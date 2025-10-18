#!/bin/bash
# 发布脚本 - 自动更新静态资源版本号并提交
# 使用方法: ./scripts/release.sh [commit-message]

set -e  # 遇到错误立即退出

echo "╔════════════════════════════════════════════════════════════╗"
echo "║         🚀 RDFZ Sandbox 前端发布工具                      ║"
echo "╚════════════════════════════════════════════════════════════╝"
echo ""

# 获取提交信息
COMMIT_MSG="${1:-chore: update cache buster version}"

# 检查是否有未提交的更改
if ! git diff-index --quiet HEAD -- 2>/dev/null; then
    echo "⚠️  检测到未提交的更改"
    echo ""
    git status --short
    echo ""
    read -p "是否要先提交这些更改? (y/N) " -n 1 -r
    echo ""
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        read -p "请输入提交信息: " user_commit_msg
        git add .
        git commit -m "$user_commit_msg"
        echo "✅ 更改已提交"
    else
        echo "⏭️  跳过提交，继续发布流程"
    fi
fi

echo ""
echo "📝 步骤 1/4: 更新静态资源版本号..."
python scripts/add_cache_buster.py

echo ""
echo "📊 步骤 2/4: 检查修改的文件..."
git diff --stat static/*.html || echo "  (无HTML文件更改)"

echo ""
echo "💾 步骤 3/4: 提交版本号更改..."
git add static/*.html
if git diff --cached --quiet; then
    echo "  ℹ️  无需提交（版本号未变化）"
else
    git commit -m "$COMMIT_MSG" || true
    echo "  ✅ 版本号更改已提交"
fi

echo ""
read -p "📤 步骤 4/4: 是否推送到远程仓库? (Y/n) " -n 1 -r
echo ""
if [[ ! $REPLY =~ ^[Nn]$ ]]; then
    git push
    echo "  ✅ 已推送到远程仓库"
else
    echo "  ⏭️  跳过推送"
fi

echo ""
echo "╔════════════════════════════════════════════════════════════╗"
echo "║                 ✅ 发布完成！                              ║"
echo "╚════════════════════════════════════════════════════════════╝"
echo ""
echo "💡 提示:"
echo "   - 所有HTML文件中的静态资源已更新版本号"
echo "   - 用户无需清除缓存即可看到最新版本"
echo "   - 建议测试网站确保一切正常"
echo ""
