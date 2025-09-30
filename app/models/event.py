from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, Boolean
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

    owner: Mapped["User"] = relationship("User", backref="events")
    category: Mapped[EventCategory | None] = relationship("EventCategory", back_populates="events")
    participants: Mapped[list["EventParticipant"]] = relationship(
        "EventParticipant",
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

    event: Mapped[Event] = relationship("Event", back_populates="participants")
    user: Mapped["User"] = relationship("User")
