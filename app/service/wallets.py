from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession as Session

from app.models import Operation
from app.repository import wallets as wallets_repository
from app.schemas import CreateWalletRequest


async def get_balance(db: Session, wallet_name: str | None, user_id: int):

    if wallet_name is None:
        wallets = await wallets_repository.get_all_wallets(db, user_id)
        return {"total_balance": sum([w.balance for w in wallets])}
    if not await wallets_repository.is_wallet_exist(db, wallet_name, user_id):
        raise HTTPException(status_code=404, detail=f"Wallet '{wallet_name}' not found")
    wallet = await wallets_repository.get_wallet_balance_by_name(
        db, wallet_name, user_id
    )
    return {"wallet": wallet.name, "balance": wallet.balance}


async def create_wallet(db: Session, wallet: CreateWalletRequest, user_id: int):

    if await wallets_repository.is_wallet_exist(db, wallet.name, user_id):
        raise HTTPException(
            status_code=409, detail=f"Wallet '{wallet.name}' already exists"
        )
    try:
        wallet = await wallets_repository.create_wallet(
            db, wallet.name, wallet.initial_balance, user_id
        )
        if wallet.balance:
            db.add(
                Operation(
                    wallet_id=wallet.id,
                    user_id=user_id,
                    kind="opening",
                    amount=wallet.balance,
                    balance_after=wallet.balance,
                    description="Initial balance",
                )
            )
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Wallet already exists")
    return {
        "message": f"Wallet '{wallet.name}' created",
        "wallet": wallet.name,
        "balance": wallet.balance,
    }
