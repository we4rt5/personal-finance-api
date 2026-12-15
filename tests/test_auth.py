import os

os.environ["JWT_SECRET_KEY"] = "test-secret-key-only-for-tests-123456789"

import httpx
import jwt
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.dependency import get_db
from app.security import SECRET_KEY
from main import app


@pytest_asyncio.fixture
async def client():
    from app.rate_limit import attempts

    attempts.clear()
    engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def database():
        async with factory() as db:
            yield db

    app.dependency_overrides[get_db] = database
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c
    app.dependency_overrides.clear()
    await engine.dispose()


async def register(client, login="alice"):
    data = {"login": login, "password": "password123"}
    r = await client.post("/api/v1/users", json=data)
    assert r.status_code == 201
    assert set(r.json()) == {"id", "login"}
    token = (await client.post("/api/v1/auth/login", json=data)).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_auth(client):
    headers = await register(client)
    assert (await client.get("/api/v1/users/me", headers=headers)).json()[
        "login"
    ] == "alice"
    assert (
        await client.post(
            "/api/v1/users", json={"login": "alice", "password": "password123"}
        )
    ).status_code == 409
    assert (
        await client.post(
            "/api/v1/auth/login", json={"login": "alice", "password": "incorrect"}
        )
    ).status_code == 401


@pytest.mark.asyncio
@pytest.mark.parametrize("path", ["/users/me", "/balance", "/rates"])
@pytest.mark.parametrize(
    "token",
    [
        "",
        "alice",
        jwt.encode({"sub": "1", "iat": 1, "exp": 2}, SECRET_KEY, algorithm="HS256"),
    ],
)
async def test_unauthorized(client, path, token):
    assert (
        await client.get("/api/v1" + path, headers={"Authorization": "Bearer " + token})
    ).status_code == 401


@pytest.mark.asyncio
async def test_wallet_ownership_and_operations(client):
    a, b = await register(client), await register(client, "bob")
    assert (
        await client.post(
            "/api/v1/wallets", headers=a, json={"name": "cash", "initial_balance": 100}
        )
    ).status_code == 200
    op = {"wallet_name": "cash", "amount": 10}
    assert (
        await client.post("/api/v1/operations/expense", headers=b, json=op)
    ).status_code == 404
    assert (
        await client.post("/api/v1/operations/expense", headers=a, json=op)
    ).status_code == 200
    assert (
        await client.post("/api/v1/operations/income", headers=a, json=op)
    ).status_code == 200
    assert (
        await client.post(
            "/api/v1/operations/expense", headers=a, json={**op, "amount": 101}
        )
    ).status_code == 400
    result = await client.get("/api/v1/balance?wallet_name=cash", headers=a)
    assert float(result.json()["balance"]) == 100
    assert (
        float((await client.get("/api/v1/balance", headers=b)).json()["total_balance"])
        == 0
    )
    assert (
        await client.post("/api/v1/wallets", headers=b, json={"name": "cash"})
    ).status_code == 200
    assert (
        await client.post(
            "/api/v1/operations/income", headers=a, json={**op, "amount": -1}
        )
    ).status_code == 422


@pytest.mark.asyncio
@pytest.mark.parametrize("mode,expected", [("ok", 200), ("timeout", 504), ("bad", 502)])
async def test_rates(client, monkeypatch, mode, expected):
    headers = await register(client)

    def respond(request):
        if mode == "timeout":
            raise httpx.ReadTimeout("timeout", request=request)
        return httpx.Response(
            200,
            json={"rates": {"USD": 1.1}, "date": "2026-12-14"} if mode == "ok" else {},
        )

    monkeypatch.setattr(
        "app.api.v1.rates.get_http_client",
        lambda: httpx.AsyncClient(transport=httpx.MockTransport(respond)),
    )
    response = await client.get("/api/v1/rates", headers=headers)
    assert response.status_code == expected
    if mode == "ok":
        assert response.json()["rate"] == 1.1


@pytest.mark.asyncio
async def test_page(client):
    response = await client.get("/")
    assert response.status_code == 200
    assert "Мои финансы" in response.text


@pytest.mark.asyncio
async def test_history(client):
    a = await register(client)
    b = await register(client, "bob")
    await client.post("/api/v1/wallets", headers=a, json={"name": "cash"})
    await client.post(
        "/api/v1/operations/income",
        headers=a,
        json={"wallet_name": "cash", "amount": 10, "description": "salary"},
    )
    rows = (await client.get("/api/v1/operations", headers=a)).json()
    assert len(rows) == 1
    assert rows[0]["description"] == "salary"
    assert (await client.get("/api/v1/operations", headers=b)).json() == []


@pytest.mark.asyncio
async def test_money(client):
    h = await register(client)
    await client.post(
        "/api/v1/wallets", headers=h, json={"name": "cash", "initial_balance": "0.10"}
    )
    for _ in range(3):
        r = await client.post(
            "/api/v1/operations/income",
            headers=h,
            json={"wallet_name": "cash", "amount": "0.10"},
        )
        assert r.status_code == 200
    r = await client.get("/api/v1/balance?wallet_name=cash", headers=h)
    assert str(r.json()["balance"]) == "0.4"
    assert (
        await client.post(
            "/api/v1/operations/income",
            headers=h,
            json={"wallet_name": "cash", "amount": "0.001"},
        )
    ).status_code == 422


@pytest.mark.asyncio
async def test_login_rate_limit(client):
    for _ in range(10):
        r = await client.post(
            "/api/v1/auth/login", json={"login": "missing", "password": "password123"}
        )
        assert r.status_code == 401
    r = await client.post(
        "/api/v1/auth/login", json={"login": "missing", "password": "password123"}
    )
    assert r.status_code == 429
    assert r.headers["retry-after"] == "60"


@pytest.mark.asyncio
async def test_duplicate_wallet(client):
    h = await register(client)
    payload = {"name": "cash"}
    assert (
        await client.post("/api/v1/wallets", headers=h, json=payload)
    ).status_code == 200
    assert (
        await client.post("/api/v1/wallets", headers=h, json=payload)
    ).status_code == 409


@pytest.mark.asyncio
async def test_idempotent_operation(client):
    h = await register(client)
    await client.post("/api/v1/wallets", headers=h, json={"name": "cash"})
    data = {"wallet_name": "cash", "amount": 10, "request_key": "one-request"}
    first = await client.post("/api/v1/operations/income", headers=h, json=data)
    second = await client.post("/api/v1/operations/income", headers=h, json=data)
    assert first.json() == second.json()
    assert len((await client.get("/api/v1/operations", headers=h)).json()) == 1
    assert (
        await client.post(
            "/api/v1/operations/income", headers=h, json={**data, "amount": 20}
        )
    ).status_code == 409


@pytest.mark.asyncio
async def test_logout_revokes_token(client):
    h = await register(client)
    assert (await client.post("/api/v1/auth/logout", headers=h)).status_code == 204
    assert (await client.get("/api/v1/users/me", headers=h)).status_code == 401


@pytest.mark.asyncio
async def test_health_and_opening_balance(client):
    assert (await client.get("/health/live")).status_code == 200
    r = await client.get("/health/ready")
    assert r.status_code == 200
    assert r.headers["X-Request-ID"]
    h = await register(client)
    await client.post(
        "/api/v1/wallets",
        headers=h,
        json={"name": "opening", "initial_balance": "12.34"},
    )
    rows = (await client.get("/api/v1/operations", headers=h)).json()
    assert rows[0]["kind"] == "opening"
    assert str(rows[0]["amount"]) == "12.34"


@pytest.mark.asyncio
async def test_balance_limit(client):
    h = await register(client)
    await client.post(
        "/api/v1/wallets",
        headers=h,
        json={"name": "max", "initial_balance": "999999999999.99"},
    )
    r = await client.post(
        "/api/v1/operations/income",
        headers=h,
        json={"wallet_name": "max", "amount": "0.01"},
    )
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_proxy_rate_limit(monkeypatch):
    from fastapi import HTTPException
    from starlette.requests import Request

    from app.rate_limit import attempts, limit_auth

    attempts.clear()
    monkeypatch.setenv("TRUSTED_PROXY", "172.30.0.2")

    def request(peer, forwarded):
        return Request(
            {
                "type": "http",
                "client": (peer, 1234),
                "headers": [(b"x-forwarded-for", forwarded.encode())],
            }
        )

    for _ in range(10):
        await limit_auth(request("172.30.0.2", "203.0.113.1"))
    with pytest.raises(HTTPException) as error:
        await limit_auth(request("172.30.0.2", "203.0.113.1"))
    assert error.value.status_code == 429
    await limit_auth(request("172.30.0.2", "203.0.113.2"))
    attempts.clear()
    for i in range(10):
        await limit_auth(request("198.51.100.1", f"203.0.113.{i}"))
    with pytest.raises(HTTPException):
        await limit_auth(request("198.51.100.1", "203.0.113.99"))
    attempts.clear()
