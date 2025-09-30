from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_
from sqlalchemy.exc import IntegrityError
from typing import Optional, Sequence, Iterable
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

    async def list(
        self,
        db: AsyncSession,
        page: int,
        limit: int,
        search: str | None = None,
        roles: Iterable[str] | None = None,
        verified: bool | None = None,
        active: bool | None = None,
        username_exact: str | None = None,
        sort_field: str = "created_at",
        sort_order: str = "desc",
    ) -> tuple[Sequence[User], int]:
        filters = [User.is_deleted == False]

        if search:
            keyword = f"%{search.strip()}%"
            filters.append(
                or_(
                    User.username.ilike(keyword),
                    User.email.ilike(keyword),
                    User.nickname.ilike(keyword),
                )
            )

        role_list = list(roles or [])
        role_list = [role for role in role_list if role]
        if role_list:
            filters.append(User.role.in_(role_list))

        if verified is not None:
            filters.append(User.is_verified == verified)

        if active is not None:
            filters.append(User.is_active == active)

        if username_exact:
            filters.append(User.username == username_exact)

        sort_map = {
            "createdat": User.created_at,
            "created_at": User.created_at,
            "lastloginat": User.last_login_at,
            "last_login_at": User.last_login_at,
            "username": User.username,
            "nickname": User.nickname,
        }
        sort_field_key = (sort_field or "created_at").lower()
        sort_column = sort_map.get(sort_field_key, User.created_at)
        order = (sort_order or "desc").lower()

        stmt = select(User).where(*filters)
        if order == "asc":
            stmt = stmt.order_by(sort_column.asc())
        else:
            stmt = stmt.order_by(sort_column.desc())

        stmt = stmt.offset((page - 1) * limit).limit(limit)
        res = await db.execute(stmt)
        items = res.scalars().all()

        count_stmt = select(func.count()).select_from(User).where(*filters)
        total = (await db.execute(count_stmt)).scalar_one()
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

    async def update_role(self, db: AsyncSession, user_id: str, role: str) -> Optional[User]:
        """更新用户角色"""
        user = await self.get(db, user_id)
        if not user:
            return None
        
        user.role = role
        user.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
        return await self.save(db, user)

    async def update_status(self, db: AsyncSession, user_id: str, is_active: bool) -> Optional[User]:
        """更新用户启用状态"""
        user = await self.get(db, user_id)
        if not user:
            return None
        
        user.is_active = is_active
        user.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
        return await self.save(db, user)

    async def stats(self, db: AsyncSession) -> dict[str, int]:
        base_filter = User.is_deleted == False

        total_stmt = select(func.count()).select_from(User).where(base_filter)
        total = (await db.execute(total_stmt)).scalar_one()

        verified_stmt = (
            select(func.count())
            .select_from(User)
            .where(base_filter, User.is_verified == True)
        )
        verified = (await db.execute(verified_stmt)).scalar_one()

        now = datetime.now(timezone.utc)
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        month_start_naive = month_start.replace(tzinfo=None)
        new_stmt = (
            select(func.count())
            .select_from(User)
            .where(base_filter, User.created_at >= month_start_naive)
        )
        new_users = (await db.execute(new_stmt)).scalar_one()

        return {
            "total_users": total,
            "verified_users": verified,
            "new_users_this_month": new_users,
        }

user_repository = UserRepository()
