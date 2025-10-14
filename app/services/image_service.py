from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import shutil
from typing import Iterable, Sequence
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.content_like import ContentLike, ContentLikeType
from ..models.image import Image, ImageCategory, ImageComment, ImageStatus, ImageTag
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

    def _store_file(self, *, data: bytes, ext: str) -> tuple[str, str, str]:
        filename = f"{uuid4().hex}.{ext}"
        storage_path = self.upload_dir / filename
        with storage_path.open("wb") as f:
            f.write(data)
        relative_path = str(UPLOAD_SUBDIR / filename)
        url = f"/static/{relative_path.replace(chr(92), '/')}"
        # 目前未生成缩略图，返回与原图一致的 URL
        return str(storage_path), url, url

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
    ) -> tuple[Sequence[Image], int]:
        status_enum: ImageStatus | None = None
        if status_value:
            try:
                status_enum = ImageStatus(status_value.lower())
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid status filter")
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
        )

    async def get_image(self, db: AsyncSession, image_id: str) -> Image:
        image = await image_repository.get_image(db, image_id)
        if not image:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found")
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
        storage_path, url, thumbnail_url = self._store_file(data=data, ext=ext)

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
        image.status = ImageStatus.APPROVED if approved else ImageStatus.REJECTED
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

    async def increment_views(self, db: AsyncSession, image: Image) -> Image:
        return await image_repository.increment_views(db, image)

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


image_service = ImageService()