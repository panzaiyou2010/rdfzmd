from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import String, Integer, Text, ForeignKey
from typing import TYPE_CHECKING
from .base import BaseModel

if TYPE_CHECKING:
    from .user import User


class PointsAccount(BaseModel):
    """用户积分账户"""
    __tablename__ = "points_accounts"

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), unique=True, index=True)
    balance: Mapped[int] = mapped_column(Integer, default=0, comment="积分余额")
    frozen_balance: Mapped[int] = mapped_column(Integer, default=0, comment="冻结积分")
    
    # 关联用户
    user: Mapped["User"] = relationship("User", back_populates="points_account")
    # 关联积分记录
    records: Mapped[list["PointsRecord"]] = relationship("PointsRecord", back_populates="account", cascade="all, delete-orphan")


class PointsRecord(BaseModel):
    """积分变动记录"""
    __tablename__ = "points_records"

    account_id: Mapped[str] = mapped_column(String(36), ForeignKey("points_accounts.id"), index=True)
    amount: Mapped[int] = mapped_column(Integer, comment="积分变动数量，正数为获得，负数为消费")
    type: Mapped[str] = mapped_column(String(32), comment="积分类型：signin, task, purchase, reward等")
    description: Mapped[str] = mapped_column(Text, comment="积分变动描述")
    balance_after: Mapped[int] = mapped_column(Integer, comment="变动后余额")
    
    # 关联积分账户
    account: Mapped["PointsAccount"] = relationship("PointsAccount", back_populates="records")