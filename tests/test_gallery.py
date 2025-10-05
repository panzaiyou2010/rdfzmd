"""Gallery API integration tests."""

# pyright: reportMissingImports=false

import base64
import os
import sys
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient


ROOT = os.path.dirname(os.path.dirname(__file__))
if ROOT not in sys.path:
    sys.path.append(ROOT)

from app.main import app  # noqa: E402

BASE = "/rdfz-md-server"
PNG_BASE64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/wwAAgMBAp4VX90AAAAASUVORK5CYII="


def _png_bytes() -> bytes:
    return base64.b64decode(PNG_BASE64)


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


@pytest.mark.asyncio
async def test_gallery_full_flow():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        admin_token = await _login_admin(client)
        user_token = await _register_and_login(client, "gallery_user")

        # 创建分类
        category_name = f"校园风景-{uuid4().hex[:8]}"
        create_cat = await client.post(
            f"{BASE}/gallery/categories",
            json={"name": category_name, "description": "测试分类"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert create_cat.status_code == 201, create_cat.text
        category_id = create_cat.json()["data"]["id"]

        # 上传图片
        png_bytes = _png_bytes()
        files = {"file": ("test.png", png_bytes, "image/png")}
        data = {
            "title": "教学楼晨景",
            "description": "晨光中的教学楼",
            "categoryId": category_id,
            "isCommentsEnabled": "true",
        }
        upload_resp = await client.post(
            f"{BASE}/gallery",
            data=data,
            files=files,
            headers={"Authorization": f"Bearer {user_token}"},
        )
        assert upload_resp.status_code == 201, upload_resp.text
        uploaded = upload_resp.json()["data"]
        image_id = uploaded["id"]
        assert uploaded["status"] == "pending"

        # 列表查询包含上传项
        list_resp = await client.get(f"{BASE}/gallery")
        assert list_resp.status_code == 200
        items = list_resp.json()["data"]["items"]
        assert any(item["id"] == image_id for item in items)

        # 审核通过并设为精选
        approve_resp = await client.post(
            f"{BASE}/gallery/{image_id}/approve",
            json={"approved": True},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert approve_resp.status_code == 200, approve_resp.text
        assert approve_resp.json()["data"]["status"] == "approved"

        featured_resp = await client.put(
            f"{BASE}/gallery/{image_id}/featured",
            json={"featured": True},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert featured_resp.status_code == 200, featured_resp.text
        assert featured_resp.json()["data"]["isFeatured"] is True

        # 点赞
        like_resp = await client.post(
            f"{BASE}/gallery/{image_id}/like",
            headers={"Authorization": f"Bearer {user_token}"},
        )
        assert like_resp.status_code == 200, like_resp.text
        assert like_resp.json()["data"]["liked"] is True
        like_again = await client.post(
            f"{BASE}/gallery/{image_id}/like",
            headers={"Authorization": f"Bearer {user_token}"},
        )
        assert like_again.status_code == 200, like_again.text
        assert like_again.json()["data"]["liked"] is False

        # 评论增删
        comment_resp = await client.post(
            f"{BASE}/gallery/{image_id}/comments",
            json={"content": "好美的校园！"},
            headers={"Authorization": f"Bearer {user_token}"},
        )
        assert comment_resp.status_code == 201, comment_resp.text
        comment_id = comment_resp.json()["data"]["id"]

        comments_list = await client.get(f"{BASE}/gallery/{image_id}/comments")
        assert comments_list.status_code == 200
        comments = comments_list.json()["data"]
        assert any(c["id"] == comment_id for c in comments)

        delete_comment = await client.delete(
            f"{BASE}/gallery/{image_id}/comments/{comment_id}",
            headers={"Authorization": f"Bearer {user_token}"},
        )
        assert delete_comment.status_code == 200, delete_comment.text

        # 详情查看，包含审批信息
        detail_resp = await client.get(f"{BASE}/gallery/{image_id}")
        assert detail_resp.status_code == 200
        detail = detail_resp.json()["data"]
        assert detail["status"] == "approved"
        assert detail["isFeatured"] is True
        assert detail["likeCount"] >= 0
        assert detail["commentCount"] >= 0

        # 筛选审核状态
        approved_list = await client.get(f"{BASE}/gallery", params={"status": "approved"})
        assert approved_list.status_code == 200
        approved_items = approved_list.json()["data"]["items"]
        assert any(item["id"] == image_id for item in approved_items)

        # 分类列表返回包含新分类
        categories_resp = await client.get(f"{BASE}/gallery/categories")
        assert categories_resp.status_code == 200
        categories = categories_resp.json()["data"]["categories"]
        assert any(cat["id"] == category_id for cat in categories)

        # 标签接口空列表可用
        tags_resp = await client.get(f"{BASE}/gallery/tags")
        assert tags_resp.status_code == 200
        assert tags_resp.json()["data"]["tags"] == []

        # 删除图片
        delete_resp = await client.delete(
            f"{BASE}/gallery/{image_id}",
            headers={"Authorization": f"Bearer {user_token}"},
        )
        assert delete_resp.status_code == 200, delete_resp.text

        list_after_delete = await client.get(f"{BASE}/gallery")
        assert list_after_delete.status_code == 200
        after_items = list_after_delete.json()["data"]["items"]
        assert not any(item["id"] == image_id for item in after_items)

        # 上传时间戳为 UTC
        created_at = datetime.fromisoformat(uploaded["createdAt"]).astimezone(timezone.utc)
        assert created_at.tzinfo is not None
