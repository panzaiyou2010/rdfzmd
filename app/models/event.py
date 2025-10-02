from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, Boolean, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import BaseModel, SoftDeleteMixin

if TYPE_CHECKING:
    from .user import User


class EventCategory(BaseModel):
    """活动分类"""

    __tablename__ = "event_categories"

    name: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    description: Mapped[str | None] = mapped_column(String(255), default=None)

    events: Mapped[list["Event"]] = relationship("Event", back_populates="category")


class Event(BaseModel, SoftDeleteMixin):
    """活动"""

    __tablename__ = "events"

    owner_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    category_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("event_categories.id"), index=True)

    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text, default=None)
    location: Mapped[str | None] = mapped_column(String(255), default=None)

    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    signup_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)

    max_participants: Mapped[int | None] = mapped_column(Integer, default=None)
    status: Mapped[str] = mapped_column(String(32), default="upcoming")
    featured_image: Mapped[str | None] = mapped_column(String(255), default=None)
    rules: Mapped[str | None] = mapped_column(Text, default=None)
    prizes: Mapped[str | None] = mapped_column(Text, default=None)

    is_featured: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    views: Mapped[int] = mapped_column(Integer, default=0)
    enable_points_reward: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reward_base_points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reward_grade_scheme: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, default=list)
    reward_return_policy: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=None)
    reward_frozen_points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    owner: Mapped["User"] = relationship("User", backref="events")
    category: Mapped[EventCategory | None] = relationship("EventCategory", back_populates="events")
    participants: Mapped[list["EventParticipant"]] = relationship(
        "EventParticipant",
        back_populates="event",
        cascade="all, delete-orphan",
    )
    reward_transactions: Mapped[list["EventRewardTransaction"]] = relationship(
        "EventRewardTransaction",
        back_populates="event",
        cascade="all, delete-orphan",
    )


class EventParticipant(BaseModel):
    """活动参与者"""

    __tablename__ = "event_participants"

    __table_args__ = (
        UniqueConstraint("event_id", "user_id", name="uq_event_participant_event_user"),
    )

    event_id: Mapped[str] = mapped_column(String(36), ForeignKey("events.id"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    planned_points: Mapped[int] = mapped_column(Integer, default=0)
    reward_status: Mapped[str] = mapped_column(String(20), default="pending")
    reward_grade: Mapped[str | None] = mapped_column(String(50), default=None)
    awarded_points: Mapped[int | None] = mapped_column(Integer, default=None)
    awarded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    return_reason: Mapped[str | None] = mapped_column(Text, default=None)

    event: Mapped[Event] = relationship("Event", back_populates="participants")
    user: Mapped["User"] = relationship("User")
    reward_transactions: Mapped[list["EventRewardTransaction"]] = relationship(
        "EventRewardTransaction",
        back_populates="participant",
        cascade="all, delete-orphan",
    )


class EventRewardTransaction(BaseModel):
    """活动积分奖励交易记录"""

    __tablename__ = "event_reward_transactions"

    event_id: Mapped[str] = mapped_column(String(36), ForeignKey("events.id"), index=True)
    participant_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("event_participants.id"), index=True, nullable=True)
    operator_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), index=True, nullable=True)
    action: Mapped[str] = mapped_column(String(32))
    grade: Mapped[str | None] = mapped_column(String(50), default=None)
    amount: Mapped[int] = mapped_column(Integer, default=0)
    freeze_delta: Mapped[int] = mapped_column(Integer, default=0)
    description: Mapped[str | None] = mapped_column(Text, default=None)
    points_record_out_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("points_records.id"), nullable=True)
    points_record_in_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("points_records.id"), nullable=True)

    event: Mapped[Event] = relationship("Event", back_populates="reward_transactions")
    participant: Mapped[EventParticipant | None] = relationship("EventParticipant", back_populates="reward_transactions")
    operator: Mapped[Optional["User"]] = relationship("User")
