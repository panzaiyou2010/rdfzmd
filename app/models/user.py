from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import String, Boolean, DateTime
from datetime import datetime
from .base import BaseModel, SoftDeleteMixin
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .points import PointsAccount
    from .image import Image, ImageComment
    from .content_like import ContentLike
    from .forum import ForumPost, ForumComment


DELETE_ORPHAN_CASCADE = "all, delete-orphan"

class User(BaseModel, SoftDeleteMixin):
    __tablename__ = "users"

    username: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    nickname: Mapped[str | None] = mapped_column(String(64))
    grade: Mapped[str | None] = mapped_column(String(32))
    class_name: Mapped[str | None] = mapped_column(String(32))
    minecraft_id: Mapped[str | None] = mapped_column(String(64))
    avatar: Mapped[str | None] = mapped_column(String(255))
    bio: Mapped[str | None] = mapped_column(String(255))
    student_id: Mapped[str | None] = mapped_column(String(64))

    role: Mapped[str] = mapped_column(String(16), default="member", index=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)  # 用户启用/禁用状态

    password_hash: Mapped[str] = mapped_column(String(255))

    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    points_account: Mapped["PointsAccount | None"] = relationship("PointsAccount", back_populates="user", uselist=False)
    images: Mapped[list["Image"]] = relationship(
        "Image",
        back_populates="uploader",
        cascade=DELETE_ORPHAN_CASCADE,
        foreign_keys="Image.uploader_id",
    )
    image_comments: Mapped[list["ImageComment"]] = relationship(
        "ImageComment",
        back_populates="author",
        cascade=DELETE_ORPHAN_CASCADE,
        foreign_keys="ImageComment.user_id",
    )
    content_likes: Mapped[list["ContentLike"]] = relationship(
        "ContentLike",
        back_populates="user",
        cascade=DELETE_ORPHAN_CASCADE,
        foreign_keys="ContentLike.user_id",
    )
    forum_posts: Mapped[list["ForumPost"]] = relationship(
        "ForumPost",
        back_populates="author",
        cascade=DELETE_ORPHAN_CASCADE,
        foreign_keys="ForumPost.author_id",
    )
    forum_comments: Mapped[list["ForumComment"]] = relationship(
        "ForumComment",
        back_populates="author",
        cascade=DELETE_ORPHAN_CASCADE,
        foreign_keys="ForumComment.author_id",
    )
