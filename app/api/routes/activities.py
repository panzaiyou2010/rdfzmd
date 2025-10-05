from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from ...api.deps import get_current_user
from ...core.database import get_db
from ...schemas.event import (
    EventBase,
    EventCategoryBase,
    EventCreate,
    EventDetail,
    EventOrganizer,
    EventParticipantDetail,
    EventParticipantUser,
    EventRewardAwardPayload,
    EventRewardGradeConfig,
    EventRewardReturnPayload,
    EventRewardReturnPolicy,
    EventUpdate,
)
from ...schemas.response import ApiResponse, Pagination
from ...services.event_service import event_service

router = APIRouter(prefix="/events", tags=["events"])


def _serialize_organizer(user) -> EventOrganizer | None:
    if not user:
        return None
    return EventOrganizer(
        id=user.id,
        username=user.username,
        nickname=getattr(user, "nickname", None),
        avatar=getattr(user, "avatar", None),
    )


def _serialize_participant(participant) -> EventParticipantDetail:
    user = participant.user
    user_payload = None
    if user:
        user_payload = EventParticipantUser(
            id=user.id,
            username=user.username,
            nickname=getattr(user, "nickname", None),
            avatar=getattr(user, "avatar", None),
        )
    return EventParticipantDetail(
        id=participant.id,
        user_id=participant.user_id,
        joined_at=participant.joined_at,
        user=user_payload,
        planned_points=participant.planned_points or 0,
        reward_status=participant.reward_status,
        reward_grade=participant.reward_grade,
        awarded_points=participant.awarded_points,
        awarded_at=participant.awarded_at,
        returned_at=participant.returned_at,
        return_reason=participant.return_reason,
    )


def _serialize_event(event, participant_count: int | None = None) -> EventBase:
    count = participant_count if participant_count is not None else len(event.participants or [])
    reward_scheme_raw = event.reward_grade_scheme or []
    reward_scheme = [EventRewardGradeConfig.model_validate(item) for item in reward_scheme_raw]
    reward_policy = (
        EventRewardReturnPolicy.model_validate(event.reward_return_policy)
        if event.reward_return_policy
        else None
    )
    return EventBase(
        id=event.id,
        title=event.title,
        description=event.description,
        location=event.location,
        start_time=event.start_time,
        end_time=event.end_time,
        signup_deadline=event.signup_deadline,
        max_participants=event.max_participants,
        status=event.status,
        featured_image=event.featured_image,
        rules=event.rules,
        prizes=event.prizes,
        is_featured=event.is_featured,
        views=event.views,
        participant_count=count,
        category_id=event.category_id,
        owner_id=event.owner_id,
        organizer=_serialize_organizer(event.owner),
        created_at=event.created_at,
        updated_at=event.updated_at,
        enable_points_reward=bool(event.enable_points_reward),
        reward_base_points=event.reward_base_points or 0,
        reward_grade_scheme=reward_scheme,
        reward_return_policy=reward_policy,
        reward_frozen_points=event.reward_frozen_points or 0,
    )


def _serialize_event_detail(event) -> EventDetail:
    participants = [_serialize_participant(p) for p in (event.participants or [])]
    base = _serialize_event(event, participant_count=len(participants))
    return EventDetail(
        **base.model_dump(),
        participants=participants,
    )


async def _ensure_owner_or_admin(event, current_user) -> None:
    if current_user.id == event.owner_id:
        return
    if current_user.role in {"admin", "super_admin"}:
        return
    raise HTTPException(status_code=403, detail="Not enough permissions")


@router.get("/categories", response_model=ApiResponse[List[EventCategoryBase]])
async def list_event_categories(db: AsyncSession = Depends(get_db)):
    categories = await event_service.list_categories(db)
    payload = [EventCategoryBase.model_validate(cat) for cat in categories]
    return {"code": 0, "message": "OK", "data": payload}


@router.get("", response_model=ApiResponse[Dict[str, Any]])
async def list_events(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    status: str | None = Query(None),
    search: str | None = Query(None),
    category_id: str | None = Query(None, alias="categoryId"),
    owner_id: str | None = Query(None, alias="ownerId"),
    sort_field: str = Query("created_at", alias="sortField"),
    sort_order: str = Query("desc", alias="sortOrder"),
    db: AsyncSession = Depends(get_db),
):
    events, total = await event_service.list_events(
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

    items = [_serialize_event(event) for event in events]
    total_pages = (total + limit - 1) // limit if total else 0
    pagination = Pagination(page=page, limit=limit, total=total, total_pages=total_pages)

    return {
        "code": 0,
        "message": "OK",
        "data": {
            "items": items,
            "pagination": pagination,
        },
    }


@router.get("/{event_id}", response_model=ApiResponse[EventDetail])
async def get_event_detail(
    event_id: str,
    db: AsyncSession = Depends(get_db),
):
    event = await event_service.get_event(db, event_id)
    await event_service.increment_views(db, event)
    # refresh participants after increment
    event = await event_service.get_event(db, event_id)
    detail = _serialize_event_detail(event)
    return {"code": 0, "message": "OK", "data": detail}


@router.post("", response_model=ApiResponse[EventDetail], status_code=201)
async def create_event(
    payload: EventCreate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    event = await event_service.create_event(
        db,
        owner_id=current_user.id,
        title=payload.title,
        description=payload.description,
        location=payload.location,
        start_time=payload.start_time,
        end_time=payload.end_time,
        signup_deadline=payload.signup_deadline,
        max_participants=payload.max_participants,
        category_id=payload.category_id,
        featured_image=payload.featured_image,
        rules=payload.rules,
        prizes=payload.prizes,
        status_value=payload.status,
        is_featured=payload.is_featured,
        enable_points_reward=payload.enable_points_reward,
        reward_base_points=payload.reward_base_points,
        reward_grade_scheme=payload.reward_grade_scheme,
        reward_return_policy=(
            payload.reward_return_policy.model_dump(by_alias=False)
            if payload.reward_return_policy
            else None
        ),
    )
    # reload to include participants + relations
    event = await event_service.get_event(db, event.id)
    detail = _serialize_event_detail(event)
    return {"code": 0, "message": "Created", "data": detail}


@router.put("/{event_id}", response_model=ApiResponse[EventDetail])
async def update_event(
    event_id: str,
    payload: EventUpdate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    event = await event_service.get_event(db, event_id)
    await _ensure_owner_or_admin(event, current_user)

    updated = await event_service.update_event(
        db,
        event,
        title=payload.title,
        description=payload.description,
        location=payload.location,
        start_time=payload.start_time,
        end_time=payload.end_time,
        signup_deadline=payload.signup_deadline,
        max_participants=payload.max_participants,
        category_id=payload.category_id,
        featured_image=payload.featured_image,
        rules=payload.rules,
        prizes=payload.prizes,
        status_value=payload.status,
        is_featured=payload.is_featured,
        enable_points_reward=payload.enable_points_reward,
        reward_base_points=payload.reward_base_points,
        reward_grade_scheme=payload.reward_grade_scheme,
        reward_return_policy=(
            payload.reward_return_policy.model_dump(by_alias=False)
            if payload.reward_return_policy
            else None
        ),
    )
    # commit already done, reload for relations
    updated = await event_service.get_event(db, updated.id)
    detail = _serialize_event_detail(updated)
    return {"code": 0, "message": "OK", "data": detail}


@router.delete("/{event_id}", response_model=ApiResponse[None])
async def delete_event(
    event_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    event = await event_service.get_event(db, event_id)
    await _ensure_owner_or_admin(event, current_user)
    await event_service.delete_event(db, event)
    return {"code": 0, "message": "Deleted", "data": None}


@router.post("/{event_id}/join", response_model=ApiResponse[Dict[str, Any]])
async def join_event(
    event_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    event = await event_service.get_event(db, event_id)
    participant = await event_service.join_event(db, event, current_user.id)
    participants = await event_service.list_participants(db, event_id)
    return {
        "code": 0,
        "message": "OK",
        "data": {
            "participantId": participant.id,
            "participantCount": len(participants),
        },
    }


@router.post("/{event_id}/leave", response_model=ApiResponse[Dict[str, Any]])
async def leave_event(
    event_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    event = await event_service.get_event(db, event_id)
    await event_service.leave_event(db, event, current_user.id)
    participants = await event_service.list_participants(db, event_id)
    return {
        "code": 0,
        "message": "OK",
        "data": {
            "participantCount": len(participants),
        },
    }


@router.get("/{event_id}/participants", response_model=ApiResponse[List[EventParticipantDetail]])
async def list_event_participants(
    event_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    event = await event_service.get_event(db, event_id)
    await _ensure_owner_or_admin(event, current_user)
    participants = await event_service.list_participants(db, event_id)
    payload = [_serialize_participant(p) for p in participants]
    return {"code": 0, "message": "OK", "data": payload}


@router.post("/{event_id}/participants/{participant_id}/award", response_model=ApiResponse[EventParticipantDetail])
async def award_event_participant(
    event_id: str,
    participant_id: str,
    payload: EventRewardAwardPayload,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    event = await event_service.get_event(db, event_id)
    await _ensure_owner_or_admin(event, current_user)
    participant = await event_service.get_participant_by_id(
        db,
        event_id,
        participant_id,
        with_user=True,
    )
    participant = await event_service.award_reward(
        db,
        event=event,
        participant=participant,
        operator_id=current_user.id,
        grade_id=payload.grade_id,
        custom_amount=payload.custom_amount,
        description=payload.description,
    )
    participant = await event_service.get_participant_by_id(
        db,
        event_id,
        participant_id,
        with_user=True,
    )
    return {
        "code": 0,
        "message": "OK",
        "data": _serialize_participant(participant),
    }


@router.post("/{event_id}/participants/{participant_id}/return", response_model=ApiResponse[EventParticipantDetail])
async def return_event_reward(
    event_id: str,
    participant_id: str,
    payload: EventRewardReturnPayload,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    event = await event_service.get_event(db, event_id)
    await _ensure_owner_or_admin(event, current_user)
    participant = await event_service.get_participant_by_id(
        db,
        event_id,
        participant_id,
        with_user=True,
    )
    participant = await event_service.return_reward(
        db,
        event=event,
        participant=participant,
        operator_id=current_user.id,
        reason=payload.reason,
    )
    participant = await event_service.get_participant_by_id(
        db,
        event_id,
        participant_id,
        with_user=True,
    )
    return {
        "code": 0,
        "message": "OK",
        "data": _serialize_participant(participant),
    }
