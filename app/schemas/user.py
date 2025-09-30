from pydantic import BaseModel, EmailStr, Field, ConfigDict
from typing import Optional, ClassVar, Callable
from datetime import datetime

def _to_camel(s: str) -> str:
    return ''.join(word.capitalize() if i else word for i, word in enumerate(s.split('_')))

class CamelModel(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        alias_generator=_to_camel,
        from_attributes=True,
        extra='ignore'
    )

class UserBase(CamelModel):
    id: str
    username: str
    email: EmailStr
    nickname: Optional[str] = None
    grade: Optional[str] = None
    class_name: Optional[str] = Field(None, alias="className")
    minecraft_id: Optional[str] = Field(None, alias="minecraftId")
    avatar: Optional[str] = None
    bio: Optional[str] = None
    role: str
    is_verified: bool = Field(False, alias="isVerified")
    is_active: bool = Field(True, alias="isActive")
    created_at: datetime | None = Field(None, alias="createdAt")
    updated_at: datetime | None = Field(None, alias="updatedAt")
    last_login_at: datetime | None = Field(None, alias="lastLoginAt")

class UserCreate(CamelModel):
    username: str
    email: EmailStr
    password: str
    grade: Optional[str] = None
    class_name: Optional[str] = Field(None, alias="className")
    nickname: Optional[str] = None
    minecraft_id: Optional[str] = Field(None, alias="minecraftId")

class UserLogin(CamelModel):
    email: EmailStr
    password: str

class UserUpdate(CamelModel):
    username: Optional[str] = None
    email: Optional[EmailStr] = None
    nickname: Optional[str] = None
    grade: Optional[str] = None
    class_name: Optional[str] = Field(None, alias="className")
    minecraft_id: Optional[str] = Field(None, alias="minecraftId")
    avatar: Optional[str] = None
    bio: Optional[str] = None

class PasswordChange(CamelModel):
    current_password: str = Field(..., alias="currentPassword")
    new_password: str = Field(..., alias="newPassword")

class Token(CamelModel):
    access_token: Optional[str] = Field(None, alias="accessToken")
    token_type: str = Field("bearer", alias="tokenType")
    refresh_token: Optional[str] = Field(None, alias="refreshToken")

class TokenUser(Token):
    user: UserBase


class UserStats(CamelModel):
    total_users: int = Field(..., alias="totalUsers")
    new_users_this_month: int = Field(..., alias="newUsersThisMonth")
    verified_users: int = Field(..., alias="verifiedUsers")

class UserRoleUpdate(CamelModel):
    role: str = Field(..., description="新角色: admin, moderator, member")

class UserStatusUpdate(CamelModel):
    is_active: bool = Field(..., alias="isActive", description="用户启用状态")
