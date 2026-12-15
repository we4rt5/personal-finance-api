import httpx
from fastapi import HTTPException

from app.config import settings


def get_http_client():
    return httpx.AsyncClient(timeout=settings.http_timeout, follow_redirects=False)


async def get_rates(base: str, target: str, client: httpx.AsyncClient):
    try:
        response = await client.get(
            settings.rates_url,
            params={"base": base, "symbols": target},
        )
        response.raise_for_status()
        data = response.json()
        rate = data["rates"][target]
        if not isinstance(rate, (int, float)) or rate <= 0:
            raise ValueError("Invalid rate")
        return {"base": base, "target": target, "rate": rate, "date": data["date"]}
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Currency provider timeout")
    except httpx.HTTPError, ValueError, KeyError, TypeError:
        raise HTTPException(status_code=502, detail="Currency provider unavailable")
