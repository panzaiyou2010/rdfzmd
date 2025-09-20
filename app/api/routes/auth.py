from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from ...core.database import get_db
from ...services.user_service import user_service
from ...schemas.user import UserCreate, UserLogin, TokenUser, UserBase
from ...core.security import create_access_token, create_refresh_token, decode_refresh_token
from ...repositories.refresh_token_repository import refresh_token_repository
from ...models.refresh_token import RefreshToken
from ...schemas.token import RefreshTokenRequest, RefreshTokenResponse
from datetime import datetime, timedelta, timezone
import hashlib
from ...api.deps import get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/register", response_model=TokenUser)
async def register(data: UserCreate, db: AsyncSession = Depends(get_db)):
    user = await user_service.register(db, data)
    token = create_access_token({"sub": user.id})
    return {"access_token": token, "token_type": "bearer", "user": user}

@router.post("/login", response_model=TokenUser)
async def login(data: UserLogin, db: AsyncSession = Depends(get_db)):
    user, token = await user_service.authenticate(db, data)
    # 生成 refresh_token
    refresh_token_str = create_refresh_token({"sub": user.id})
    token_hash = hashlib.sha256(refresh_token_str.encode()).hexdigest()
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)
    refresh_token_obj = RefreshToken(user_id=user.id, token_hash=token_hash, expires_at=expires_at)
    await refresh_token_repository.create(db, refresh_token_obj)
    return {"access_token": token, "token_type": "bearer", "refresh_token": refresh_token_str, "user": user}
@router.post("/refresh", response_model=RefreshTokenResponse)
async def refresh_token(data: RefreshTokenRequest, db: AsyncSession = Depends(get_db)):
    try:
        payload = decode_refresh_token(data.refresh_token)
    except Exception:
        return {"access_token": "", "token_type": "bearer"}
    user_id = payload.get("sub")
    if not user_id:
        return {"access_token": "", "token_type": "bearer"}
    import hashlib
    token_hash = hashlib.sha256(data.refresh_token.encode()).hexdigest()
    token_obj = await refresh_token_repository.get_by_hash(db, token_hash)
    if not token_obj or token_obj.expires_at < datetime.now(timezone.utc):
        return {"access_token": "", "token_type": "bearer"}
    access_token = create_access_token({"sub": user_id})
    return {"access_token": access_token, "token_type": "bearer"}

@router.get("/me", response_model=UserBase)
async def me(current_user=Depends(get_current_user)):
    return current_user
