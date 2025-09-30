from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
TOKEN_URL = "/rdfz-md-server/auth/token"
from sqlalchemy.ext.asyncio import AsyncSession
from ..core.database import get_db
from ..core.security import decode_token
from ..services.user_service import user_service
from ..repositories.user_repository import user_repository
from ..models.user import User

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
