from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status
from ..repositories.user_repository import user_repository
from ..models.user import User
from ..core.security import get_password_hash, verify_password, create_access_token
from ..schemas.user import UserCreate, UserLogin, UserUpdate, PasswordChange

class UserService:
    async def register(self, db: AsyncSession, data: UserCreate) -> User:
        existing = await user_repository.get_by_email(db, data.email)
        if existing:
            raise HTTPException(status_code=400, detail="Email already registered")
        user = User(
            username=data.username,
            email=data.email,
            password_hash=get_password_hash(data.password),
            grade=data.grade,
            class_name=data.class_name,
            nickname=data.nickname,
            minecraft_id=data.minecraft_id,
        )
        return await user_repository.create(db, user)

    async def authenticate(self, db: AsyncSession, data: UserLogin) -> tuple[User, str]:
        user = await user_repository.get_by_email(db, data.email)
        if not user or not verify_password(data.password, user.password_hash):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
        user.last_login_at = datetime.now(timezone.utc)
        await user_repository.save(db, user)
        token = create_access_token({"sub": user.id})
        return user, token

    async def get(self, db: AsyncSession, user_id: str) -> User:
        user = await user_repository.get(db, user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return user

    async def list(self, db: AsyncSession, page: int, limit: int, username: str = None, email: str = None):
        return await user_repository.list(db, page, limit, username=username, email=email)

    async def update(self, db: AsyncSession, user: User, data: UserUpdate) -> User:
        for field, value in data.dict(exclude_unset=True).items():
            setattr(user, field, value)
        return await user_repository.save(db, user)

    async def change_password(self, db: AsyncSession, user: User, data: PasswordChange) -> None:
        if not verify_password(data.current_password, user.password_hash):
            raise HTTPException(status_code=400, detail="Current password incorrect")
        user.password_hash = get_password_hash(data.new_password)
        await user_repository.save(db, user)

user_service = UserService()
