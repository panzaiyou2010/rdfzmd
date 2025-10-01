from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from ...core.database import get_db
from ...api.deps import get_current_user, get_current_admin
from ...services.points_service import points_service
from ...services.points_voucher_service import points_voucher_service
from ...schemas.points import (
    PointsBalanceResponse,
    PointsRecordList,
    PointsOperation,
    PointsVoucherRedeemRequest,
    PointsVoucherRedeemResponse,
)
from ...schemas.response import ApiResponse

router = APIRouter(prefix="/users/me/points", tags=["points"])


@router.get("/balance", response_model=ApiResponse[PointsBalanceResponse])
async def get_points_balance(
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """获取当前用户积分余额"""
    balance = await points_service.get_balance(db, current_user.id)
    return {
        "code": 0,
        "message": "OK",
        "data": PointsBalanceResponse(balance=balance)
    }


@router.get("/records", response_model=ApiResponse[PointsRecordList])
async def get_points_records(
    page: int = Query(1, ge=1, description="页码"),
    limit: int = Query(10, ge=1, le=100, description="每页数量"),
    type: Optional[str] = Query(None, description="记录类型筛选"),
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """获取当前用户积分记录"""
    records = await points_service.get_records(db, current_user.id, page, limit, type)
    return {
        "code": 0,
        "message": "OK",
        "data": records
    }


@router.post("/signin", response_model=ApiResponse[dict])
async def daily_signin(
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """每日签到"""
    try:
        record = await points_service.signin_reward(db, current_user.id)
        return {
            "code": 0,
            "message": "签到成功！",
            "data": {
                "reward": 10,
                "balance": record.balance_after
            }
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/redeem", response_model=ApiResponse[PointsVoucherRedeemResponse])
async def redeem_points_voucher(
    payload: PointsVoucherRedeemRequest,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user),
):
    try:
        voucher, balance = await points_voucher_service.redeem_voucher(
            db,
            code=payload.code,
            user_id=current_user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    response = PointsVoucherRedeemResponse(
        voucher=voucher,
        added_points=voucher.value,
        balance=balance,
    )
    return ApiResponse(code=0, message="积分券兑换成功", data=response)


# 管理员积分操作路由
admin_router = APIRouter(prefix="/users", tags=["admin-points"])


@admin_router.post("/{user_id}/points/add", response_model=ApiResponse[dict])
async def add_user_points(
    user_id: str,
    operation: PointsOperation,
    db: AsyncSession = Depends(get_db),
    current_admin = Depends(get_current_admin)
):
    """管理员给用户增加积分"""
    record = await points_service.add_points(
        db, user_id, operation.amount, operation.type, operation.description
    )
    return {
        "code": 0,
        "message": "积分添加成功",
        "data": {
            "amount": operation.amount,
            "balance": record.balance_after
        }
    }


@admin_router.post("/{user_id}/points/deduct", response_model=ApiResponse[dict])
async def deduct_user_points(
    user_id: str,
    operation: PointsOperation,
    db: AsyncSession = Depends(get_db),
    current_admin = Depends(get_current_admin)
):
    """管理员扣除用户积分"""
    record = await points_service.deduct_points(
        db, user_id, operation.amount, operation.type, operation.description
    )
    
    if not record:
        raise HTTPException(status_code=400, detail="用户积分余额不足")
    
    return {
        "code": 0,
        "message": "积分扣除成功",
        "data": {
            "amount": operation.amount,
            "balance": record.balance_after
        }
    }