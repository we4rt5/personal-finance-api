from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession as Session

from app.dependency import get_current_user, get_db
from app.models import User
from app.schemas import (
    BalanceResponse,
    CreateWalletRequest,
    TotalBalanceResponse,
    WalletCreatedResponse,
    WalletResponse,
)
from app.service import wallets as wallets_service

router = APIRouter()


@router.get("/balance", response_model=BalanceResponse | TotalBalanceResponse)
async def get_balance(
    wallet_name: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await wallets_service.get_balance(db, wallet_name, current_user.id)


@router.post("/wallets", response_model=WalletCreatedResponse)
async def create_wallet(
    wallet: CreateWalletRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await wallets_service.create_wallet(db, wallet, current_user.id)


@router.get("/wallets", response_model=list[WalletResponse])
async def list_wallets(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    from app.repository.wallets import get_all_wallets

    return [
        {"id": wallet.id, "name": wallet.name, "balance": wallet.balance}
        for wallet in await get_all_wallets(db, current_user.id)
    ]
