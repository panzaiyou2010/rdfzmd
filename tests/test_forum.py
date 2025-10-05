import pytest
from httpx import AsyncClient, ASGITransport
import os, sys
from datetime import datetime, timezone, timedelta
import hashlib
from pathlib import Path
ROOT = os.path.dirname(os.path.dirname(__file__))
if ROOT not in sys.path:
    sys.path.append(ROOT)
from app.core.database import get_db
from app.repositories.refresh_token_repository import refresh_token_repository
from app.repositories.points_repository import points_repository
from app.main import app
from app.models.user import User
from app.repositories.user_repository import user_repository
from app.core.security import get_password_hash
BASE = "/rdfz-md-server"
STATIC_DIR = Path(__file__).resolve().parents[1] / "static"


TEST_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n"
    b"\x00\x00\x00\rIHDR"
    b"\x00\x00\x00\x01"
    b"\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00"
    b"\x1f\x15\xc4\x89"
    b"\x00\x00\x00\x0cIDAT\x08\xd7c\xf8\x0f\x00\x01\x05\x01\x02"
    b"\x00\x18\xdd\x8d\x18"
    b"\x00\x00\x00\x00IEND\xaeB`\x82"
)


async def get_test_user_and_token(client: AsyncClient) -> tuple[User, str]:
    """获取测试用户和访问令牌"""
    # 注册测试用户
    user_data = {
        "username": "forum_test_user",
        "email": "forum_test@example.com",
        "password": "test123"
    }
    await client.post(f"{BASE}/auth/register", json=user_data)

    # 登录获取令牌
    login_resp = await client.post(f"{BASE}/auth/login", json={
        "email": user_data["email"],
        "password": user_data["password"]
    })
    access_token = login_resp.json()["data"]["accessToken"]

    # 获取用户对象
    async for session in get_db():
        user = await user_repository.get_by_email(session, user_data["email"])
        break

    return user, access_token


async def get_admin_token(client: AsyncClient) -> str:
    """获取管理员访问令牌"""
    # 使用默认管理员账户
    login_resp = await client.post(f"{BASE}/auth/login", json={
        "email": "admin@example.com",
        "password": "admin123"
    })
    return login_resp.json()["data"]["accessToken"]


@pytest.mark.asyncio
async def test_forum_post_crud_flow():
    """测试论坛帖子CRUD操作"""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        _, access_token = await get_test_user_and_token(client)
        headers = {"Authorization": f"Bearer {access_token}"}

        # 创建帖子
        post_data = {
            "title": "测试论坛帖子",
            "content": "这是一个测试帖子内容",
            "topic": "general"
        }

        response = await client.post(f"{BASE}/api/forum", json=post_data, headers=headers)
        assert response.status_code == 201
        post_response = response.json()
        assert post_response["code"] == 0
        post_id = post_response["data"]["id"]

        # 获取帖子详情
        response = await client.get(f"{BASE}/api/forum/{post_id}", headers=headers)
        assert response.status_code == 200
        post_detail = response.json()
        assert post_detail["data"]["title"] == post_data["title"]
        assert post_detail["data"]["content"] == post_data["content"]
        assert post_detail["data"]["topic"] == post_data["topic"]

        # 更新帖子
        update_data = {
            "title": "更新的测试论坛帖子",
            "content": "这是更新后的测试帖子内容",
            "topic": "building"
        }
        response = await client.put(f"{BASE}/api/forum/{post_id}", json=update_data, headers=headers)
        assert response.status_code == 200
        updated_post = response.json()
        assert updated_post["data"]["title"] == update_data["title"]
        assert updated_post["data"]["content"] == update_data["content"]
        assert updated_post["data"]["topic"] == update_data["topic"]

        # 删除帖子
        response = await client.delete(f"{BASE}/api/forum/{post_id}", headers=headers)
        assert response.status_code == 200

        # 验证帖子已被删除
        response = await client.get(f"{BASE}/api/forum/{post_id}", headers=headers)
        assert response.status_code == 404


@pytest.mark.asyncio
async def test_forum_comment_flow():
    """测试论坛评论功能"""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        _, access_token = await get_test_user_and_token(client)
        headers = {"Authorization": f"Bearer {access_token}"}

        # 先创建一个帖子
        post_data = {
            "title": "测试评论帖子",
            "content": "用于测试评论的帖子",
            "topic": "general"
        }
        response = await client.post(f"{BASE}/api/forum", json=post_data, headers=headers)
        post_id = response.json()["data"]["id"]

        # 添加评论
        comment_data = {
            "content": "这是一个测试评论"
        }
        response = await client.post(f"{BASE}/api/forum/{post_id}/comments", json=comment_data, headers=headers)
        assert response.status_code == 201
        comment_response = response.json()
        assert comment_response["code"] == 0
        comment_id = comment_response["data"]["id"]

        # 获取评论列表
        response = await client.get(f"{BASE}/api/forum/{post_id}/comments", headers=headers)
        assert response.status_code == 200
        comments = response.json()["data"]
        assert len(comments) == 1
        assert comments[0]["content"] == comment_data["content"]

        # 删除评论
        response = await client.delete(f"{BASE}/api/forum/{post_id}/comments/{comment_id}", headers=headers)
        assert response.status_code == 200


@pytest.mark.asyncio
async def test_forum_like_flow():
    """测试论坛点赞功能"""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        _, access_token = await get_test_user_and_token(client)
        headers = {"Authorization": f"Bearer {access_token}"}

        # 创建帖子
        post_data = {
            "title": "测试点赞帖子",
            "content": "用于测试点赞的帖子",
            "topic": "general"
        }
        response = await client.post(f"{BASE}/api/forum", json=post_data, headers=headers)
        post_id = response.json()["data"]["id"]

        # 点赞
        response = await client.post(f"{BASE}/api/forum/{post_id}/like", headers=headers)
        assert response.status_code == 200
        like_response = response.json()
        assert like_response["data"]["liked"] is True
        assert like_response["data"]["likeCount"] == 1

        # 再次点赞（取消点赞）
        response = await client.post(f"{BASE}/api/forum/{post_id}/like", headers=headers)
        assert response.status_code == 200
        unlike_response = response.json()
        assert unlike_response["data"]["liked"] is False
        assert unlike_response["data"]["likeCount"] == 0


@pytest.mark.asyncio
async def test_forum_list_posts():
    """测试论坛帖子列表"""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        _, access_token = await get_test_user_and_token(client)
        headers = {"Authorization": f"Bearer {access_token}"}

        # 创建多个帖子
        posts_data = [
            {"title": "帖子1", "content": "内容1", "topic": "general"},
            {"title": "帖子2", "content": "内容2", "topic": "building"},
            {"title": "帖子3", "content": "内容3", "topic": "general"}
        ]

        for post_data in posts_data:
            await client.post(f"{BASE}/api/forum", json=post_data, headers=headers)

        # 获取帖子列表
        response = await client.get(f"{BASE}/api/forum", headers=headers)
        assert response.status_code == 200
        posts_list = response.json()
        assert posts_list["code"] == 0
        assert len(posts_list["data"]["items"]) >= 3

        # 测试按主题过滤
        response = await client.get(f"{BASE}/api/forum?topic=building", headers=headers)
        assert response.status_code == 200
        tech_posts = response.json()
        assert len(tech_posts["data"]["items"]) >= 1
        for post in tech_posts["data"]["items"]:
            assert post["topic"] == "building"


@pytest.mark.asyncio
async def test_forum_award_points():
    """测试论坛积分奖励功能"""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        test_user, access_token = await get_test_user_and_token(client)
        admin_token = await get_admin_token(client)

        user_headers = {"Authorization": f"Bearer {access_token}"}
        admin_headers = {"Authorization": f"Bearer {admin_token}"}

        async for session in get_db():
            admin_user = await user_repository.get_by_email(session, "admin@example.com")
            if not admin_user:
                raise AssertionError("Admin user not found")
            admin_user_id = admin_user.id
            await points_repository.add_points(
                session,
                user_id=admin_user_id,
                amount=100,
                type="test_seed",
                description="测试积分种子",
            )
            admin_balance_before = await points_repository.get_balance(session, admin_user_id)
            author_balance_before = await points_repository.get_balance(session, test_user.id)
            break

        # 创建帖子
        post_data = {
            "title": "测试积分奖励帖子",
            "content": "用于测试积分奖励的帖子",
            "topic": "general"
        }
        response = await client.post(f"{BASE}/api/forum", json=post_data, headers=user_headers)
        post_id = response.json()["data"]["id"]

        # 管理员奖励积分
        award_data = {"points": 10}
        response = await client.post(f"{BASE}/api/forum/{post_id}/award", json=award_data, headers=admin_headers)
        assert response.status_code == 200
        award_response = response.json()
        assert award_response["data"]["points_received"] == 10

        async for session in get_db():
            admin_balance_after = await points_repository.get_balance(session, admin_user_id)
            author_balance_after = await points_repository.get_balance(session, test_user.id)
            break

        assert admin_balance_after == admin_balance_before - award_data["points"]
        assert author_balance_after == author_balance_before + award_data["points"]


@pytest.mark.asyncio
async def test_forum_post_with_image_upload():
    """测试带图片的发帖会注册到图库并返回图片信息"""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        _, access_token = await get_test_user_and_token(client)
        headers = {"Authorization": f"Bearer {access_token}"}

        form_data = {
            "title": "带图测试帖子",
            "content": "这是一个包含图片的帖子",
            "topic": "building",
        }
        files = [("images", ("test.png", TEST_PNG_BYTES, "image/png"))]

        response = await client.post(
            f"{BASE}/api/forum",
            data=form_data,
            files=files,
            headers=headers,
        )
        assert response.status_code == 201
        post_payload = response.json()
        assert post_payload["code"] == 0
        post_id = post_payload["data"]["id"]
        images = post_payload["data"].get("images", [])
        assert len(images) == 1
        image_info = images[0]
        assert image_info["url"].startswith("/static/")

        detail_resp = await client.get(f"{BASE}/api/forum/{post_id}", headers=headers)
        assert detail_resp.status_code == 200
        detail_payload = detail_resp.json()
        assert detail_payload["data"]["images"]
        assert detail_payload["data"]["images"][0]["id"] == image_info["id"]

        gallery_resp = await client.get(f"{BASE}/gallery/{image_info['id']}", headers=headers)
        assert gallery_resp.status_code == 200

        relative_path = image_info["url"].replace("/static/", "", 1)
        file_path = STATIC_DIR / relative_path
        assert file_path.exists()

        await client.delete(f"{BASE}/api/forum/{post_id}", headers=headers)
        file_path.unlink(missing_ok=True)