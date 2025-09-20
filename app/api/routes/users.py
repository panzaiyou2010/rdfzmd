from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from ...core.database import get_db
from ...api.deps import get_current_user, get_current_admin
from ...services.user_service import user_service
from ...schemas.user import UserBase, UserUpdate, PasswordChange
from ...schemas.response import ApiResponse, Pagination

router = APIRouter(prefix="/users", tags=["users"])

@router.get("", response_model=ApiResponse[dict])
async def list_users(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    username: str = Query(None),
    email: str = Query(None),
    db: AsyncSession = Depends(get_db),
    current_admin=Depends(get_current_admin)
):
    items, total = await user_service.list(db, page, limit, username=username, email=email)
    items_schema = [UserBase.model_validate(u) for u in items]
    return {"code": 0, "message": "OK", "data": {"items": items_schema, "pagination": {"page": page, "limit": limit, "total": total, "totalPages": (total + limit - 1)//limit}}}
@router.put("/{user_id}/role", response_model=ApiResponse[dict])
async def update_user_role(user_id: str, role: str, db: AsyncSession = Depends(get_db), current_admin=Depends(get_current_admin)):
    allowed_roles = {"admin", "moderator", "member"}
    if role not in allowed_roles:
        raise HTTPException(status_code=400, detail="Invalid role value")
    user = await user_service.get(db, user_id)
    user.role = role
    # 这里只是单独更新角色字段，不需要构造 UserUpdate Pydantic 模型，直接持久化即可
    from ...repositories.user_repository import user_repository
    await user_repository.save(db, user)
    return {"code": 0, "message": "OK", "data": {"userId": user_id, "role": role}}

@router.get("/{user_id}", response_model=ApiResponse[UserBase])
async def get_user(user_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    user = await user_service.get(db, user_id)
    return {"code": 0, "message": "OK", "data": UserBase.model_validate(user)}

@router.put("/{user_id}", response_model=ApiResponse[UserBase])
async def update_user(user_id: str, data: UserUpdate, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    user = await user_service.get(db, user_id)
    if current_user.id != user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not enough permissions")
    user = await user_service.update(db, user, data)
    return {"code": 0, "message": "OK", "data": UserBase.model_validate(user)}

# 当前用户资料获取
@router.get("/me", response_model=ApiResponse[UserBase])
async def get_me(current_user=Depends(get_current_user)):
    return {"code": 0, "message": "OK", "data": UserBase.model_validate(current_user)}

# 当前用户资料更新
@router.put("/me", response_model=ApiResponse[UserBase])
async def update_me(data: UserUpdate, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    user = await user_service.update(db, current_user, data)
    return {"code": 0, "message": "OK", "data": UserBase.model_validate(user)}

# 当前用户软删除（注销）
@router.delete("/me", response_model=ApiResponse[None])
async def delete_me(db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    from ...repositories.user_repository import user_repository
    await user_repository.delete(db, current_user)
    return {"code": 0, "message": "OK", "data": None}

@router.put("/me/password", response_model=ApiResponse[None])
async def change_password(data: PasswordChange, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    await user_service.change_password(db, current_user, data)
    return {"code": 0, "message": "OK", "data": None}

@router.delete("/{user_id}", response_model=ApiResponse[None])
async def delete_user(user_id: str, db: AsyncSession = Depends(get_db), current_admin=Depends(get_current_admin)):
    user = await user_service.get(db, user_id)
    from ...repositories.user_repository import user_repository
    await user_repository.delete(db, user)
    return {"code": 0, "message": "OK", "data": None}
