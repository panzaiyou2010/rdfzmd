from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from ...core.database import get_db
from ...api.deps import get_current_user, get_current_admin
from ...services.user_service import user_service
from ...services.points_service import points_service  # 新增
from ...schemas.user import UserBase, UserUpdate, PasswordChange, UserStats, UserRoleUpdate, UserStatusUpdate
from ...schemas.response import ApiResponse
from ...schemas.points import PointsBalanceResponse  # 新增

router = APIRouter(prefix="/users", tags=["users"])

@router.get("", response_model=ApiResponse[dict])
async def list_users(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    search: str | None = Query(None, description="用户名、昵称或邮箱关键字"),
    username: str | None = Query(None, description="按用户名精确匹配"),
    roles: str | None = Query(
        None,
        description="按角色筛选，多个角色用逗号分隔，例如 admin,member",
    ),
    verified: bool | None = Query(None, description="是否已验证"),
    active: bool | None = Query(None, description="是否启用"),
    sort_field: str = Query("createdAt", alias="sortField"),
    sort_order: str = Query("desc", alias="sortOrder"),
    db: AsyncSession = Depends(get_db),
    current_admin=Depends(get_current_admin)
):
    role_list = None
    if roles:
        role_list = [role.strip() for role in roles.split(",") if role.strip()]
        if not role_list:
            role_list = None

    normalized_sort_field = (sort_field or "createdAt").strip()
    normalized_sort_order = (sort_order or "desc").strip().lower()
    sort_field_map = {
        "createdat": "created_at",
        "created_at": "created_at",
        "lastloginat": "last_login_at",
        "last_login_at": "last_login_at",
        "username": "username",
    }
    normalized_sort_field_internal = sort_field_map.get(
        normalized_sort_field.replace(" ", "").lower(),
        "created_at",
    )

    if normalized_sort_order not in {"asc", "desc"}:
        normalized_sort_order = "desc"

    items, total = await user_service.list(
        db,
        page,
        limit,
        search=search,
        roles=role_list,
        verified=verified,
        active=active,
        username_exact=username,
        sort_field=normalized_sort_field_internal,
        sort_order=normalized_sort_order,
    )

    items_schema = [UserBase.model_validate(u) for u in items]
    total_pages = (total + limit - 1) // limit if total else 0

    return {
        "code": 0,
        "message": "OK",
        "data": {
            "items": items_schema,
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "totalPages": total_pages,
                "sortField": normalized_sort_field_internal,
                "sortOrder": normalized_sort_order,
            },
        },
    }


@router.get("/stats", response_model=ApiResponse[UserStats])
async def get_user_stats(
    db: AsyncSession = Depends(get_db),
    current_admin=Depends(get_current_admin)
):
    stats = await user_service.stats(db)
    return {"code": 0, "message": "OK", "data": UserStats.model_validate(stats)}

# 当前用户相关路由需要置于动态参数路由之前，避免将 "me" 解析为 user_id
@router.get("/me", response_model=ApiResponse[UserBase])
async def get_me(current_user=Depends(get_current_user)):
    return {"code": 0, "message": "OK", "data": UserBase.model_validate(current_user)}


@router.put("/me", response_model=ApiResponse[UserBase])
async def update_me(data: UserUpdate, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    user = await user_service.update(db, current_user, data)
    return {"code": 0, "message": "OK", "data": UserBase.model_validate(user)}


@router.delete("/me", response_model=ApiResponse[None])
async def delete_me(db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    from ...repositories.user_repository import user_repository
    await user_repository.delete(db, current_user)
    return {"code": 0, "message": "OK", "data": None}


@router.put("/me/password", response_model=ApiResponse[None])
async def change_password(data: PasswordChange, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    await user_service.change_password(db, current_user, data)
    return {"code": 0, "message": "OK", "data": None}

@router.put("/{user_id}/role", response_model=ApiResponse[UserBase])
async def update_user_role(
    user_id: str, 
    data: UserRoleUpdate, 
    db: AsyncSession = Depends(get_db), 
    current_admin=Depends(get_current_admin)
):
    """更新用户角色（超级管理员可添加管理员）"""
    user = await user_service.update_user_role(db, user_id, data.role, current_admin.role)
    return {"code": 0, "message": "OK", "data": UserBase.model_validate(user)}

@router.put("/{user_id}/status", response_model=ApiResponse[UserBase])
async def update_user_status(
    user_id: str, 
    data: UserStatusUpdate, 
    db: AsyncSession = Depends(get_db), 
    current_admin=Depends(get_current_admin)
):
    """更新用户启用状态（管理员可禁用普通成员）"""
    user = await user_service.update_user_status(db, user_id, data.is_active, current_admin.role)
    return {"code": 0, "message": "OK", "data": UserBase.model_validate(user)}

@router.get("/{user_id}", response_model=ApiResponse[UserBase])
async def get_user(user_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    user = await user_service.get(db, user_id)
    return {"code": 0, "message": "OK", "data": UserBase.model_validate(user)}

@router.put("/{user_id}", response_model=ApiResponse[UserBase])
async def update_user(user_id: str, data: UserUpdate, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    user = await user_service.get(db, user_id)
    if current_user.id != user.id and current_user.role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Not enough permissions")
    user = await user_service.update(db, user, data)
    return {"code": 0, "message": "OK", "data": UserBase.model_validate(user)}

@router.delete("/{user_id}", response_model=ApiResponse[None])
async def delete_user(user_id: str, db: AsyncSession = Depends(get_db), current_admin=Depends(get_current_admin)):
    user = await user_service.get(db, user_id)
    from ...repositories.user_repository import user_repository
    await user_repository.delete(db, user)
    return {"code": 0, "message": "OK", "data": None}

@router.get("/me/points/balance", response_model=ApiResponse[PointsBalanceResponse])
async def get_my_points_balance(db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    balance = await points_service.get_balance(db, current_user.id)
    return {"code": 0, "message": "OK", "data": {"balance": balance}}
