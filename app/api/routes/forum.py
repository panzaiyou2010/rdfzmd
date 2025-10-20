from __future__ import annotations

import json
from json import JSONDecodeError
from typing import List, Optional, Sequence

from fastapi import APIRouter, Depends, HTTPException, Query, Request, UploadFile, status
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from ...api.deps import get_current_admin, get_current_user, get_current_user_optional
from ...core.database import get_db
from ...models.forum import ForumPost, ForumComment
from ...models.user import User
from ...repositories.forum_repository import forum_repository
from ...schemas.forum import (
    ForumAwardPointsPayload,
    ForumCommentAuthor,
    ForumCommentCreate,
    ForumCommentOut,
    ForumLikePayload,
    ForumPostAuthor,
    ForumPostCreate,
    ForumPostDetail,
    ForumPostImageOut,
    ForumPostSummary,
    ForumPostUpdate,
)
from ...schemas.response import ApiResponse, Pagination
from ...services.forum_service import forum_service


router = APIRouter(prefix="/forum", tags=["forum"])


def _serialize_user(user: Optional[User]) -> Optional[ForumPostAuthor]:
    if not user:
        return None
    return ForumPostAuthor(
        id=user.id,
        username=user.username,
        nickname=getattr(user, "nickname", None),
        avatar=getattr(user, "avatar", None),
    )


def _serialize_comment_author(user: Optional[User]) -> ForumCommentAuthor:
    if not user:
        raise HTTPException(status_code=500, detail="Comment author missing")
    return ForumCommentAuthor(
        id=user.id,
        username=user.username,
        nickname=getattr(user, "nickname", None),
        avatar=getattr(user, "avatar", None),
    )


def _serialize_comment(comment) -> ForumCommentOut:
    return ForumCommentOut(
        id=comment.id,
        post_id=comment.post_id,
        parent_id=comment.parent_id,
        content=comment.content,
        like_count=comment.like_count,
        created_at=comment.created_at,
        author=_serialize_comment_author(comment.author),
    )


def _serialize_post_images(post: ForumPost, current_user: Optional[User] = None) -> List[ForumPostImageOut]:
    images: List[ForumPostImageOut] = []
    for link in getattr(post, "image_links", []) or []:
        image = getattr(link, "image", None)
        if not image:
            continue

        # 权限检查：管理员、帖子作者、图片作者可以看到所有状态的图片，其他用户只能看到已审核的图片
        image_status = getattr(image, "status", None)
        is_admin = current_user and current_user.role in {"admin", "super_admin"}
        is_post_author = current_user and current_user.id == post.author_id
        is_image_owner = current_user and current_user.id == image.uploader_id

        if not is_admin and not is_post_author and not is_image_owner and image_status and str(image_status) != "approved":
            continue

        # 保证 status 字段为字符串，前端只认 'approved' 等字符串
        status_str = None
        if image_status is not None:
            if hasattr(image_status, "value"):
                status_str = str(image_status.value)
            else:
                status_str = str(image_status)

        images.append(
            ForumPostImageOut(
                id=image.id,
                url=image.url,
                thumbnail_url=image.thumbnail_url,
                title=image.title,
                status=status_str,
            )
        )
    return images


def _serialize_summary(post: ForumPost, current_user: Optional[User] = None) -> ForumPostSummary:
    author = _serialize_user(post.author)
    last_reply_by = _serialize_user(post.last_reply_by)
    return ForumPostSummary(
        id=post.id,
        title=post.title,
        content=post.content,
        topic=post.topic.value,
        views=post.views,
        like_count=post.like_count,
        comment_count=post.comment_count,
        points_received=post.points_received,
        is_pinned=post.is_pinned,
        is_locked=post.is_locked,
        created_at=post.created_at,
        updated_at=post.updated_at,
        last_reply_at=post.last_reply_at,
        author=author,
        last_reply_by=last_reply_by,
        images=_serialize_post_images(post, current_user),
    )


def _serialize_detail(post: ForumPost, comments: Optional[List] = None, current_user: Optional[User] = None) -> ForumPostDetail:
    summary = _serialize_summary(post, current_user)
    comment_objs = comments if comments is not None else getattr(post, "comments", []) or []
    comment_payload = [_serialize_comment(comment) for comment in comment_objs]
    return ForumPostDetail(
        **summary.model_dump(),
        comments=comment_payload,
    )


def _ensure_owner_or_admin(post: ForumPost, current_user: User) -> None:
    if current_user.id == post.author_id:
        return
    if current_user.role in {"admin", "super_admin"}:
        return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions")


def _normalize_image_ids(raw: Sequence[str] | str | None) -> Optional[List[str]]:
    candidates = _ensure_sequence(raw)
    normalized: List[str] = []
    for item in candidates:
        normalized.extend(_extract_image_ids_from_text(item))
    return normalized or None


def _ensure_sequence(raw: Sequence[str] | str | None) -> List[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        return [raw]
    return [str(value) for value in raw if value is not None]


def _extract_image_ids_from_text(text: str) -> List[str]:
    stripped = text.strip()
    if not stripped:
        return []
    json_values = _try_parse_json_list(stripped)
    if json_values is not None:
        return json_values
    return _split_and_clean(stripped)


def _try_parse_json_list(text: str) -> Optional[List[str]]:
    if not (text.startswith("[") and text.endswith("]")):
        return None
    try:
        decoded = json.loads(text)
    except JSONDecodeError:
        return None
    if not isinstance(decoded, Sequence):
        return None
    cleaned: List[str] = []
    for value in decoded:
        value_str = str(value).strip().strip("'").strip('"')
        if value_str:
            cleaned.append(value_str)
    return cleaned or None


def _split_and_clean(text: str) -> List[str]:
    cleaned: List[str] = []
    for part in text.split(","):
        value_str = part.strip().strip("'").strip('"')
        if value_str:
            cleaned.append(value_str)
    return cleaned


def _extract_image_ids_from_form(form) -> Optional[List[str]]:
    keys = ("imageIds", "image_ids", "imageIds[]", "image_ids[]")
    collected: List[str] = []
    for key in keys:
        if hasattr(form, "getlist"):
            values = form.getlist(key)
            if values:
                collected.extend(values)
        value = form.get(key)
        if value:
            collected.append(value)
    return _normalize_image_ids(collected) if collected else None


def _collect_uploads(form) -> List[UploadFile]:
    uploads: List[UploadFile] = []
    print(f"[DEBUG] _collect_uploads called with form: {type(form)}")

    if hasattr(form, "multi_items"):
        print(f"[DEBUG] Using multi_items approach")
        for key, value in form.multi_items():
            print(f"[DEBUG] Processing key='{key}', value type={type(value)}, has filename={hasattr(value, 'filename')}, has read={hasattr(value, 'read')}")
            # Check for UploadFile interface - both fastapi and starlette types
            if hasattr(value, 'filename') and hasattr(value, 'read'):
                print(f"[DEBUG] Adding UploadFile: {value}")
                uploads.append(value)
    else:
        print(f"[DEBUG] Using form.values() approach")
        for value in form.values():
            print(f"[DEBUG] Processing value type={type(value)}, has filename={hasattr(value, 'filename')}, has read={hasattr(value, 'read')}")
            if hasattr(value, 'filename') and hasattr(value, 'read'):
                print(f"[DEBUG] Adding UploadFile: {value}")
                uploads.append(value)

    print(f"[DEBUG] Final uploads list: {uploads}, count: {len(uploads)}")
    return uploads


def _is_multipart(request: Request) -> bool:
    content_type = request.headers.get("content-type", "")
    return content_type.startswith("multipart/form-data")


def _extract_payload_from_form(form, schema_cls):
    data = {}
    for field_name, field_info in schema_cls.model_fields.items():
        if field_name == "image_ids":
            continue
        alias = field_info.alias or field_name
        value = form.get(alias)
        if value is None:
            value = form.get(field_name)
        if value is None:
            continue
        data[field_name] = value

    image_ids = _extract_image_ids_from_form(form)
    if image_ids is not None:
        data["image_ids"] = image_ids

    try:
        payload = schema_cls(**data)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors())

    final_image_ids = image_ids if image_ids is not None else getattr(payload, "image_ids", None)
    return payload, final_image_ids


async def _parse_request_payload(request: Request, schema_cls):
    if _is_multipart(request):
        return await _parse_multipart_payload(request, schema_cls)
    return await _parse_json_payload(request, schema_cls)


async def _parse_multipart_payload(request: Request, schema_cls):
    form = await request.form()
    uploads = _collect_uploads(form)
    raw_payload = _first_present(form, ("payload", "data", "json"))
    if raw_payload:
        try:
            payload = schema_cls.model_validate_json(raw_payload)
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.errors())
        image_ids = _extract_image_ids_from_form(form)
        if image_ids is None:
            image_ids = getattr(payload, "image_ids", None)
        return payload, uploads, image_ids

    payload, image_ids = _extract_payload_from_form(form, schema_cls)
    return payload, uploads, image_ids


async def _parse_json_payload(request: Request, schema_cls):
    try:
        data = await request.json()
    except JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    try:
        payload = schema_cls.model_validate(data)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors())

    image_ids = getattr(payload, "image_ids", None)
    return payload, [], image_ids


def _first_present(form, keys: Sequence[str]) -> Optional[str]:
    for key in keys:
        value = form.get(key)
        if value:
            return value
    return None


async def _parse_create_request(request: Request):
    return await _parse_request_payload(request, ForumPostCreate)


async def _parse_update_request(request: Request):
    return await _parse_request_payload(request, ForumPostUpdate)


@router.get("", response_model=ApiResponse[dict])
async def list_posts(
    request: Request,
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    topic: Optional[str] = Query(None),
    author_id: Optional[str] = Query(None, alias="authorId"),
    search: Optional[str] = Query(None),
    sort_field: str = Query("created_at", alias="sortField"),
    sort_order: str = Query("desc", alias="sortOrder"),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    posts, total = await forum_service.list_posts(
        db,
        page=page,
        limit=limit,
        topic=topic,
        author_id=author_id,
        search=search,
        sort_field=sort_field,
        sort_order=sort_order,
    )
    items = [_serialize_summary(post, current_user) for post in posts]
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


@router.get("/{post_id}", response_model=ApiResponse[ForumPostDetail])
async def get_post_detail(
    post_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    post = await forum_service.get_post(db, post_id)
    post = await forum_service.increment_views(db, post)
    comments = await forum_service.list_comments(db, post_id)
    detail = _serialize_detail(post, comments, current_user)
    return {"code": 0, "message": "OK", "data": detail}


@router.post("", response_model=ApiResponse[ForumPostDetail], status_code=status.HTTP_201_CREATED)
async def create_post(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 先尝试简化版本：检查是否有直接的文件上传
    content_type = request.headers.get("content-type", "")

    if content_type.startswith("multipart/form-data"):
        # 如果是 multipart，尝试直接解析表单和文件
        form = await request.form()

        # 提取基本字段
        title = form.get("title")
        content = form.get("content")
        topic = form.get("topic")
        image_ids_raw = form.get("imageIds") or form.get("image_ids")

        if not title or not content or not topic:
            raise HTTPException(status_code=422, detail="Missing required fields: title, content, topic")

        # 解析现有图片ID
        existing_image_ids = None
        if image_ids_raw:
            existing_image_ids = _normalize_image_ids(image_ids_raw)

        # 直接收集文件
        uploads = []
        for key, value in form.multi_items():
            print(f"[DEBUG] Field '{key}': {type(value)} = {value}")
            if hasattr(value, 'filename') and hasattr(value, 'read'):
                if value.filename:  # 确保有文件名
                    uploads.append(value)
                    print(f"[DEBUG] Added file: {value.filename}")

        print(f"[DEBUG] Direct form parsing - files found: {len(uploads)}")
        for upload in uploads:
            print(f"[DEBUG] File: {upload.filename}, size: {upload.size if hasattr(upload, 'size') else 'unknown'}")

        post = await forum_service.create_post(
            db,
            author=current_user,
            title=title,
            content=content,
            topic=topic,
            image_files=uploads,
            existing_image_ids=existing_image_ids,
        )
    else:
        # JSON 请求的处理
        payload, uploads, image_ids = await _parse_create_request(request)
        post = await forum_service.create_post(
            db,
            author=current_user,
            title=payload.title,
            content=payload.content,
            topic=payload.topic,
            image_files=uploads,
            existing_image_ids=image_ids,
        )

    post = await forum_service.get_post(db, post.id)
    detail = _serialize_detail(post, current_user=current_user)
    return {"code": 0, "message": "Created", "data": detail}


@router.put("/{post_id}", response_model=ApiResponse[ForumPostDetail])
async def update_post(
    post_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    payload, uploads, image_ids = await _parse_update_request(request)
    post = await forum_service.get_post(db, post_id)
    _ensure_owner_or_admin(post, current_user)
    updated = await forum_service.update_post(
        db,
        post,
        title=payload.title,
        content=payload.content,
        topic=payload.topic,
        is_pinned=payload.is_pinned,
        is_locked=payload.is_locked,
        actor=current_user,
        image_files=uploads,
        existing_image_ids=image_ids,
    )
    detail = _serialize_detail(updated, current_user=current_user)
    return {"code": 0, "message": "OK", "data": detail}


@router.delete("/{post_id}", response_model=ApiResponse[dict])
async def delete_post(
    post_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    post = await forum_service.get_post(db, post_id)
    _ensure_owner_or_admin(post, current_user)
    await forum_service.delete_post(db, post, current_user)
    return {"code": 0, "message": "Deleted", "data": {"id": post_id}}


@router.post("/{post_id}/like", response_model=ApiResponse[ForumLikePayload])
async def toggle_like(
    post_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    post = await forum_service.get_post(db, post_id)
    liked, like_count = await forum_service.toggle_like(db, post, current_user)
    return {
        "code": 0,
        "message": "OK",
        "data": ForumLikePayload(liked=liked, like_count=like_count),
    }

@router.get("/{post_id}/like", response_model=ApiResponse[ForumLikePayload])
async def get_like(
        post_id: str,
        db: AsyncSession = Depends(get_db),
        current_user: User = Depends(get_current_user),
):
    post = await forum_service.get_post(db, post_id)
    liked, like_count = await forum_service.get_liked(db, post, current_user)
    return {
        "code": 0,
        "message": "OK",
        "data": ForumLikePayload(liked=liked, like_count=like_count),
    }


@router.post("/{post_id}/award", response_model=ApiResponse[ForumPostSummary])
async def award_points(
    post_id: str,
    payload: ForumAwardPointsPayload,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    post = await forum_service.get_post(db, post_id)
    updated = await forum_service.award_points(db, post, payload.points, current_user)
    summary = _serialize_summary(updated, current_user)
    return {"code": 0, "message": "OK", "data": summary}


@router.get("/{post_id}/comments", response_model=ApiResponse[List[ForumCommentOut]])
async def list_comments(post_id: str, db: AsyncSession = Depends(get_db)):
    await forum_service.get_post(db, post_id)
    comments = await forum_service.list_comments(db, post_id)
    payload = [_serialize_comment(comment) for comment in comments]
    return {"code": 0, "message": "OK", "data": payload}


@router.post("/{post_id}/comments", response_model=ApiResponse[ForumCommentOut], status_code=status.HTTP_201_CREATED)
async def add_comment(
    post_id: str,
    payload: ForumCommentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    post = await forum_service.get_post(db, post_id)
    comment = await forum_service.add_comment(
        db,
        post,
        current_user,
        content=payload.content,
        parent_id=payload.parent_id,
    )
    return {"code": 0, "message": "Created", "data": _serialize_comment(comment)}


@router.delete("/{post_id}/comments/{comment_id}", response_model=ApiResponse[dict])
async def delete_comment(
    post_id: str,
    comment_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    post = await forum_service.get_post(db, post_id)
    comment = await forum_repository.get_comment(db, comment_id)
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")
    await forum_service.delete_comment(db, post, comment, current_user)
    return {"code": 0, "message": "Deleted", "data": {"id": comment_id}}