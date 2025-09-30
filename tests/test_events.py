"""Event API integration tests."""

# pyright: reportMissingImports=false

import os
import sys
from datetime import datetime, timedelta, timezone

import pytest
from httpx import ASGITransport, AsyncClient


ROOT = os.path.dirname(os.path.dirname(__file__))
if ROOT not in sys.path:
    sys.path.append(ROOT)

from app.main import app  # noqa: E402

BASE = "/rdfz-md-server"


def _iso(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


async def _register_and_login(client: AsyncClient, username: str) -> str:
    email = f"{username}@example.com"
    password = "Passw0rd!"
    await client.post(
        f"{BASE}/auth/register",
        json={"username": username, "email": email, "password": password},
    )
    resp = await client.post(
        f"{BASE}/auth/login",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["accessToken"]


@pytest.mark.asyncio
async def test_event_crud_and_participation_flow():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        owner_token = await _register_and_login(client, "event_owner")

        start_time = datetime.now(timezone.utc) + timedelta(hours=2)
        end_time = start_time + timedelta(hours=3)

        create_resp = await client.post(
            f"{BASE}/events",
            json={
                "title": "测试活动",
                "description": "用于单元测试的活动",
                "location": "线上",
                "startTime": _iso(start_time),
                "endTime": _iso(end_time),
                "maxParticipants": 5,
                "rules": "规则",
                "prizes": "奖励",
            },
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert create_resp.status_code == 201, create_resp.text
        created = create_resp.json()["data"]
        event_id = created["id"]
        assert created["participantCount"] == 0

        list_resp = await client.get(f"{BASE}/events")
        assert list_resp.status_code == 200
        items = list_resp.json()["data"]["items"]
        assert any(item["id"] == event_id for item in items)

        detail_resp = await client.get(f"{BASE}/events/{event_id}")
        assert detail_resp.status_code == 200
        detail = detail_resp.json()["data"]
        assert detail["title"] == "测试活动"
        assert detail["participantCount"] == 0

        # 活动所有者不能重复加入
        join_owner = await client.post(
            f"{BASE}/events/{event_id}/join",
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert join_owner.status_code == 400

        participant_token = await _register_and_login(client, "event_member")

        join_resp = await client.post(
            f"{BASE}/events/{event_id}/join",
            headers={"Authorization": f"Bearer {participant_token}"},
        )
        assert join_resp.status_code == 200
        assert join_resp.json()["data"]["participantCount"] == 1

        duplicate_join = await client.post(
            f"{BASE}/events/{event_id}/join",
            headers={"Authorization": f"Bearer {participant_token}"},
        )
        assert duplicate_join.status_code == 400

        leave_resp = await client.post(
            f"{BASE}/events/{event_id}/leave",
            headers={"Authorization": f"Bearer {participant_token}"},
        )
        assert leave_resp.status_code == 200
        assert leave_resp.json()["data"]["participantCount"] == 0

        detail_after = await client.get(f"{BASE}/events/{event_id}")
        assert detail_after.status_code == 200
        assert detail_after.json()["data"]["participantCount"] == 0