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

    async def list(
        self,
        db: AsyncSession,
        page: int,
        limit: int,
        search: str | None = None,
        roles: list[str] | None = None,
        verified: bool | None = None,
        active: bool | None = None,
        *,
        username_exact: str | None = None,
        sort_field: str = "created_at",
        sort_order: str = "desc",
    ):
        return await user_repository.list(
            db,
            page,
            limit,
            search=search,
            roles=roles,
            verified=verified,
            active=active,
            username_exact=username_exact,
            sort_field=sort_field,
            sort_order=sort_order,
        )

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

    async def stats(self, db: AsyncSession) -> dict[str, int]:
        return await user_repository.stats(db)

    async def update_user_role(self, db: AsyncSession, user_id: str, role: str, current_user_role: str) -> User:
        """更新用户角色（仅超级管理员可添加管理员）"""
        # 验证角色权限：只有超级管理员可以设置admin角色
        if role == "admin" and current_user_role != "super_admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只有超级管理员可以添加管理员"
            )
        
        # 验证角色值
        valid_roles = ["member", "moderator", "admin"]
        if role not in valid_roles:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"无效的角色，必须是: {', '.join(valid_roles)}"
            )
        
        user = await user_repository.update_role(db, user_id, role)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )
        
        return user

    async def update_user_status(self, db: AsyncSession, user_id: str, is_active: bool, current_user_role: str) -> User:
        """更新用户启用状态（管理员可禁用普通成员）"""
        # 获取目标用户信息
        target_user = await user_repository.get(db, user_id)
        if not target_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )
        
        # 权限检查：不能禁用同级或更高级别用户
        role_hierarchy = {"super_admin": 3, "admin": 2, "moderator": 1, "member": 0}
        current_level = role_hierarchy.get(current_user_role, 0)
        target_level = role_hierarchy.get(target_user.role, 0)
        
        if target_level >= current_level:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="不能禁用同级或更高级别用户"
            )
        
        user = await user_repository.update_status(db, user_id, is_active)
        return user

user_service = UserService()
