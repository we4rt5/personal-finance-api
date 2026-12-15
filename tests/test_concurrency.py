import asyncio

import httpx
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.database import Base
from app.dependency import get_db
from app.rate_limit import attempts
from main import app


@pytest.mark.asyncio
async def test_concurrent_expenses_and_duplicate_wallet(tmp_path):
    attempts.clear()
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/concurrent.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def database():
        async with factory() as db:
            try:
                yield db
            except Exception:
                await db.rollback()
                raise

    app.dependency_overrides[get_db] = database
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as c:
            data = {"login": "concurrent", "password": "password123"}
            await c.post("/api/v1/users", json=data)
            token = (await c.post("/api/v1/auth/login", json=data)).json()[
                "access_token"
            ]
            h = {"Authorization": f"Bearer {token}"}
            responses = await asyncio.gather(
                *[
                    c.post(
                        "/api/v1/wallets",
                        headers=h,
                        json={"name": "cash", "initial_balance": 100},
                    )
                    for _ in range(2)
                ]
            )
            assert sorted(r.status_code for r in responses) == [200, 409]
            responses = await asyncio.gather(
                *[
                    c.post(
                        "/api/v1/operations/expense",
                        headers=h,
                        json={"wallet_name": "cash", "amount": 80},
                    )
                    for _ in range(2)
                ]
            )
            assert sorted(r.status_code for r in responses) == [200, 400]
            assert (
                str(
                    (await c.get("/api/v1/balance?wallet_name=cash", headers=h)).json()[
                        "balance"
                    ]
                )
                == "20"
            )
            data = {"wallet_name": "cash", "amount": 5, "request_key": "concurrent-key"}
            responses = await asyncio.gather(
                *[
                    c.post("/api/v1/operations/income", headers=h, json=data)
                    for _ in range(2)
                ]
            )
            assert [r.status_code for r in responses] == [200, 200]
            assert (
                str(
                    (await c.get("/api/v1/balance?wallet_name=cash", headers=h)).json()[
                        "balance"
                    ]
                )
                == "25"
            )
    finally:
        app.dependency_overrides.clear()
        await engine.dispose()
