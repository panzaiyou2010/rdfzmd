from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import BaseModel, SoftDeleteMixin
from ..core.database import Base

if TYPE_CHECKING:  # pragma: no cover - 类型提示使用
    from .user import User
    from .image import Image


USERS_ID_FK = "users.id"
DELETE_ORPHAN_CASCADE = "all, delete-orphan"


class ForumTopic(str, Enum):
    GENERAL = "general"
    BUILDING = "building"
    REDSTONE = "redstone"
    ADVENTURE = "adventure"
    SURVIVAL = "survival"
    CREATIVE = "creative"
    EVENTS = "events"
    DEVELOPMENT = "development"
    SUGGESTIONS = "suggestions"


class ForumPost(BaseModel, SoftDeleteMixin):
    """论坛帖子"""

    __tablename__ = "forum_posts"

    author_id: Mapped[str] = mapped_column(String(36), ForeignKey(USERS_ID_FK), index=True)

    title: Mapped[str] = mapped_column(String(200))
    content: Mapped[str] = mapped_column(Text)
    topic: Mapped[ForumTopic] = mapped_column(
        SAEnum(ForumTopic, name="forum_topic"),
        nullable=False,
        index=True,
    )

    views: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    like_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    comment_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    points_received: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    last_reply_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None, index=True)
    last_reply_by_id: Mapped[str | None] = mapped_column(String(36), ForeignKey(USERS_ID_FK), index=True, default=None)

    author: Mapped["User"] = relationship("User", back_populates="forum_posts", foreign_keys=[author_id])
    last_reply_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[last_reply_by_id])
    comments: Mapped[list["ForumComment"]] = relationship(
        "ForumComment",
        back_populates="post",
        cascade=DELETE_ORPHAN_CASCADE,
        order_by="ForumComment.created_at.asc()",
    )
    image_links: Mapped[list["ForumPostImage"]] = relationship(
        "ForumPostImage",
        back_populates="post",
        cascade=DELETE_ORPHAN_CASCADE,
        order_by="ForumPostImage.sort_order.asc()",
    )

    @property
    def images(self) -> list["Image"]:
        return [link.image for link in self.image_links if link.image is not None]


class ForumComment(BaseModel, SoftDeleteMixin):
    """论坛评论"""

    __tablename__ = "forum_comments"

    post_id: Mapped[str] = mapped_column(String(36), ForeignKey("forum_posts.id"), index=True)
    author_id: Mapped[str] = mapped_column(String(36), ForeignKey(USERS_ID_FK), index=True)
    parent_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("forum_comments.id"), default=None)

    content: Mapped[str] = mapped_column(Text)
    like_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    post: Mapped[ForumPost] = relationship("ForumPost", back_populates="comments")
    author: Mapped["User"] = relationship("User", back_populates="forum_comments", foreign_keys=[author_id])
    parent: Mapped[Optional["ForumComment"]] = relationship(
        "ForumComment",
        remote_side="ForumComment.id",
        back_populates="children",
    )
    children: Mapped[list["ForumComment"]] = relationship(
        "ForumComment",
        back_populates="parent",
        cascade=DELETE_ORPHAN_CASCADE,
    )


class ForumPostImage(Base):
    """帖子与图库图片的关联表"""

    __tablename__ = "forum_post_images"

    post_id: Mapped[str] = mapped_column(String(36), ForeignKey("forum_posts.id"), primary_key=True)
    image_id: Mapped[str] = mapped_column(String(36), ForeignKey("images.id"), primary_key=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    post: Mapped[ForumPost] = relationship("ForumPost", back_populates="image_links")
    image: Mapped["Image"] = relationship("Image", back_populates="forum_links")