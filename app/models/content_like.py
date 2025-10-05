from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import Enum as SAEnum
from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import BaseModel

if TYPE_CHECKING:
    from .user import User


class ContentLikeType(str, Enum):
    POST = "post"
    IMAGE = "image"
    FORUM_POST = "forum_post"
    TOPIC = "topic"
    EVENT = "event"


class ContentLike(BaseModel):
    """多态点赞表，支持帖子、图片、活动等内容类型。"""

    __tablename__ = "content_likes"

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    content_type: Mapped[ContentLikeType] = mapped_column(
        SAEnum(ContentLikeType, name="content_like_type"),
        default=ContentLikeType.POST,
    )
    content_id: Mapped[str] = mapped_column(String(36), index=True)

    user: Mapped["User"] = relationship("User", back_populates="content_likes", foreign_keys=[user_id])

    __table_args__ = (
        UniqueConstraint("user_id", "content_type", "content_id", name="uq_content_likes_user_content"),
    )
