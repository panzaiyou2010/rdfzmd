from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Optional, Sequence, Tuple, Any, List

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError

from ..models.event import (
    Event,
    EventCategory,
    EventParticipant,
    EventRewardTransaction,
)
from ..repositories.event_repository import event_repository
from ..services.points_service import points_service

REWARD_STATUS_PENDING = "pending"
REWARD_STATUS_AWARDED = "awarded"
REWARD_STATUS_RETURNED = "returned"

REWARD_ACTION_FREEZE = "freeze"
REWARD_ACTION_UNFREEZE = "unfreeze"
REWARD_ACTION_AWARD = "award"
REWARD_ACTION_RETURN = "return"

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
        enable_points_reward: bool = False,
        reward_base_points: int = 0,
        reward_grade_scheme: Optional[List[dict[str, Any]]] = None,
        reward_return_policy: Optional[dict[str, Any]] = None,
    ) -> Event:
        await self._validate_event_times(start_time, end_time, signup_deadline)

        normalized_scheme = self._normalize_reward_scheme(reward_grade_scheme)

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
        if enable_points_reward:
            self._validate_reward_base(reward_base_points)
            event.enable_points_reward = True
            event.reward_base_points = reward_base_points
            event.reward_grade_scheme = normalized_scheme
            event.reward_return_policy = reward_return_policy or {}

        try:
            await event_repository.create_event(db, event, commit=False)

            if event.enable_points_reward:
                await self._ensure_reward_budget(
                    db,
                    event,
                    operator_id=owner_id,
                    target_freeze=self._calculate_required_freeze(event),
                )

            await db.commit()
        except Exception:
            await db.rollback()
            raise

        await db.refresh(event)
        event.status = _derive_status(event)
        return event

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
        enable_points_reward: Optional[bool] = None,
        reward_base_points: Optional[int] = None,
        reward_grade_scheme: Optional[List[dict[str, Any]]] = None,
        reward_return_policy: Optional[dict[str, Any]] = None,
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

        # 奖励配置
        if enable_points_reward is not None:
            event.enable_points_reward = enable_points_reward

        if reward_base_points is not None:
            self._validate_reward_base(reward_base_points)
            event.reward_base_points = reward_base_points

        if reward_grade_scheme is not None:
            normalized_scheme = self._normalize_reward_scheme(reward_grade_scheme)
            event.reward_grade_scheme = normalized_scheme

        if reward_return_policy is not None:
            event.reward_return_policy = reward_return_policy

        event.status = self._normalize_status(status_value, event)

        try:
            await event_repository.save_event(db, event, commit=False)
            target = self._calculate_required_freeze(event) if event.enable_points_reward else 0
            if event.reward_frozen_points or target > 0:
                await self._ensure_reward_budget(
                    db,
                    event,
                    operator_id=event.owner_id,
                    target_freeze=target,
                )
            await db.commit()
        except Exception:
            await db.rollback()
            raise

        await db.refresh(event)
        event.status = _derive_status(event)
        return event

    async def delete_event(self, db: AsyncSession, event: Event) -> None:
        try:
            if event.enable_points_reward and event.reward_frozen_points > 0:
                await self._ensure_reward_budget(
                    db,
                    event,
                    operator_id=event.owner_id,
                    target_freeze=0,
                )
            await event_repository.soft_delete_event(db, event, commit=False)
            await db.commit()
        except Exception:
            await db.rollback()
            raise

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

        try:
            participant = EventParticipant(event_id=event.id, user_id=user_id)
            if event.enable_points_reward:
                participant.planned_points = event.reward_base_points
            try:
                participant = await event_repository.add_participant(db, participant, commit=False)
            except IntegrityError:
                await db.rollback()
                raise HTTPException(status_code=400, detail="Already joined the event")

            if event.enable_points_reward and event.max_participants is None:
                await self._ensure_reward_budget(
                    db,
                    event,
                    operator_id=event.owner_id,
                    target_freeze=self._calculate_required_freeze(event),
                )

            await db.commit()
        except HTTPException as exc:
            await db.rollback()
            raise exc
        except Exception:
            await db.rollback()
            raise

        return participant

    async def leave_event(self, db: AsyncSession, event: Event, user_id: str) -> None:
        participant = await event_repository.get_participant(db, event.id, user_id)
        if not participant:
            raise HTTPException(status_code=404, detail="Participant not found")
        await event_repository.remove_participant(db, participant)

    async def list_participants(self, db: AsyncSession, event_id: str) -> Sequence[EventParticipant]:
        return await event_repository.list_participants(db, event_id)

    async def get_participant_by_id(
        self,
        db: AsyncSession,
        event_id: str,
        participant_id: str,
        *,
        with_user: bool = False,
    ) -> EventParticipant:
        participant = await event_repository.get_participant_by_id(
            db,
            event_id,
            participant_id,
            with_user=with_user,
        )
        if not participant:
            raise HTTPException(status_code=404, detail="Participant not found")
        return participant

    async def increment_views(self, db: AsyncSession, event: Event) -> Event:
        event.views += 1
        return await event_repository.save_event(db, event)

    def _validate_reward_base(self, value: int) -> None:
        if value < 0:
            raise HTTPException(status_code=400, detail="Reward base points must be non-negative")

    def _normalize_reward_scheme(self, scheme: Optional[List[Any]]) -> List[dict[str, Any]]:
        if not scheme:
            return []
        normalized: List[dict[str, Any]] = []
        seen_ids: set[str] = set()
        for entry in scheme:
            if isinstance(entry, dict):
                data = entry
            else:
                data = entry.model_dump(by_alias=False)  # type: ignore[attr-defined]
            grade_id = str(data.get("id") or "").strip()
            if not grade_id:
                raise HTTPException(status_code=400, detail="Reward grade id is required")
            if grade_id in seen_ids:
                raise HTTPException(status_code=400, detail=f"Duplicate reward grade id '{grade_id}'")
            ratio_raw = data.get("ratio")
            try:
                ratio = float(ratio_raw)
            except (TypeError, ValueError):
                raise HTTPException(status_code=400, detail="Reward grade ratio must be numeric")
            if ratio < 0:
                raise HTTPException(status_code=400, detail="Reward grade ratio must be non-negative")
            normalized.append(
                {
                    "id": grade_id,
                    "label": str(data.get("label") or grade_id),
                    "ratio": ratio,
                    "description": data.get("description"),
                }
            )
            seen_ids.add(grade_id)
        return normalized

    def _calculate_required_freeze(self, event: Event, participant_count: Optional[int] = None) -> int:
        if not event.enable_points_reward:
            return 0
        base = max(event.reward_base_points or 0, 0)
        if participant_count is None:
            if event.max_participants is not None:
                participant_count = max(event.max_participants, 0)
            else:
                participant_count = len(event.participants or [])
        return base * max(participant_count, 0)

    async def _ensure_reward_budget(
        self,
        db: AsyncSession,
        event: Event,
        *,
        operator_id: str,
        target_freeze: Optional[int] = None,
    ) -> None:
        if target_freeze is None:
            if not event.enable_points_reward:
                return
            target_freeze = self._calculate_required_freeze(event)
        else:
            target_freeze = max(target_freeze, 0)

        current = event.reward_frozen_points or 0
        delta = target_freeze - current
        if delta == 0:
            return

        if delta > 0:
            record = await points_service.freeze_points(
                db,
                event.owner_id,
                delta,
                type="event_reward_freeze",
                description=f"活动 {event.title} 冻结奖励预算 {delta}",
                commit=False,
            )
            if not record:
                raise HTTPException(status_code=400, detail="Insufficient points to freeze reward budget")
            event.reward_frozen_points = current + delta
            transaction = EventRewardTransaction(
                event_id=event.id,
                participant_id=None,
                operator_id=operator_id,
                action=REWARD_ACTION_FREEZE,
                grade=None,
                amount=0,
                freeze_delta=delta,
                description=f"冻结奖励预算 {delta}",
            )
            await event_repository.create_reward_transaction(db, transaction, commit=False)
        else:
            release_amount = min(-delta, current)
            if release_amount <= 0:
                return
            record = await points_service.unfreeze_points(
                db,
                event.owner_id,
                release_amount,
                type="event_reward_unfreeze",
                description=f"活动 {event.title} 释放奖励预算 {release_amount}",
                commit=False,
            )
            if not record:
                return
            event.reward_frozen_points = current - release_amount
            transaction = EventRewardTransaction(
                event_id=event.id,
                participant_id=None,
                operator_id=operator_id,
                action=REWARD_ACTION_UNFREEZE,
                grade=None,
                amount=0,
                freeze_delta=-release_amount,
                description=f"释放奖励预算 {release_amount}",
            )
            await event_repository.create_reward_transaction(db, transaction, commit=False)

    def _find_grade(self, event: Event, grade_id: Optional[str]) -> Optional[dict[str, Any]]:
        if not grade_id:
            return None
        scheme = event.reward_grade_scheme or []
        for grade in scheme:
            if str(grade.get("id")) == str(grade_id):
                return grade
        return None

    async def award_reward(
        self,
        db: AsyncSession,
        *,
        event: Event,
        participant: EventParticipant,
        operator_id: str,
        grade_id: Optional[str] = None,
        custom_amount: Optional[int] = None,
        description: Optional[str] = None,
    ) -> EventParticipant:
        if not event.enable_points_reward:
            raise HTTPException(status_code=400, detail="Reward is not enabled for this event")
        if participant.reward_status == REWARD_STATUS_AWARDED:
            raise HTTPException(status_code=400, detail="Reward already granted")

        grade = self._find_grade(event, grade_id)
        if grade_id and not grade:
            raise HTTPException(status_code=404, detail="Reward grade not found")

        if custom_amount is not None:
            if custom_amount <= 0:
                raise HTTPException(status_code=400, detail="Custom reward must be positive")
            amount = custom_amount
        else:
            ratio_value = float(grade.get("ratio", 1.0)) if grade else 1.0
            base_points_value = float(event.reward_base_points or 0)
            raw_amount = base_points_value * ratio_value
            amount = int(math.floor(raw_amount + 0.5))

            if raw_amount > 0 and amount < 1:
                amount = 1

            if amount <= 0:
                raise HTTPException(status_code=400, detail="Calculated reward must be positive")

        try:
            transfer = await points_service.transfer_between_users(
                db,
                event.owner_id,
                participant.user_id,
                amount,
                type_out="event_reward_out",
                type_in="event_reward_in",
                description_out=description or f"活动 {event.title} 奖励发放",
                description_in=description or f"活动 {event.title} 奖励获得",
                unfreeze_amount=amount,
                commit=False,
            )
            if not transfer:
                raise HTTPException(status_code=400, detail="Insufficient balance to award points")

            record_out, record_in = transfer
            participant.reward_status = REWARD_STATUS_AWARDED
            participant.reward_grade = grade.get("id") if grade else grade_id
            participant.awarded_points = amount
            participant.awarded_at = datetime.now(timezone.utc)
            participant.returned_at = None
            participant.return_reason = None

            event.reward_frozen_points = max(event.reward_frozen_points - amount, 0)

            transaction = EventRewardTransaction(
                event_id=event.id,
                participant_id=participant.id,
                operator_id=operator_id,
                action=REWARD_ACTION_AWARD,
                grade=participant.reward_grade,
                amount=amount,
                freeze_delta=-min(amount, event.reward_frozen_points + amount),
                description=description or "活动奖励发放",
                points_record_out_id=record_out.id,
                points_record_in_id=record_in.id,
            )
            await event_repository.create_reward_transaction(db, transaction, commit=False)

            await db.commit()
        except HTTPException as exc:
            await db.rollback()
            raise exc
        except Exception:
            await db.rollback()
            raise

        return participant

    async def return_reward(
        self,
        db: AsyncSession,
        *,
        event: Event,
        participant: EventParticipant,
        operator_id: str,
        reason: Optional[str] = None,
    ) -> EventParticipant:
        if participant.reward_status != REWARD_STATUS_AWARDED or not participant.awarded_points:
            raise HTTPException(status_code=400, detail="Reward is not in awarded state")

        amount = participant.awarded_points

        try:
            transfer = await points_service.transfer_between_users(
                db,
                participant.user_id,
                event.owner_id,
                amount,
                type_out="event_reward_return_out",
                type_in="event_reward_return_in",
                description_out=reason or f"活动 {event.title} 奖励退回",
                description_in=reason or f"活动 {event.title} 奖励退回",
                unfreeze_amount=0,
                commit=False,
            )
            if not transfer:
                raise HTTPException(status_code=400, detail="Participant has insufficient points to return")

            record_out, record_in = transfer

            participant.reward_status = REWARD_STATUS_RETURNED
            participant.reward_grade = None
            participant.returned_at = datetime.now(timezone.utc)
            participant.return_reason = reason
            participant.awarded_points = None
            participant.awarded_at = None

            auto_refreeze = bool((event.reward_return_policy or {}).get("autoRefreeze", True))
            if auto_refreeze:
                freeze_record = await points_service.freeze_points(
                    db,
                    event.owner_id,
                    amount,
                    type="event_reward_freeze",
                    description=f"活动 {event.title} 奖励退回后重新冻结 {amount}",
                    commit=False,
                )
                if freeze_record:
                    event.reward_frozen_points += amount
                    await event_repository.create_reward_transaction(
                        db,
                        EventRewardTransaction(
                            event_id=event.id,
                            participant_id=participant.id,
                            operator_id=operator_id,
                            action=REWARD_ACTION_FREEZE,
                            grade=None,
                            amount=0,
                            freeze_delta=amount,
                            description="奖励退回自动冻结预算",
                        ),
                        commit=False,
                    )

            transaction = EventRewardTransaction(
                event_id=event.id,
                participant_id=participant.id,
                operator_id=operator_id,
                action=REWARD_ACTION_RETURN,
                grade=None,
                amount=amount,
                freeze_delta=0,
                description=reason or "活动奖励退回",
                points_record_out_id=record_out.id,
                points_record_in_id=record_in.id,
            )
            await event_repository.create_reward_transaction(db, transaction, commit=False)

            await db.commit()
        except HTTPException as exc:
            await db.rollback()
            raise exc
        except Exception:
            await db.rollback()
            raise

        return participant


event_service = EventService()