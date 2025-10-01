from __future__ import annotations

from datetime import datetime
from typing import Optional, Sequence, Tuple

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.points_voucher import PointsVoucher, PointsVoucherStatus


class PointsVoucherRepository:
    async def create(self, db: AsyncSession, voucher: PointsVoucher) -> PointsVoucher:
        db.add(voucher)
        await db.commit()
        await db.refresh(voucher)
        return voucher

    async def create_bulk(self, db: AsyncSession, vouchers: Sequence[PointsVoucher]) -> Sequence[PointsVoucher]:
        db.add_all(vouchers)
        await db.commit()
        for voucher in vouchers:
            await db.refresh(voucher)
        return vouchers

    async def get(self, db: AsyncSession, voucher_id: str, *, include_deleted: bool = False) -> Optional[PointsVoucher]:
        stmt = select(PointsVoucher).where(PointsVoucher.id == voucher_id)
        if not include_deleted:
            stmt = stmt.where(PointsVoucher.deleted_at.is_(None))
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_code(self, db: AsyncSession, code: str) -> Optional[PointsVoucher]:
        stmt = select(PointsVoucher).where(
            PointsVoucher.code == code,
            PointsVoucher.deleted_at.is_(None),
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def list(
        self,
        db: AsyncSession,
        *,
        page: int = 1,
        limit: int = 20,
        status: Optional[str] = None,
        batch_id: Optional[str] = None,
        created_by: Optional[str] = None,
        search: Optional[str] = None,
        include_deleted: bool = False,
    ) -> Tuple[Sequence[PointsVoucher], int]:
        stmt = select(PointsVoucher)
        if not include_deleted:
            stmt = stmt.where(PointsVoucher.deleted_at.is_(None))
        if status and status.lower() != "all":
            stmt = stmt.where(PointsVoucher.status == status)
        if batch_id:
            stmt = stmt.where(PointsVoucher.batch_id == batch_id)
        if created_by:
            stmt = stmt.where(PointsVoucher.created_by == created_by)
        if search:
            keyword = f"%{search.strip()}%"
            stmt = stmt.where(or_(PointsVoucher.code.ilike(keyword), PointsVoucher.batch_id.ilike(keyword)))

        stmt = stmt.order_by(PointsVoucher.created_at.desc())
        stmt = stmt.offset((page - 1) * limit).limit(limit)
        result = await db.execute(stmt)
        items = result.scalars().all()

        count_stmt = select(func.count()).select_from(PointsVoucher)
        if not include_deleted:
            count_stmt = count_stmt.where(PointsVoucher.deleted_at.is_(None))
        if status and status.lower() != "all":
            count_stmt = count_stmt.where(PointsVoucher.status == status)
        if batch_id:
            count_stmt = count_stmt.where(PointsVoucher.batch_id == batch_id)
        if created_by:
            count_stmt = count_stmt.where(PointsVoucher.created_by == created_by)
        if search:
            keyword = f"%{search.strip()}%"
            count_stmt = count_stmt.where(or_(PointsVoucher.code.ilike(keyword), PointsVoucher.batch_id.ilike(keyword)))
        total = (await db.execute(count_stmt)).scalar_one()
        return items, total

    async def update_status(self, db: AsyncSession, voucher: PointsVoucher, status: PointsVoucherStatus) -> PointsVoucher:
        voucher.status = status.value
        await db.commit()
        await db.refresh(voucher)
        return voucher

    async def soft_delete(self, db: AsyncSession, voucher: PointsVoucher) -> None:
        voucher.deleted_at = datetime.utcnow()
        await db.commit()

    async def mark_redeemed(self, db: AsyncSession, voucher: PointsVoucher, user_id: str) -> PointsVoucher:
        voucher.status = PointsVoucherStatus.REDEEMED.value
        voucher.redeemed_by = user_id
        voucher.redeemed_at = datetime.utcnow()
        await db.commit()
        await db.refresh(voucher)
        return voucher


points_voucher_repository = PointsVoucherRepository()
