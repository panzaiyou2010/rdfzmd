from pydantic import BaseModel, Field
from typing import Optional

class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., alias="refreshToken")

class RefreshTokenResponse(BaseModel):
    access_token: str = Field(..., alias="accessToken")
    token_type: str = Field("bearer", alias="tokenType")
    refresh_token: Optional[str] = Field(None, alias="refreshToken")
