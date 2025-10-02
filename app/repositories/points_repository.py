from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import Optional, Sequence, Tuple

from ..models.points import PointsAccount, PointsRecord


class PointsRepository:
    
    async def get_or_create_account(
        self,
        db: AsyncSession,
        user_id: str,
        *,
        commit: bool = True,
    ) -> PointsAccount:
        """获取或创建用户积分账户"""
        # 先尝试获取现有账户
        result = await db.execute(
            select(PointsAccount).where(PointsAccount.user_id == user_id)
        )
        account = result.scalar_one_or_none()
        
        if not account:
            # 创建新账户
            account = PointsAccount(user_id=user_id, balance=0)
            db.add(account)
            if commit:
                await db.commit()
                await db.refresh(account)
            else:
                await db.flush()
        
        return account
    
    async def get_balance(self, db: AsyncSession, user_id: str) -> int:
        """获取用户积分余额"""
        account = await self.get_or_create_account(db, user_id)
        return account.balance

    async def get_available_balance(self, db: AsyncSession, user_id: str) -> int:
        """获取可用积分（扣除冻结余额）"""
        account = await self.get_or_create_account(db, user_id)
        return account.balance - account.frozen_balance
    
    async def add_points(
        self,
        db: AsyncSession,
        user_id: str,
        amount: int,
        type: str,
        description: str,
        *,
        commit: bool = True,
    ) -> PointsRecord:
        """增加积分"""
        if amount < 0:
            raise ValueError("amount must be non-negative")

        account = await self.get_or_create_account(db, user_id, commit=False)

        account.balance += amount
        new_balance = account.balance

        record = PointsRecord(
            account_id=account.id,
            amount=amount,
            type=type,
            description=description,
            balance_after=new_balance,
        )

        db.add(record)
        if commit:
            await db.commit()
            await db.refresh(record)
        else:
            await db.flush()

        return record

    async def deduct_points(
        self,
        db: AsyncSession,
        user_id: str,
        amount: int,
        type: str,
        description: str,
        *,
        commit: bool = True,
    ) -> Optional[PointsRecord]:
        """扣除积分（余额不足时返回None）"""
        if amount < 0:
            raise ValueError("amount must be non-negative")

        account = await self.get_or_create_account(db, user_id, commit=False)

        available = account.balance - account.frozen_balance
        if available < amount:
            return None  # 余额不足

        account.balance -= amount
        new_balance = account.balance

        record = PointsRecord(
            account_id=account.id,
            amount=-amount,
            type=type,
            description=description,
            balance_after=new_balance,
        )

        db.add(record)
        if commit:
            await db.commit()
            await db.refresh(record)
        else:
            await db.flush()

        return record
    
    async def freeze_points(
        self,
        db: AsyncSession,
        user_id: str,
        amount: int,
        *,
        type: str = "event_reward_freeze",
        description: str = "冻结积分",
        commit: bool = True,
    ) -> Optional[PointsRecord]:
        """冻结积分（占用可用余额），成功时返回记录，失败返回None"""
        if amount <= 0:
            raise ValueError("amount must be positive")

        account = await self.get_or_create_account(db, user_id, commit=False)
        available = account.balance - account.frozen_balance
        if available < amount:
            return None

        account.frozen_balance += amount

        record = PointsRecord(
            account_id=account.id,
            amount=0,
            type=type,
            description=description,
            balance_after=account.balance,
        )

        db.add(record)
        if commit:
            await db.commit()
            await db.refresh(record)
        else:
            await db.flush()

        return record

    async def unfreeze_points(
        self,
        db: AsyncSession,
        user_id: str,
        amount: int,
        *,
        type: str = "event_reward_unfreeze",
        description: str = "释放冻结积分",
        commit: bool = True,
    ) -> Optional[PointsRecord]:
        """释放冻结积分，返回记录，若没有可释放金额则返回None"""
        if amount <= 0:
            raise ValueError("amount must be positive")

        account = await self.get_or_create_account(db, user_id, commit=False)
        if account.frozen_balance <= 0:
            return None

        release_amount = min(amount, account.frozen_balance)
        account.frozen_balance -= release_amount

        record = PointsRecord(
            account_id=account.id,
            amount=0,
            type=type,
            description=description,
            balance_after=account.balance,
        )

        db.add(record)
        if commit:
            await db.commit()
            await db.refresh(record)
        else:
            await db.flush()

        return record

    async def transfer_between_users(
        self,
        db: AsyncSession,
        from_user_id: str,
        to_user_id: str,
        amount: int,
        *,
        type_out: str,
        type_in: str,
        description_out: str,
        description_in: str,
        unfreeze_amount: int = 0,
        commit: bool = True,
    ) -> Optional[Tuple[PointsRecord, PointsRecord]]:
        """在两个用户之间转账积分，成功返回出入账记录"""
        if amount <= 0:
            raise ValueError("amount must be positive")

        if unfreeze_amount < 0:
            raise ValueError("unfreeze_amount must be non-negative")

        from_account = await self.get_or_create_account(db, from_user_id, commit=False)
        to_account = await self.get_or_create_account(db, to_user_id, commit=False)

        if unfreeze_amount:
            if from_account.frozen_balance < unfreeze_amount:
                return None
            from_account.frozen_balance -= unfreeze_amount

        available = from_account.balance - from_account.frozen_balance
        if available < amount:
            return None

        from_account.balance -= amount
        to_account.balance += amount

        record_out = PointsRecord(
            account_id=from_account.id,
            amount=-amount,
            type=type_out,
            description=description_out,
            balance_after=from_account.balance,
        )
        record_in = PointsRecord(
            account_id=to_account.id,
            amount=amount,
            type=type_in,
            description=description_in,
            balance_after=to_account.balance,
        )

        db.add_all([record_out, record_in])
        if commit:
            await db.commit()
            await db.refresh(record_out)
            await db.refresh(record_in)
        else:
            await db.flush()

        return record_out, record_in

    async def get_records(
        self, 
        db: AsyncSession, 
        user_id: str, 
        page: int = 1, 
        limit: int = 10,
        type: Optional[str] = None
    ) -> tuple[Sequence[PointsRecord], int]:
        """获取积分记录"""
        account = await self.get_or_create_account(db, user_id)
        
        # 构建查询条件
        query = select(PointsRecord).where(PointsRecord.account_id == account.id)
        
        if type:
            query = query.where(PointsRecord.type == type)
        
        # 排序和分页
        query = query.order_by(PointsRecord.created_at.desc())
        query = query.offset((page - 1) * limit).limit(limit)
        
        # 执行查询
        result = await db.execute(query)
        records = result.scalars().all()
        
        # 获取总数
        count_query = select(func.count()).select_from(PointsRecord).where(
            PointsRecord.account_id == account.id
        )
        if type:
            count_query = count_query.where(PointsRecord.type == type)
        
        total_result = await db.execute(count_query)
        total = total_result.scalar_one()
        
        return records, total

    async def get_recent_records(
        self,
        db: AsyncSession,
        user_id: str,
        limit: int = 10,
        type: Optional[str] = None
    ) -> Sequence[PointsRecord]:
        """获取最近的积分记录（不分页）。"""
        account = await self.get_or_create_account(db, user_id)

        query = select(PointsRecord).where(PointsRecord.account_id == account.id)

        if type:
            query = query.where(PointsRecord.type == type)

        query = query.order_by(PointsRecord.created_at.desc()).limit(limit)

        result = await db.execute(query)
        return result.scalars().all()

    async def get_summary(self, db: AsyncSession, user_id: str) -> dict[str, int]:
        """获取积分的累计统计信息。"""
        account = await self.get_or_create_account(db, user_id)

        earned_stmt = (
            select(func.coalesce(func.sum(PointsRecord.amount), 0))
            .where(PointsRecord.account_id == account.id, PointsRecord.amount > 0)
        )
        spent_stmt = (
            select(func.coalesce(func.sum(PointsRecord.amount), 0))
            .where(PointsRecord.account_id == account.id, PointsRecord.amount < 0)
        )
        count_stmt = (
            select(func.count())
            .select_from(PointsRecord)
            .where(PointsRecord.account_id == account.id)
        )
        completed_stmt = (
            select(func.count())
            .select_from(PointsRecord)
            .where(PointsRecord.account_id == account.id, PointsRecord.amount > 0)
        )

        earned = (await db.execute(earned_stmt)).scalar_one() or 0
        spent_raw = (await db.execute(spent_stmt)).scalar_one() or 0
        total_records = (await db.execute(count_stmt)).scalar_one() or 0
        completed = (await db.execute(completed_stmt)).scalar_one() or 0

        return {
            "balance": account.balance,
            "total_points": account.balance,
            "total_earned_points": earned,
            "total_spent_points": abs(spent_raw),
            "total_activities": total_records,
            "completed_activities": completed,
        }


points_repository = PointsRepository()