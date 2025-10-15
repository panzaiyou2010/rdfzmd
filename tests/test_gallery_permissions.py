"""图库权限控制测试"""
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.image import Image, ImageStatus
from app.services.image_service import ImageService
from app.repositories.image_repository import ImageRepository


class TestGalleryPermissions:
    """图库权限控制测试类"""

    @pytest.mark.asyncio
    async def test_list_images_as_guest(
        self, client: AsyncClient, db_session: AsyncSession
    ):
        """测试：未登录用户只能看到已审核通过的图片"""
        # 创建测试图片数据（已审核、待审核、已驳回）
        test_user = User(
            id="test-user-1",
            username="testuser",
            nickname="Test User",
            role="member"
        )
        db_session.add(test_user)
        
        # 创建不同状态的图片
        approved_image = Image(
            uploader_id=test_user.id,
            title="Approved Image",
            image_url="/uploads/approved.jpg",
            status=ImageStatus.APPROVED
        )
        pending_image = Image(
            uploader_id=test_user.id,
            title="Pending Image",
            image_url="/uploads/pending.jpg",
            status=ImageStatus.PENDING
        )
        rejected_image = Image(
            uploader_id=test_user.id,
            title="Rejected Image",
            image_url="/uploads/rejected.jpg",
            status=ImageStatus.REJECTED
        )
        
        db_session.add_all([approved_image, pending_image, rejected_image])
        await db_session.commit()
        
        # 未登录用户请求图片列表
        response = await client.get("/gallery")
        assert response.status_code == 200
        
        data = response.json()
        # 只能看到已审核通过的图片
        assert len(data["items"]) == 1
        assert data["items"][0]["status"] == "approved"

    @pytest.mark.asyncio
    async def test_list_images_as_regular_user(
        self, client: AsyncClient, auth_headers: dict, db_session: AsyncSession
    ):
        """测试：普通用户只能看到已审核通过的图片，即使指定了其他status参数"""
        response = await client.get(
            "/gallery?status=pending", 
            headers=auth_headers
        )
        assert response.status_code == 200
        
        data = response.json()
        # 即使请求pending状态，也会被强制过滤为approved
        for item in data["items"]:
            assert item["status"] == "approved"

    @pytest.mark.asyncio
    async def test_list_images_as_admin(
        self, client: AsyncClient, admin_auth_headers: dict, db_session: AsyncSession
    ):
        """测试：管理员可以看到所有状态的图片"""
        # 请求待审核的图片
        response = await client.get(
            "/gallery?status=pending", 
            headers=admin_auth_headers
        )
        assert response.status_code == 200
        
        data = response.json()
        # 管理员可以看到pending状态的图片
        for item in data["items"]:
            assert item["status"] == "pending"

    @pytest.mark.asyncio
    async def test_view_pending_image_as_guest(
        self, client: AsyncClient, db_session: AsyncSession
    ):
        """测试：未登录用户无法查看待审核图片"""
        # 创建一个待审核图片
        test_user = User(
            id="test-user-2",
            username="testuser2",
            nickname="Test User 2",
            role="member"
        )
        db_session.add(test_user)
        
        pending_image = Image(
            id="pending-img-1",
            uploader_id=test_user.id,
            title="Pending Image",
            image_url="/uploads/pending.jpg",
            status=ImageStatus.PENDING
        )
        db_session.add(pending_image)
        await db_session.commit()
        
        # 尝试查看待审核图片
        response = await client.get(f"/gallery/{pending_image.id}")
        assert response.status_code == 403
        assert "没有权限" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_view_own_pending_image(
        self, client: AsyncClient, auth_headers: dict, current_user: User, db_session: AsyncSession
    ):
        """测试：用户可以查看自己的待审核图片"""
        # 创建用户自己的待审核图片
        pending_image = Image(
            id="my-pending-img",
            uploader_id=current_user.id,
            title="My Pending Image",
            image_url="/uploads/my_pending.jpg",
            status=ImageStatus.PENDING
        )
        db_session.add(pending_image)
        await db_session.commit()
        
        # 查看自己的待审核图片
        response = await client.get(
            f"/gallery/{pending_image.id}", 
            headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == pending_image.id
        assert data["status"] == "pending"

    @pytest.mark.asyncio
    async def test_admin_can_view_any_pending_image(
        self, client: AsyncClient, admin_auth_headers: dict, db_session: AsyncSession
    ):
        """测试：管理员可以查看任何待审核图片"""
        # 创建其他用户的待审核图片
        test_user = User(
            id="test-user-3",
            username="testuser3",
            nickname="Test User 3",
            role="member"
        )
        db_session.add(test_user)
        
        pending_image = Image(
            id="admin-view-pending",
            uploader_id=test_user.id,
            title="Someone's Pending Image",
            image_url="/uploads/someone_pending.jpg",
            status=ImageStatus.PENDING
        )
        db_session.add(pending_image)
        await db_session.commit()
        
        # 管理员查看
        response = await client.get(
            f"/gallery/{pending_image.id}", 
            headers=admin_auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "pending"

    @pytest.mark.asyncio
    async def test_service_layer_permission_filtering(
        self, db_session: AsyncSession
    ):
        """测试：服务层的权限过滤逻辑"""
        image_repo = ImageRepository(db_session)
        image_service = ImageService(db_session, image_repo)
        
        # 创建测试用户
        regular_user = User(
            id="regular-user",
            username="regular",
            nickname="Regular User",
            role="member"
        )
        admin_user = User(
            id="admin-user",
            username="admin",
            nickname="Admin User",
            role="admin"
        )
        db_session.add_all([regular_user, admin_user])
        
        # 创建不同状态的图片
        for status in [ImageStatus.APPROVED, ImageStatus.PENDING, ImageStatus.REJECTED]:
            image = Image(
                uploader_id=regular_user.id,
                title=f"{status.value} Image",
                image_url=f"/uploads/{status.value}.jpg",
                status=status
            )
            db_session.add(image)
        await db_session.commit()
        
        # 普通用户调用服务层
        regular_result = await image_service.list_images(
            current_user=regular_user,
            page=1,
            page_size=20
        )
        # 只能看到approved
        assert all(img.status == ImageStatus.APPROVED for img in regular_result["items"])
        
        # 管理员调用服务层
        admin_result = await image_service.list_images(
            current_user=admin_user,
            page=1,
            page_size=20
        )
        # 可以看到所有状态
        statuses = {img.status for img in admin_result["items"]}
        assert ImageStatus.APPROVED in statuses
        assert ImageStatus.PENDING in statuses
        assert ImageStatus.REJECTED in statuses


class TestViewCountDeduplication:
    """浏览计数防重复测试"""

    @pytest.mark.asyncio
    async def test_view_count_increments_once_per_user(
        self, client: AsyncClient, auth_headers: dict, db_session: AsyncSession
    ):
        """测试：同一用户24小时内只计数一次"""
        # 创建测试图片
        test_user = User(
            id="uploader",
            username="uploader",
            nickname="Uploader",
            role="member"
        )
        db_session.add(test_user)
        
        test_image = Image(
            id="test-view-img",
            uploader_id=test_user.id,
            title="Test View Image",
            image_url="/uploads/test_view.jpg",
            status=ImageStatus.APPROVED,
            views=0
        )
        db_session.add(test_image)
        await db_session.commit()
        
        # 第一次访问
        response1 = await client.get(
            f"/gallery/{test_image.id}", 
            headers=auth_headers
        )
        assert response1.status_code == 200
        
        await db_session.refresh(test_image)
        first_view_count = test_image.views
        assert first_view_count == 1
        
        # 第二次访问（24小时内）
        response2 = await client.get(
            f"/gallery/{test_image.id}", 
            headers=auth_headers
        )
        assert response2.status_code == 200
        
        await db_session.refresh(test_image)
        second_view_count = test_image.views
        # 浏览数不应该增加
        assert second_view_count == first_view_count


class TestReviewHistory:
    """审核历史测试"""

    @pytest.mark.asyncio
    async def test_review_history_created_on_approval(
        self, client: AsyncClient, admin_auth_headers: dict, db_session: AsyncSession
    ):
        """测试：审核通过时创建审核历史记录"""
        # 创建待审核图片
        test_user = User(
            id="uploader-2",
            username="uploader2",
            nickname="Uploader 2",
            role="member"
        )
        db_session.add(test_user)
        
        pending_image = Image(
            id="review-test-img",
            uploader_id=test_user.id,
            title="Review Test Image",
            image_url="/uploads/review_test.jpg",
            status=ImageStatus.PENDING
        )
        db_session.add(pending_image)
        await db_session.commit()
        
        # 管理员审核通过
        response = await client.post(
            f"/gallery/{pending_image.id}/approve",
            json={"notes": "Good quality image"},
            headers=admin_auth_headers
        )
        assert response.status_code == 200
        
        # 获取审核历史
        history_response = await client.get(
            f"/gallery/{pending_image.id}/review-history",
            headers=admin_auth_headers
        )
        assert history_response.status_code == 200
        
        history = history_response.json()
        assert len(history) > 0
        assert history[0]["new_status"] == "approved"
        assert history[0]["notes"] == "Good quality image"


class TestBatchApproval:
    """批量审核测试"""

    @pytest.mark.asyncio
    async def test_batch_approve_images(
        self, client: AsyncClient, admin_auth_headers: dict, db_session: AsyncSession
    ):
        """测试：管理员批量审核图片"""
        # 创建多个待审核图片
        test_user = User(
            id="batch-uploader",
            username="batchuploader",
            nickname="Batch Uploader",
            role="member"
        )
        db_session.add(test_user)
        
        image_ids = []
        for i in range(3):
            image = Image(
                uploader_id=test_user.id,
                title=f"Batch Image {i}",
                image_url=f"/uploads/batch_{i}.jpg",
                status=ImageStatus.PENDING
            )
            db_session.add(image)
            await db_session.flush()
            image_ids.append(image.id)
        await db_session.commit()
        
        # 批量审核
        response = await client.post(
            "/gallery/admin/batch-approve",
            json={
                "image_ids": image_ids,
                "action": "approve",
                "notes": "Batch approval"
            },
            headers=admin_auth_headers
        )
        assert response.status_code == 200
        
        result = response.json()
        assert result["success_count"] == 3
        
        # 验证所有图片都已审核通过
        for image_id in image_ids:
            image = await db_session.get(Image, image_id)
            assert image.status == ImageStatus.APPROVED
