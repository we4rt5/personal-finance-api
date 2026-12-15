from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession as Session

from app.dependency import get_current_user, get_db
from app.models import User
from app.rate_limit import limit_auth
from app.schemas import TokenResponse, UserRequest, UserResponse
from app.service import users as users_service

router = APIRouter()


@router.post(
    "/users",
    response_model=UserResponse,
    status_code=201,
    dependencies=[Depends(limit_auth)],
)
async def create_user(payload: UserRequest, db: Session = Depends(get_db)):
    return await users_service.create_user(db, payload)


@router.post(
    "/auth/login", response_model=TokenResponse, dependencies=[Depends(limit_auth)]
)
async def login(payload: UserRequest, db: Session = Depends(get_db)):
    return await users_service.login(db, payload)


@router.get("/users/me", response_model=UserResponse)
async def read_current_user(current_user: User = Depends(get_current_user)):
    return current_user


@router.post("/auth/logout", status_code=204)
async def logout(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    from sqlalchemy import update

    await db.execute(
        update(User)
        .where(User.id == current_user.id)
        .values(token_version=User.token_version + 1)
    )
    await db.commit()
