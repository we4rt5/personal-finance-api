from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession as Session
from starlette.concurrency import run_in_threadpool

from app.repository import users as users_repository
from app.schemas import UserRequest
from app.security import DUMMY_HASH, create_access_token, password_hash


async def create_user(db: Session, payload: UserRequest):
    if await users_repository.get_user(db, payload.login):
        raise HTTPException(status_code=409, detail="User already exists")
    try:
        user = await users_repository.create_user(
            db,
            payload.login,
            await run_in_threadpool(password_hash.hash, payload.password),
        )
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="User already exists")
    return user


async def login(db: Session, payload: UserRequest):
    user = await users_repository.get_user(db, payload.login)
    valid = await run_in_threadpool(
        password_hash.verify,
        payload.password,
        user.hashed_password if user else DUMMY_HASH,
    )
    if not user or not valid:
        raise HTTPException(
            status_code=401,
            detail="Incorrect login or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return {
        "access_token": create_access_token(user.id, user.token_version),
        "token_type": "bearer",
    }
