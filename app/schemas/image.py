from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import Field

from .response import CamelModel


class ImageCategoryOut(CamelModel):
    id: str
    name: str
    description: Optional[str] = None
    sort_order: Optional[int] = Field(None, alias="sortOrder")
    is_active: bool = Field(True, alias="isActive")


class ImageCategoryCreate(CamelModel):
    name: str
    description: Optional[str] = None
    sort_order: Optional[int] = Field(None, alias="sortOrder")


class ImageTagOut(CamelModel):
    id: str
    name: str
    description: Optional[str] = None
    slug: Optional[str] = None


class ImageUploader(CamelModel):
    id: str
    username: Optional[str] = None
    nickname: Optional[str] = None
    avatar: Optional[str] = None


class ImageStats(CamelModel):
    like_count: int = Field(0, alias="likeCount")
    comment_count: int = Field(0, alias="commentCount")
    views: int = 0


class ImageCommentAuthor(CamelModel):
    id: str
    username: Optional[str] = None
    nickname: Optional[str] = None
    avatar: Optional[str] = None


class ImageCommentOut(CamelModel):
    id: str
    image_id: str = Field(..., alias="imageId")
    parent_id: Optional[str] = Field(None, alias="parentId")
    content: str
    like_count: int = Field(0, alias="likeCount")
    created_at: datetime = Field(..., alias="createdAt")
    author: ImageCommentAuthor


class ImageCommentCreate(CamelModel):
    content: str
    parent_id: Optional[str] = Field(None, alias="parentId")


class ImageSummary(CamelModel):
    id: str
    title: str
    description: Optional[str] = None
    url: str
    thumbnail_url: Optional[str] = Field(None, alias="thumbnailUrl")
    category_id: Optional[str] = Field(None, alias="categoryId")
    status: str
    is_featured: bool = Field(False, alias="isFeatured")
    is_comments_enabled: bool = Field(True, alias="isCommentsEnabled")
    uploader: Optional[ImageUploader] = None
    tags: List[ImageTagOut] = Field(default_factory=list)
    like_count: int = Field(0, alias="likeCount")
    comment_count: int = Field(0, alias="commentCount")
    views: int = 0
    created_at: datetime = Field(..., alias="createdAt")
    updated_at: datetime = Field(..., alias="updatedAt")
    approved_at: Optional[datetime] = Field(None, alias="approvedAt")
    approved_by: Optional[ImageUploader] = Field(None, alias="approvedBy")
    featured_at: Optional[datetime] = Field(None, alias="featuredAt")
    featured_by: Optional[ImageUploader] = Field(None, alias="featuredBy")


class ImageDetail(ImageSummary):
    storage_path: Optional[str] = Field(None, alias="storagePath")
    mime_type: Optional[str] = Field(None, alias="mimeType")
    file_size: Optional[int] = Field(None, alias="fileSize")
    width: Optional[int] = None
    height: Optional[int] = None
    review_notes: Optional[str] = Field(None, alias="reviewNotes")
    comments: List[ImageCommentOut] = Field(default_factory=list)


class ImageListPayload(CamelModel):
    items: List[ImageSummary]
    pagination: dict


class ImageUpdatePayload(CamelModel):
    title: Optional[str] = None
    description: Optional[str] = None
    category_id: Optional[str] = Field(None, alias="categoryId")
    tags: Optional[List[str]] = None
    is_comments_enabled: Optional[bool] = Field(None, alias="isCommentsEnabled")
    status: Optional[str] = None


class ImageApprovePayload(CamelModel):
    approved: bool
    reason: Optional[str] = None


class ImageFeaturedPayload(CamelModel):
    featured: bool


class ImageLikePayload(CamelModel):
    liked: bool
    like_count: int = Field(..., alias="likeCount")
