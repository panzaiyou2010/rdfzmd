from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

from .points_voucher import PointsVoucherDetail
from .response import CamelModel


class PointsBalanceResponse(BaseModel):
    """积分余额响应"""
    balance: int = Field(..., description="当前积分余额")


class PointsRecordBase(BaseModel):
    """积分记录基础模型"""
    amount: int = Field(..., description="积分变动数量")
    type: str = Field(..., description="积分类型")
    description: str = Field(..., description="变动描述")
    balance_after: int = Field(..., description="变动后余额")


class PointsRecord(PointsRecordBase):
    """积分记录"""
    id: str = Field(..., description="记录ID")
    created_at: datetime = Field(..., description="创建时间")
    
    class Config:
        from_attributes = True


class PointsRecordList(BaseModel):
    """积分记录列表"""
    items: list[PointsRecord] = Field(default_factory=list)
    total: int = Field(0, description="总记录数")
    page: int = Field(1, description="当前页码")
    limit: int = Field(10, description="每页大小")
    total_pages: int = Field(0, description="总页数")


class PointsOperation(BaseModel):
    """积分操作"""
    amount: int = Field(..., description="积分数量")
    type: str = Field(..., description="操作类型")
    description: str = Field(..., description="操作描述")


class PointsVoucherRedeemRequest(CamelModel):
    """积分券兑换请求"""
    code: str = Field(..., description="积分券兑换码")


class PointsVoucherRedeemResponse(CamelModel):
    """积分券兑换响应"""
    voucher: PointsVoucherDetail = Field(..., description="积分券详情")
    added_points: int = Field(..., alias="addedPoints", description="增加的积分数量")
    balance: int = Field(..., description="兑换后的积分余额")