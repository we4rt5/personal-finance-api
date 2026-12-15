from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession as Session

from app.dependency import get_current_user, get_db
from app.models import Operation, User, Wallet
from app.schemas import OperationRequest, OperationResponse, OperationResult
from app.service import operations as operations_service

router = APIRouter()


@router.post("/operations/income", response_model=OperationResult)
async def add_income(
    operation: OperationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await operations_service.add_income(db, operation, current_user.id)


@router.post("/operations/expense", response_model=OperationResult)
async def add_expense(
    operation: OperationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await operations_service.add_expense(db, operation, current_user.id)


@router.get("/operations", response_model=list[OperationResponse])
async def history(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    rows = await db.execute(
        select(Operation, Wallet.name)
        .join(Wallet)
        .where(Wallet.user_id == current_user.id)
        .order_by(Operation.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return [
        {
            "id": op.id,
            "wallet": name,
            "kind": op.kind,
            "amount": op.amount,
            "balance_after": op.balance_after,
            "description": op.description,
            "created_at": op.created_at,
        }
        for op, name in rows
    ]
