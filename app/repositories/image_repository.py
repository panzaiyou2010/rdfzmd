from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable, Optional, Sequence, Tuple

from sqlalchemy import delete, func, insert, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.sql import Select

from ..models.content_like import ContentLike, ContentLikeType
from ..models.image import (
    Image,
    ImageCategory,
    ImageComment,
    ImageStatus,
    ImageTag,
    ImageTagLink,
    ImageReviewHistory,
    ImageViewLog,
)


def _base_image_query() -> Select[Tuple[Image]]:
    return (
        select(Image)
        .options(
            selectinload(Image.uploader),
            selectinload(Image.category),
            selectinload(Image.tags),
            selectinload(Image.approved_by),
            selectinload(Image.featured_by),
        )
        .where(Image.deleted_at.is_(None))
    )


class ImageRepository:
    # ------------------- categories -------------------
    async def list_categories(self, db: AsyncSession) -> Sequence[ImageCategory]:
        stmt = select(ImageCategory).where(ImageCategory.deleted_at.is_(None)).order_by(ImageCategory.sort_order.asc().nullslast(), ImageCategory.created_at.asc())
        result = await db.execute(stmt)
        return result.scalars().all()

    async def get_category(self, db: AsyncSession, category_id: str) -> Optional[ImageCategory]:
        stmt = select(ImageCategory).where(ImageCategory.id == category_id, ImageCategory.deleted_at.is_(None))
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_category_by_name(self, db: AsyncSession, name: str) -> Optional[ImageCategory]:
        stmt = select(ImageCategory).where(func.lower(ImageCategory.name) == func.lower(name), ImageCategory.deleted_at.is_(None))
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def create_category(self, db: AsyncSession, category: ImageCategory, *, commit: bool = True) -> ImageCategory:
        db.add(category)
        if commit:
            await db.commit()
            await db.refresh(category)
        else:
            await db.flush()
        return category

    # ------------------- tags -------------------
    async def list_tags(self, db: AsyncSession) -> Sequence[ImageTag]:
        stmt = select(ImageTag).where(ImageTag.deleted_at.is_(None)).order_by(ImageTag.name.asc())
        result = await db.execute(stmt)
        return result.scalars().all()

    async def get_tag_by_name(self, db: AsyncSession, name: str) -> Optional[ImageTag]:
        stmt = select(ImageTag).where(func.lower(ImageTag.name) == func.lower(name), ImageTag.deleted_at.is_(None))
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def create_tag(self, db: AsyncSession, tag: ImageTag, *, commit: bool = True) -> ImageTag:
        db.add(tag)
        if commit:
            await db.commit()
            await db.refresh(tag)
        else:
            await db.flush()
        return tag

    # ------------------- images -------------------
    async def list_images(
        self,
        db: AsyncSession,
        *,
        page: int,
        limit: int,
        status: Optional[ImageStatus | str] = None,
        category_id: Optional[str] = None,
        tag_ids: Optional[Iterable[str]] = None,
        uploader_id: Optional[str] = None,
        is_featured: Optional[bool] = None,
        search: Optional[str] = None,
        sort_field: str = "created_at",
        sort_order: str = "desc",
        include_own_all_status: bool = False,
        current_user_id: Optional[str] = None,
    ) -> Tuple[Sequence[Image], int]:
        filters = [Image.deleted_at.is_(None)]

        # 处理状态过滤：支持"显示已审核的图片 OR 自己的所有状态图片"
        if include_own_all_status and current_user_id:
            # 显示已审核通过的图片 OR 自己上传的任何状态的图片
            if status:
                normalized = status.value if isinstance(status, ImageStatus) else str(status).lower()
                filters.append(
                    or_(
                        Image.status == normalized,
                        Image.uploader_id == current_user_id
                    )
                )
            else:
                # 没有指定状态时，显示已审核的 OR 自己的
                filters.append(
                    or_(
                        Image.status == ImageStatus.APPROVED,
                        Image.uploader_id == current_user_id
                    )
                )
        else:
            # 普通过滤：只按状态过滤
            if status:
                normalized = status.value if isinstance(status, ImageStatus) else str(status).lower()
                filters.append(Image.status == normalized)

        if category_id:
            filters.append(Image.category_id == category_id)

        if uploader_id:
            filters.append(Image.uploader_id == uploader_id)

        if is_featured is not None:
            filters.append(Image.is_featured == is_featured)

        if search:
            keyword = f"%{search.strip()}%"
            filters.append(
                or_(
                    Image.title.ilike(keyword),
                    Image.description.ilike(keyword),
                )
            )

        stmt = _base_image_query().where(*filters)

        tag_id_list = [t for t in (tag_ids or []) if t]
        if tag_id_list:
            stmt = stmt.join(ImageTagLink, Image.id == ImageTagLink.image_id).where(ImageTagLink.tag_id.in_(tag_id_list))

        sort_map = {
            "created_at": Image.created_at,
            "createdat": Image.created_at,
            "updated_at": Image.updated_at,
            "updatedat": Image.updated_at,
            "views": Image.views,
            "like_count": Image.like_count,
            "likecount": Image.like_count,
            "comment_count": Image.comment_count,
            "commentcount": Image.comment_count,
            "title": Image.title,
        }
        sort_key = (sort_field or "created_at").replace(" ", "").lower()
        sort_column = sort_map.get(sort_key, Image.created_at)
        order = (sort_order or "desc").lower()

        if order == "asc":
            stmt = stmt.order_by(sort_column.asc())
        else:
            stmt = stmt.order_by(sort_column.desc())

        stmt = stmt.distinct().offset((page - 1) * limit).limit(limit)
        result = await db.execute(stmt)
        items = result.scalars().unique().all()

        count_stmt = select(func.count(func.distinct(Image.id))).where(*filters)
        if tag_id_list:
            count_stmt = count_stmt.join(ImageTagLink, Image.id == ImageTagLink.image_id).where(ImageTagLink.tag_id.in_(tag_id_list))
        total = (await db.execute(count_stmt)).scalar_one()
        return items, total

    async def get_image(self, db: AsyncSession, image_id: str) -> Optional[Image]:
        stmt = (
            select(Image)
            .options(
                selectinload(Image.uploader),
                selectinload(Image.category),
                selectinload(Image.tags),
                selectinload(Image.comments).selectinload(ImageComment.author),
            )
            .where(Image.id == image_id, Image.deleted_at.is_(None))
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def _persist_image(self, db: AsyncSession, image: Image, *, commit: bool) -> Image:
        db.add(image)
        if commit:
            await db.commit()
            await db.refresh(image)
        else:
            await db.flush()
        return image

    async def create_image(self, db: AsyncSession, image: Image, *, commit: bool = True) -> Image:
        return await self._persist_image(db, image, commit=commit)

    async def save_image(self, db: AsyncSession, image: Image, *, commit: bool = True) -> Image:
        return await self._persist_image(db, image, commit=commit)

    async def soft_delete_image(self, db: AsyncSession, image: Image, *, commit: bool = True) -> None:
        image.deleted_at = datetime.now(timezone.utc)
        db.add(image)
        if commit:
            await db.commit()

    async def set_image_tags(self, db: AsyncSession, image: Image, tags: Sequence[ImageTag], *, commit: bool = False) -> Image:
        await db.execute(delete(ImageTagLink).where(ImageTagLink.image_id == image.id))
        if tags:
            values = [{"image_id": image.id, "tag_id": tag.id} for tag in tags]
            await db.execute(insert(ImageTagLink), values)
        if commit:
            await db.commit()
        else:
            await db.flush()
        await db.refresh(image, attribute_names=["tags"])
        return image

    async def increment_views(self, db: AsyncSession, image: Image, *, commit: bool = True) -> Image:
        image.views += 1
        db.add(image)
        if commit:
            await db.commit()
            await db.refresh(image)
        else:
            await db.flush()
        return image

    async def adjust_counters(
        self,
        db: AsyncSession,
        image: Image,
        *,
        like_delta: int = 0,
        comment_delta: int = 0,
        commit: bool = False,
    ) -> Image:
        if like_delta:
            image.like_count = max(image.like_count + like_delta, 0)
        if comment_delta:
            image.comment_count = max(image.comment_count + comment_delta, 0)
        db.add(image)
        if commit:
            await db.commit()
            await db.refresh(image)
        else:
            await db.flush()
        return image

    # ------------------- comments -------------------
    async def create_comment(self, db: AsyncSession, comment: ImageComment, *, commit: bool = True) -> ImageComment:
        db.add(comment)
        if commit:
            await db.commit()
            await db.refresh(comment)
        else:
            await db.flush()
        return comment

    async def get_comment(self, db: AsyncSession, comment_id: str) -> Optional[ImageComment]:
        stmt = (
            select(ImageComment)
            .options(selectinload(ImageComment.author))
            .where(ImageComment.id == comment_id, ImageComment.deleted_at.is_(None))
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def delete_comment(self, db: AsyncSession, comment: ImageComment, *, commit: bool = True) -> None:
        comment.deleted_at = datetime.now(timezone.utc)
        db.add(comment)
        if commit:
            await db.commit()

    async def list_comments(self, db: AsyncSession, image_id: str) -> Sequence[ImageComment]:
        stmt = (
            select(ImageComment)
            .options(selectinload(ImageComment.author))
            .where(
                ImageComment.image_id == image_id,
                ImageComment.deleted_at.is_(None),
            )
            .order_by(ImageComment.created_at.asc())
        )
        result = await db.execute(stmt)
        return result.scalars().all()

    # ------------------- likes -------------------
    async def get_like(self, db: AsyncSession, *, user_id: str, image_id: str) -> Optional[ContentLike]:
        stmt = select(ContentLike).where(
            ContentLike.user_id == user_id,
            ContentLike.content_type == ContentLikeType.IMAGE,
            ContentLike.content_id == image_id,
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def create_like(self, db: AsyncSession, like: ContentLike, *, commit: bool = True) -> ContentLike:
        db.add(like)
        if commit:
            await db.commit()
            await db.refresh(like)
        else:
            await db.flush()
        return like

    async def delete_like(self, db: AsyncSession, like: ContentLike, *, commit: bool = True) -> None:
        await db.delete(like)
        if commit:
            await db.commit()

    async def get_user_liked_images(self, db: AsyncSession, user_id: str, image_ids: Sequence[str]) -> set[str]:
        """批量获取用户点赞的图片ID"""
        if not image_ids:
            return set()
        
        stmt = select(ContentLike.content_id).where(
            ContentLike.user_id == user_id,
            ContentLike.content_type == ContentLikeType.IMAGE,
            ContentLike.content_id.in_(image_ids),
        )
        result = await db.execute(stmt)
        return set(result.scalars().all())

    # ------------------- view logs -------------------
    async def should_increment_view(
        self, 
        db: AsyncSession, 
        *,
        image_id: str, 
        user_id: str | None = None, 
        ip_address: str | None = None,
        hours_threshold: int = 24
    ) -> bool:
        """检查是否应该增加浏览量（防重复计数）"""
        if not user_id and not ip_address:
            return True  # 无法识别客户端，允许计数
        
        from datetime import timedelta
        threshold_time = datetime.now(timezone.utc) - timedelta(hours=hours_threshold)
        
        filters = [
            ImageViewLog.image_id == image_id,
            ImageViewLog.viewed_at > threshold_time,
        ]
        
        if user_id:
            filters.append(ImageViewLog.user_id == user_id)
        elif ip_address:
            filters.append(ImageViewLog.ip_address == ip_address)
        
        stmt = select(func.count(ImageViewLog.id)).where(*filters)
        result = await db.execute(stmt)
        count = result.scalar_one()
        
        return count == 0

    async def create_view_log(
        self, 
        db: AsyncSession, 
        *,
        image_id: str, 
        user_id: str | None = None, 
        ip_address: str | None = None,
        user_agent: str | None = None,
        commit: bool = True
    ) -> None:
        """创建浏览记录"""
        view_log = ImageViewLog(
            image_id=image_id,
            user_id=user_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.add(view_log)
        if commit:
            await db.commit()
        else:
            await db.flush()

    # ------------------- review history -------------------
    async def create_review_history(
        self,
        db: AsyncSession,
        *,
        image_id: str,
        reviewer_id: str,
        previous_status: ImageStatus,
        new_status: ImageStatus,
        review_notes: str | None = None,
        action_type: str = "review",
        commit: bool = True,
    ) -> None:
        """创建审核历史记录"""
        history = ImageReviewHistory(
            image_id=image_id,
            reviewer_id=reviewer_id,
            previous_status=previous_status,
            new_status=new_status,
            review_notes=review_notes,
            action_type=action_type,
        )
        db.add(history)
        if commit:
            await db.commit()
        else:
            await db.flush()

    async def get_review_history(self, db: AsyncSession, image_id: str) -> Sequence[ImageReviewHistory]:
        """获取图片审核历史"""
        stmt = (
            select(ImageReviewHistory)
            .options(selectinload(ImageReviewHistory.reviewer))
            .where(ImageReviewHistory.image_id == image_id)
            .order_by(ImageReviewHistory.created_at.desc())
        )
        result = await db.execute(stmt)
        return result.scalars().all()

    # ------------------- statistics -------------------
    async def get_gallery_stats(self, db: AsyncSession) -> dict:
        """获取图库统计信息"""
        # 总图片数
        total_stmt = select(func.count(Image.id)).where(Image.deleted_at.is_(None))
        total_result = await db.execute(total_stmt)
        total_count = total_result.scalar_one()
        
        # 按状态统计
        status_stmt = (
            select(Image.status, func.count(Image.id))
            .where(Image.deleted_at.is_(None))
            .group_by(Image.status)
        )
        status_result = await db.execute(status_stmt)
        status_counts = dict(status_result.all())
        
        # 精选图片数
        featured_stmt = select(func.count(Image.id)).where(
            Image.deleted_at.is_(None),
            Image.is_featured.is_(True),
        )
        featured_result = await db.execute(featured_stmt)
        featured_count = featured_result.scalar_one()
        
        # 今日上传
        from datetime import date
        today = date.today()
        today_stmt = select(func.count(Image.id)).where(
            Image.deleted_at.is_(None),
            func.date(Image.created_at) == today,
        )
        today_result = await db.execute(today_stmt)
        today_count = today_result.scalar_one()
        
        return {
            "total": total_count,
            "pending": status_counts.get(ImageStatus.PENDING, 0),
            "approved": status_counts.get(ImageStatus.APPROVED, 0),
            "rejected": status_counts.get(ImageStatus.REJECTED, 0),
            "featured": featured_count,
            "today": today_count,
        }


image_repository = ImageRepository()