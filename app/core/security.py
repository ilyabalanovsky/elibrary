import hashlib
import secrets
import time

from sqlalchemy import delete

from app.db.session import DB
from app.models import Token
from app.schemas.auth import Tokens


def password_hash(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    key = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 600_000)
    return f"{salt}:{key.hex()}"


def matches(password: str, stored: str) -> bool:
    salt = stored.split(":")[0]
    return secrets.compare_digest(password_hash(password, salt), stored)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


async def issue_tokens(db: DB, user_id: int) -> Tokens:
    now = int(time.time())
    await db.execute(delete(Token).where(Token.expires <= now))
    access = secrets.token_urlsafe(32)
    refresh = secrets.token_urlsafe(32)
    for value, seconds, is_refresh in (
        (access, 15 * 60, False),
        (refresh, 7 * 86400, True),
    ):
        db.add(
            Token(
                digest=digest(value),
                user_id=user_id,
                expires=now + seconds,
                refresh=is_refresh,
            )
        )
    await db.commit()
    return Tokens(access_token=access, refresh_token=refresh)
