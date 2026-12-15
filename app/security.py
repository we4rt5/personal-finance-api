from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from app.config import settings

password_hash = PasswordHash.recommended()
SECRET_KEY = settings.jwt_secret_key
ALGORITHM = "HS256"
DUMMY_HASH = password_hash.hash("dummy-password")


def create_access_token(user_id: int, token_version: int = 0) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(user_id),
            "ver": token_version,
            "iat": now,
            "exp": now + timedelta(minutes=settings.token_minutes),
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
