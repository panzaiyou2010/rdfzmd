from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional, Sequence

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.content_like import ContentLike, ContentLikeType
from ..models.forum import ForumPost, ForumComment, ForumTopic
from ..models.user import User
from ..repositories.forum_repository import forum_repository
from ..repositories.points_repository import points_repository
from ..services.image_service import image_service


class ForumService:
    # -------------------------------------------------------------
    # Core operations
    # -------------------------------------------------------------
    async def list_posts(
        self,
        db: AsyncSession,
        *,
        page: int,
        limit: int,
        topic: str | None = None,
        author_id: str | None = None,
        search: str | None = None,
        sort_field: str = "created_at",
        sort_order: str = "desc",
    ) -> tuple[Sequence[ForumPost], int]:
        topic_enum: ForumTopic | None = None
        if topic:
            try:
                topic_enum = ForumTopic(topic.lower())
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid topic filter")
        return await forum_repository.list_posts(
            db,
            page=page,
            limit=limit,
            topic=topic_enum,
            author_id=author_id,
            search=search,
            sort_field=sort_field,
            sort_order=sort_order,
        )

    async def get_post(self, db: AsyncSession, post_id: str) -> ForumPost:
        post = await forum_repository.get_post(db, post_id)
        if not post:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")
        return post

    async def create_post(
        self,
        db: AsyncSession,
        *,
        author: User,
        title: str,
        content: str,
        topic: str,
        image_files: Sequence[UploadFile] | None = None,
        existing_image_ids: Sequence[str] | None = None,
    ) -> ForumPost:
        try:
            topic_enum = ForumTopic(topic.lower())
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid topic")

        post = ForumPost(
            author_id=author.id,
            title=title.strip(),
            content=content.strip(),
            topic=topic_enum,
        )
        post = await forum_repository.create_post(db, post)
        await self._update_post_images(
            db,
            post,
            author,
            image_files=image_files,
            existing_image_ids=existing_image_ids,
        )
        return await forum_repository.get_post(db, post.id) or post

    async def update_post(
        self,
        db: AsyncSession,
        post: ForumPost,
        *,
        title: str | None = None,
        content: str | None = None,
        topic: str | None = None,
        is_pinned: bool | None = None,
        is_locked: bool | None = None,
        actor: User,
        image_files: Sequence[UploadFile] | None = None,
        existing_image_ids: Sequence[str] | None = None,
    ) -> ForumPost:
        if title is not None:
            post.title = title.strip()
        if content is not None:
            post.content = content.strip()
        if topic is not None:
            try:
                post.topic = ForumTopic(topic.lower())
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid topic")
        if is_pinned is not None:
            post.is_pinned = is_pinned
        if is_locked is not None:
            post.is_locked = is_locked
        updated = await forum_repository.save_post(db, post)
        await self._update_post_images(
            db,
            updated,
            actor,
            image_files=image_files,
            existing_image_ids=existing_image_ids,
        )
        return await forum_repository.get_post(db, updated.id) or updated

    async def delete_post(self, db: AsyncSession, post: ForumPost, user: User) -> None:
        if post.author_id != user.id and user.role not in {"admin", "super_admin"}:
            raise HTTPException(status_code=403, detail="Not enough permissions to delete post")

        await forum_repository.soft_delete_post(db, post)

    async def increment_views(self, db: AsyncSession, post: ForumPost) -> ForumPost:
        return await forum_repository.increment_views(db, post)

    # -------------------------------------------------------------
    # Likes & comments
    # -------------------------------------------------------------
    async def toggle_like(self, db: AsyncSession, post: ForumPost, user: User) -> tuple[bool, int]:
        existing = await forum_repository.get_like(db, user_id=user.id, post_id=post.id)
        if existing:
            await forum_repository.delete_like(db, existing, commit=False)
            await forum_repository.adjust_counters(db, post, like_delta=-1, commit=False)
            await db.commit()
            await db.refresh(post)
            return False, post.like_count

        like = ContentLike(user_id=user.id, content_type=ContentLikeType.FORUM_POST, content_id=post.id)
        await forum_repository.create_like(db, like, commit=False)
        await forum_repository.adjust_counters(db, post, like_delta=1, commit=False)
        await db.commit()
        await db.refresh(post)
        return True, post.like_count

    async def get_liked(self, db: AsyncSession, post: ForumPost, user: User) -> tuple[bool, int]:
        return (await forum_repository.get_like(db, user_id=user.id, post_id=post.id)) is not None, post.like_count

    async def add_comment(
        self,
        db: AsyncSession,
        post: ForumPost,
        user: User,
        content: str,
        *,
        parent_id: str | None = None,
    ) -> ForumComment:
        if post.is_locked:
            raise HTTPException(status_code=400, detail="Post is locked")
        text = content.strip()
        if not text:
            raise HTTPException(status_code=400, detail="Comment cannot be empty")

        parent: ForumComment | None = None
        if parent_id:
            parent = await forum_repository.get_comment(db, parent_id)
            if not parent or parent.post_id != post.id:
                raise HTTPException(status_code=404, detail="Parent comment not found")

        comment = ForumComment(
            post_id=post.id,
            author_id=user.id,
            parent_id=parent.id if parent else None,
            content=text,
        )

        await forum_repository.create_comment(db, comment, commit=False)
        await forum_repository.adjust_counters(db, post, comment_delta=1, commit=False)
        await forum_repository.update_last_reply(db, post, user.id, commit=False)
        await db.commit()
        await db.refresh(comment)
        await db.refresh(post)
        return comment

    async def delete_comment(self, db: AsyncSession, post: ForumPost, comment: ForumComment, user: User) -> None:
        if comment.post_id != post.id:
            raise HTTPException(status_code=400, detail="Comment does not belong to this post")
        if comment.author_id != user.id and user.role not in {"admin", "super_admin"}:
            raise HTTPException(status_code=403, detail="Not enough permissions to delete comment")

        await forum_repository.delete_comment(db, comment, commit=False)
        await forum_repository.adjust_counters(db, post, comment_delta=-1, commit=False)
        await db.commit()

    async def list_comments(self, db: AsyncSession, post_id: str) -> Sequence[ForumComment]:
        return await forum_repository.list_comments(db, post_id)

    # -------------------------------------------------------------
    # Image helpers
    # -------------------------------------------------------------
    async def _update_post_images(
        self,
        db: AsyncSession,
        post: ForumPost,
        actor: User,
        *,
        image_files: Sequence[UploadFile] | None,
        existing_image_ids: Sequence[str] | None,
    ) -> None:
        desired_order = await self._resolve_existing_image_ids(db, actor, existing_image_ids)
        uploads = self._filter_uploads(image_files)

        if desired_order is None and not uploads:
            return

        # Get current image links via direct query to avoid lazy loading greenlet issues
        from sqlalchemy import select
        from ..models.forum import ForumPostImage
        result = await db.execute(select(ForumPostImage).where(ForumPostImage.post_id == post.id).order_by(ForumPostImage.sort_order))
        current_image_links = result.scalars().all()
        image_ids = list(desired_order) if desired_order is not None else [link.image_id for link in current_image_links]
        uploaded_ids = await self._persist_uploads(db, post, actor, uploads)

        for image_id in uploaded_ids:
            if image_id not in image_ids:
                image_ids.append(image_id)

        await forum_repository.set_post_images(db, post, image_ids, commit=True)
        await db.refresh(post, attribute_names=["image_links"])

    async def _resolve_existing_image_ids(
        self,
        db: AsyncSession,
        actor: User,
        image_ids: Sequence[str] | None,
    ) -> list[str] | None:
        if image_ids is None:
            return None

        resolved: list[str] = []
        for raw_id in image_ids:
            image_id = raw_id.strip()
            if not image_id:
                continue
            image = await image_service.get_image(db, image_id)
            if image.uploader_id != actor.id and actor.role not in {"admin", "super_admin"}:
                raise HTTPException(status_code=403, detail="Cannot attach images you did not upload")
            resolved.append(image.id)
        return resolved

    def _filter_uploads(self, files: Sequence[UploadFile] | None) -> list[UploadFile]:
        return [upload for upload in (files or []) if upload and upload.filename]

    async def _persist_uploads(
        self,
        db: AsyncSession,
        post: ForumPost,
        actor: User,
        uploads: Sequence[UploadFile],
    ) -> list[str]:
        import logging
        logger = logging.getLogger("forum.upload")
        created_ids: list[str] = []
        logger.info(f"[UPLOAD] 开始处理 {len(uploads)} 个上传文件，帖子ID={post.id}, 作者={actor.id}")
        for upload in uploads:
            try:
                logger.info(f"[UPLOAD] 正在上传文件: filename={upload.filename}, content_type={getattr(upload, 'content_type', None)}, size={getattr(upload, 'size', '未知')}")
                image = await image_service.create_image(
                    db,
                    uploader=actor,
                    upload=upload,
                    title=upload.filename or post.title,
                    description=f"帖子《{post.title}》附件",
                    tag_names=[post.topic.value, "forum"],
                    status_value="approved" if actor.role in {"admin", "super_admin"} else None,
                )
                created_ids.append(image.id)
                logger.info(f"[UPLOAD] 上传成功: image_id={image.id}, url={image.url}, status={image.status}")
            except Exception as e:
                logger.error(f"[UPLOAD] 上传失败: filename={getattr(upload, 'filename', None)}, 错误={e}")
                import traceback
                logger.error(f"[UPLOAD] Traceback: {traceback.format_exc()}")
                continue
        logger.info(f"[UPLOAD] 上传流程结束，成功图片数={len(created_ids)}，图片IDs={created_ids}")
        return created_ids

    # -------------------------------------------------------------
    # Points system
    # -------------------------------------------------------------
    async def award_points(self, db: AsyncSession, post: ForumPost, points: int, user: User) -> ForumPost:
        if points <= 0:
            raise HTTPException(status_code=400, detail="Points must be positive")

        if post.author_id == user.id:
            raise HTTPException(status_code=400, detail="Cannot award points to your own post")

        title = post.title or "帖子"
        giver_display = user.nickname or user.username or user.email or "用户"
        is_admin = user.role in {"admin", "super_admin"}

        description_out = f"给《{title}》投积分"
        description_in = f"《{title}》收到积分奖励"
        if is_admin:
            description_out = f"管理员 {giver_display} 给《{title}》投积分"
            description_in = f"管理员 {giver_display} 给《{title}》投了积分"

        transfer = await points_repository.transfer_between_users(
            db,
            from_user_id=user.id,
            to_user_id=post.author_id,
            amount=points,
            type_out="forum_award_out",
            type_in="forum_award_in",
            description_out=description_out,
            description_in=description_in,
            commit=False,
        )
        if not transfer:
            raise HTTPException(status_code=400, detail="Insufficient points")

        await forum_repository.adjust_counters(db, post, points_delta=points, commit=False)

        await db.commit()
        await db.refresh(post)
        return post


forum_service = ForumService()