from datetime import timedelta
from hashlib import sha256
from secrets import token_urlsafe
from typing import Annotated, Any, Self
from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pwdlib import PasswordHash
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.api.dependencies import DatabaseSession
from backend.core.config import Environment, get_settings
from backend.models import AuthSession, User
from backend.services.login_limits import client_ip, release, reserve
from backend.utils.datetime import utc_now

router = APIRouter(tags=["Authentication"])
passwords = PasswordHash.recommended()
settings = get_settings()
dummy_hash = passwords.hash(token_urlsafe(32))
issuer = f"jobtracker:{settings.environment}"
audience = "jobtracker-api"


class Profile(BaseModel):
    username: str = Field(min_length=3, max_length=30, pattern=r"^[a-zA-Z0-9_.-]+$")
    email: EmailStr

    @field_validator("username", "email", mode="before")
    @classmethod
    def normalize(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value


class Register(Profile):
    password: str = Field(min_length=12, max_length=256)
    confirmation: str = Field(max_length=256)

    @model_validator(mode="after")
    def match(self) -> Self:
        if self.password != self.confirmation:
            raise ValueError("Passwords differ")
        return self


class Login(BaseModel):
    username: str = Field(max_length=254)
    password: str = Field(max_length=256)
    remember_me: bool = False


class PasswordChange(BaseModel):
    current_password: str = Field(max_length=256)
    password: str = Field(min_length=12, max_length=256)
    confirmation: str = Field(max_length=256)


def public(user: User) -> dict[str, Any]:
    return {
        k: getattr(user, k)
        for k in ("id", "username", "email", "is_active", "is_admin", "created_at", "last_login_at")
    }


def commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Duplicate value") from exc


def digest(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def issue(response: Response, session: AuthSession) -> None:
    now = utc_now()
    refresh = token_urlsafe(48)
    session.refresh_token_hash = digest(refresh)
    ttl = settings.access_seconds or settings.access_token_expire_minutes * 60
    remaining = max(1, int((session.expires_at - now).total_seconds()))
    response.headers["X-Session-Expires"] = str(session.expires_at.timestamp())
    access = jwt.encode(
        {
            "sub": str(session.user_id),
            "sid": str(session.id),
            "exp": min(session.expires_at, now + timedelta(seconds=ttl)),
            "iss": issuer,
            "aud": audience,
            "jti": token_urlsafe(16),
            "iat": now,
            "type": "access",
        },
        settings.secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )
    secure = settings.environment == Environment.PRODUCTION
    response.set_cookie(
        "jt_access",
        access,
        httponly=True,
        secure=secure,
        samesite="strict",
        path=settings.api_prefix,
        max_age=min(remaining, ttl) if session.remember_me else None,
    )
    response.set_cookie(
        "jt_refresh",
        refresh,
        httponly=True,
        secure=secure,
        samesite="strict",
        path=settings.api_prefix + "/auth",
        max_age=remaining if session.remember_me else None,
    )


def current_session(request: Request, db: DatabaseSession) -> AuthSession:
    try:
        claims = jwt.decode(
            request.cookies.get("jt_access", ""),
            settings.secret_key.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            issuer=issuer,
            audience=audience,
            options={"require": ["exp", "iat", "jti", "iss", "aud", "sub", "sid", "type"]},
        )
        session = db.get(AuthSession, UUID(claims["sid"]))
        if (
            claims["type"] != "access"
            or session is None
            or str(session.user_id) != claims["sub"]
            or not session.is_valid
            or not session.user.is_active
        ):
            raise ValueError()
        now = utc_now()
        cutoff = now - timedelta(minutes=5)
        if session.last_used_at < cutoff:
            db.execute(
                update(AuthSession)
                .where(AuthSession.id == session.id, AuthSession.last_used_at < cutoff)
                .values(last_used_at=now)
            )
            db.commit()
        return session
    except (jwt.PyJWTError, ValueError, TypeError, AttributeError, OverflowError) as exc:
        raise HTTPException(401, "Authentication required") from exc


CurrentSession = Annotated[AuthSession, Depends(current_session)]


def current_user(session: CurrentSession) -> User:
    return session.user


CurrentUser = Annotated[User, Depends(current_user)]


def admin(user: CurrentUser) -> User:
    if not user.is_admin:
        raise HTTPException(403, "Administrator required")
    return user


Admin = Annotated[User, Depends(admin)]


@router.post("/auth/register", status_code=201)
def register(data: Register, db: DatabaseSession):
    user = User(
        username=data.username.lower(),
        email=str(data.email).lower(),
        password_hash=passwords.hash(data.password),
    )
    db.add(user)
    commit(db)
    return public(user)


@router.post("/auth/login")
def login(data: Login, request: Request, response: Response, db: DatabaseSession):
    identifier = data.username.strip().lower()
    peer = client_ip(request)
    ticket = reserve(identifier, peer)
    user = db.scalar(select(User).where((User.username == identifier) | (User.email == identifier)))
    valid, upgraded = passwords.verify_and_update(
        data.password, user.password_hash if user else dummy_hash
    )
    if not user or not user.is_active or not valid:
        raise HTTPException(401, "Invalid credentials")
    release(*ticket)
    # Serialize login with password changes and deactivation before inserting a session.
    result = db.execute(
        update(User)
        .where(
            User.id == user.id, User.is_active.is_(True), User.password_hash == user.password_hash
        )
        .values(last_login_at=utc_now(), password_hash=upgraded or user.password_hash)
    )
    if result.rowcount != 1:
        raise HTTPException(401, "Invalid credentials")
    now = utc_now()
    session = AuthSession(
        user_id=user.id,
        refresh_token_hash=digest(token_urlsafe(48)),
        remember_me=data.remember_me,
        expires_at=now
        + timedelta(seconds=settings.session_seconds or settings.refresh_token_expire_days * 86400),
        user_agent=request.headers.get("user-agent", "")[:512],
        ip_address=peer,
    )
    db.add(session)
    db.flush()
    issue(response, session)
    commit(db)
    return public(user)


@router.post("/auth/refresh")
def refresh(request: Request, response: Response, db: DatabaseSession):
    old = digest(request.cookies.get("jt_refresh", ""))
    # SQLite acquires the writer lock before checking the single-use hash.
    session = db.scalar(
        update(AuthSession)
        .where(
            AuthSession.refresh_token_hash == old,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > utc_now(),
        )
        .values(last_used_at=utc_now())
        .returning(AuthSession)
    )
    if not session or not session.is_valid or not session.user.is_active:
        raise HTTPException(401, "Invalid session")
    issue(response, session)
    db.commit()
    return public(session.user)


@router.post("/auth/logout")
def logout(request: Request, response: Response, db: DatabaseSession):
    db.execute(
        update(AuthSession)
        .where(
            AuthSession.refresh_token_hash == digest(request.cookies.get("jt_refresh", "")),
            AuthSession.revoked_at.is_(None),
        )
        .values(revoked_at=utc_now())
    )
    db.commit()
    for key in ("jt_access", "jt_refresh"):
        response.delete_cookie(
            key,
            path=settings.api_prefix + ("/auth" if key == "jt_refresh" else ""),
            secure=settings.environment == Environment.PRODUCTION,
            httponly=True,
            samesite="strict",
        )
    return {"ok": True}


@router.get("/users/me")
def me(user: CurrentUser):
    return public(user)


@router.put("/users/me")
def profile(data: Profile, user: CurrentUser, db: DatabaseSession):
    user.username = data.username.lower()
    user.email = str(data.email).lower()
    commit(db)
    return public(user)


@router.post("/users/me/password")
def change_password(data: PasswordChange, user: CurrentUser, db: DatabaseSession):
    if data.password != data.confirmation or not passwords.verify(
        data.current_password, user.password_hash
    ):
        raise HTTPException(400, "Invalid password or confirmation")
    result = db.execute(
        update(User)
        .where(
            User.id == user.id, User.is_active.is_(True), User.password_hash == user.password_hash
        )
        .values(password_hash=passwords.hash(data.password))
    )
    if result.rowcount != 1:
        raise HTTPException(401, "Authentication required")
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=utc_now())
    )
    db.commit()
    return {"ok": True}


@router.get("/users/me/sessions")
def sessions(user: CurrentUser, current: CurrentSession, db: DatabaseSession):
    return [
        {
            "current": s.id == current.id,
            "state": "revoked" if s.is_revoked else "expired" if s.is_expired else "active",
            **{
                k: getattr(s, k)
                for k in (
                    "id",
                    "created_at",
                    "expires_at",
                    "revoked_at",
                    "last_used_at",
                    "user_agent",
                    "ip_address",
                )
            },
        }
        for s in db.scalars(select(AuthSession).where(AuthSession.user_id == user.id))
    ]


@router.delete("/users/me/sessions/others")
def revoke_others(current: CurrentSession, db: DatabaseSession) -> dict[str, bool]:
    db.execute(
        update(AuthSession)
        .where(
            AuthSession.user_id == current.user_id,
            AuthSession.id != current.id,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > utc_now(),
        )
        .values(revoked_at=utc_now())
    )
    db.commit()
    return {"ok": True}


@router.delete("/users/me/sessions/{sid}")
def revoke(sid: UUID, user: CurrentUser, db: DatabaseSession):
    s = db.get(AuthSession, sid)
    if not s or s.user_id != user.id:
        raise HTTPException(404, "Session not found")
    s.revoked_at = utc_now()
    db.commit()
    return {"ok": True}


@router.get("/admin/users")
def users(user: Admin, db: DatabaseSession):
    return [public(u) for u in db.scalars(select(User))]


@router.patch("/admin/users/{uid}")
def activate(uid: int, active: bool, user: Admin, db: DatabaseSession):
    target = db.get(User, uid)
    if not target:
        raise HTTPException(404, "User not found")
    if target.id == user.id:
        raise HTTPException(400, "Cannot change own activation")
    target.is_active = active
    if not active:
        db.execute(
            update(AuthSession)
            .where(AuthSession.user_id == uid, AuthSession.revoked_at.is_(None))
            .values(revoked_at=utc_now())
        )
    db.commit()
    return public(target)
