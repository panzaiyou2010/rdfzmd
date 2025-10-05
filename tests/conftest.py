import asyncio

from sqlalchemy import text

from app.core.database import AsyncSessionLocal, engine
from app.core.security import get_password_hash
from app.models.event import EventRewardTransaction
from app.models.forum import ForumPost, ForumComment
from app.models.user import User
from app.repositories.user_repository import user_repository

BASE = "/rdfz-md-server"

ADMIN_EMAIL = "admin@example.com"
ADMIN_PASSWORD = "admin123"


async def _ensure_schema() -> None:
	async with AsyncSessionLocal() as session:
		# events table columns
		result = await session.execute(text("PRAGMA table_info(events)"))
		event_columns = {row[1] for row in result.all()}
		alter_statements = []
		if "enable_points_reward" not in event_columns:
			alter_statements.append("ALTER TABLE events ADD COLUMN enable_points_reward BOOLEAN NOT NULL DEFAULT 0")
		if "reward_base_points" not in event_columns:
			alter_statements.append("ALTER TABLE events ADD COLUMN reward_base_points INTEGER NOT NULL DEFAULT 0")
		if "reward_grade_scheme" not in event_columns:
			alter_statements.append("ALTER TABLE events ADD COLUMN reward_grade_scheme TEXT DEFAULT '[]'")
		if "reward_return_policy" not in event_columns:
			alter_statements.append("ALTER TABLE events ADD COLUMN reward_return_policy TEXT")
		if "reward_frozen_points" not in event_columns:
			alter_statements.append("ALTER TABLE events ADD COLUMN reward_frozen_points INTEGER NOT NULL DEFAULT 0")

		for stmt in alter_statements:
			await session.execute(text(stmt))

		# event_participants table columns
		result = await session.execute(text("PRAGMA table_info(event_participants)"))
		participant_columns = {row[1] for row in result.all()}
		participant_alters = []
		if "planned_points" not in participant_columns:
			participant_alters.append("ALTER TABLE event_participants ADD COLUMN planned_points INTEGER NOT NULL DEFAULT 0")
		if "reward_status" not in participant_columns:
			participant_alters.append("ALTER TABLE event_participants ADD COLUMN reward_status TEXT NOT NULL DEFAULT 'pending'")
		if "reward_grade" not in participant_columns:
			participant_alters.append("ALTER TABLE event_participants ADD COLUMN reward_grade TEXT")
		if "awarded_points" not in participant_columns:
			participant_alters.append("ALTER TABLE event_participants ADD COLUMN awarded_points INTEGER")
		if "awarded_at" not in participant_columns:
			participant_alters.append("ALTER TABLE event_participants ADD COLUMN awarded_at DATETIME")
		if "returned_at" not in participant_columns:
			participant_alters.append("ALTER TABLE event_participants ADD COLUMN returned_at DATETIME")
		if "return_reason" not in participant_columns:
			participant_alters.append("ALTER TABLE event_participants ADD COLUMN return_reason TEXT")

		for stmt in participant_alters:
			await session.execute(text(stmt))

		# points_accounts table columns
		result = await session.execute(text("PRAGMA table_info(points_accounts)"))
		account_columns = {row[1] for row in result.all()}
		if "frozen_balance" not in account_columns:
			await session.execute(
				text("ALTER TABLE points_accounts ADD COLUMN frozen_balance INTEGER NOT NULL DEFAULT 0")
			)

		await session.commit()

	async with engine.begin() as conn:
		await conn.run_sync(EventRewardTransaction.__table__.create, checkfirst=True)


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
		async def _prepare() -> None:
			await _ensure_schema()
			await _ensure_admin_user()

		asyncio.run(_prepare())
	except RuntimeError:
		loop = asyncio.new_event_loop()
		try:
			loop.run_until_complete(_ensure_schema())
			loop.run_until_complete(_ensure_admin_user())
		finally:
			loop.close()
		asyncio.set_event_loop(None)
