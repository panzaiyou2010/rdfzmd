from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Sequence
from uuid import uuid4
import shutil
import hashlib
import io

from fastapi import HTTPException, UploadFile, status, Request
from sqlalchemy.ext.asyncio import AsyncSession

try:
    from PIL import Image as PILImage
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

from ..models.content_like import ContentLike, ContentLikeType
from ..models.image import Image, ImageCategory, ImageComment, ImageStatus, ImageTag, ImageReviewHistory, ImageViewLog
from ..models.user import User
from ..repositories.image_repository import image_repository


ALLOWED_CONTENT_TYPES = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/gif": "gif",
    "image/webp": "webp",
}

MAX_FILE_SIZE = 5 * 1024 * 1024
UPLOAD_SUBDIR = Path("uploads") / "images"


class ImageService:
    def __init__(self) -> None:
        project_root = Path(__file__).resolve().parents[2]
        fallback_base = Path(__file__).resolve().parents[1]
        candidate_static = project_root / "static"
        fallback_static = fallback_base / "static"

        self.static_dir = candidate_static if candidate_static.exists() else fallback_static
        self.static_dir.mkdir(parents=True, exist_ok=True)
        self.upload_dir = self.static_dir / UPLOAD_SUBDIR
        self.upload_dir.mkdir(parents=True, exist_ok=True)

        legacy_upload_dir = fallback_static / UPLOAD_SUBDIR
        if legacy_upload_dir.exists() and legacy_upload_dir != self.upload_dir:
            for legacy_file in legacy_upload_dir.glob("*"):
                target_file = self.upload_dir / legacy_file.name
                if target_file.exists():
                    continue
                try:
                    shutil.copy2(legacy_file, target_file)
                except Exception:
                    pass

    # -------------------------------------------------------------
    # Category & tag helpers
    # -------------------------------------------------------------
    async def list_categories(self, db: AsyncSession) -> Sequence[ImageCategory]:
        return await image_repository.list_categories(db)

    async def create_category(self, db: AsyncSession, name: str, description: str | None = None, sort_order: int | None = None) -> ImageCategory:
        existing = await image_repository.get_category_by_name(db, name)
        if existing:
            raise HTTPException(status_code=400, detail="Category already exists")
        category = ImageCategory(name=name.strip(), description=description, sort_order=sort_order)
        return await image_repository.create_category(db, category)

    async def list_tags(self, db: AsyncSession) -> Sequence[ImageTag]:
        return await image_repository.list_tags(db)

    async def _resolve_category(self, db: AsyncSession, category_id: str | None) -> str | None:
        if not category_id:
            return None
        category = await image_repository.get_category(db, category_id)
        if not category:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
        return category.id

    async def _resolve_tags(self, db: AsyncSession, tag_names: Iterable[str] | None, *, commit: bool = False) -> Sequence[ImageTag]:
        tags: list[ImageTag] = []
        seen: set[str] = set()
        for raw in tag_names or []:
            name = raw.strip()
            if not name:
                continue
            key = name.lower()
            if key in seen:
                continue
            seen.add(key)
            existing = await image_repository.get_tag_by_name(db, name)
            if existing:
                tags.append(existing)
                continue
            tag = ImageTag(name=name)
            await image_repository.create_tag(db, tag, commit=False)
            tags.append(tag)
        if commit:
            await db.commit()
            for tag in tags:
                await db.refresh(tag)
        else:
            await db.flush()
        return tags

    # -------------------------------------------------------------
    # File helpers
    # -------------------------------------------------------------
    async def _read_file(self, upload: UploadFile) -> bytes:
        data = await upload.read()
        if not data:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty file")
        if len(data) > MAX_FILE_SIZE:
            raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="File exceeds 5MB limit")
        return data

    def _detect_image_format(self, data: bytes) -> str | None:
        """检测图片格式，替代 imghdr.what()"""
        if not data:
            return None
        
        # JPEG
        if data.startswith(b'\xff\xd8\xff'):
            return 'jpeg'
        
        # PNG
        if data.startswith(b'\x89PNG\r\n\x1a\n'):
            return 'png'
        
        # GIF
        if data.startswith(b'GIF87a') or data.startswith(b'GIF89a'):
            return 'gif'
        
        # WebP
        if data.startswith(b'RIFF') and b'WEBP' in data[:12]:
            return 'webp'
        
        return None

    def _determine_extension(self, upload: UploadFile, data: bytes) -> tuple[str, str]:
        content_type = (upload.content_type or "").lower()
        ext = ALLOWED_CONTENT_TYPES.get(content_type)
        if not ext:
            detected = self._detect_image_format(data)
            if detected in ("jpeg", "jpg"):
                ext = "jpg"
                content_type = "image/jpeg"
            elif detected in ("png", "gif", "webp"):
                ext = detected
                content_type = f"image/{detected}"
        if not ext or content_type not in ALLOWED_CONTENT_TYPES:
            raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="Unsupported image format")
        return content_type, ext

    def _get_image_info_sync(self, data: bytes) -> tuple[int | None, int | None]:
        """获取图片尺寸信息（同步版本）"""
        if not PIL_AVAILABLE:
            return None, None

        try:
            with io.BytesIO(data) as buffer:
                with PILImage.open(buffer) as img:
                    return img.width, img.height
        except Exception:
            return None, None

    async def _get_image_info(self, data: bytes) -> tuple[int | None, int | None]:
        """获取图片尺寸信息（异步版本）"""
        import asyncio
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._get_image_info_sync, data)

    def _generate_thumbnail_sync(self, data: bytes, max_size: tuple[int, int] = (300, 300)) -> bytes | None:
        """生成缩略图，返回缩略图数据（同步版本）"""
        if not PIL_AVAILABLE:
            return None

        try:
            with io.BytesIO(data) as buffer:
                with PILImage.open(buffer) as img:
                    # 转换为RGB模式（处理RGBA等模式）
                    if img.mode != 'RGB':
                        img = img.convert('RGB')

                    # 生成缩略图
                    img.thumbnail(max_size, PILImage.Resampling.LANCZOS)

                    # 保存为JPEG格式
                    output_buffer = io.BytesIO()
                    img.save(output_buffer, format='JPEG', quality=85, optimize=True)
                    return output_buffer.getvalue()
        except Exception:
            return None

    async def _generate_thumbnail(self, data: bytes, max_size: tuple[int, int] = (300, 300)) -> bytes | None:
        """生成缩略图，返回缩略图数据（异步版本）"""
        import asyncio
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._generate_thumbnail_sync, data, max_size)

    async def _store_file(self, *, data: bytes, ext: str) -> tuple[str, str, str]:
        import aiofiles
        from app.core.config import get_settings

        filename = f"{uuid4().hex}.{ext}"
        storage_path = self.upload_dir / filename

        # 保存原图
        async with aiofiles.open(storage_path, "wb") as f:
            await f.write(data)

        relative_path = str(UPLOAD_SUBDIR / filename)
        settings = get_settings()
        root_path = settings.root_path.rstrip("/") if settings.root_path else ""
        url = f"{root_path}/static/{relative_path.replace(chr(92), '/')}"

        # 生成缩略图
        thumbnail_url = url  # 默认使用原图URL
        thumbnail_data = await self._generate_thumbnail(data)
        if thumbnail_data:
            thumb_filename = f"{uuid4().hex}_thumb.jpg"
            thumb_path = self.upload_dir / thumb_filename
            async with aiofiles.open(thumb_path, "wb") as f:
                await f.write(thumbnail_data)
            thumb_relative = str(UPLOAD_SUBDIR / thumb_filename)
            thumbnail_url = f"{root_path}/static/{thumb_relative.replace(chr(92), '/')}"

        return str(storage_path), url, thumbnail_url

    # -------------------------------------------------------------
    # Core operations
    # -------------------------------------------------------------
    async def list_images(
        self,
        db: AsyncSession,
        *,
        page: int,
        limit: int,
        status_value: str | None = None,
        category_id: str | None = None,
        tag_ids: Iterable[str] | None = None,
        uploader_id: str | None = None,
        is_featured: bool | None = None,
        search: str | None = None,
        sort_field: str = "created_at",
        sort_order: str = "desc",
        current_user: User | None = None,
    ) -> tuple[Sequence[Image], int]:
        """
        获取图片列表，根据用户权限过滤状态：
        - 管理员/超级管理员：可以看到所有状态的图片
        - 普通用户未勾选"仅看我的"：显示所有已审核通过的图片 + 自己上传的所有状态图片
        - 普通用户勾选"仅看我的"：只显示自己上传的所有状态图片
        - 未登录用户：只能看到已审核通过的图片
        """
        status_enum: ImageStatus | None = None
        include_own_all_status = False
        
        # 权限检查
        is_admin = current_user and current_user.role in {"admin", "super_admin"}
        is_viewing_own_only = current_user and uploader_id and current_user.id == uploader_id
        
        if status_value:
            try:
                status_enum = ImageStatus(status_value.lower())
                # 非管理员且不是只查看自己的图片时，启用混合模式
                if not is_admin and not is_viewing_own_only and current_user:
                    # 混合模式：显示指定状态的图片 + 自己的所有状态图片
                    include_own_all_status = True
                elif not is_admin and not is_viewing_own_only and status_enum != ImageStatus.APPROVED:
                    # 未登录用户强制只能看approved
                    status_enum = ImageStatus.APPROVED
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid status filter")
        else:
            # 如果没有指定状态：
            # - 管理员：可以看到所有状态
            # - 用户只查看自己的图片：可以看到所有状态
            # - 已登录用户（未指定uploader_id）：显示已审核的 + 自己的所有状态
            # - 未登录用户：只看approved状态
            if is_admin:
                pass  # 管理员不设置状态过滤
            elif is_viewing_own_only:
                pass  # 只看自己的，不设置状态过滤
            elif current_user:
                # 已登录但未指定uploader_id：混合模式
                status_enum = ImageStatus.APPROVED
                include_own_all_status = True
            else:
                # 未登录：只看approved
                status_enum = ImageStatus.APPROVED
        
        return await image_repository.list_images(
            db,
            page=page,
            limit=limit,
            status=status_enum,
            category_id=category_id,
            tag_ids=tag_ids,
            uploader_id=uploader_id,
            is_featured=is_featured,
            search=search,
            sort_field=sort_field,
            sort_order=sort_order,
            include_own_all_status=include_own_all_status,
            current_user_id=current_user.id if current_user else None,
        )

    async def get_image(
        self, 
        db: AsyncSession, 
        image_id: str,
        *,
        current_user: User | None = None,
        allow_all_status: bool = False
    ) -> Image:
        """
        获取图片详情，根据用户权限过滤：
        - 管理员/超级管理员：可以查看所有状态的图片
        - 普通用户：只能查看已审核通过的图片
        - 图片上传者：可以查看自己上传的图片（任何状态）
        - allow_all_status=True时跳过权限检查（用于内部调用）
        """
        image = await image_repository.get_image(db, image_id)
        if not image:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found")
        
        # 权限检查
        if not allow_all_status and image.status != ImageStatus.APPROVED:
            is_admin = current_user and current_user.role in {"admin", "super_admin"}
            is_owner = current_user and current_user.id == image.uploader_id
            
            if not is_admin and not is_owner:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN, 
                    detail="You don't have permission to view this image"
                )
        
        return image

    async def create_image(
        self,
        db: AsyncSession,
        *,
        uploader: User,
        upload: UploadFile,
        title: str,
        description: str | None = None,
        category_id: str | None = None,
        tag_names: Iterable[str] | None = None,
        is_comments_enabled: bool = True,
        status_value: str | None = None,
    ) -> Image:
        data = await self._read_file(upload)
        content_type, ext = self._determine_extension(upload, data)
        storage_path, url, thumbnail_url = await self._store_file(data=data, ext=ext)
        
        # 获取图片尺寸信息
        width, height = await self._get_image_info(data)

        resolved_category = await self._resolve_category(db, category_id)
        tags = await self._resolve_tags(db, tag_names, commit=False)

        status_enum = ImageStatus.PENDING
        if status_value:
            try:
                status_candidate = ImageStatus(status_value.lower())
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid status value")
            status_enum = status_candidate

        image = Image(
            uploader_id=uploader.id,
            category_id=resolved_category,
            title=title.strip(),
            description=description,
            url=url,
            thumbnail_url=thumbnail_url,
            storage_path=storage_path,
            mime_type=content_type,
            file_size=len(data),
            width=width,
            height=height,
            status=status_enum,
            is_comments_enabled=is_comments_enabled,
        )

        await image_repository.create_image(db, image, commit=False)
        await image_repository.set_image_tags(db, image, tags, commit=False)

        await db.commit()
        await db.refresh(image)
        return image

    async def update_image(
        self,
        db: AsyncSession,
        image: Image,
        *,
        title: str | None = None,
        description: str | None = None,
        category_id: str | None = None,
        tag_names: Iterable[str] | None = None,
        is_comments_enabled: bool | None = None,
        status_value: str | None = None,
        allow_status_change: bool = False,
    ) -> Image:
        if title is not None:
            image.title = title.strip()
        if description is not None:
            image.description = description
        if category_id is not None:
            image.category_id = await self._resolve_category(db, category_id)
        if is_comments_enabled is not None:
            image.is_comments_enabled = is_comments_enabled
        if status_value is not None:
            if not allow_status_change:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Status update not permitted")
            try:
                image.status = ImageStatus(status_value.lower())
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid status value")

        if tag_names is not None:
            tags = await self._resolve_tags(db, tag_names, commit=False)
            await image_repository.set_image_tags(db, image, tags, commit=False)

        await image_repository.save_image(db, image, commit=False)
        await db.commit()
        await db.refresh(image)
        return image

    async def delete_image(self, db: AsyncSession, image: Image) -> None:
        storage_path = Path(image.storage_path) if image.storage_path else None
        await image_repository.soft_delete_image(db, image, commit=False)
        await db.commit()
        if storage_path and storage_path.exists():
            try:
                storage_path.unlink(missing_ok=True)  # type: ignore[arg-type]
            except Exception:
                pass

    async def approve_image(
        self,
        db: AsyncSession,
        image: Image,
        *,
        approved: bool,
        operator: User,
        reason: str | None = None,
    ) -> Image:
        previous_status = image.status
        new_status = ImageStatus.APPROVED if approved else ImageStatus.REJECTED
        
        # 记录审核历史
        await image_repository.create_review_history(
            db,
            image_id=image.id,
            reviewer_id=operator.id,
            previous_status=previous_status,
            new_status=new_status,
            review_notes=reason,
            action_type="approve" if approved else "reject",
            commit=False
        )
        
        # 更新图片状态
        image.status = new_status
        image.approved_at = datetime.now(timezone.utc)
        image.approved_by_id = operator.id
        image.review_notes = reason if not approved else None
        
        await image_repository.save_image(db, image, commit=False)
        await db.commit()
        await db.refresh(image)
        return image

    async def set_featured(
        self,
        db: AsyncSession,
        image: Image,
        *,
        featured: bool,
        operator: User,
    ) -> Image:
        image.is_featured = featured
        if featured:
            image.featured_at = datetime.now(timezone.utc)
            image.featured_by_id = operator.id
        else:
            image.featured_at = None
            image.featured_by_id = None
        await image_repository.save_image(db, image, commit=False)
        await db.commit()
        await db.refresh(image)
        return image

    def _get_client_identifier(self, request: Request | None, user: User | None) -> tuple[str | None, str | None]:
        """获取客户端标识符（用户ID或IP地址）"""
        user_id = user.id if user else None
        ip_address = None
        
        if request:
            # 尝试获取真实IP地址
            forwarded_for = request.headers.get("X-Forwarded-For")
            if forwarded_for:
                ip_address = forwarded_for.split(",")[0].strip()
            else:
                ip_address = request.client.host if request.client else None
        
        return user_id, ip_address

    async def increment_views(
        self, 
        db: AsyncSession, 
        image: Image, 
        *,
        request: Request | None = None,
        user: User | None = None
    ) -> Image:
        """增加浏览量，防止重复计数"""
        user_id, ip_address = self._get_client_identifier(request, user)
        
        # 检查是否已经浏览过（24小时内）
        should_increment = await image_repository.should_increment_view(
            db, 
            image_id=image.id, 
            user_id=user_id, 
            ip_address=ip_address
        )
        
        if should_increment:
            # 记录浏览日志
            await image_repository.create_view_log(
                db, 
                image_id=image.id, 
                user_id=user_id, 
                ip_address=ip_address,
                user_agent=request.headers.get("User-Agent") if request else None
            )
            # 增加浏览量
            return await image_repository.increment_views(db, image)
        
        return image

    # -------------------------------------------------------------
    # Likes & comments
    # -------------------------------------------------------------
    async def toggle_like(self, db: AsyncSession, image: Image, user: User) -> tuple[bool, int]:
        existing = await image_repository.get_like(db, user_id=user.id, image_id=image.id)
        if existing:
            await image_repository.delete_like(db, existing, commit=False)
            await image_repository.adjust_counters(db, image, like_delta=-1, commit=False)
            await db.commit()
            await db.refresh(image)
            return False, image.like_count

        like = ContentLike(user_id=user.id, content_type=ContentLikeType.IMAGE, content_id=image.id)
        await image_repository.create_like(db, like, commit=False)
        await image_repository.adjust_counters(db, image, like_delta=1, commit=False)
        await db.commit()
        await db.refresh(image)
        return True, image.like_count

    async def add_comment(
        self,
        db: AsyncSession,
        image: Image,
        user: User,
        content: str,
        *,
        parent_id: str | None = None,
    ) -> ImageComment:
        if not image.is_comments_enabled:
            raise HTTPException(status_code=400, detail="Comments are disabled for this image")
        text = content.strip()
        if not text:
            raise HTTPException(status_code=400, detail="Comment cannot be empty")

        parent: ImageComment | None = None
        if parent_id:
            parent = await image_repository.get_comment(db, parent_id)
            if not parent or parent.image_id != image.id:
                raise HTTPException(status_code=404, detail="Parent comment not found")

        comment = ImageComment(
            image_id=image.id,
            user_id=user.id,
            parent_id=parent.id if parent else None,
            content=text,
        )

        await image_repository.create_comment(db, comment, commit=False)
        await image_repository.adjust_counters(db, image, comment_delta=1, commit=False)
        await db.commit()
        await db.refresh(comment)
        await db.refresh(image)
        return comment

    async def delete_comment(self, db: AsyncSession, image: Image, comment: ImageComment, user: User) -> None:
        if comment.image_id != image.id:
            raise HTTPException(status_code=400, detail="Comment does not belong to this image")
        if comment.user_id != user.id and user.role not in {"admin", "super_admin"}:
            raise HTTPException(status_code=403, detail="Not enough permissions to delete comment")

        await image_repository.delete_comment(db, comment, commit=False)
        await image_repository.adjust_counters(db, image, comment_delta=-1, commit=False)
        await db.commit()

    async def list_comments(self, db: AsyncSession, image_id: str) -> Sequence[ImageComment]:
        return await image_repository.list_comments(db, image_id)

    # -------------------------------------------------------------
    # 管理功能
    # -------------------------------------------------------------
    async def get_gallery_stats(self, db: AsyncSession) -> dict:
        """获取图库统计信息"""
        return await image_repository.get_gallery_stats(db)

    async def batch_approve_images(
        self, 
        db: AsyncSession, 
        image_ids: Sequence[str], 
        approved: bool, 
        operator: User, 
        reason: str | None = None
    ) -> int:
        """批量审核图片"""
        count = 0
        for image_id in image_ids:
            try:
                image = await self.get_image(db, image_id)
                if image.status == ImageStatus.PENDING:
                    await self.approve_image(db, image, approved=approved, operator=operator, reason=reason)
                    count += 1
            except HTTPException:
                continue  # 跳过不存在的图片
        return count

    async def get_image_review_history(self, db: AsyncSession, image_id: str) -> Sequence:
        """获取图片审核历史"""
        return await image_repository.get_review_history(db, image_id)

    async def check_user_liked_image(self, db: AsyncSession, user_id: str, image_id: str) -> bool:
        """检查用户是否已点赞图片"""
        like = await image_repository.get_like(db, user_id=user_id, image_id=image_id)
        return like is not None

    async def get_user_liked_images(self, db: AsyncSession, user_id: str, image_ids: Sequence[str]) -> set[str]:
        """批量检查用户点赞状态"""
        return await image_repository.get_user_liked_images(db, user_id, image_ids)


image_service = ImageService()