from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status
from ..repositories.user_repository import user_repository
from ..models.user import User
from ..core.security import get_password_hash, verify_password, create_access_token
from ..schemas.user import UserCreate, UserLogin, UserUpdate, PasswordChange
from sqlalchemy.exc import IntegrityError

class UserService:
    async def register(self, db: AsyncSession, data: UserCreate) -> tuple[User, bool]:
        # 检查 email
        existing = await user_repository.get_by_email(db, data.email)
        if existing:
            return existing, False
        # 检查 username
        existing_username = await user_repository.get_by_username(db, data.username)
        if existing_username:
            return existing_username, False
        user = User(
            username=data.username,
            email=data.email,
            password_hash=get_password_hash(data.password),
            grade=data.grade,
            class_name=data.class_name,
            nickname=data.nickname,
            minecraft_id=data.minecraft_id,
        )
        try:
            created_user = await user_repository.create(db, user)
            return created_user, True
        except IntegrityError as e:
            # 双保险：数据库层仍可能因为竞态条件触发唯一约束
            # 简单判断字段类型（SQLite 提供的错误字符串包含列名）
            msg = str(e.orig) if getattr(e, 'orig', None) else ''
            if 'username' in msg:
                raise HTTPException(status_code=400, detail="Username already registered")
            if 'email' in msg:
                raise HTTPException(status_code=400, detail="Email already registered")
            raise HTTPException(status_code=400, detail="Duplicate value")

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
        # pydantic v2: dict() 已弃用，使用 model_dump
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(user, field, value)
        return await user_repository.save(db, user)

    async def change_password(self, db: AsyncSession, user: User, data: PasswordChange) -> None:
        if not verify_password(data.current_password, user.password_hash):
            raise HTTPException(status_code=400, detail="Current password incorrect")
        user.password_hash = get_password_hash(data.new_password)
        await user_repository.save(db, user)

user_service = UserService()
