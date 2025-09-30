from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional, Sequence, Tuple

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError

from ..models.event import Event, EventCategory, EventParticipant
from ..repositories.event_repository import event_repository

ALLOWED_STATUSES = {"upcoming", "ongoing", "ended", "cancelled"}


def _ensure_timezone(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _derive_status(event: Event) -> str:
    explicit_status = (event.status or "").lower()
    if explicit_status in {"cancelled"}:
        return explicit_status

    now = datetime.now(timezone.utc)
    start = _ensure_timezone(event.start_time)
    end = _ensure_timezone(event.end_time)

    if end and end <= now:
        return "ended"
    if start and start <= now <= (end or start):
        return "ongoing"
    return "upcoming"


class EventService:
    async def list_categories(self, db: AsyncSession) -> Sequence[EventCategory]:
        return await event_repository.list_categories(db)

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
        events, total = await event_repository.list_events(
            db,
            page=page,
            limit=limit,
            status=status,
            search=search,
            category_id=category_id,
            owner_id=owner_id,
            sort_field=sort_field,
            sort_order=sort_order,
        )
        for event in events:
            event.status = _derive_status(event)
        return events, total

    async def get_event(self, db: AsyncSession, event_id: str) -> Event:
        event = await event_repository.get_event(db, event_id)
        if not event:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found")
        event.status = _derive_status(event)
        return event

    async def _validate_event_times(
        self,
        start_time: datetime,
        end_time: datetime,
        signup_deadline: datetime | None,
    ) -> None:
        if end_time <= start_time:
            raise HTTPException(status_code=400, detail="End time must be after start time")
        if signup_deadline and signup_deadline > start_time:
            raise HTTPException(status_code=400, detail="Signup deadline must be before start time")

    def _normalize_status(self, status_value: Optional[str], event: Event | None = None) -> str:
        if status_value:
            value = status_value.lower()
            if value not in ALLOWED_STATUSES:
                raise HTTPException(status_code=400, detail="Invalid status value")
            return value
        if event:
            return _derive_status(event)
        return "upcoming"

    async def create_event(
        self,
        db: AsyncSession,
        *,
        owner_id: str,
        title: str,
        description: Optional[str] = None,
        location: Optional[str] = None,
        start_time: datetime,
        end_time: datetime,
        signup_deadline: Optional[datetime] = None,
        max_participants: Optional[int] = None,
        category_id: Optional[str] = None,
        featured_image: Optional[str] = None,
        rules: Optional[str] = None,
        prizes: Optional[str] = None,
        status_value: Optional[str] = None,
        is_featured: bool = False,
    ) -> Event:
        await self._validate_event_times(start_time, end_time, signup_deadline)

        event = Event(
            owner_id=owner_id,
            category_id=category_id,
            title=title,
            description=description,
            location=location,
            start_time=_ensure_timezone(start_time),
            end_time=_ensure_timezone(end_time),
            signup_deadline=_ensure_timezone(signup_deadline),
            max_participants=max_participants,
            featured_image=featured_image,
            rules=rules,
            prizes=prizes,
            is_featured=is_featured,
        )

        event.status = self._normalize_status(status_value, event)

        created = await event_repository.create_event(db, event)
        created.status = _derive_status(created)
        return created

    async def update_event(
        self,
        db: AsyncSession,
        event: Event,
        *,
        title: Optional[str] = None,
        description: Optional[str] = None,
        location: Optional[str] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        signup_deadline: Optional[datetime] = None,
        max_participants: Optional[int] = None,
        category_id: Optional[str] = None,
        featured_image: Optional[str] = None,
        rules: Optional[str] = None,
        prizes: Optional[str] = None,
        status_value: Optional[str] = None,
        is_featured: Optional[bool] = None,
    ) -> Event:
        new_start = _ensure_timezone(start_time) if start_time else event.start_time
        new_end = _ensure_timezone(end_time) if end_time else event.end_time
        new_deadline = _ensure_timezone(signup_deadline) if signup_deadline else event.signup_deadline

        await self._validate_event_times(new_start, new_end, new_deadline)

        if title is not None:
            event.title = title
        if description is not None:
            event.description = description
        if location is not None:
            event.location = location
        event.start_time = new_start
        event.end_time = new_end
        event.signup_deadline = new_deadline
        if max_participants is not None:
            event.max_participants = max_participants
        if category_id is not None:
            event.category_id = category_id
        if featured_image is not None:
            event.featured_image = featured_image
        if rules is not None:
            event.rules = rules
        if prizes is not None:
            event.prizes = prizes
        if is_featured is not None:
            event.is_featured = is_featured

        event.status = self._normalize_status(status_value, event)

        updated = await event_repository.save_event(db, event)
        updated.status = _derive_status(updated)
        return updated

    async def delete_event(self, db: AsyncSession, event: Event) -> None:
        await event_repository.soft_delete_event(db, event)

    async def join_event(self, db: AsyncSession, event: Event, user_id: str) -> EventParticipant:
        if event.owner_id == user_id:
            raise HTTPException(status_code=400, detail="Owner already part of the event")

        status_now = _derive_status(event)
        if status_now in {"ended", "cancelled"}:
            raise HTTPException(status_code=400, detail="Event is not open for registration")

        deadline = _ensure_timezone(event.signup_deadline)
        if deadline and datetime.now(timezone.utc) > deadline:
            raise HTTPException(status_code=400, detail="Signup deadline has passed")

        existing = await event_repository.get_participant(db, event.id, user_id)
        if existing:
            raise HTTPException(status_code=400, detail="Already joined the event")

        if event.max_participants is not None:
            count = await event_repository.count_participants(db, event.id)
            if count >= event.max_participants:
                raise HTTPException(status_code=400, detail="Event is full")

        participant = EventParticipant(event_id=event.id, user_id=user_id)
        try:
            participant = await event_repository.add_participant(db, participant)
        except IntegrityError:
            raise HTTPException(status_code=400, detail="Already joined the event")

        return participant

    async def leave_event(self, db: AsyncSession, event: Event, user_id: str) -> None:
        participant = await event_repository.get_participant(db, event.id, user_id)
        if not participant:
            raise HTTPException(status_code=404, detail="Participant not found")
        await event_repository.remove_participant(db, participant)

    async def list_participants(self, db: AsyncSession, event_id: str) -> Sequence[EventParticipant]:
        return await event_repository.list_participants(db, event_id)

    async def increment_views(self, db: AsyncSession, event: Event) -> Event:
        event.views += 1
        return await event_repository.save_event(db, event)


event_service = EventService()