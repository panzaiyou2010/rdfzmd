from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from ..repositories.points_repository import points_repository
from ..schemas.points import PointsRecordList, PointsRecord as PointsRecordSchema


class PointsService:
    
    async def get_balance(self, db: AsyncSession, user_id: str) -> int:
        """获取用户积分余额"""
        return await points_repository.get_balance(db, user_id)

    async def get_available_balance(self, db: AsyncSession, user_id: str) -> int:
        """获取可用积分（扣除冻结额）"""
        return await points_repository.get_available_balance(db, user_id)
    
    async def add_points(
        self, 
        db: AsyncSession, 
        user_id: str, 
        amount: int, 
        type: str = "manual", 
        description: str = "管理员添加"
    ) -> PointsRecordSchema:
        """增加积分"""
        record = await points_repository.add_points(db, user_id, amount, type, description)
        return PointsRecordSchema.model_validate(record)
    
    async def deduct_points(
        self, 
        db: AsyncSession, 
        user_id: str, 
        amount: int, 
        type: str = "manual", 
        description: str = "管理员扣除"
    ) -> Optional[PointsRecordSchema]:
        """扣除积分"""
        record = await points_repository.deduct_points(db, user_id, amount, type, description)
        if record:
            return PointsRecordSchema.model_validate(record)
        return None
    
    async def get_records(
        self, 
        db: AsyncSession, 
        user_id: str, 
        page: int = 1, 
        limit: int = 10,
        type: Optional[str] = None
    ) -> PointsRecordList:
        """获取积分记录"""
        records, total = await points_repository.get_records(db, user_id, page, limit, type)
        
        total_pages = (total + limit - 1) // limit if total > 0 else 0
        
        return PointsRecordList(
            items=[PointsRecordSchema.model_validate(record) for record in records],
            total=total,
            page=page,
            limit=limit,
            total_pages=total_pages
        )

    async def get_recent_records(
        self,
        db: AsyncSession,
        user_id: str,
        limit: int = 10,
        type: Optional[str] = None
    ) -> list[PointsRecordSchema]:
        """获取最近的积分记录列表。"""
        records = await points_repository.get_recent_records(db, user_id, limit, type)
        return [PointsRecordSchema.model_validate(record) for record in records]

    async def get_summary(self, db: AsyncSession, user_id: str) -> dict[str, int]:
        """获取积分相关统计数据。"""
        return await points_repository.get_summary(db, user_id)
    
    async def signin_reward(self, db: AsyncSession, user_id: str) -> PointsRecordSchema:
        """签到奖励"""
        return await self.add_points(db, user_id, 10, "signin", "每日签到奖励")
    
    async def task_reward(
        self, 
        db: AsyncSession, 
        user_id: str, 
        task_name: str, 
        reward_amount: int
    ) -> PointsRecordSchema:
        """任务奖励"""
        description = f"完成任务：{task_name}"
        return await self.add_points(db, user_id, reward_amount, "task", description)

    async def freeze_points(
        self,
        db: AsyncSession,
        user_id: str,
        amount: int,
        *,
        type: str = "event_reward_freeze",
        description: str = "冻结积分",
        commit: bool = True,
    ) -> Optional[PointsRecordSchema]:
        record = await points_repository.freeze_points(
            db,
            user_id,
            amount,
            type=type,
            description=description,
            commit=commit,
        )
        if record:
            return PointsRecordSchema.model_validate(record)
        return None

    async def unfreeze_points(
        self,
        db: AsyncSession,
        user_id: str,
        amount: int,
        *,
        type: str = "event_reward_unfreeze",
        description: str = "释放冻结积分",
        commit: bool = True,
    ) -> Optional[PointsRecordSchema]:
        record = await points_repository.unfreeze_points(
            db,
            user_id,
            amount,
            type=type,
            description=description,
            commit=commit,
        )
        if record:
            return PointsRecordSchema.model_validate(record)
        return None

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
    ) -> Optional[tuple[PointsRecordSchema, PointsRecordSchema]]:
        result = await points_repository.transfer_between_users(
            db,
            from_user_id,
            to_user_id,
            amount,
            type_out=type_out,
            type_in=type_in,
            description_out=description_out,
            description_in=description_in,
            unfreeze_amount=unfreeze_amount,
            commit=commit,
        )
        if not result:
            return None
        out_record, in_record = result
        return (
            PointsRecordSchema.model_validate(out_record),
            PointsRecordSchema.model_validate(in_record),
        )


points_service = PointsService()