from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from typing import Optional, Sequence
from ..models.user import User

class UserRepository:
    async def get_by_email(self, db: AsyncSession, email: str) -> Optional[User]:
        res = await db.execute(select(User).where(User.email == email, User.is_deleted == False))
        return res.scalar_one_or_none()

    async def get_by_username(self, db: AsyncSession, username: str) -> Optional[User]:
        res = await db.execute(select(User).where(User.username == username, User.is_deleted == False))
        return res.scalar_one_or_none()

    async def create(self, db: AsyncSession, user: User) -> User:
        db.add(user)
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            # 让上层 service 决定如何转成 HTTPException
            raise
        await db.refresh(user)
        return user

    async def get(self, db: AsyncSession, user_id: str) -> Optional[User]:
        res = await db.execute(select(User).where(User.id == user_id, User.is_deleted == False))
        return res.scalar_one_or_none()

    async def list(self, db: AsyncSession, page: int, limit: int, username: str = None, email: str = None) -> tuple[Sequence[User], int]:
        filters = [User.is_deleted == False]
        if username:
            filters.append(User.username.like(f"%{username}%"))
        if email:
            filters.append(User.email.like(f"%{email}%"))
        stmt = select(User).where(*filters).offset((page - 1) * limit).limit(limit)
        res = await db.execute(stmt)
        items = res.scalars().all()
        count_res = await db.execute(select(User).where(*filters))
        total = len(count_res.scalars().all())  # simple for sqlite
        return items, total

    async def delete(self, db: AsyncSession, user: User) -> None:
        user.is_deleted = True
        db.add(user)
        await db.commit()

    async def save(self, db: AsyncSession, user: User) -> User:
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user

user_repository = UserRepository()
