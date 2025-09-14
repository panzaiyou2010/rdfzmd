from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from ...core.database import get_db
from ...services.user_service import user_service
from ...schemas.user import UserCreate, UserLogin, TokenUser, UserBase
from ...core.security import create_access_token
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
    return {"access_token": token, "token_type": "bearer", "user": user}

@router.get("/me", response_model=UserBase)
async def me(current_user=Depends(get_current_user)):
    return current_user
