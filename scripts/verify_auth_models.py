from datetime import UTC, timedelta
from hashlib import sha256
from secrets import token_urlsafe

from sqlalchemy import select

from backend.core.config import Environment, get_settings
from backend.db.session import SessionLocal
from backend.models import AuthSession, User
from backend.utils.datetime import utc_now


def main() -> None:
    if get_settings().environment != Environment.TESTING:
        raise RuntimeError("Verification requires testing environment")

    with SessionLocal() as db:
        try:
            identifier = token_urlsafe(8)

            user = User(
                username=f"smoke_{identifier}",
                email=f"smoke_{identifier}@example.com",
                password_hash="temporary-placeholder",
            )

            db.add(user)
            db.flush()

            auth_session = AuthSession(
                user_id=user.id,
                refresh_token_hash=sha256(token_urlsafe(32).encode()).hexdigest(),
                expires_at=utc_now() + timedelta(days=7),
            )

            db.add(auth_session)
            db.flush()

            user_id = user.id
            session_id = auth_session.id

            db.expire_all()

            loaded_user = db.get(User, user_id)
            loaded_session = db.get(AuthSession, session_id)

            assert loaded_user is not None
            assert loaded_session is not None

            assert loaded_user.is_active
            assert not loaded_user.is_admin

            assert loaded_user.created_at.tzinfo == UTC
            assert loaded_session.expires_at.tzinfo == UTC

            assert loaded_session.is_valid
            assert loaded_session.user.id == user_id

            assert len(loaded_user.auth_sessions) == 1

            loaded_session.revoked_at = utc_now()

            assert loaded_session.is_revoked
            assert not loaded_session.is_valid

            result = db.scalar(select(User).where(User.id == user_id))

            assert result is not None

            print("User model: OK")
            print("AuthSession model: OK")
            print("UTC datetime round trip: OK")
            print("ORM relationships: OK")
            print("Session revocation: OK")

        finally:
            db.rollback()

    print("Verification completed; temporary records rolled back")


if __name__ == "__main__":
    main()
