import uuid
from datetime import datetime, timedelta, timezone

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app

BASE = "/rdfz-md-server"


async def _admin_login(client: AsyncClient) -> str:
    response = await client.post(
        f"{BASE}/auth/login",
        json={"email": "admin@example.com", "password": "admin123"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["code"] == 0
    return body["data"]["accessToken"]


async def _register_user(client: AsyncClient, username_prefix: str = "member") -> tuple[str, str]:
    suffix = uuid.uuid4().hex[:8]
    username = f"{username_prefix}_{suffix}"
    email = f"{username}@example.com"
    payload = {"username": username, "email": email, "password": "pass123"}

    register = await client.post(f"{BASE}/auth/register", json=payload)
    assert register.status_code == 200, register.text

    login = await client.post(
        f"{BASE}/auth/login",
        json={"email": email, "password": "pass123"},
    )
    assert login.status_code == 200, login.text
    token = login.json()["data"]["accessToken"]
    return token, username


@pytest.mark.asyncio
async def test_super_admin_can_create_and_list_vouchers():
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        admin_token = await _admin_login(client)

        expires_at = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        create_resp = await client.post(
            f"{BASE}/admin/points/vouchers",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"value": 80, "expiresAt": expires_at},
        )
        assert create_resp.status_code == 200, create_resp.text
        body = create_resp.json()
        assert body["code"] == 0
        voucher = body["data"]
        assert voucher["value"] == 80
        assert voucher["code"]

        list_resp = await client.get(
            f"{BASE}/admin/points/vouchers",
            headers={"Authorization": f"Bearer {admin_token}"},
            params={"status": "active", "limit": 10},
        )
        assert list_resp.status_code == 200, list_resp.text
        list_body = list_resp.json()
        assert list_body["code"] == 0
        assert any(item["code"] == voucher["code"] for item in list_body["data"]["items"])


@pytest.mark.asyncio
async def test_member_redeem_voucher_and_cannot_redeem_twice():
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        admin_token = await _admin_login(client)

        expires_at = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        create_resp = await client.post(
            f"{BASE}/admin/points/vouchers",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"value": 45, "expiresAt": expires_at},
        )
        assert create_resp.status_code == 200, create_resp.text
        voucher_code = create_resp.json()["data"]["code"]

        member_token, _ = await _register_user(client, "redeemer")

        redeem_resp = await client.post(
            f"{BASE}/users/me/points/redeem",
            headers={"Authorization": f"Bearer {member_token}"},
            json={"code": voucher_code},
        )
        assert redeem_resp.status_code == 200, redeem_resp.text
        redeem_body = redeem_resp.json()
        assert redeem_body["code"] == 0
        assert redeem_body["data"]["addedPoints"] == 45
        assert redeem_body["data"]["voucher"]["code"] == voucher_code

        balance_resp = await client.get(
            f"{BASE}/users/me/points/balance",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert balance_resp.status_code == 200, balance_resp.text
        balance_body = balance_resp.json()
        assert balance_body["data"]["balance"] >= 45

        second_redeem = await client.post(
            f"{BASE}/users/me/points/redeem",
            headers={"Authorization": f"Bearer {member_token}"},
            json={"code": voucher_code},
        )
        assert second_redeem.status_code == 400
        error_body = second_redeem.json()
        assert error_body["code"] == 400
        assert "积分券" in error_body["message"]
        assert "traceId" in error_body.get("data", {})