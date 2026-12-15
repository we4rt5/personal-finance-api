from fastapi import APIRouter, Depends, Query

from app.dependency import get_current_user
from app.service.rates import get_http_client, get_rates

router = APIRouter()


@router.get("/rates", dependencies=[Depends(get_current_user)])
async def rates(
    base: str = Query("EUR", pattern="^[A-Z]{3}$"),
    target: str = Query("USD", pattern="^[A-Z]{3}$"),
):
    if base == target:
        return {"base": base, "target": target, "rate": 1, "date": None}
    async with get_http_client() as client:
        return await get_rates(base, target, client)
