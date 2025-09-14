from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional, Sequence
from ..models.user import User

class UserRepository:
    async def get_by_email(self, db: AsyncSession, email: str) -> Optional[User]:
        res = await db.execute(select(User).where(User.email == email))
        return res.scalar_one_or_none()

    async def get_by_username(self, db: AsyncSession, username: str) -> Optional[User]:
        res = await db.execute(select(User).where(User.username == username))
        return res.scalar_one_or_none()

    async def create(self, db: AsyncSession, user: User) -> User:
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user

    async def get(self, db: AsyncSession, user_id: str) -> Optional[User]:
        res = await db.execute(select(User).where(User.id == user_id))
        return res.scalar_one_or_none()

    async def list(self, db: AsyncSession, page: int, limit: int) -> tuple[Sequence[User], int]:
        stmt = select(User).offset((page - 1) * limit).limit(limit)
        res = await db.execute(stmt)
        items = res.scalars().all()
        count_res = await db.execute(select(User))
        total = len(count_res.scalars().all())  # simple for sqlite
        return items, total

    async def delete(self, db: AsyncSession, user: User) -> None:
        await db.delete(user)
        await db.commit()

    async def save(self, db: AsyncSession, user: User) -> User:
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user

user_repository = UserRepository()
