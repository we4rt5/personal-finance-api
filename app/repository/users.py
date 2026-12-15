from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User


async def get_user(db: AsyncSession, login: str) -> User | None:
    return await db.scalar(select(User).where(User.login == login))


async def create_user(db: AsyncSession, login: str, hashed_password: str) -> User:
    user = User(login=login, hashed_password=hashed_password)
    db.add(user)
    await db.flush()
    return user
