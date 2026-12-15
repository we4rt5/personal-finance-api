from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession as Session

from app.models import Operation
from app.repository import wallets as wallets_repository
from app.schemas import OperationRequest


async def _add_income(db: Session, operation: OperationRequest, user_id: int):

    if not await wallets_repository.is_wallet_exist(db, operation.wallet_name, user_id):
        raise HTTPException(
            status_code=404, detail=f"Wallet '{operation.wallet_name}' not found"
        )
    wallet = await wallets_repository.add_income(
        db, operation.wallet_name, operation.amount, user_id
    )
    if wallet is None:
        raise HTTPException(400, "Balance limit exceeded")
    db.add(
        Operation(
            user_id=user_id,
            request_key=operation.request_key,
            wallet_id=wallet.id,
            kind="income",
            amount=operation.amount,
            balance_after=wallet.balance,
            description=operation.description,
        )
    )
    await db.commit()
    return {
        "message": "Income added",
        "wallet": operation.wallet_name,
        "amount": operation.amount,
        "description": operation.description,
        "new_balance": wallet.balance,
    }


async def _add_expense(db: Session, operation: OperationRequest, user_id: int):

    if not await wallets_repository.is_wallet_exist(db, operation.wallet_name, user_id):
        raise HTTPException(
            status_code=404, detail=f"Wallet '{operation.wallet_name}' not found"
        )
    wallet = await wallets_repository.get_wallet_balance_by_name(
        db, operation.wallet_name, user_id
    )
    if wallet.balance < operation.amount:
        raise HTTPException(status_code=400, detail="Insufficient funds")
    wallet = await wallets_repository.add_expense(
        db, operation.wallet_name, operation.amount, user_id
    )
    if wallet is None:
        raise HTTPException(status_code=400, detail="Insufficient funds")
    db.add(
        Operation(
            user_id=user_id,
            request_key=operation.request_key,
            wallet_id=wallet.id,
            kind="expense",
            amount=operation.amount,
            balance_after=wallet.balance,
            description=operation.description,
        )
    )
    await db.commit()
    return {
        "message": "Expense added",
        "wallet": operation.wallet_name,
        "amount": operation.amount,
        "description": operation.description,
        "new_balance": wallet.balance,
    }


async def execute(db, operation, user_id, kind):
    async def previous():
        if operation.request_key is None:
            return None
        return await db.scalar(
            select(Operation).where(
                Operation.user_id == user_id,
                Operation.request_key == operation.request_key,
            )
        )

    def replay(saved):
        if (
            saved.kind != kind
            or saved.amount != operation.amount
            or saved.description != operation.description
            or saved.wallet_id != wallet.id
        ):
            raise HTTPException(409, "Request key already used with different data")
        return {
            "message": "Income added" if kind == "income" else "Expense added",
            "wallet": operation.wallet_name,
            "amount": saved.amount,
            "description": saved.description,
            "new_balance": saved.balance_after,
        }

    wallet = await wallets_repository.get_wallet_balance_by_name(
        db, operation.wallet_name, user_id
    )
    if wallet is None:
        raise HTTPException(404, "Wallet not found")
    saved = await previous()
    if saved:
        return replay(saved)
    try:
        return await (_add_income if kind == "income" else _add_expense)(
            db, operation, user_id
        )
    except IntegrityError:
        await db.rollback()
        saved = await previous()
        if saved:
            wallet = await wallets_repository.get_wallet_balance_by_name(
                db, operation.wallet_name, user_id
            )
            return replay(saved)
        raise


async def add_income(db, operation, user_id):
    return await execute(db, operation, user_id, "income")


async def add_expense(db, operation, user_id):
    return await execute(db, operation, user_id, "expense")
