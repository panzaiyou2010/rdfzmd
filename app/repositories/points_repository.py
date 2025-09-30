from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import Optional, Sequence
from datetime import datetime, timezone
from ..models.points import PointsAccount, PointsRecord
from ..models.user import User


class PointsRepository:
    
    async def get_or_create_account(self, db: AsyncSession, user_id: str) -> PointsAccount:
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
            await db.commit()
            await db.refresh(account)
        
        return account
    
    async def get_balance(self, db: AsyncSession, user_id: str) -> int:
        """获取用户积分余额"""
        account = await self.get_or_create_account(db, user_id)
        return account.balance
    
    async def add_points(
        self, 
        db: AsyncSession, 
        user_id: str, 
        amount: int, 
        type: str, 
        description: str
    ) -> PointsRecord:
        """增加积分"""
        account = await self.get_or_create_account(db, user_id)
        
        # 更新余额
        account.balance += amount
        new_balance = account.balance
        
        # 创建记录
        record = PointsRecord(
            account_id=account.id,
            amount=amount,
            type=type,
            description=description,
            balance_after=new_balance
        )
        
        db.add(record)
        await db.commit()
        await db.refresh(record)
        
        return record
    
    async def deduct_points(
        self, 
        db: AsyncSession, 
        user_id: str, 
        amount: int, 
        type: str, 
        description: str
    ) -> Optional[PointsRecord]:
        """扣除积分（余额不足时返回None）"""
        account = await self.get_or_create_account(db, user_id)
        
        if account.balance < amount:
            return None  # 余额不足
        
        # 更新余额
        account.balance -= amount
        new_balance = account.balance
        
        # 创建记录
        record = PointsRecord(
            account_id=account.id,
            amount=-amount,  # 负数表示扣除
            type=type,
            description=description,
            balance_after=new_balance
        )
        
        db.add(record)
        await db.commit()
        await db.refresh(record)
        
        return record
    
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