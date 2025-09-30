from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError
from ...core.database import get_db
from ...services.user_service import user_service
from ...schemas.user import UserCreate, UserLogin, TokenUser, UserBase, Token
from ...schemas.response import ApiResponse
from ...core.security import create_access_token, create_refresh_token, decode_refresh_token
from ...repositories.refresh_token_repository import refresh_token_repository
from ...models.refresh_token import RefreshToken
from ...schemas.token import RefreshTokenRequest, RefreshTokenResponse
from datetime import datetime, timedelta, timezone
from typing import Optional
import hashlib
from ...api.deps import get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])

def _issue_tokens(user_id: str):
    access_token = create_access_token({"sub": user_id})
    refresh_token_str = create_refresh_token({"sub": user_id})
    token_hash = hashlib.sha256(refresh_token_str.encode()).hexdigest()
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)
    return access_token, refresh_token_str, token_hash, expires_at

@router.post("/register", response_model=ApiResponse[TokenUser], summary="用户注册", description="注册新用户并返回访问与刷新令牌")
async def register(data: UserCreate, db: AsyncSession = Depends(get_db)):
    user, created = await user_service.register(db, data)
    user_schema = UserBase.model_validate(user)
    if not created:
        return {
            "code": 1,
            "message": "User already exists",
            "data": {
                "accessToken": None,
                "tokenType": "bearer",
                "refreshToken": None,
                "user": user_schema
            }
        }
    access_token, refresh_token_str, token_hash, expires_at = _issue_tokens(user.id)
    refresh_token_obj = RefreshToken(user_id=user.id, token_hash=token_hash, expires_at=expires_at)
    await refresh_token_repository.create(db, refresh_token_obj)
    return {
        "code": 0,
        "message": "OK",
        "data": {
            "accessToken": access_token,
            "tokenType": "bearer",
            "refreshToken": refresh_token_str,
            "user": user_schema
        }
    }

@router.post("/login", response_model=ApiResponse[TokenUser], summary="JSON 登录", description="使用 email/password JSON 登录，返回令牌")
async def login(data: UserLogin, db: AsyncSession = Depends(get_db)):
    user, _ = await user_service.authenticate(db, data)
    retries = 2
    while True:
        access_token, refresh_token_str, token_hash, expires_at = _issue_tokens(user.id)
        refresh_token_obj = RefreshToken(user_id=user.id, token_hash=token_hash, expires_at=expires_at)
        try:
            await refresh_token_repository.create(db, refresh_token_obj)
            break
        except IntegrityError:
            await db.rollback()
            retries -= 1
            if retries <= 0:
                raise
    user_schema = UserBase.model_validate(user)
    return {"code": 0, "message": "OK", "data": {"accessToken": access_token, "tokenType": "bearer", "refreshToken": refresh_token_str, "user": user_schema}}

@router.post("/token", summary="表单登录 (OAuth2 Password)", description="兼容 Swagger UI，返回标准 OAuth2 token 响应；附加用户信息在扩展字段 user")
async def login_form(form: OAuth2PasswordRequestForm = Depends(), db: AsyncSession = Depends(get_db)):
    """兼容 OAuth2 Password Grant 的表单登录：grant_type=password&username=&password=  
    这里的 username 作为 email 使用。"""
    # OAuth2PasswordRequestForm 不含 email 字段，使用 username 代替
    user, _ = await user_service.authenticate(db, UserLogin(email=form.username, password=form.password))
    retries = 2
    while True:
        access_token, refresh_token_str, token_hash, expires_at = _issue_tokens(user.id)
        refresh_token_obj = RefreshToken(user_id=user.id, token_hash=token_hash, expires_at=expires_at)
        try:
            await refresh_token_repository.create(db, refresh_token_obj)
            break
        except IntegrityError:
            await db.rollback()
            retries -= 1
            if retries <= 0:
                raise
    # 注意：为了兼容 Swagger OAuth2 Password 机制，该端点仍需提供未包裹格式，否则 Authorize 解析不到 access_token。
    user_schema = UserBase.model_validate(user)
    return {"access_token": access_token, "token_type": "bearer", "refresh_token": refresh_token_str, "user": user_schema}
@router.post("/refresh", response_model=ApiResponse[RefreshTokenResponse], summary="刷新访问令牌", description="使用 refreshToken 获取新的访问与刷新令牌（旧令牌作废）")
async def refresh_token(data: RefreshTokenRequest, db: AsyncSession = Depends(get_db)):
    try:
        payload = decode_refresh_token(data.refresh_token)
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    token_hash = hashlib.sha256(data.refresh_token.encode()).hexdigest()
    token_obj = await refresh_token_repository.get_by_hash(db, token_hash)
    if not token_obj:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token expired or not found")
    expires_at = token_obj.expires_at
    if expires_at.tzinfo is None:
        # 强制视为 UTC
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token expired or not found")
    # 可选：刷新时删除旧 token 以实现一次性使用策略
    await refresh_token_repository.delete(db, token_obj)
    # 颁发新 token 对
    retries = 2
    while True:
        access_token, new_refresh_token_str, new_hash, expires_at = _issue_tokens(user_id)
        new_obj = RefreshToken(user_id=user_id, token_hash=new_hash, expires_at=expires_at)
        try:
            await refresh_token_repository.create(db, new_obj)
            break
        except IntegrityError:
            await db.rollback()
            retries -= 1
            if retries <= 0:
                raise
    return {"code": 0, "message": "OK", "data": {"accessToken": access_token, "tokenType": "bearer", "refreshToken": new_refresh_token_str}}

@router.post("/logout", response_model=ApiResponse[None], summary="登出 (注销 refresh token)", description="提交 refreshToken 使其失效")
async def logout(data: Optional[RefreshTokenRequest] = None, db: AsyncSession = Depends(get_db)):
    """注销：删除对应 refresh token（静默，不泄露 token 是否存在）。"""
    if data and data.refresh_token:
        token_hash = hashlib.sha256(data.refresh_token.encode()).hexdigest()
        token_obj = await refresh_token_repository.get_by_hash(db, token_hash)
        if token_obj:
            await refresh_token_repository.delete(db, token_obj)
    return {"code": 0, "message": "OK", "data": None}

@router.get("/me", response_model=ApiResponse[UserBase], summary="当前用户信息")
async def me(current_user=Depends(get_current_user)):
    user_schema = UserBase.model_validate(current_user)
    return {"code": 0, "message": "OK", "data": user_schema}
