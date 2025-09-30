from __future__ import annotations

from datetime import datetime
from typing import Optional, Sequence, Tuple

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..models.event import Event, EventCategory, EventParticipant


class EventRepository:
    async def list_categories(self, db: AsyncSession) -> Sequence[EventCategory]:
        stmt = select(EventCategory).order_by(EventCategory.name.asc())
        result = await db.execute(stmt)
        return result.scalars().all()

    async def get_category(self, db: AsyncSession, category_id: str) -> Optional[EventCategory]:
        result = await db.execute(
            select(EventCategory).where(EventCategory.id == category_id)
        )
        return result.scalar_one_or_none()

    async def create_category(self, db: AsyncSession, category: EventCategory) -> EventCategory:
        db.add(category)
        await db.commit()
        await db.refresh(category)
        return category

    async def list_events(
        self,
        db: AsyncSession,
        *,
        page: int,
        limit: int,
        status: Optional[str] = None,
        search: Optional[str] = None,
        category_id: Optional[str] = None,
        owner_id: Optional[str] = None,
        sort_field: str = "start_time",
        sort_order: str = "asc",
    ) -> Tuple[Sequence[Event], int]:
        filters = [Event.deleted_at.is_(None)]

        if status and status.lower() != "all":
            filters.append(Event.status == status)

        if search:
            keyword = f"%{search.strip()}%"
            filters.append(
                or_(
                    Event.title.ilike(keyword),
                    Event.description.ilike(keyword),
                    Event.location.ilike(keyword),
                )
            )

        if category_id:
            filters.append(Event.category_id == category_id)

        if owner_id:
            filters.append(Event.owner_id == owner_id)

        sort_map = {
            "start_time": Event.start_time,
            "end_time": Event.end_time,
            "created_at": Event.created_at,
            "updated_at": Event.updated_at,
            "views": Event.views,
            "title": Event.title,
        }

        sort_column = sort_map.get(sort_field.lower(), Event.start_time)
        stmt = (
            select(Event)
            .options(
                selectinload(Event.category),
                selectinload(Event.owner),
                selectinload(Event.participants),
            )
            .where(*filters)
        )

        if sort_order.lower() == "desc":
            stmt = stmt.order_by(sort_column.desc())
        else:
            stmt = stmt.order_by(sort_column.asc())

        stmt = stmt.offset((page - 1) * limit).limit(limit)
        result = await db.execute(stmt)
        items = result.scalars().all()

        count_stmt = select(func.count()).select_from(Event).where(*filters)
        total = (await db.execute(count_stmt)).scalar_one()

        return items, total

    async def get_event(self, db: AsyncSession, event_id: str) -> Optional[Event]:
        stmt = (
            select(Event)
            .options(
                selectinload(Event.category),
                selectinload(Event.owner),
                selectinload(Event.participants).selectinload(EventParticipant.user),
            )
            .where(Event.id == event_id, Event.deleted_at.is_(None))
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def create_event(self, db: AsyncSession, event: Event) -> Event:
        db.add(event)
        await db.commit()
        await db.refresh(event)
        return event

    async def save_event(self, db: AsyncSession, event: Event) -> Event:
        db.add(event)
        await db.commit()
        await db.refresh(event)
        return event

    async def soft_delete_event(self, db: AsyncSession, event: Event) -> None:
        event.deleted_at = datetime.utcnow()
        db.add(event)
        await db.commit()

    async def add_participant(self, db: AsyncSession, participant: EventParticipant) -> EventParticipant:
        db.add(participant)
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            raise
        await db.refresh(participant)
        return participant

    async def remove_participant(self, db: AsyncSession, participant: EventParticipant) -> None:
        await db.delete(participant)
        await db.commit()

    async def get_participant(self, db: AsyncSession, event_id: str, user_id: str) -> Optional[EventParticipant]:
        result = await db.execute(
            select(EventParticipant).where(
                EventParticipant.event_id == event_id,
                EventParticipant.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_participants(self, db: AsyncSession, event_id: str) -> Sequence[EventParticipant]:
        result = await db.execute(
            select(EventParticipant)
            .options(selectinload(EventParticipant.user))
            .where(EventParticipant.event_id == event_id)
            .order_by(EventParticipant.joined_at.asc())
        )
        return result.scalars().all()

    async def count_participants(self, db: AsyncSession, event_id: str) -> int:
        stmt = (
            select(func.count())
            .select_from(EventParticipant)
            .where(EventParticipant.event_id == event_id)
        )
        return (await db.execute(stmt)).scalar_one()


event_repository = EventRepository()