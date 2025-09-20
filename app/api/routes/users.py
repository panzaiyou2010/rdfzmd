from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from ...core.database import get_db
from ...api.deps import get_current_user, get_current_admin
from ...services.user_service import user_service
from ...schemas.user import UserBase, UserUpdate, PasswordChange

router = APIRouter(prefix="/users", tags=["users"])

@router.get("", response_model=dict)
async def list_users(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    username: str = Query(None),
    email: str = Query(None),
    db: AsyncSession = Depends(get_db),
    current_admin=Depends(get_current_admin)
):
    items, total = await user_service.list(db, page, limit, username=username, email=email)
    return {"data": items, "pagination": {"page": page, "limit": limit, "total": total, "totalPages": (total + limit - 1)//limit}}
@router.put("/{user_id}/role")
async def update_user_role(user_id: str, role: str, db: AsyncSession = Depends(get_db), current_admin=Depends(get_current_admin)):
    user = await user_service.get(db, user_id)
    user.role = role
    await user_service.update(db, user, {})
    return {"message": "Role updated", "user_id": user_id, "role": role}

@router.get("/{user_id}", response_model=UserBase)
async def get_user(user_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    user = await user_service.get(db, user_id)
    return user

@router.put("/{user_id}", response_model=UserBase)
async def update_user(user_id: str, data: UserUpdate, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    user = await user_service.get(db, user_id)
    if current_user.id != user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not enough permissions")
    user = await user_service.update(db, user, data)
    return user

# 当前用户资料获取
@router.get("/me", response_model=UserBase)
async def get_me(current_user=Depends(get_current_user)):
    return current_user

# 当前用户资料更新
@router.put("/me", response_model=UserBase)
async def update_me(data: UserUpdate, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    user = await user_service.update(db, current_user, data)
    return user

# 当前用户软删除（注销）
@router.delete("/me")
async def delete_me(db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    from ...repositories.user_repository import user_repository
    await user_repository.delete(db, current_user)
    return {"message": "Account deleted"}

@router.put("/me/password")
async def change_password(data: PasswordChange, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    await user_service.change_password(db, current_user, data)
    return {"message": "Password updated"}

@router.delete("/{user_id}")
async def delete_user(user_id: str, db: AsyncSession = Depends(get_db), current_admin=Depends(get_current_admin)):
    user = await user_service.get(db, user_id)
    from ...repositories.user_repository import user_repository
    await user_repository.delete(db, user)
    return {"message": "User deleted"}
