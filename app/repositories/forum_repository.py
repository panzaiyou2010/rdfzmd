from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable, Optional, Sequence, Tuple

from sqlalchemy import delete, func, insert, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.sql import Select

from ..models.content_like import ContentLike, ContentLikeType
from ..models.forum import ForumPost, ForumComment, ForumTopic, ForumPostImage


def _base_post_query() -> Select[Tuple[ForumPost]]:
    return (
        select(ForumPost)
        .options(
            selectinload(ForumPost.author),
            selectinload(ForumPost.last_reply_by),
            selectinload(ForumPost.image_links).selectinload(ForumPostImage.image),
        )
        .where(ForumPost.deleted_at.is_(None))
    )


class ForumRepository:
    # ------------------- posts -------------------
    async def list_posts(
        self,
        db: AsyncSession,
        *,
        page: int,
        limit: int,
        topic: Optional[ForumTopic | str] = None,
        author_id: Optional[str] = None,
        search: Optional[str] = None,
        sort_field: str = "created_at",
        sort_order: str = "desc",
    ) -> Tuple[Sequence[ForumPost], int]:
        filters = [ForumPost.deleted_at.is_(None)]

        if topic:
            normalized = topic.value if isinstance(topic, ForumTopic) else str(topic).lower()
            filters.append(ForumPost.topic == normalized)

        if author_id:
            filters.append(ForumPost.author_id == author_id)

        if search:
            keyword = f"%{search.strip()}%"
            filters.append(
                or_(
                    ForumPost.title.ilike(keyword),
                    ForumPost.content.ilike(keyword),
                )
            )

        stmt = _base_post_query().where(*filters)

        sort_map = {
            "created_at": ForumPost.created_at,
            "createdat": ForumPost.created_at,
            "updated_at": ForumPost.updated_at,
            "updatedat": ForumPost.updated_at,
            "views": ForumPost.views,
            "like_count": ForumPost.like_count,
            "likecount": ForumPost.like_count,
            "comment_count": ForumPost.comment_count,
            "commentcount": ForumPost.comment_count,
            "last_reply_at": ForumPost.last_reply_at,
            "lastreplyat": ForumPost.last_reply_at,
            "title": ForumPost.title,
        }
        sort_key = (sort_field or "created_at").replace(" ", "").lower()
        sort_column = sort_map.get(sort_key, ForumPost.created_at)
        order = (sort_order or "desc").lower()

        if order == "asc":
            stmt = stmt.order_by(ForumPost.is_pinned.desc(), sort_column.asc())
        else:
            stmt = stmt.order_by(ForumPost.is_pinned.desc(), sort_column.desc())

        stmt = stmt.distinct().offset((page - 1) * limit).limit(limit)
        result = await db.execute(stmt)
        items = result.scalars().unique().all()

        count_stmt = select(func.count(func.distinct(ForumPost.id))).where(*filters)
        total = (await db.execute(count_stmt)).scalar_one()
        return items, total

    async def get_post(self, db: AsyncSession, post_id: str) -> Optional[ForumPost]:
        stmt = (
            select(ForumPost)
            .options(
                selectinload(ForumPost.author),
                selectinload(ForumPost.comments).selectinload(ForumComment.author),
                selectinload(ForumPost.image_links).selectinload(ForumPostImage.image),
            )
            .where(ForumPost.id == post_id, ForumPost.deleted_at.is_(None))
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def create_post(self, db: AsyncSession, post: ForumPost, *, commit: bool = True) -> ForumPost:
        return await self.save_post(db, post, commit=commit)

    async def save_post(self, db: AsyncSession, post: ForumPost, *, commit: bool = True) -> ForumPost:
        db.add(post)
        if commit:
            await db.commit()
            await db.refresh(post)
        else:
            await db.flush()
        return post

    async def set_post_images(
        self,
        db: AsyncSession,
        post: ForumPost,
        image_ids: Sequence[str],
        *,
        commit: bool = False,
    ) -> ForumPost:
        await db.execute(delete(ForumPostImage).where(ForumPostImage.post_id == post.id))
        if image_ids:
            values = [
                {"post_id": post.id, "image_id": image_id, "sort_order": index}
                for index, image_id in enumerate(image_ids)
            ]
            await db.execute(insert(ForumPostImage), values)
        if commit:
            await db.commit()
        else:
            await db.flush()
        await db.refresh(post, attribute_names=["image_links"])
        return post

    async def soft_delete_post(self, db: AsyncSession, post: ForumPost, *, commit: bool = True) -> None:
        post.deleted_at = datetime.now(timezone.utc)
        db.add(post)
        if commit:
            await db.commit()

    async def increment_views(self, db: AsyncSession, post: ForumPost, *, commit: bool = True) -> ForumPost:
        post.views += 1
        db.add(post)
        if commit:
            await db.commit()
            await db.refresh(post)
        else:
            await db.flush()
        return post

    async def update_last_reply(
        self,
        db: AsyncSession,
        post: ForumPost,
        reply_by_id: str,
        *,
        commit: bool = True,
    ) -> ForumPost:
        post.last_reply_at = datetime.now(timezone.utc)
        post.last_reply_by_id = reply_by_id
        db.add(post)
        if commit:
            await db.commit()
            await db.refresh(post)
        else:
            await db.flush()
        return post

    async def adjust_counters(
        self,
        db: AsyncSession,
        post: ForumPost,
        *,
        like_delta: int = 0,
        comment_delta: int = 0,
        points_delta: int = 0,
        commit: bool = False,
    ) -> ForumPost:
        if like_delta:
            post.like_count = max(post.like_count + like_delta, 0)
        if comment_delta:
            post.comment_count = max(post.comment_count + comment_delta, 0)
        if points_delta:
            post.points_received = max(post.points_received + points_delta, 0)
        db.add(post)
        if commit:
            await db.commit()
            await db.refresh(post)
        else:
            await db.flush()
        return post

    # ------------------- comments -------------------
    async def create_comment(self, db: AsyncSession, comment: ForumComment, *, commit: bool = True) -> ForumComment:
        db.add(comment)
        if commit:
            await db.commit()
            await db.refresh(comment)
        else:
            await db.flush()
        return comment

    async def get_comment(self, db: AsyncSession, comment_id: str) -> Optional[ForumComment]:
        stmt = (
            select(ForumComment)
            .options(selectinload(ForumComment.author))
            .where(ForumComment.id == comment_id, ForumComment.deleted_at.is_(None))
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def delete_comment(self, db: AsyncSession, comment: ForumComment, *, commit: bool = True) -> None:
        comment.deleted_at = datetime.now(timezone.utc)
        db.add(comment)
        if commit:
            await db.commit()

    async def list_comments(self, db: AsyncSession, post_id: str) -> Sequence[ForumComment]:
        stmt = (
            select(ForumComment)
            .options(selectinload(ForumComment.author))
            .where(
                ForumComment.post_id == post_id,
                ForumComment.deleted_at.is_(None),
            )
            .order_by(ForumComment.created_at.asc())
        )
        result = await db.execute(stmt)
        return result.scalars().all()

    # ------------------- likes -------------------
    async def get_like(self, db: AsyncSession, *, user_id: str, post_id: str) -> Optional[ContentLike]:
        stmt = select(ContentLike).where(
            ContentLike.user_id == user_id,
            ContentLike.content_type == ContentLikeType.FORUM_POST,
            ContentLike.content_id == post_id,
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


forum_repository = ForumRepository()