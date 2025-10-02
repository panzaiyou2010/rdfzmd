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


async def _login_admin(client: AsyncClient) -> str:
    resp = await client.post(
        f"{BASE}/auth/login",
        json={"email": "admin@example.com", "password": "admin123"},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["accessToken"]


async def _prepare_reward_event(
    client: AsyncClient,
    *,
    owner_username: str,
    participant_username: str,
    base_points: int = 100,
    max_participants: int = 3,
) -> dict[str, str]:
    admin_token = await _login_admin(client)
    owner_token = await _register_and_login(client, owner_username)

    owner_profile = await client.get(
        f"{BASE}/users/me",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert owner_profile.status_code == 200, owner_profile.text
    owner_id = owner_profile.json()["data"]["id"]

    add_points_resp = await client.post(
        f"{BASE}/users/{owner_id}/points/add",
        json={"amount": 1000, "type": "test_topup", "description": "测试增资"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert add_points_resp.status_code == 200, add_points_resp.text

    start_time = datetime.now(timezone.utc) + timedelta(hours=1)
    end_time = start_time + timedelta(hours=2)

    create_resp = await client.post(
        f"{BASE}/events",
        json={
            "title": "奖励测试活动",
            "description": "用于奖励流程验证",
            "location": "线下",
            "startTime": _iso(start_time),
            "endTime": _iso(end_time),
            "maxParticipants": max_participants,
            "enablePointsReward": True,
            "rewardBasePoints": base_points,
            "rewardReturnPolicy": {"enabled": True, "autoRefreeze": True},
        },
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert create_resp.status_code == 201, create_resp.text
    event = create_resp.json()["data"]
    event_id = event["id"]

    participant_token = await _register_and_login(client, participant_username)
    join_resp = await client.post(
        f"{BASE}/events/{event_id}/join",
        headers={"Authorization": f"Bearer {participant_token}"},
    )
    assert join_resp.status_code == 200, join_resp.text
    participant_id = join_resp.json()["data"]["participantId"]

    return {
        "admin_token": admin_token,
        "owner_token": owner_token,
        "owner_id": owner_id,
        "participant_token": participant_token,
        "event_id": event_id,
        "participant_id": participant_id,
    }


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


@pytest.mark.asyncio
async def test_event_reward_award_and_return_flow():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        admin_token = await _login_admin(client)
        owner_token = await _register_and_login(client, "reward_owner")

        owner_profile = await client.get(
            f"{BASE}/users/me",
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert owner_profile.status_code == 200
        owner_id = owner_profile.json()["data"]["id"]

        add_points_resp = await client.post(
            f"{BASE}/users/{owner_id}/points/add",
            json={"amount": 1000, "type": "test_topup", "description": "测试增资"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert add_points_resp.status_code == 200, add_points_resp.text

        start_time = datetime.now(timezone.utc) + timedelta(hours=1)
        end_time = start_time + timedelta(hours=2)

        create_resp = await client.post(
            f"{BASE}/events",
            json={
                "title": "奖励测试活动",
                "description": "用于奖励流程验证",
                "location": "线下",
                "startTime": _iso(start_time),
                "endTime": _iso(end_time),
                "maxParticipants": 3,
                "enablePointsReward": True,
                "rewardBasePoints": 100,
                "rewardReturnPolicy": {"enabled": True, "autoRefreeze": True},
            },
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert create_resp.status_code == 201, create_resp.text
        event = create_resp.json()["data"]
        event_id = event["id"]
        assert event["enablePointsReward"] is True
        assert event["rewardFrozenPoints"] == 300  # 100 * maxParticipants

        participant_token = await _register_and_login(client, "reward_member")
        join_resp = await client.post(
            f"{BASE}/events/{event_id}/join",
            headers={"Authorization": f"Bearer {participant_token}"},
        )
        assert join_resp.status_code == 200
        participant_id = join_resp.json()["data"]["participantId"]

        list_resp = await client.get(
            f"{BASE}/events/{event_id}/participants",
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert list_resp.status_code == 200
        participants = list_resp.json()["data"]
        assert len(participants) == 1
        assert participants[0]["rewardStatus"] == "pending"
        assert participants[0]["plannedPoints"] == 100

        unauthorized_award = await client.post(
            f"{BASE}/events/{event_id}/participants/{participant_id}/award",
            json={},
            headers={"Authorization": f"Bearer {participant_token}"},
        )
        assert unauthorized_award.status_code == 403

        award_resp = await client.post(
            f"{BASE}/events/{event_id}/participants/{participant_id}/award",
            json={"description": "优秀表现"},
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert award_resp.status_code == 200, award_resp.text
        awarded = award_resp.json()["data"]
        assert awarded["rewardStatus"] == "awarded"
        assert awarded["awardedPoints"] == 100

        event_after_award = await client.get(
            f"{BASE}/events/{event_id}",
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert event_after_award.status_code == 200
        assert event_after_award.json()["data"]["rewardFrozenPoints"] == 200

        return_resp = await client.post(
            f"{BASE}/events/{event_id}/participants/{participant_id}/return",
            json={"reason": "状态不符"},
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert return_resp.status_code == 200
        returned = return_resp.json()["data"]
        assert returned["rewardStatus"] == "returned"
        assert returned["awardedPoints"] is None

        event_after_return = await client.get(
            f"{BASE}/events/{event_id}",
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert event_after_return.status_code == 200
        assert event_after_return.json()["data"]["rewardFrozenPoints"] == 300


@pytest.mark.asyncio
async def test_event_reward_authorization_checks():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        ctx = await _prepare_reward_event(
            client,
            owner_username="reward_owner_auth",
            participant_username="reward_member_auth",
        )

        event_id = ctx["event_id"]
        participant_id = ctx["participant_id"]
        owner_token = ctx["owner_token"]
        participant_token = ctx["participant_token"]

        no_auth_resp = await client.post(
            f"{BASE}/events/{event_id}/participants/{participant_id}/award",
            json={},
        )
        assert no_auth_resp.status_code == 401

        outsider_token = await _register_and_login(client, "reward_outsider")
        outsider_resp = await client.post(
            f"{BASE}/events/{event_id}/participants/{participant_id}/award",
            json={},
            headers={"Authorization": f"Bearer {outsider_token}"},
        )
        assert outsider_resp.status_code == 403

        award_resp = await client.post(
            f"{BASE}/events/{event_id}/participants/{participant_id}/award",
            json={"description": "奖励发放"},
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert award_resp.status_code == 200, award_resp.text

        participant_return = await client.post(
            f"{BASE}/events/{event_id}/participants/{participant_id}/return",
            json={"reason": "尝试退回"},
            headers={"Authorization": f"Bearer {participant_token}"},
        )
        assert participant_return.status_code == 403

        no_auth_return = await client.post(
            f"{BASE}/events/{event_id}/participants/{participant_id}/return",
            json={"reason": "未授权退回"},
        )
        assert no_auth_return.status_code == 401


@pytest.mark.asyncio
async def test_event_reward_state_validation():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        ctx = await _prepare_reward_event(
            client,
            owner_username="reward_owner_state",
            participant_username="reward_member_state",
        )

        event_id = ctx["event_id"]
        participant_id = ctx["participant_id"]
        owner_token = ctx["owner_token"]

        first_award = await client.post(
            f"{BASE}/events/{event_id}/participants/{participant_id}/award",
            json={},
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert first_award.status_code == 200, first_award.text

        second_award = await client.post(
            f"{BASE}/events/{event_id}/participants/{participant_id}/award",
            json={},
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert second_award.status_code == 400

        first_return = await client.post(
            f"{BASE}/events/{event_id}/participants/{participant_id}/return",
            json={"reason": "首次退回"},
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert first_return.status_code == 200, first_return.text

        second_return = await client.post(
            f"{BASE}/events/{event_id}/participants/{participant_id}/return",
            json={"reason": "重复退回"},
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert second_return.status_code == 400

        ctx_pending = await _prepare_reward_event(
            client,
            owner_username="reward_owner_pending",
            participant_username="reward_member_pending",
        )
        pending_return = await client.post(
            f"{BASE}/events/{ctx_pending['event_id']}/participants/{ctx_pending['participant_id']}/return",
            json={"reason": "尚未发放"},
            headers={"Authorization": f"Bearer {ctx_pending['owner_token']}"},
        )
        assert pending_return.status_code == 400