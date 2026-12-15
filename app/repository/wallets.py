from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Wallet


async def get_wallet_balance_by_name(db: AsyncSession, wallet_name: str, user_id: int):
    return await db.scalar(
        select(Wallet).where(Wallet.name == wallet_name, Wallet.user_id == user_id)
    )


async def is_wallet_exist(db: AsyncSession, wallet_name: str, user_id: int):
    return await get_wallet_balance_by_name(db, wallet_name, user_id) is not None


async def get_all_wallets(db: AsyncSession, user_id: int):
    return list(await db.scalars(select(Wallet).where(Wallet.user_id == user_id)))


async def create_wallet(
    db: AsyncSession, wallet_name: str, amount: Decimal, user_id: int
):
    wallet = Wallet(name=wallet_name, balance=amount, user_id=user_id)
    db.add(wallet)
    await db.flush()
    return wallet


async def add_income(db: AsyncSession, wallet_name: str, amount: Decimal, user_id: int):
    return await db.scalar(
        update(Wallet)
        .where(
            Wallet.name == wallet_name,
            Wallet.user_id == user_id,
            Wallet.balance <= Decimal("999999999999.99") - amount,
        )
        .values(balance=Wallet.balance + amount)
        .returning(Wallet)
        .execution_options(populate_existing=True)
    )


async def add_expense(
    db: AsyncSession, wallet_name: str, amount: Decimal, user_id: int
):
    return await db.scalar(
        update(Wallet)
        .where(
            Wallet.name == wallet_name,
            Wallet.user_id == user_id,
            Wallet.balance >= amount,
        )
        .values(balance=Wallet.balance - amount)
        .returning(Wallet)
        .execution_options(populate_existing=True)
    )
