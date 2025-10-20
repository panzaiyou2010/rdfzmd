from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.database import get_db
from ..core.security import decode_token
from ..repositories.user_repository import user_repository
from ..models.user import User

TOKEN_URL = "/rdfz-md-server/auth/token"
reuseable_oauth = OAuth2PasswordBearer(tokenUrl=TOKEN_URL, scheme_name="Bearer")

async def get_current_user(token: str = Depends(reuseable_oauth), db: AsyncSession = Depends(get_db)):
    try:
        payload = decode_token(token)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    user_id: str | None = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload")
    user = await user_repository.get(db, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user

async def get_current_user_optional(request: Request, db: AsyncSession = Depends(get_db)) -> Optional[User]:
    """获取当前用户（可选，未登录时返回None）"""
    try:
        from fastapi.security.utils import get_authorization_scheme_param
        authorization = request.headers.get("Authorization")
        if not authorization:
            return None

        scheme, token = get_authorization_scheme_param(authorization)
        if not token or scheme.lower() != "bearer":
            return None

        payload = decode_token(token)
        user_id: str | None = payload.get("sub")
        if not user_id:
            return None
        user = await user_repository.get(db, user_id)
        return user
    except (ValueError, HTTPException, Exception):
        return None

def get_current_admin(current_user: User = Depends(get_current_user)):
    """获取当前管理员用户"""
    if current_user.role not in ["admin", "super_admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="需要管理员权限"
        )
    return current_user

def get_current_super_admin(current_user: User = Depends(get_current_user)):
    """获取当前超级管理员用户"""
    if current_user.role != "super_admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="需要超级管理员权限"
        )
    return current_user
