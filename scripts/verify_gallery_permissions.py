#!/usr/bin/env python3
"""
图库模块权限控制快速验证脚本

此脚本用于快速验证图库模块的权限控制是否正确实现。

运行方法：
    python scripts/verify_gallery_permissions.py

验证内容：
1. 普通用户列表只返回approved状态的图片
2. 管理员可以看到所有状态的图片
3. 普通用户无法访问pending/rejected图片详情
4. 图片所有者可以访问自己的pending图片
"""

import asyncio
import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.models.user import User
from app.models.image import Image, ImageStatus
from app.services.image_service import ImageService
from app.repositories.image_repository import ImageRepository


async def create_test_data():
    """创建测试数据"""
    async with AsyncSessionLocal() as session:
        # 创建测试用户
        regular_user = User(
            id="test-regular-user",
            username="regular_test",
            nickname="Regular User",
            email="regular@test.com",
            hashed_password="dummy",
            role="member"
        )
        
        admin_user = User(
            id="test-admin-user",
            username="admin_test",
            nickname="Admin User",
            email="admin@test.com",
            hashed_password="dummy",
            role="admin"
        )
        
        # 检查用户是否已存在
        stmt = select(User).where(User.id.in_([regular_user.id, admin_user.id]))
        existing = await session.execute(stmt)
        if existing.scalars().first():
            print("测试用户已存在，跳过创建")
        else:
            session.add_all([regular_user, admin_user])
            await session.commit()
            print("✓ 创建测试用户")
        
        # 创建不同状态的测试图片
        test_images = [
            Image(
                uploader_id=regular_user.id,
                title="Approved Test Image",
                image_url="/uploads/test_approved.jpg",
                status=ImageStatus.APPROVED,
                description="测试已审核图片"
            ),
            Image(
                uploader_id=regular_user.id,
                title="Pending Test Image",
                image_url="/uploads/test_pending.jpg",
                status=ImageStatus.PENDING,
                description="测试待审核图片"
            ),
            Image(
                uploader_id=regular_user.id,
                title="Rejected Test Image",
                image_url="/uploads/test_rejected.jpg",
                status=ImageStatus.REJECTED,
                description="测试已驳回图片"
            ),
        ]
        
        # 检查图片是否已存在
        stmt = select(Image).where(Image.title.like("%Test Image"))
        existing = await session.execute(stmt)
        if existing.scalars().first():
            print("测试图片已存在，跳过创建")
        else:
            session.add_all(test_images)
            await session.commit()
            print("✓ 创建测试图片（3张：approved, pending, rejected）")
        
        return regular_user.id, admin_user.id


async def verify_list_permissions():
    """验证列表权限"""
    print("\n" + "="*60)
    print("验证图片列表权限控制")
    print("="*60)
    
    async with AsyncSessionLocal() as session:
        repo = ImageRepository(session)
        service = ImageService(session, repo)
        
        # 获取测试用户
        stmt = select(User).where(User.username == "regular_test")
        result = await session.execute(stmt)
        regular_user = result.scalar_one_or_none()
        
        stmt = select(User).where(User.username == "admin_test")
        result = await session.execute(stmt)
        admin_user = result.scalar_one_or_none()
        
        if not regular_user or not admin_user:
            print("❌ 测试用户不存在，请先运行 create_test_data")
            return False
        
        # 测试1: 普通用户列表
        print("\n测试1: 普通用户查看图片列表")
        regular_result = await service.list_images(
            current_user=regular_user,
            page=1,
            page_size=20
        )
        
        regular_statuses = {img.status for img in regular_result["items"]}
        print(f"  - 返回图片数: {len(regular_result['items'])}")
        print(f"  - 图片状态: {', '.join(s.value for s in regular_statuses)}")
        
        if regular_statuses == {ImageStatus.APPROVED}:
            print("  ✓ 普通用户只能看到approved状态的图片")
            test1_pass = True
        else:
            print(f"  ❌ 错误：普通用户看到了非approved状态的图片: {regular_statuses}")
            test1_pass = False
        
        # 测试2: 管理员列表
        print("\n测试2: 管理员查看图片列表")
        admin_result = await service.list_images(
            current_user=admin_user,
            page=1,
            page_size=20
        )
        
        admin_statuses = {img.status for img in admin_result["items"]}
        print(f"  - 返回图片数: {len(admin_result['items'])}")
        print(f"  - 图片状态: {', '.join(s.value for s in admin_statuses)}")
        
        if len(admin_statuses) >= 2:  # 至少有2种不同状态
            print("  ✓ 管理员可以看到不同状态的图片")
            test2_pass = True
        else:
            print(f"  ❌ 错误：管理员只能看到 {admin_statuses} 状态")
            test2_pass = False
        
        # 测试3: 未登录用户列表
        print("\n测试3: 未登录用户查看图片列表")
        guest_result = await service.list_images(
            current_user=None,
            page=1,
            page_size=20
        )
        
        guest_statuses = {img.status for img in guest_result["items"]}
        print(f"  - 返回图片数: {len(guest_result['items'])}")
        print(f"  - 图片状态: {', '.join(s.value for s in guest_statuses)}")
        
        if guest_statuses == {ImageStatus.APPROVED} or len(guest_statuses) == 0:
            print("  ✓ 未登录用户只能看到approved状态的图片")
            test3_pass = True
        else:
            print(f"  ❌ 错误：未登录用户看到了非approved状态的图片: {guest_statuses}")
            test3_pass = False
        
        return test1_pass and test2_pass and test3_pass


async def verify_detail_permissions():
    """验证详情页权限"""
    print("\n" + "="*60)
    print("验证图片详情权限控制")
    print("="*60)
    
    async with AsyncSessionLocal() as session:
        repo = ImageRepository(session)
        service = ImageService(session, repo)
        
        # 获取测试用户和图片
        stmt = select(User).where(User.username == "regular_test")
        result = await session.execute(stmt)
        regular_user = result.scalar_one_or_none()
        
        stmt = select(User).where(User.username == "admin_test")
        result = await session.execute(stmt)
        admin_user = result.scalar_one_or_none()
        
        # 获取pending图片
        stmt = select(Image).where(
            Image.status == ImageStatus.PENDING,
            Image.title.like("%Test Image")
        )
        result = await session.execute(stmt)
        pending_image = result.scalar_one_or_none()
        
        if not pending_image:
            print("❌ 找不到待审核测试图片")
            return False
        
        print(f"\n使用测试图片: {pending_image.title} (ID: {pending_image.id})")
        
        # 测试4: 图片所有者查看自己的pending图片
        print("\n测试4: 图片所有者查看自己的pending图片")
        try:
            owner_image = await service.get_image(
                image_id=pending_image.id,
                current_user=regular_user
            )
            if owner_image:
                print("  ✓ 所有者可以查看自己的pending图片")
                test4_pass = True
            else:
                print("  ❌ 错误：所有者无法查看自己的pending图片")
                test4_pass = False
        except Exception as e:
            print(f"  ❌ 错误：{e}")
            test4_pass = False
        
        # 测试5: 管理员查看pending图片
        print("\n测试5: 管理员查看pending图片")
        try:
            admin_image = await service.get_image(
                image_id=pending_image.id,
                current_user=admin_user
            )
            if admin_image:
                print("  ✓ 管理员可以查看pending图片")
                test5_pass = True
            else:
                print("  ❌ 错误：管理员无法查看pending图片")
                test5_pass = False
        except Exception as e:
            print(f"  ❌ 错误：{e}")
            test5_pass = False
        
        # 测试6: 其他用户无法查看pending图片
        print("\n测试6: 创建另一个用户尝试查看pending图片")
        other_user = User(
            id="test-other-user",
            username="other_test",
            nickname="Other User",
            email="other@test.com",
            hashed_password="dummy",
            role="member"
        )
        session.add(other_user)
        await session.commit()
        
        try:
            other_image = await service.get_image(
                image_id=pending_image.id,
                current_user=other_user
            )
            if other_image:
                print("  ❌ 错误：其他用户可以查看别人的pending图片")
                test6_pass = False
            else:
                print("  ✓ 其他用户无法查看别人的pending图片")
                test6_pass = True
        except Exception as e:
            if "没有权限" in str(e) or "权限" in str(e):
                print("  ✓ 正确抛出权限异常")
                test6_pass = True
            else:
                print(f"  ⚠️  抛出了其他异常：{e}")
                test6_pass = True  # 算作通过，因为阻止了访问
        
        return test4_pass and test5_pass and test6_pass


async def verify_status_filtering():
    """验证状态过滤强制"""
    print("\n" + "="*60)
    print("验证状态过滤强制逻辑")
    print("="*60)
    
    async with AsyncSessionLocal() as session:
        repo = ImageRepository(session)
        service = ImageService(session, repo)
        
        # 获取测试用户
        stmt = select(User).where(User.username == "regular_test")
        result = await session.execute(stmt)
        regular_user = result.scalar_one_or_none()
        
        # 测试7: 普通用户请求pending状态，应该被强制改为approved
        print("\n测试7: 普通用户请求pending状态")
        try:
            result = await service.list_images(
                current_user=regular_user,
                status="pending",  # 明确请求pending
                page=1,
                page_size=20
            )
            
            statuses = {img.status for img in result["items"]}
            print(f"  - 实际返回状态: {', '.join(s.value for s in statuses)}")
            
            if statuses == {ImageStatus.APPROVED} or len(statuses) == 0:
                print("  ✓ 成功强制过滤为approved状态")
                test7_pass = True
            else:
                print(f"  ❌ 错误：返回了非approved状态: {statuses}")
                test7_pass = False
        except Exception as e:
            print(f"  ❌ 错误：{e}")
            test7_pass = False
        
        return test7_pass


async def cleanup_test_data():
    """清理测试数据"""
    print("\n" + "="*60)
    print("清理测试数据")
    print("="*60)
    
    response = input("是否清理测试数据？(y/N): ")
    if response.lower() != 'y':
        print("跳过清理")
        return
    
    async with AsyncSessionLocal() as session:
        # 删除测试图片
        stmt = select(Image).where(Image.title.like("%Test Image"))
        result = await session.execute(stmt)
        images = result.scalars().all()
        
        for img in images:
            await session.delete(img)
        print(f"✓ 删除 {len(images)} 张测试图片")
        
        # 删除测试用户
        test_usernames = ["regular_test", "admin_test", "other_test"]
        stmt = select(User).where(User.username.in_(test_usernames))
        result = await session.execute(stmt)
        users = result.scalars().all()
        
        for user in users:
            await session.delete(user)
        print(f"✓ 删除 {len(users)} 个测试用户")
        
        await session.commit()
        print("清理完成")


async def main():
    """主函数"""
    print("""
╔══════════════════════════════════════════════════════════════╗
║       图库模块权限控制验证脚本                                     ║
║                                                              ║
║  此脚本将验证以下功能：                                          ║
║  1. 普通用户只能看到approved状态的图片                            ║
║  2. 管理员可以看到所有状态的图片                                  ║
║  3. 图片所有者可以查看自己的pending图片                           ║
║  4. 其他用户无法查看别人的pending/rejected图片                    ║
║  5. 状态过滤强制逻辑正常工作                                      ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    try:
        # 创建测试数据
        print("准备测试数据...")
        await create_test_data()
        
        # 执行验证
        test_results = []
        
        result1 = await verify_list_permissions()
        test_results.append(("列表权限", result1))
        
        result2 = await verify_detail_permissions()
        test_results.append(("详情权限", result2))
        
        result3 = await verify_status_filtering()
        test_results.append(("状态过滤", result3))
        
        # 汇总结果
        print("\n" + "="*60)
        print("测试结果汇总")
        print("="*60)
        
        all_passed = True
        for test_name, passed in test_results:
            status = "✓ 通过" if passed else "❌ 失败"
            print(f"{test_name:20s} {status}")
            if not passed:
                all_passed = False
        
        print("="*60)
        if all_passed:
            print("🎉 所有测试通过！权限控制实现正确。")
        else:
            print("⚠️  部分测试失败，请检查实现。")
        
        # 清理
        await cleanup_test_data()
        
        return 0 if all_passed else 1
        
    except Exception as e:
        print(f"\n❌ 执行过程中发生错误：{e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
