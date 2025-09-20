from pydantic import BaseModel, Field, ConfigDict
from typing import Optional

class RefreshTokenRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    refresh_token: str = Field(..., alias="refreshToken")

class RefreshTokenResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    access_token: str = Field(..., alias="accessToken")
    token_type: str = Field("bearer", alias="tokenType")
    refresh_token: Optional[str] = Field(None, alias="refreshToken")
