from __future__ import annotations

from datetime import datetime
from typing import Optional, List

from pydantic import Field

from .response import CamelModel


class EventCategoryBase(CamelModel):
    id: str
    name: str
    description: Optional[str] = None
    created_at: datetime | None = Field(None, alias="createdAt")
    updated_at: datetime | None = Field(None, alias="updatedAt")


class EventCategoryCreate(CamelModel):
    name: str
    description: Optional[str] = None


class EventOrganizer(CamelModel):
    id: str
    username: Optional[str] = None
    nickname: Optional[str] = None
    avatar: Optional[str] = None


class EventParticipantUser(CamelModel):
    id: str
    username: Optional[str] = None
    nickname: Optional[str] = None
    avatar: Optional[str] = None


class EventParticipantDetail(CamelModel):
    id: str
    user_id: str = Field(..., alias="userId")
    joined_at: datetime = Field(..., alias="joinedAt")
    user: Optional[EventParticipantUser] = None
    planned_points: int = Field(0, alias="plannedPoints")
    reward_status: Optional[str] = Field(None, alias="rewardStatus")
    reward_grade: Optional[str] = Field(None, alias="rewardGrade")
    awarded_points: Optional[int] = Field(None, alias="awardedPoints")
    awarded_at: Optional[datetime] = Field(None, alias="awardedAt")
    returned_at: Optional[datetime] = Field(None, alias="returnedAt")
    return_reason: Optional[str] = Field(None, alias="returnReason")


class EventRewardGradeConfig(CamelModel):
    id: str
    label: str
    ratio: float
    description: Optional[str] = None


class EventRewardReturnPolicy(CamelModel):
    enabled: bool = False
    auto_refreeze: bool = Field(True, alias="autoRefreeze")
    deadline_days: Optional[int] = Field(None, alias="deadlineDays")


class EventRewardAwardPayload(CamelModel):
    grade_id: Optional[str] = Field(None, alias="gradeId")
    custom_amount: Optional[int] = Field(None, alias="customAmount")
    description: Optional[str] = None


class EventRewardReturnPayload(CamelModel):
    reason: Optional[str] = None


class EventBase(CamelModel):
    id: str
    title: str
    description: Optional[str] = None
    location: Optional[str] = None
    start_time: datetime = Field(..., alias="startTime")
    end_time: datetime = Field(..., alias="endTime")
    signup_deadline: Optional[datetime] = Field(None, alias="signupDeadline")
    max_participants: Optional[int] = Field(None, alias="maxParticipants")
    status: str
    featured_image: Optional[str] = Field(None, alias="featuredImage")
    rules: Optional[str] = None
    prizes: Optional[str] = None
    is_featured: bool = Field(False, alias="isFeatured")
    views: int
    participant_count: int = Field(0, alias="participantCount")
    category_id: Optional[str] = Field(None, alias="categoryId")
    owner_id: str = Field(..., alias="ownerId")
    organizer: Optional[EventOrganizer] = None
    created_at: datetime | None = Field(None, alias="createdAt")
    updated_at: datetime | None = Field(None, alias="updatedAt")
    enable_points_reward: bool = Field(False, alias="enablePointsReward")
    reward_base_points: int = Field(0, alias="rewardBasePoints")
    reward_grade_scheme: List[EventRewardGradeConfig] = Field(default_factory=list, alias="rewardGradeScheme")
    reward_return_policy: Optional[EventRewardReturnPolicy] = Field(None, alias="rewardReturnPolicy")
    reward_frozen_points: int = Field(0, alias="rewardFrozenPoints")


class EventDetail(EventBase):
    participants: list[EventParticipantDetail] = Field(default_factory=list)


class EventCreate(CamelModel):
    title: str
    description: Optional[str] = None
    location: Optional[str] = None
    start_time: datetime = Field(..., alias="startTime")
    end_time: datetime = Field(..., alias="endTime")
    signup_deadline: Optional[datetime] = Field(None, alias="signupDeadline")
    max_participants: Optional[int] = Field(None, alias="maxParticipants")
    category_id: Optional[str] = Field(None, alias="categoryId")
    featured_image: Optional[str] = Field(None, alias="featuredImage")
    rules: Optional[str] = None
    prizes: Optional[str] = None
    status: Optional[str] = None
    is_featured: bool = Field(False, alias="isFeatured")
    enable_points_reward: bool = Field(False, alias="enablePointsReward")
    reward_base_points: Optional[int] = Field(0, alias="rewardBasePoints")
    reward_grade_scheme: Optional[List[EventRewardGradeConfig]] = Field(None, alias="rewardGradeScheme")
    reward_return_policy: Optional[EventRewardReturnPolicy] = Field(None, alias="rewardReturnPolicy")
    reward_frozen_points: Optional[int] = Field(None, alias="rewardFrozenPoints")


class EventUpdate(CamelModel):
    title: Optional[str] = None
    description: Optional[str] = None
    location: Optional[str] = None
    start_time: Optional[datetime] = Field(None, alias="startTime")
    end_time: Optional[datetime] = Field(None, alias="endTime")
    signup_deadline: Optional[datetime] = Field(None, alias="signupDeadline")
    max_participants: Optional[int] = Field(None, alias="maxParticipants")
    category_id: Optional[str] = Field(None, alias="categoryId")
    featured_image: Optional[str] = Field(None, alias="featuredImage")
    rules: Optional[str] = None
    prizes: Optional[str] = None
    status: Optional[str] = None
    is_featured: Optional[bool] = Field(None, alias="isFeatured")
    enable_points_reward: Optional[bool] = Field(None, alias="enablePointsReward")
    reward_base_points: Optional[int] = Field(None, alias="rewardBasePoints")
    reward_grade_scheme: Optional[List[EventRewardGradeConfig]] = Field(None, alias="rewardGradeScheme")
    reward_return_policy: Optional[EventRewardReturnPolicy] = Field(None, alias="rewardReturnPolicy")
