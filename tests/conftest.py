import asyncio

from app.core.database import AsyncSessionLocal
from app.core.security import get_password_hash
from app.models.user import User
from app.repositories.user_repository import user_repository

BASE = "/rdfz-md-server"

ADMIN_EMAIL = "admin@example.com"
ADMIN_PASSWORD = "admin123"


async def _ensure_admin_user() -> None:
	async with AsyncSessionLocal() as session:
		admin = await user_repository.get_by_email(session, ADMIN_EMAIL)
		if not admin:
			admin = User(
				username="admin",
				email=ADMIN_EMAIL,
				password_hash=get_password_hash(ADMIN_PASSWORD),
				role="super_admin",  # 设为超级管理员
				is_verified=True,
				is_active=True,
			)
			await user_repository.create(session, admin)
		else:
			admin.password_hash = get_password_hash(ADMIN_PASSWORD)
			admin.role = "super_admin"  # 设为超级管理员
			admin.is_verified = True
			admin.is_active = True
			admin.is_deleted = False
			admin.deleted_at = None
			await user_repository.save(session, admin)


def pytest_sessionstart(session) -> None:  # type: ignore[unused-argument]
	try:
		asyncio.run(_ensure_admin_user())
	except RuntimeError:
		loop = asyncio.new_event_loop()
		try:
			loop.run_until_complete(_ensure_admin_user())
		finally:
			loop.close()
		asyncio.set_event_loop(None)
