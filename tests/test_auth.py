import pytest
from httpx import AsyncClient, ASGITransport
import os, sys
from datetime import datetime, timezone, timedelta
import hashlib
ROOT = os.path.dirname(os.path.dirname(__file__))
if ROOT not in sys.path:
    sys.path.append(ROOT)
from app.core.database import get_db
from app.repositories.refresh_token_repository import refresh_token_repository
from app.main import app
BASE = "/rdfz-md-server"


@pytest.mark.asyncio
async def test_register_and_duplicate():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        payload = {"username": "u_test1", "email": "u_test1@example.com", "password": "pass123"}
        r1 = await client.post(f"{BASE}/auth/register", json=payload)
        j1 = r1.json()
        assert j1["code"] in (0, 1)
        r2 = await client.post(f"{BASE}/auth/register", json=payload)
        assert r2.json()["code"] == 1


@pytest.mark.asyncio
async def test_login_success_and_wrong_password():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        await client.post(f"{BASE}/auth/register", json={"username": "u_login", "email": "u_login@example.com", "password": "pass123"})
        ok = await client.post(f"{BASE}/auth/login", json={"email": "u_login@example.com", "password": "pass123"})
        assert ok.status_code == 200
        data = ok.json()["data"]
        assert data["accessToken"] and data["refreshToken"]
        wrong = await client.post(f"{BASE}/auth/login", json={"email": "u_login@example.com", "password": "bad"})
        assert wrong.status_code == 401


@pytest.mark.asyncio
async def test_form_login_oauth2_password():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        await client.post(f"{BASE}/auth/register", json={"username": "u_form", "email": "u_form@example.com", "password": "pass123"})
        # form login uses username as email
        resp = await client.post(
            f"{BASE}/auth/token",
            data={"username": "u_form@example.com", "password": "pass123"},
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body.get("access_token") and body.get("refresh_token")


@pytest.mark.asyncio
async def test_refresh_and_old_token_invalid():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        await client.post(f"{BASE}/auth/register", json={"username": "u_refresh", "email": "u_refresh@example.com", "password": "pass123"})
        login = await client.post(f"{BASE}/auth/login", json={"email": "u_refresh@example.com", "password": "pass123"})
        rt = login.json()["data"]["refreshToken"]
        r1 = await client.post(f"{BASE}/auth/refresh", json={"refreshToken": rt})
        assert r1.status_code == 200
        new_rt = r1.json()["data"]["refreshToken"]
        r_old = await client.post(f"{BASE}/auth/refresh", json={"refreshToken": rt})
        assert r_old.status_code == 401
        r_new = await client.post(f"{BASE}/auth/refresh", json={"refreshToken": new_rt})
        assert r_new.status_code == 200
        # fake token (random string)
        fake = await client.post(f"{BASE}/auth/refresh", json={"refreshToken": "not-a-jwt"})
        assert fake.status_code == 401


@pytest.mark.asyncio
async def test_logout():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        await client.post(f"{BASE}/auth/register", json={"username": "u_logout", "email": "u_logout@example.com", "password": "pass123"})
        login = await client.post(f"{BASE}/auth/login", json={"email": "u_logout@example.com", "password": "pass123"})
        rt = login.json()["data"]["refreshToken"]
        out = await client.post(f"{BASE}/auth/logout", json={"refreshToken": rt})
        assert out.status_code == 200
        # second logout should still be 200 (幂等)
        out2 = await client.post(f"{BASE}/auth/logout", json={"refreshToken": rt})
        assert out2.status_code == 200
        r_fail = await client.post(f"{BASE}/auth/refresh", json={"refreshToken": rt})
        assert r_fail.status_code == 401


@pytest.mark.asyncio
async def test_me_requires_auth():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        await client.post(f"{BASE}/auth/register", json={"username": "u_me", "email": "u_me@example.com", "password": "pass123"})
        login = await client.post(f"{BASE}/auth/login", json={"email": "u_me@example.com", "password": "pass123"})
        at = login.json()["data"]["accessToken"]
        me_ok = await client.get(f"{BASE}/auth/me", headers={"Authorization": f"Bearer {at}"})
        assert me_ok.status_code == 200
        me_no = await client.get(f"{BASE}/auth/me")
        assert me_no.status_code == 401

@pytest.mark.asyncio
async def test_refresh_token_expired():
    """模拟刷新令牌过期：注册并登录后将数据库中 refresh token 的 expires_at 修改为过去，再刷新应 401"""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        await client.post(f"{BASE}/auth/register", json={"username": "u_expire", "email": "u_expire@example.com", "password": "pass123"})
        login = await client.post(f"{BASE}/auth/login", json={"email": "u_expire@example.com", "password": "pass123"})
        rt = login.json()["data"]["refreshToken"]
        token_hash = hashlib.sha256(rt.encode()).hexdigest()
        # 直接打开一个数据库会话修改 expires_at
        async for db in get_db():  # get_db 是 async generator
            token_obj = await refresh_token_repository.get_by_hash(db, token_hash)
            assert token_obj is not None
            token_obj.expires_at = datetime.now(timezone.utc) - timedelta(days=1)
            db.add(token_obj)
            await db.commit()
            break
        # 刷新应 401
        r = await client.post(f"{BASE}/auth/refresh", json={"refreshToken": rt})
        assert r.status_code == 401, r.text
