@echo off
REM 发布脚本 - Windows版本
REM 自动更新静态资源版本号并提交
REM 使用方法: scripts\release.bat [commit-message]

setlocal EnableDelayedExpansion

echo ╔════════════════════════════════════════════════════════════╗
echo ║         🚀 RDFZ Sandbox 前端发布工具                      ║
echo ╚════════════════════════════════════════════════════════════╝
echo.

REM 获取提交信息
if "%~1"=="" (
    set "COMMIT_MSG=chore: update cache buster version"
) else (
    set "COMMIT_MSG=%~1"
)

REM 检查是否有未提交的更改
git diff-index --quiet HEAD -- 2>nul
if errorlevel 1 (
    echo ⚠️  检测到未提交的更改
    echo.
    git status --short
    echo.
    set /p "REPLY=是否要先提交这些更改? (y/N) "
    if /i "!REPLY!"=="y" (
        set /p "USER_COMMIT_MSG=请输入提交信息: "
        git add .
        git commit -m "!USER_COMMIT_MSG!"
        echo ✅ 更改已提交
    ) else (
        echo ⏭️  跳过提交，继续发布流程
    )
)

echo.
echo 📝 步骤 1/4: 更新静态资源版本号...
python scripts\add_cache_buster.py

echo.
echo 📊 步骤 2/4: 检查修改的文件...
git diff --stat static\*.html 2>nul || echo   (无HTML文件更改)

echo.
echo 💾 步骤 3/4: 提交版本号更改...
git add static\*.html
git diff --cached --quiet
if errorlevel 1 (
    git commit -m "%COMMIT_MSG%"
    echo   ✅ 版本号更改已提交
) else (
    echo   ℹ️  无需提交（版本号未变化）
)

echo.
set /p "PUSH_REPLY=📤 步骤 4/4: 是否推送到远程仓库? (Y/n) "
if /i not "!PUSH_REPLY!"=="n" (
    git push
    echo   ✅ 已推送到远程仓库
) else (
    echo   ⏭️  跳过推送
)

echo.
echo ╔════════════════════════════════════════════════════════════╗
echo ║                 ✅ 发布完成！                              ║
echo ╚════════════════════════════════════════════════════════════╝
echo.
echo 💡 提示:
echo    - 所有HTML文件中的静态资源已更新版本号
echo    - 用户无需清除缓存即可看到最新版本
echo    - 建议测试网站确保一切正常
echo.

pause
