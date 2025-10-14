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
    from .forum import ForumPost, ForumPostImage


USERS_ID_FK = "users.id"
DELETE_ORPHAN_CASCADE = "all, delete-orphan"


class ImageStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class ImageCategory(BaseModel, SoftDeleteMixin):
    """图库分类"""

    __tablename__ = "image_categories"

    name: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    description: Mapped[str | None] = mapped_column(String(255), default=None)
    sort_order: Mapped[int | None] = mapped_column(Integer, default=None)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    images: Mapped[list["Image"]] = relationship("Image", back_populates="category")


class ImageTag(BaseModel, SoftDeleteMixin):
    """图库标签"""

    __tablename__ = "image_tags"

    name: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    description: Mapped[str | None] = mapped_column(String(255), default=None)
    slug: Mapped[str | None] = mapped_column(String(64), unique=True, index=True, default=None)

    images: Mapped[list["Image"]] = relationship(
        "Image",
        secondary="image_tag_map",
        back_populates="tags",
        overlaps="tag_links",
    )
    tag_links: Mapped[list[ImageTagLink]] = relationship(
        "ImageTagLink",
        back_populates="tag",
        cascade=DELETE_ORPHAN_CASCADE,
        overlaps="images",
    )


class ImageTagLink(Base):
    """图片与标签多对多关联表"""

    __tablename__ = "image_tag_map"

    image_id: Mapped[str] = mapped_column(String(36), ForeignKey("images.id"), primary_key=True)
    tag_id: Mapped[str] = mapped_column(String(36), ForeignKey("image_tags.id"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)

    image: Mapped["Image"] = relationship("Image", back_populates="tag_links", overlaps="images")
    tag: Mapped[ImageTag] = relationship("ImageTag", back_populates="tag_links", overlaps="images")


class Image(BaseModel, SoftDeleteMixin):
    """图库图片主表"""

    __tablename__ = "images"

    uploader_id: Mapped[str] = mapped_column(String(36), ForeignKey(USERS_ID_FK), index=True)
    category_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("image_categories.id"), index=True)

    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text, default=None)
    url: Mapped[str] = mapped_column(String(512))
    thumbnail_url: Mapped[str | None] = mapped_column(String(512), default=None)
    storage_path: Mapped[str | None] = mapped_column(String(512), default=None)
    mime_type: Mapped[str | None] = mapped_column(String(64), default=None)
    file_size: Mapped[int | None] = mapped_column(Integer, default=None)
    width: Mapped[int | None] = mapped_column(Integer, default=None)
    height: Mapped[int | None] = mapped_column(Integer, default=None)

    status: Mapped[ImageStatus] = mapped_column(
        SAEnum(ImageStatus, name="image_status"),
        default=ImageStatus.PENDING,
        nullable=False,
        index=True,
    )
    is_featured: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    is_comments_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    views: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    like_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    comment_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    approved_by_id: Mapped[str | None] = mapped_column(String(36), ForeignKey(USERS_ID_FK), index=True, default=None)
    review_notes: Mapped[str | None] = mapped_column(Text, default=None)
    featured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    featured_by_id: Mapped[str | None] = mapped_column(String(36), ForeignKey(USERS_ID_FK), index=True, default=None)

    uploader: Mapped["User"] = relationship("User", back_populates="images", foreign_keys=[uploader_id])
    approved_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[approved_by_id])
    featured_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[featured_by_id])
    category: Mapped[ImageCategory | None] = relationship("ImageCategory", back_populates="images")
    comments: Mapped[list["ImageComment"]] = relationship(
        "ImageComment",
        back_populates="image",
        cascade=DELETE_ORPHAN_CASCADE,
        order_by="ImageComment.created_at.asc()",
    )
    tag_links: Mapped[list[ImageTagLink]] = relationship(
        "ImageTagLink",
        back_populates="image",
        cascade=DELETE_ORPHAN_CASCADE,
        overlaps="images",
    )
    tags: Mapped[list[ImageTag]] = relationship(
        "ImageTag",
        secondary="image_tag_map",
        back_populates="images",
        lazy="selectin",
        overlaps="tag_links,image,tag",
    )
    forum_links: Mapped[list["ForumPostImage"]] = relationship(
        "ForumPostImage",
        back_populates="image",
        cascade=DELETE_ORPHAN_CASCADE,
        overlaps="image_links,post",
    )
    review_history: Mapped[list["ImageReviewHistory"]] = relationship(
        "ImageReviewHistory",
        back_populates="image",
        cascade=DELETE_ORPHAN_CASCADE,
        order_by="ImageReviewHistory.created_at.desc()",
    )
    view_logs: Mapped[list["ImageViewLog"]] = relationship(
        "ImageViewLog",
        back_populates="image",
        cascade=DELETE_ORPHAN_CASCADE,
    )


class ImageComment(BaseModel, SoftDeleteMixin):
    """图片评论"""

    __tablename__ = "image_comments"

    image_id: Mapped[str] = mapped_column(String(36), ForeignKey("images.id"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey(USERS_ID_FK), index=True)
    parent_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("image_comments.id"), default=None)

    content: Mapped[str] = mapped_column(Text)
    like_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    image: Mapped[Image] = relationship("Image", back_populates="comments")
    author: Mapped["User"] = relationship("User", back_populates="image_comments", foreign_keys=[user_id])
    parent: Mapped[Optional["ImageComment"]] = relationship(
        "ImageComment",
        remote_side="ImageComment.id",
        back_populates="children",
    )
    children: Mapped[list["ImageComment"]] = relationship(
        "ImageComment",
        back_populates="parent",
        cascade=DELETE_ORPHAN_CASCADE,
    )


class ImageReviewHistory(BaseModel):
    """图片审核历史记录"""

    __tablename__ = "image_review_history"

    image_id: Mapped[str] = mapped_column(String(36), ForeignKey("images.id"), index=True)
    reviewer_id: Mapped[str] = mapped_column(String(36), ForeignKey(USERS_ID_FK), index=True)
    
    previous_status: Mapped[ImageStatus] = mapped_column(
        SAEnum(ImageStatus, name="image_status"),
        nullable=False
    )
    new_status: Mapped[ImageStatus] = mapped_column(
        SAEnum(ImageStatus, name="image_status"),
        nullable=False
    )
    review_notes: Mapped[str | None] = mapped_column(Text, default=None)
    action_type: Mapped[str] = mapped_column(String(50), nullable=False)  # approve, reject, status_change

    image: Mapped[Image] = relationship("Image", back_populates="review_history")
    reviewer: Mapped["User"] = relationship("User", foreign_keys=[reviewer_id])


class ImageViewLog(BaseModel):
    """图片浏览记录（防重复计数）"""

    __tablename__ = "image_view_logs"

    image_id: Mapped[str] = mapped_column(String(36), ForeignKey("images.id"), index=True)
    user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey(USERS_ID_FK), index=True, default=None)
    ip_address: Mapped[str | None] = mapped_column(String(45), index=True, default=None)  # Support IPv6
    user_agent: Mapped[str | None] = mapped_column(String(512), default=None)
    
    viewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, index=True)

    image: Mapped[Image] = relationship("Image", back_populates="view_logs")
    viewer: Mapped[Optional["User"]] = relationship("User", foreign_keys=[user_id])
