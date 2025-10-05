from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import Field

from .response import CamelModel


class ForumPostAuthor(CamelModel):
    id: str
    username: Optional[str] = None
    nickname: Optional[str] = None
    avatar: Optional[str] = None


class ForumCommentAuthor(CamelModel):
    id: str
    username: Optional[str] = None
    nickname: Optional[str] = None
    avatar: Optional[str] = None


class ForumCommentOut(CamelModel):
    id: str
    post_id: str = Field(..., alias="postId")
    parent_id: Optional[str] = Field(None, alias="parentId")
    content: str
    like_count: int = Field(0, alias="likeCount")
    created_at: datetime = Field(..., alias="createdAt")
    author: ForumCommentAuthor


class ForumCommentCreate(CamelModel):
    content: str
    parent_id: Optional[str] = Field(None, alias="parentId")


class ForumPostImageOut(CamelModel):
    id: str
    url: str
    thumbnail_url: Optional[str] = Field(None, alias="thumbnailUrl")
    title: Optional[str] = None
    status: Optional[str] = None


class ForumPostSummary(CamelModel):
    id: str
    title: str
    content: str
    topic: str
    views: int = 0
    like_count: int = Field(0, alias="likeCount")
    comment_count: int = Field(0, alias="commentCount")
    points_received: int = Field(0, alias="pointsReceived")
    is_pinned: bool = Field(False, alias="isPinned")
    is_locked: bool = Field(False, alias="isLocked")
    created_at: datetime = Field(..., alias="createdAt")
    updated_at: datetime = Field(..., alias="updatedAt")
    last_reply_at: Optional[datetime] = Field(None, alias="lastReplyAt")
    author: Optional[ForumPostAuthor] = None
    last_reply_by: Optional[ForumPostAuthor] = Field(None, alias="lastReplyBy")
    images: List[ForumPostImageOut] = Field(default_factory=list)


class ForumPostDetail(ForumPostSummary):
    comments: List[ForumCommentOut] = Field(default_factory=list)


class ForumPostCreate(CamelModel):
    title: str
    content: str
    topic: str
    image_ids: Optional[List[str]] = Field(None, alias="imageIds")


class ForumPostUpdate(CamelModel):
    title: Optional[str] = None
    content: Optional[str] = None
    topic: Optional[str] = None
    is_pinned: Optional[bool] = Field(None, alias="isPinned")
    is_locked: Optional[bool] = Field(None, alias="isLocked")
    image_ids: Optional[List[str]] = Field(None, alias="imageIds")


class ForumLikePayload(CamelModel):
    liked: bool
    like_count: int = Field(..., alias="likeCount")


class ForumAwardPointsPayload(CamelModel):
    points: int