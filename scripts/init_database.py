#!/usr/bin/env python3
"""
数据库初始化脚本
功能：
1. 清除所有表数据（可选）
2. 初始化超级管理员账号
3. 初始化默认活动分类
4. 初始化默认图库分类
5. 创建测试数据（可选）
"""

import asyncio
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project_root))

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from passlib.context import CryptContext

from app.core.database import get_db, engine
from app.core.config import get_settings

# 导入基础模型和所有关联模型以确保 SQLAlchemy 关系正确加载
from app.models.base import Base
from app.models.user import User
from app.models.event import EventCategory
from app.models.image import ImageCategory
from app.models.points import PointsAccount
# 导入论坛模型以确保 User.forum_posts 关系正确注册
from app.models.forum import ForumPost, ForumComment  # noqa: F401


pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


async def drop_all_data(db: AsyncSession, confirm: bool = False):
    """清除所有表数据（保留表结构）"""
    if not confirm:
        print("⚠️  警告：此操作将清除所有数据！")
        response = input("确认清除所有数据？(yes/no): ")
        if response.lower() != "yes":
            print("❌ 操作已取消")
            return False
    
    print("🗑️  开始清除数据...")
    
    # 按依赖顺序删除数据
    tables_to_clear = [
        "event_reward_transactions",
        "event_participants",
        "events",
        "event_categories",
        "forum_post_images",
        "forum_comments",
        "forum_posts",
        "image_view_logs",
        "image_review_history",
        "image_comments",
        "content_likes",
        "image_tag_map",
        "images",
        "image_tags",
        "image_categories",
        "points_records",
        "points_vouchers",
        "points_accounts",
        "refresh_tokens",
        "users",
    ]
    
    for table_name in tables_to_clear:
        try:
            await db.execute(delete(Base.metadata.tables[table_name]))
            print(f"  ✓ 清除表: {table_name}")
        except Exception as e:
            print(f"  ⚠️  清除表 {table_name} 时出错: {e}")
    
    await db.commit()
    print("✅ 数据清除完成\n")
    return True


async def create_super_admin(db: AsyncSession, force: bool = False):
    """创建超级管理员账号"""
    print("👤 创建超级管理员账号...")
    
    # 检查是否已存在
    stmt = select(User).where(User.username == "admin")
    result = await db.execute(stmt)
    existing_admin = result.scalar_one_or_none()
    
    if existing_admin and not force:
        print("  ℹ️  超级管理员账号已存在")
        return existing_admin
    
    if existing_admin and force:
        print("  ⚠️  删除现有超级管理员账号")
        await db.delete(existing_admin)
        await db.commit()
    
    # 创建新的超级管理员
    admin = User(
        username="admin",
        email="admin@rdfz.cn",
        nickname="超级管理员",
        role="super_admin",
        is_verified=True,
        is_active=True,
        password_hash=pwd_context.hash("Admin@123"),
        grade=None,
        class_name=None,
        minecraft_id="Admin",
        avatar=None,
        bio="系统超级管理员",
        student_id=None,
    )
    
    db.add(admin)
    await db.flush()
    
    # 创建积分账户
    points_account = PointsAccount(
        user_id=admin.id,
        balance=10000,  # 初始积分
    )
    db.add(points_account)
    
    await db.commit()
    await db.refresh(admin)
    
    print(f"  ✓ 超级管理员创建成功")
    print(f"    用户名: admin")
    print(f"    密码: Admin@123")
    print(f"    邮箱: admin@rdfz.cn")
    print(f"    初始积分: 10000")
    print("  ⚠️  请及时修改默认密码！\n")
    
    return admin


async def create_default_event_categories(db: AsyncSession):
    """创建默认活动分类"""
    print("📁 创建默认活动分类...")
    
    default_categories = [
        {"name": "学术竞赛", "description": "各类学术类竞赛活动"},
        {"name": "文体活动", "description": "文化艺术和体育类活动"},
        {"name": "社团活动", "description": "各类社团组织的活动"},
        {"name": "讲座论坛", "description": "学术讲座和主题论坛"},
        {"name": "志愿服务", "description": "公益志愿服务活动"},
        {"name": "技术工作坊", "description": "技术分享和实践工作坊"},
        {"name": "游戏比赛", "description": "Minecraft等游戏相关比赛"},
        {"name": "其他活动", "description": "其他类型的活动"},
    ]
    
    created_count = 0
    for cat_data in default_categories:
        # 检查是否已存在
        stmt = select(EventCategory).where(EventCategory.name == cat_data["name"])
        result = await db.execute(stmt)
        existing = result.scalar_one_or_none()
        
        if not existing:
            category = EventCategory(**cat_data)
            db.add(category)
            created_count += 1
            print(f"  ✓ 创建分类: {cat_data['name']}")
        else:
            print(f"  ℹ️  分类已存在: {cat_data['name']}")
    
    await db.commit()
    print(f"✅ 活动分类初始化完成 (新建 {created_count} 个)\n")


async def create_default_image_categories(db: AsyncSession):
    """创建默认图库分类"""
    print("🖼️  创建默认图库分类...")
    
    default_categories = [
        {"name": "校园风光", "description": "校园美景与建筑", "sort_order": 1},
        {"name": "活动现场", "description": "各类活动现场照片", "sort_order": 2},
        {"name": "社团风采", "description": "社团活动与成员风采", "sort_order": 3},
        {"name": "Minecraft作品", "description": "Minecraft游戏内建筑和作品", "sort_order": 4},
        {"name": "学习生活", "description": "日常学习生活场景", "sort_order": 5},
        {"name": "竞赛获奖", "description": "各类竞赛获奖照片", "sort_order": 6},
        {"name": "创意作品", "description": "学生原创艺术和设计作品", "sort_order": 7},
        {"name": "其他", "description": "其他类型图片", "sort_order": 99},
    ]
    
    created_count = 0
    for cat_data in default_categories:
        # 检查是否已存在
        stmt = select(ImageCategory).where(ImageCategory.name == cat_data["name"])
        result = await db.execute(stmt)
        existing = result.scalar_one_or_none()
        
        if not existing:
            category = ImageCategory(**cat_data)
            db.add(category)
            created_count += 1
            print(f"  ✓ 创建分类: {cat_data['name']}")
        else:
            print(f"  ℹ️  分类已存在: {cat_data['name']}")
    
    await db.commit()
    print(f"✅ 图库分类初始化完成 (新建 {created_count} 个)\n")


async def create_test_users(db: AsyncSession, count: int = 3):
    """创建测试用户"""
    print(f"👥 创建 {count} 个测试用户...")
    
    created_count = 0
    for i in range(1, count + 1):
        username = f"testuser{i}"
        
        # 检查是否已存在
        stmt = select(User).where(User.username == username)
        result = await db.execute(stmt)
        existing = result.scalar_one_or_none()
        
        if existing:
            print(f"  ℹ️  用户已存在: {username}")
            continue
        
        user = User(
            username=username,
            email=f"test{i}@rdfz.cn",
            nickname=f"测试用户{i}",
            role="member",
            is_verified=True,
            is_active=True,
            password_hash=pwd_context.hash("Test@123"),
            grade=f"高{i % 3 + 1}",
            class_name=f"{i}班",
            minecraft_id=f"test_player_{i}",
            avatar=None,
            bio=f"这是测试用户{i}的个人简介",
            student_id=f"2024{i:04d}",
        )
        
        db.add(user)
        await db.flush()
        
        # 创建积分账户
        points_account = PointsAccount(
            user_id=user.id,
            balance=100,
        )
        db.add(points_account)
        
        created_count += 1
        print(f"  ✓ 创建用户: {username} (密码: Test@123)")
    
    await db.commit()
    print(f"✅ 测试用户创建完成 (新建 {created_count} 个)\n")


async def show_statistics(db: AsyncSession):
    """显示数据库统计信息"""
    print("📊 数据库统计信息:")
    print("=" * 50)
    
    # 用户统计
    stmt = select(User).where(User.deleted_at.is_(None))
    result = await db.execute(stmt)
    total_users = len(result.scalars().all())
    
    stmt = select(User).where(User.role == "super_admin", User.deleted_at.is_(None))
    result = await db.execute(stmt)
    admin_count = len(result.scalars().all())
    
    print(f"👤 用户总数: {total_users}")
    print(f"   超级管理员: {admin_count}")
    print(f"   普通用户: {total_users - admin_count}")
    
    # 活动分类统计
    stmt = select(EventCategory)
    result = await db.execute(stmt)
    event_categories = len(result.scalars().all())
    print(f"📁 活动分类: {event_categories}")
    
    # 图库分类统计
    stmt = select(ImageCategory).where(ImageCategory.deleted_at.is_(None))
    result = await db.execute(stmt)
    image_categories = len(result.scalars().all())
    print(f"🖼️  图库分类: {image_categories}")
    
    print("=" * 50)
    print()


async def main():
    """主函数"""
    print("\n" + "=" * 60)
    print("     RDFZ Sandbox 数据库初始化脚本")
    print("=" * 60)
    print()
    
    settings = get_settings()
    print(f"📦 数据库: {settings.database_url}")
    print()
    
    # 获取命令行参数
    import argparse
    parser = argparse.ArgumentParser(description="初始化数据库")
    parser.add_argument("--clear", action="store_true", help="清除所有数据")
    parser.add_argument("--no-confirm", action="store_true", help="不需要确认（危险）")
    parser.add_argument("--test-users", type=int, default=0, help="创建测试用户数量")
    parser.add_argument("--force-admin", action="store_true", help="强制重建超级管理员")
    args = parser.parse_args()
    
    async with AsyncSession(engine) as db:
        # 1. 清除数据（可选）
        if args.clear:
            cleared = await drop_all_data(db, confirm=args.no_confirm)
            if not cleared:
                return
        
        # 2. 创建超级管理员
        await create_super_admin(db, force=args.force_admin)
        
        # 3. 创建默认分类
        await create_default_event_categories(db)
        await create_default_image_categories(db)
        
        # 4. 创建测试用户（可选）
        if args.test_users > 0:
            await create_test_users(db, count=args.test_users)
        
        # 5. 显示统计信息
        await show_statistics(db)
    
    print("✅ 数据库初始化完成！")
    print()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n⚠️  操作已被用户中断")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ 发生错误: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
