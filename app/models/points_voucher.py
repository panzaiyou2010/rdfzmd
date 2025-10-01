from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import BaseModel, SoftDeleteMixin

if TYPE_CHECKING:  # pragma: no cover - type checking only
    from .user import User


class PointsVoucherStatus(str, Enum):
    """积分券状态"""

    ACTIVE = "active"
    DISABLED = "disabled"
    REDEEMED = "redeemed"


class PointsVoucher(BaseModel, SoftDeleteMixin):
    """积分券，用于用户兑换积分"""

    __tablename__ = "points_vouchers"

    code: Mapped[str] = mapped_column(String(64), unique=True, index=True, comment="积分券兑换码")
    value: Mapped[int] = mapped_column(Integer, nullable=False, comment="积分面值")
    status: Mapped[str] = mapped_column(
        String(16),
        default=PointsVoucherStatus.ACTIVE.value,
        index=True,
        comment="券状态：active, disabled, redeemed",
    )
    batch_id: Mapped[str | None] = mapped_column(String(36), default=None, index=True, comment="批次ID")
    qr_code_image: Mapped[str | None] = mapped_column(Text, default=None, comment="二维码Base64数据")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, comment="过期时间")

    created_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), nullable=True, comment="创建管理员")
    redeemed_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), nullable=True, comment="兑换用户")
    redeemed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, comment="兑换时间")

    creator: Mapped[User | None] = relationship("User", foreign_keys=[created_by])
    redeemed_user: Mapped[User | None] = relationship("User", foreign_keys=[redeemed_by])
