from datetime import timedelta
from hashlib import sha256
from secrets import token_urlsafe
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pwdlib import PasswordHash
from pydantic import BaseModel, EmailStr, Field, model_validator
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from backend.api.dependencies import DatabaseSession
from backend.core.config import Environment, get_settings
from backend.models import AuthSession, User
from backend.utils.datetime import utc_now

router = APIRouter(tags=["Authentication"])
passwords = PasswordHash.recommended()
settings = get_settings()


class Register(BaseModel):
    username: str = Field(min_length=3, max_length=30, pattern=r"^[a-zA-Z0-9_.-]+$")
    email: EmailStr
    password: str = Field(min_length=12, max_length=256)
    confirmation: str

    @model_validator(mode="after")
    def match(self):
        if self.password != self.confirmation:
            raise ValueError("Passwords differ")
        return self


class Login(BaseModel):
    username: str
    password: str = Field(max_length=256)
    remember_me: bool = False


class PasswordChange(BaseModel):
    current_password: str
    password: str = Field(min_length=12, max_length=256)
    confirmation: str


class Profile(BaseModel):
    username: str = Field(min_length=3, max_length=30, pattern=r"^[a-zA-Z0-9_.-]+$")
    email: EmailStr


def public(user):
    return {
        k: getattr(user, k)
        for k in ("id", "username", "email", "is_active", "is_admin", "created_at", "last_login_at")
    }


def commit(db):
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Duplicate value") from exc


def digest(token):
    return sha256(token.encode()).hexdigest()


def issue(response, session, remember=False):
    now = utc_now()
    refresh = token_urlsafe(48)
    session.refresh_token_hash = digest(refresh)
    access = jwt.encode(
        {
            "sub": str(session.user_id),
            "sid": str(session.id),
            "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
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
        max_age=settings.access_token_expire_minutes * 60,
    )
    response.set_cookie(
        "jt_refresh",
        refresh,
        httponly=True,
        secure=secure,
        samesite="strict",
        max_age=max(0, int((session.expires_at - now).total_seconds())) if remember else None,
    )


def current_session(request: Request, db: DatabaseSession):
    try:
        claims = jwt.decode(
            request.cookies.get("jt_access", ""),
            settings.secret_key.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "sub", "sid", "type"]},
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
        return session
    except (jwt.PyJWTError, ValueError, TypeError) as exc:
        raise HTTPException(401, "Authentication required") from exc


CurrentSession = Annotated[AuthSession, Depends(current_session)]


def current_user(session: CurrentSession):
    return session.user


CurrentUser = Annotated[User, Depends(current_user)]


def admin(user: CurrentUser):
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
    user = db.scalar(
        select(User).where(
            (User.username == data.username.lower()) | (User.email == data.username.lower())
        )
    )
    if not user or not user.is_active or not passwords.verify(data.password, user.password_hash):
        raise HTTPException(401, "Invalid credentials")
    now = utc_now()
    session = AuthSession(
        user_id=user.id,
        refresh_token_hash=digest(token_urlsafe(48)),
        expires_at=now + timedelta(days=settings.refresh_token_expire_days),
        user_agent=request.headers.get("user-agent", "")[:512],
        ip_address=request.client.host if request.client else None,
    )
    db.add(session)
    db.flush()
    issue(response, session, data.remember_me)
    user.last_login_at = now
    commit(db)
    return public(user)


@router.post("/auth/refresh")
def refresh(request: Request, response: Response, db: DatabaseSession):
    old = digest(request.cookies.get("jt_refresh", ""))
    session = db.scalar(select(AuthSession).where(AuthSession.refresh_token_hash == old))
    if not session or not session.is_valid or not session.user.is_active:
        raise HTTPException(401, "Invalid session")
    issue(response, session)
    session.last_used_at = utc_now()
    db.commit()
    return public(session.user)


@router.post("/auth/logout")
def logout(request: Request, response: Response, db: DatabaseSession):
    session = db.scalar(
        select(AuthSession).where(
            AuthSession.refresh_token_hash == digest(request.cookies.get("jt_refresh", ""))
        )
    )
    if session:
        session.revoked_at = utc_now()
        db.commit()
    for key in ("jt_access", "jt_refresh"):
        response.delete_cookie(key)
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
    user.password_hash = passwords.hash(data.password)
    db.execute(
        update(AuthSession).where(AuthSession.user_id == user.id).values(revoked_at=utc_now())
    )
    db.commit()
    return {"ok": True}


@router.get("/users/me/sessions")
def sessions(user: CurrentUser, db: DatabaseSession):
    return [
        {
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
        }
        for s in db.scalars(select(AuthSession).where(AuthSession.user_id == user.id))
    ]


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
            update(AuthSession).where(AuthSession.user_id == uid).values(revoked_at=utc_now())
        )
    db.commit()
    return public(target)
