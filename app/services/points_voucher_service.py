from __future__ import annotations

import base64
import secrets
from datetime import datetime, timezone
from io import BytesIO
from typing import Sequence

import qrcode
from qrcode.constants import ERROR_CORRECT_M
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.points_voucher import PointsVoucher, PointsVoucherStatus
from ..repositories.points_voucher_repository import points_voucher_repository
from ..repositories.points_repository import points_repository
from ..schemas.points_voucher import (
    PointsVoucherBase,
    PointsVoucherBatchCreate,
    PointsVoucherCreate,
    PointsVoucherDetail,
    PointsVoucherList,
)
from ..schemas.response import Pagination


class PointsVoucherService:
    MAX_BATCH_QUANTITY = 200

    @staticmethod
    def _normalize_datetime(value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    @staticmethod
    def _generate_qr_code_image(payload: str) -> str:
        qr = qrcode.QRCode(
            version=None,
            error_correction=ERROR_CORRECT_M,
            box_size=6,
            border=2,
        )
        qr.add_data(payload)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buffer = BytesIO()
        img.save(buffer, format="PNG")
        encoded = base64.b64encode(buffer.getvalue()).decode("utf-8")
        return f"data:image/png;base64,{encoded}"

    async def _generate_unique_code(self, db: AsyncSession, length: int = 12) -> str:
        alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
        for _ in range(20):
            code = "".join(secrets.choice(alphabet) for _ in range(length))
            existing = await points_voucher_repository.get_by_code(db, code)
            if not existing:
                return code
        raise ValueError("无法生成唯一的积分券编码，请稍后重试")

    async def create_voucher(
        self,
        db: AsyncSession,
        *,
        data: PointsVoucherCreate,
        created_by: str,
    ) -> PointsVoucherDetail:
        expires_at = self._normalize_datetime(data.expires_at)
        if expires_at and expires_at <= datetime.now(timezone.utc):
            raise ValueError("过期时间必须在当前时间之后")

        code = await self._generate_unique_code(db)
        qr_payload = code
        qr_image = self._generate_qr_code_image(qr_payload)

        voucher = PointsVoucher(
            code=code,
            value=data.value,
            expires_at=expires_at,
            batch_id=data.batch_id,
            created_by=created_by,
            qr_code_image=qr_image,
        )
        voucher = await points_voucher_repository.create(db, voucher)
        return PointsVoucherDetail.model_validate(voucher)

    async def create_vouchers_batch(
        self,
        db: AsyncSession,
        *,
        data: PointsVoucherBatchCreate,
        created_by: str,
    ) -> Sequence[PointsVoucherBase]:
        if data.quantity > self.MAX_BATCH_QUANTITY:
            raise ValueError(f"批量生成数量不能超过{self.MAX_BATCH_QUANTITY}")
        expires_at = self._normalize_datetime(data.expires_at)
        if expires_at and expires_at <= datetime.now(timezone.utc):
            raise ValueError("过期时间必须在当前时间之后")

        batch_id = data.batch_id or datetime.now(timezone.utc).strftime("BATCH%Y%m%d%H%M%S%f")
        vouchers: list[PointsVoucher] = []
        for _ in range(data.quantity):
            code = await self._generate_unique_code(db)
            qr_image = self._generate_qr_code_image(code)
            vouchers.append(
                PointsVoucher(
                    code=code,
                    value=data.value,
                    expires_at=expires_at,
                    batch_id=batch_id,
                    created_by=created_by,
                    qr_code_image=qr_image,
                )
            )
        vouchers = list(await points_voucher_repository.create_bulk(db, vouchers))
        return [PointsVoucherBase.model_validate(v) for v in vouchers]

    async def list_vouchers(
        self,
        db: AsyncSession,
        *,
        page: int,
        limit: int,
        status: str | None = None,
        batch_id: str | None = None,
        search: str | None = None,
    ) -> PointsVoucherList:
        vouchers, total = await points_voucher_repository.list(
            db,
            page=page,
            limit=limit,
            status=status,
            batch_id=batch_id,
            search=search,
        )
        pagination = Pagination(
            page=page,
            limit=limit,
            total=total,
            total_pages=(total + limit - 1) // limit if total else 0,
        )
        items = [PointsVoucherBase.model_validate(v) for v in vouchers]
        return PointsVoucherList(items=items, pagination=pagination)

    async def get_voucher(self, db: AsyncSession, voucher_id: str) -> PointsVoucherDetail | None:
        voucher = await points_voucher_repository.get(db, voucher_id)
        if not voucher:
            return None
        return PointsVoucherDetail.model_validate(voucher)

    async def disable_voucher(self, db: AsyncSession, voucher_id: str) -> PointsVoucherDetail:
        voucher = await points_voucher_repository.get(db, voucher_id)
        if not voucher:
            raise ValueError("积分券不存在")
        if voucher.status == PointsVoucherStatus.REDEEMED.value:
            raise ValueError("积分券已被兑换，无法禁用")
        voucher = await points_voucher_repository.update_status(db, voucher, PointsVoucherStatus.DISABLED)
        return PointsVoucherDetail.model_validate(voucher)

    async def enable_voucher(self, db: AsyncSession, voucher_id: str) -> PointsVoucherDetail:
        voucher = await points_voucher_repository.get(db, voucher_id)
        if not voucher:
            raise ValueError("积分券不存在")
        if voucher.status == PointsVoucherStatus.REDEEMED.value:
            raise ValueError("积分券已被兑换，无法启用")
        voucher = await points_voucher_repository.update_status(db, voucher, PointsVoucherStatus.ACTIVE)
        return PointsVoucherDetail.model_validate(voucher)

    async def delete_voucher(self, db: AsyncSession, voucher_id: str) -> None:
        voucher = await points_voucher_repository.get(db, voucher_id)
        if not voucher:
            raise ValueError("积分券不存在")
        if voucher.status == PointsVoucherStatus.REDEEMED.value:
            raise ValueError("积分券已被兑换，无法删除")
        await points_voucher_repository.soft_delete(db, voucher)

    async def redeem_voucher(
        self,
        db: AsyncSession,
        *,
        code: str,
        user_id: str,
    ) -> tuple[PointsVoucherDetail, int]:
        voucher = await points_voucher_repository.get_by_code(db, code.upper().strip())
        if not voucher or voucher.deleted_at is not None:
            raise ValueError("积分券不存在或已失效")
        if voucher.status != PointsVoucherStatus.ACTIVE.value:
            raise ValueError("积分券状态不可用")
        normalized_expires_at = self._normalize_datetime(voucher.expires_at)
        if normalized_expires_at and normalized_expires_at <= datetime.now(timezone.utc):
            raise ValueError("积分券已过期")
        if voucher.redeemed_by:
            raise ValueError("积分券已被使用")

        record = await points_repository.add_points(
            db,
            user_id,
            voucher.value,
            "voucher_redeem",
            f"兑换积分券 {voucher.code}",
        )
        voucher = await points_voucher_repository.mark_redeemed(db, voucher, user_id)
        return PointsVoucherDetail.model_validate(voucher), record.balance_after


points_voucher_service = PointsVoucherService()
