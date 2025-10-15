from __future__ import annotations

from typing import Iterable, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status, Request
from sqlalchemy.ext.asyncio import AsyncSession

from ...api.deps import get_current_admin, get_current_user, get_current_user_optional
from ...core.database import get_db
from ...models.image import Image
from ...models.user import User
from ...repositories.image_repository import image_repository
from ...schemas.image import (
    ImageApprovePayload,
    ImageCategoryOut,
    ImageCategoryCreate,
    ImageCommentAuthor,
    ImageCommentOut,
    ImageCommentCreate,
    ImageDetail,
    ImageFeaturedPayload,
    ImageLikePayload,
    ImageSummary,
    ImageTagOut,
    ImageUpdatePayload,
    ImageUploader,
)
from ...schemas.response import ApiResponse, Pagination
from ...services.image_service import image_service


router = APIRouter(prefix="/gallery", tags=["gallery"])


def _serialize_user(user: Optional[User]) -> Optional[ImageUploader]:
    if not user:
        return None
    return ImageUploader(
        id=user.id,
        username=user.username,
        nickname=getattr(user, "nickname", None),
        avatar=getattr(user, "avatar", None),
    )


def _serialize_comment_author(user: Optional[User]) -> ImageCommentAuthor:
    if not user:
        raise HTTPException(status_code=500, detail="Comment author missing")
    return ImageCommentAuthor(
        id=user.id,
        username=user.username,
        nickname=getattr(user, "nickname", None),
        avatar=getattr(user, "avatar", None),
    )


def _serialize_tag(tag) -> ImageTagOut:
    return ImageTagOut.model_validate(tag)


def _serialize_comment(comment) -> ImageCommentOut:
    return ImageCommentOut(
        id=comment.id,
        image_id=comment.image_id,
        parent_id=comment.parent_id,
        content=comment.content,
        like_count=comment.like_count,
        created_at=comment.created_at,
        author=_serialize_comment_author(comment.author),
    )


def _serialize_summary(image: Image) -> ImageSummary:
    uploader = _serialize_user(image.uploader)
    approved_by_rel = image.__dict__.get("approved_by")
    featured_by_rel = image.__dict__.get("featured_by")
    approved_by = _serialize_user(approved_by_rel) if approved_by_rel else None
    featured_by = _serialize_user(featured_by_rel) if featured_by_rel else None
    tags = [_serialize_tag(tag) for tag in (image.tags or [])]
    return ImageSummary(
        id=image.id,
        title=image.title,
        description=image.description,
        url=image.url,
        thumbnail_url=image.thumbnail_url,
        category_id=image.category_id,
        status=image.status.value if hasattr(image.status, "value") else str(image.status),
        is_featured=bool(image.is_featured),
        is_comments_enabled=bool(image.is_comments_enabled),
        uploader=uploader,
        tags=tags,
        like_count=image.like_count,
        comment_count=image.comment_count,
        views=image.views,
        created_at=image.created_at,
        updated_at=image.updated_at,
        approved_at=image.approved_at,
        approved_by=approved_by,
        featured_at=image.featured_at,
        featured_by=featured_by,
    )


def _serialize_detail(image: Image, comments: Optional[Iterable] = None) -> ImageDetail:
    summary = _serialize_summary(image)
    comment_objs = comments if comments is not None else getattr(image, "comments", []) or []
    comment_payload = [_serialize_comment(comment) for comment in comment_objs]
    return ImageDetail(
        **summary.model_dump(),
        storage_path=image.storage_path,
        mime_type=image.mime_type,
        file_size=image.file_size,
        width=image.width,
        height=image.height,
        review_notes=image.review_notes,
        comments=comment_payload,
    )


def _ensure_owner_or_admin(image: Image, current_user: User) -> None:
    if current_user.id == image.uploader_id:
        return
    if current_user.role in {"admin", "super_admin"}:
        return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions")


@router.get("/categories", response_model=ApiResponse[dict])
async def list_categories(db: AsyncSession = Depends(get_db)):
    categories = await image_service.list_categories(db)
    payload = [ImageCategoryOut.model_validate(cat) for cat in categories]
    return {"code": 0, "message": "OK", "data": {"categories": payload}}


@router.post("/categories", response_model=ApiResponse[ImageCategoryOut], status_code=status.HTTP_201_CREATED)
async def create_category(
    payload: ImageCategoryCreate,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(get_current_admin),
):
    category = await image_service.create_category(
        db,
        name=payload.name,
        description=payload.description,
        sort_order=payload.sort_order,
    )
    return {"code": 0, "message": "Created", "data": ImageCategoryOut.model_validate(category)}


@router.get("/tags", response_model=ApiResponse[dict])
async def list_tags(db: AsyncSession = Depends(get_db)):
    tags = await image_service.list_tags(db)
    payload = [ImageTagOut.model_validate(tag) for tag in tags]
    return {"code": 0, "message": "OK", "data": {"tags": payload}}


@router.get("", response_model=ApiResponse[dict])
async def list_images(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    status: Optional[str] = Query(None),
    category_id: Optional[str] = Query(None, alias="categoryId"),
    tag_ids: Optional[List[str]] = Query(None, alias="tagIds"),
    uploader_id: Optional[str] = Query(None, alias="uploaderId"),
    is_featured: Optional[bool] = Query(None, alias="isFeatured"),
    search: Optional[str] = Query(None),
    sort_field: str = Query("created_at", alias="sortField"),
    sort_order: str = Query("desc", alias="sortOrder"),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    images, total = await image_service.list_images(
        db,
        page=page,
        limit=limit,
        status_value=status,
        category_id=category_id,
        tag_ids=tag_ids,
        uploader_id=uploader_id,
        is_featured=is_featured,
        search=search,
        sort_field=sort_field,
        sort_order=sort_order,
        current_user=current_user,
    )
    items = [_serialize_summary(image) for image in images]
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


@router.get("/{image_id}", response_model=ApiResponse[ImageDetail])
async def get_image_detail(
    image_id: str, 
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    image = await image_service.get_image(db, image_id, current_user=current_user)
    image = await image_service.increment_views(db, image, request=request, user=current_user)
    comments = await image_service.list_comments(db, image_id)
    detail = _serialize_detail(image, comments)
    return {"code": 0, "message": "OK", "data": detail}


@router.post("", response_model=ApiResponse[ImageDetail], status_code=status.HTTP_201_CREATED)
async def upload_image(
    upload: UploadFile = File(..., alias="file"),
    title: str = Form(...),
    description: Optional[str] = Form(None),
    category_id: Optional[str] = Form(None, alias="categoryId"),
    tags: Optional[List[str]] = Form(None),
    is_comments_enabled: bool = Form(True, alias="isCommentsEnabled"),
    status_value: Optional[str] = Form(None, alias="status"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if status_value and current_user.role not in {"admin", "super_admin"}:
        raise HTTPException(status_code=403, detail="Only admins can set status")
    image = await image_service.create_image(
        db,
        uploader=current_user,
        upload=upload,
        title=title,
        description=description,
        category_id=category_id,
        tag_names=tags,
        is_comments_enabled=is_comments_enabled,
        status_value=status_value,
    )
    # 创建后立即获取，跳过权限检查
    image = await image_service.get_image(db, image.id, allow_all_status=True)
    detail = _serialize_detail(image)
    return {"code": 0, "message": "Created", "data": detail}


@router.put("/{image_id}", response_model=ApiResponse[ImageDetail])
async def update_image(
    image_id: str,
    payload: ImageUpdatePayload,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 编辑需要通过权限检查（所有者或管理员）
    image = await image_service.get_image(db, image_id, current_user=current_user, allow_all_status=True)
    _ensure_owner_or_admin(image, current_user)
    allow_status = current_user.role in {"admin", "super_admin"}
    updated = await image_service.update_image(
        db,
        image,
        title=payload.title,
        description=payload.description,
        category_id=payload.category_id,
        tag_names=payload.tags,
        is_comments_enabled=payload.is_comments_enabled,
        status_value=payload.status,
        allow_status_change=allow_status,
    )
    detail = _serialize_detail(updated)
    return {"code": 0, "message": "OK", "data": detail}


@router.delete("/{image_id}", response_model=ApiResponse[dict])
async def delete_image(
    image_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 删除需要通过权限检查（所有者或管理员）
    image = await image_service.get_image(db, image_id, current_user=current_user, allow_all_status=True)
    _ensure_owner_or_admin(image, current_user)
    await image_service.delete_image(db, image)
    return {"code": 0, "message": "Deleted", "data": {"id": image_id}}


@router.post("/{image_id}/approve", response_model=ApiResponse[ImageSummary])
async def approve_image(
    image_id: str,
    payload: ImageApprovePayload,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    # 管理员审核，跳过权限检查
    image = await image_service.get_image(db, image_id, allow_all_status=True)
    updated = await image_service.approve_image(
        db,
        image,
        approved=payload.approved,
        operator=current_user,
        reason=payload.reason,
    )
    summary = _serialize_summary(updated)
    return {"code": 0, "message": "OK", "data": summary}


@router.put("/{image_id}/featured", response_model=ApiResponse[ImageSummary])
async def set_featured(
    image_id: str,
    payload: ImageFeaturedPayload,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    # 管理员设置精选，跳过权限检查
    image = await image_service.get_image(db, image_id, allow_all_status=True)
    updated = await image_service.set_featured(db, image, featured=payload.featured, operator=current_user)
    summary = _serialize_summary(updated)
    return {"code": 0, "message": "OK", "data": summary}


@router.post("/{image_id}/like", response_model=ApiResponse[ImageLikePayload])
async def toggle_like(
    image_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 点赞需要是已审核通过的图片
    image = await image_service.get_image(db, image_id, current_user=current_user)
    liked, like_count = await image_service.toggle_like(db, image, current_user)
    return {
        "code": 0,
        "message": "OK",
        "data": ImageLikePayload(liked=liked, like_count=like_count),
    }


@router.get("/{image_id}/comments", response_model=ApiResponse[List[ImageCommentOut]])
async def list_comments(
    image_id: str, 
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    # 评论列表需要先验证图片访问权限
    await image_service.get_image(db, image_id, current_user=current_user)
    comments = await image_service.list_comments(db, image_id)
    payload = [_serialize_comment(comment) for comment in comments]
    return {"code": 0, "message": "OK", "data": payload}


@router.post("/{image_id}/comments", response_model=ApiResponse[ImageCommentOut], status_code=status.HTTP_201_CREATED)
async def add_comment(
    image_id: str,
    payload: ImageCommentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 只能对已审核通过的图片评论
    image = await image_service.get_image(db, image_id, current_user=current_user)
    comment = await image_service.add_comment(
        db,
        image,
        current_user,
        content=payload.content,
        parent_id=payload.parent_id,
    )
    return {"code": 0, "message": "Created", "data": _serialize_comment(comment)}


@router.delete("/{image_id}/comments/{comment_id}", response_model=ApiResponse[dict])
async def delete_comment(
    image_id: str,
    comment_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 删除评论前需要验证图片权限
    image = await image_service.get_image(db, image_id, current_user=current_user, allow_all_status=True)
    comment = await image_repository.get_comment(db, comment_id)
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")
    await image_service.delete_comment(db, image, comment, current_user)
    return {"code": 0, "message": "Deleted", "data": {"id": comment_id}}


# -------------------------------------------------------------
# 管理功能端点
# -------------------------------------------------------------

@router.get("/admin/stats", response_model=ApiResponse[dict])
async def get_gallery_stats(
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(get_current_admin),
):
    """获取图库统计信息（管理员专用）"""
    stats = await image_service.get_gallery_stats(db)
    return {"code": 0, "message": "OK", "data": stats}


@router.post("/admin/batch-approve", response_model=ApiResponse[dict])
async def batch_approve_images(
    image_ids: List[str],
    approved: bool,
    reason: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """批量审核图片（管理员专用）"""
    count = await image_service.batch_approve_images(
        db, 
        image_ids=image_ids, 
        approved=approved, 
        operator=current_user, 
        reason=reason
    )
    return {
        "code": 0, 
        "message": "OK", 
        "data": {"count": count, "approved": approved}
    }


@router.get("/{image_id}/review-history", response_model=ApiResponse[List[dict]])
async def get_image_review_history(
    image_id: str,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(get_current_admin),
):
    """获取图片审核历史（管理员专用）"""
    # 管理员查看审核历史，跳过权限检查
    await image_service.get_image(db, image_id, allow_all_status=True)
    history = await image_service.get_image_review_history(db, image_id)
    
    result = []
    for record in history:
        result.append({
            "id": record.id,
            "imageId": record.image_id,
            "reviewerId": record.reviewer_id,
            "reviewer": _serialize_user(record.reviewer) if hasattr(record, 'reviewer') else None,
            "previousStatus": record.previous_status.value if hasattr(record.previous_status, "value") else str(record.previous_status),
            "newStatus": record.new_status.value if hasattr(record.new_status, "value") else str(record.new_status),
            "reviewNotes": record.review_notes,
            "actionType": record.action_type,
            "createdAt": record.created_at,
        })
    
    return {"code": 0, "message": "OK", "data": result}


@router.get("/{image_id}/liked", response_model=ApiResponse[dict])
async def check_user_liked_image(
    image_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """检查当前用户是否已点赞图片"""
    # 只能查看已审核通过的图片点赞状态
    await image_service.get_image(db, image_id, current_user=current_user)
    liked = await image_service.check_user_liked_image(db, current_user.id, image_id)
    return {"code": 0, "message": "OK", "data": {"liked": liked}}