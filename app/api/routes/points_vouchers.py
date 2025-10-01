from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from ...api.deps import get_current_super_admin
from ...core.database import get_db
from ...schemas.points_voucher import (
    PointsVoucherBase,
    PointsVoucherBatchCreate,
    PointsVoucherCreate,
    PointsVoucherDetail,
    PointsVoucherList,
)
from ...schemas.response import ApiResponse
from ...services.points_voucher_service import points_voucher_service

router = APIRouter(prefix="/admin/points/vouchers", tags=["points-vouchers"])


@router.post("", response_model=ApiResponse[PointsVoucherDetail])
async def create_points_voucher(
    payload: PointsVoucherCreate,
    db: AsyncSession = Depends(get_db),
    current_admin=Depends(get_current_super_admin),
):
    try:
        voucher = await points_voucher_service.create_voucher(
            db,
            data=payload,
            created_by=current_admin.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(code=0, message="积分券创建成功", data=voucher)


@router.post("/batch", response_model=ApiResponse[list[PointsVoucherBase]])
async def create_points_vouchers_batch(
    payload: PointsVoucherBatchCreate,
    db: AsyncSession = Depends(get_db),
    current_admin=Depends(get_current_super_admin),
):
    try:
        vouchers = await points_voucher_service.create_vouchers_batch(
            db,
            data=payload,
            created_by=current_admin.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(code=0, message="批量生成积分券成功", data=list(vouchers))


@router.get("", response_model=ApiResponse[PointsVoucherList])
async def list_points_vouchers(
    page: int = Query(1, ge=1, description="页码"),
    limit: int = Query(20, ge=1, le=200, description="每页数量"),
    status: str | None = Query(None, description="状态筛选"),
    batch_id: str | None = Query(None, alias="batchId", description="批次ID"),
    search: str | None = Query(None, description="按编码或批次模糊搜索"),
    db: AsyncSession = Depends(get_db),
    current_admin=Depends(get_current_super_admin),
):
    vouchers = await points_voucher_service.list_vouchers(
        db,
        page=page,
        limit=limit,
        status=status,
        batch_id=batch_id,
        search=search,
    )
    return ApiResponse(code=0, message="OK", data=vouchers)


@router.get("/{voucher_id}", response_model=ApiResponse[PointsVoucherDetail])
async def get_points_voucher(
    voucher_id: str,
    db: AsyncSession = Depends(get_db),
    current_admin=Depends(get_current_super_admin),
):
    voucher = await points_voucher_service.get_voucher(db, voucher_id)
    if not voucher:
        raise HTTPException(status_code=404, detail="积分券不存在")
    return ApiResponse(code=0, message="OK", data=voucher)


@router.post("/{voucher_id}/disable", response_model=ApiResponse[PointsVoucherDetail])
async def disable_points_voucher(
    voucher_id: str,
    db: AsyncSession = Depends(get_db),
    current_admin=Depends(get_current_super_admin),
):
    try:
        voucher = await points_voucher_service.disable_voucher(db, voucher_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(code=0, message="积分券已禁用", data=voucher)


@router.post("/{voucher_id}/enable", response_model=ApiResponse[PointsVoucherDetail])
async def enable_points_voucher(
    voucher_id: str,
    db: AsyncSession = Depends(get_db),
    current_admin=Depends(get_current_super_admin),
):
    try:
        voucher = await points_voucher_service.enable_voucher(db, voucher_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(code=0, message="积分券已启用", data=voucher)


@router.delete("/{voucher_id}", response_model=ApiResponse[dict])
async def delete_points_voucher(
    voucher_id: str,
    db: AsyncSession = Depends(get_db),
    current_admin=Depends(get_current_super_admin),
):
    try:
        await points_voucher_service.delete_voucher(db, voucher_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(code=0, message="积分券已删除", data={"voucherId": voucher_id})
