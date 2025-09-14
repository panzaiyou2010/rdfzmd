from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime

class CamelModel(BaseModel):
    class Config:
        populate_by_name = True
        alias_generator = lambda s: ''.join(
            word.capitalize() if i else word for i, word in enumerate(s.split('_'))
        )
        from_attributes = True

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
    access_token: str = Field(..., alias="accessToken")
    token_type: str = Field("bearer", alias="tokenType")

class TokenUser(Token):
    user: UserBase
