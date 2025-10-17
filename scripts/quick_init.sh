#!/bin/bash
# 快速初始化脚本 - 用于开发环境

echo "🚀 RDFZ Sandbox 开发环境快速初始化"
echo "======================================"
echo ""

# 检查是否在项目根目录
if [ ! -f "requirements.txt" ]; then
    echo "❌ 错误：请在项目根目录执行此脚本"
    exit 1
fi

# 询问是否清除现有数据
echo "⚠️  警告：此操作将清除所有现有数据并重新初始化"
read -p "是否继续？(yes/no): " confirm

if [ "$confirm" != "yes" ]; then
    echo "❌ 操作已取消"
    exit 0
fi

# 询问是否创建测试用户
read -p "是否创建测试用户？(输入数量，0表示不创建): " test_users

# 执行初始化
echo ""
echo "📦 开始初始化数据库..."
echo ""

if [ "$test_users" -gt 0 ]; then
    python scripts/init_database.py --clear --no-confirm --test-users $test_users
else
    python scripts/init_database.py --clear --no-confirm
fi

# 检查执行结果
if [ $? -eq 0 ]; then
    echo ""
    echo "✅ 初始化成功！"
    echo ""
    echo "🔐 管理员登录信息:"
    echo "   用户名: admin"
    echo "   密码: Admin@123"
    echo ""
    echo "🚀 启动服务器："
    echo "   bash start.sh"
    echo ""
else
    echo ""
    echo "❌ 初始化失败，请查看错误信息"
    exit 1
fi
