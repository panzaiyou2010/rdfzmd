from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from ..models.refresh_token import RefreshToken
from typing import Optional

class RefreshTokenRepository:
    async def create(self, db: AsyncSession, token: RefreshToken) -> RefreshToken:
        db.add(token)
        await db.commit()
        await db.refresh(token)
        return token

    async def get_by_hash(self, db: AsyncSession, token_hash: str) -> Optional[RefreshToken]:
        res = await db.execute(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
        return res.scalar_one_or_none()

    async def delete(self, db: AsyncSession, token: RefreshToken):
        await db.delete(token)
        await db.commit()

refresh_token_repository = RefreshTokenRepository()
