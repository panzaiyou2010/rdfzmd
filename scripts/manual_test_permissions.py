#!/usr/bin/env python3
"""简单的权限验证脚本 - 直接测试API"""

import asyncio
import httpx
import json

BASE_URL = "http://localhost:8000"

async def test_permissions():
    print("="*60)
    print("图库权限控制手动测试")
    print("="*60)
    print("\n请确保服务器正在运行: ./start.sh")
    input("按Enter继续...")
    
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=10.0) as client:
        # 测试1: 未登录用户访问图库列表
        print("\n[测试1] 未登录用户访问图库")
        try:
            response = await client.get("/gallery")
            if response.status_code == 200:
                data = response.json()
                items = data.get("items", [])
                print(f"✓ 成功获取图片列表: {len(items)} 张")
                if items:
                    statuses = {item["status"] for item in items}
                    print(f"  状态分布: {statuses}")
                    if statuses == {"approved"}:
                        print("  ✓ 只包含approved状态 - 正确")
                    else:
                        print(f"  ❌ 包含其他状态: {statuses} - 错误")
                else:
                    print("  提示: 没有图片数据")
            else:
                print(f"❌ 请求失败: {response.status_code}")
        except Exception as e:
            print(f"❌ 错误: {e}")
        
        # 测试2: 登录获取token
        print("\n[测试2] 尝试登录获取token")
        print("提示: 如果没有测试用户，请先创建")
        
        # 提供登录信息
        username = input("输入用户名 (或按Enter跳过): ").strip()
        if not username:
            print("跳过登录测试")
            return
        
        password = input("输入密码: ").strip()
        
        try:
            response = await client.post(
                "/auth/login",
                data={
                    "username": username,
                    "password": password
                }
            )
            if response.status_code == 200:
                data = response.json()
                token = data.get("access_token")
                print(f"✓ 登录成功")
                print(f"  Token: {token[:50]}...")
                
                # 测试3: 使用token访问图库
                print("\n[测试3] 使用token访问图库")
                headers = {"Authorization": f"Bearer {token}"}
                response = await client.get("/gallery", headers=headers)
                if response.status_code == 200:
                    data = response.json()
                    items = data.get("items", [])
                    print(f"✓ 成功获取图片列表: {len(items)} 张")
                    if items:
                        statuses = {item["status"] for item in items}
                        print(f"  状态分布: {statuses}")
                else:
                    print(f"❌ 请求失败: {response.status_code}")
                
                # 测试4: 尝试访问pending状态
                print("\n[测试4] 尝试请求pending状态的图片")
                response = await client.get("/gallery?status=pending", headers=headers)
                if response.status_code == 200:
                    data = response.json()
                    items = data.get("items", [])
                    print(f"✓ 请求成功")
                    if items:
                        statuses = {item["status"] for item in items}
                        print(f"  实际返回状态: {statuses}")
                        # 如果不是管理员，应该强制返回approved
                    else:
                        print("  返回空列表")
                
                # 测试5: 管理员统计功能
                print("\n[测试5] 访问管理员统计端点")
                response = await client.get("/gallery/admin/stats", headers=headers)
                if response.status_code == 200:
                    stats = response.json()
                    print("✓ 成功获取统计数据 (您是管理员)")
                    print(f"  总数: {stats.get('total_count', 0)}")
                    print(f"  待审核: {stats.get('pending_count', 0)}")
                    print(f"  已通过: {stats.get('approved_count', 0)}")
                    print(f"  已驳回: {stats.get('rejected_count', 0)}")
                elif response.status_code == 403:
                    print("✓ 权限不足 (您不是管理员) - 正确")
                else:
                    print(f"❌ 意外的响应: {response.status_code}")
                    
            else:
                print(f"❌ 登录失败: {response.status_code}")
                print(f"   {response.text}")
        except Exception as e:
            print(f"❌ 错误: {e}")
    
    print("\n" + "="*60)
    print("测试完成")
    print("="*60)

if __name__ == "__main__":
    try:
        asyncio.run(test_permissions())
    except KeyboardInterrupt:
        print("\n\n测试被中断")
    except Exception as e:
        print(f"\n\n发生错误: {e}")
        import traceback
        traceback.print_exc()
