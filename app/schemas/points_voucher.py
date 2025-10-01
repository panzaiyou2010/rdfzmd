from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import Field, PositiveInt

from .response import CamelModel, Pagination


class PointsVoucherBase(CamelModel):
    id: str
    code: str
    value: int
    status: str
    batch_id: Optional[str] = Field(None, alias="batchId")
    qr_code_image: Optional[str] = Field(None, alias="qrCodeImage")
    expires_at: Optional[datetime] = Field(None, alias="expiresAt")
    created_by: Optional[str] = Field(None, alias="createdBy")
    redeemed_by: Optional[str] = Field(None, alias="redeemedBy")
    redeemed_at: Optional[datetime] = Field(None, alias="redeemedAt")
    created_at: datetime = Field(..., alias="createdAt")
    updated_at: datetime = Field(..., alias="updatedAt")


class PointsVoucherDetail(PointsVoucherBase):
    pass


class PointsVoucherCreate(CamelModel):
    value: PositiveInt
    expires_at: Optional[datetime] = Field(None, alias="expiresAt")
    batch_id: Optional[str] = Field(None, alias="batchId")


class PointsVoucherBatchCreate(PointsVoucherCreate):
    quantity: PositiveInt = Field(..., alias="quantity")


class PointsVoucherList(CamelModel):
    items: list[PointsVoucherBase]
    pagination: Pagination


class PointsVoucherListQuery(CamelModel):
    status: Optional[str] = None
    batch_id: Optional[str] = Field(None, alias="batchId")
    search: Optional[str] = None
    page: int = 1
    limit: int = 20


class PointsVoucherStatusChange(CamelModel):
    status: str
