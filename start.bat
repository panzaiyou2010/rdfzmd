@echo off
setlocal enabledelayedexpansion

REM RDFZ-MD Backend Windows 启动脚本
REM 项目根目录为脚本所在目录

set SCRIPT_DIR=%~dp0
set PROJECT_ROOT=%SCRIPT_DIR:~0,-1%

echo [info] 切换到项目目录: %PROJECT_ROOT%
cd /d "%PROJECT_ROOT%"

REM 加载 .env 文件 (如果存在)
if exist ".env" (
    echo [info] 加载 .env 配置文件
    for /f "usebackq tokens=1,* delims==" %%a in (".env") do (
        set "line=%%a"
        if not "!line:~0,1!"=="#" (
            if not "%%b"=="" (
                set "%%a=%%b"
            )
        )
    )
)

REM 寻找可用的 Python 可执行文件
set PYTHON_BIN=python
where python3.12 >nul 2>&1
if !errorlevel! equ 0 (
    set PYTHON_BIN=python3.12
    echo [info] 使用 Python 3.12
) else (
    where python3.11 >nul 2>&1
    if !errorlevel! equ 0 (
        set PYTHON_BIN=python3.11
        echo [info] 使用 Python 3.11
    ) else (
        where python3 >nul 2>&1
        if !errorlevel! equ 0 (
            set PYTHON_BIN=python3
            echo [info] 使用 python3
        ) else (
            echo [info] 使用默认的 python
        )
    )
)

REM 检查 Python 是否可用
%PYTHON_BIN% --version >nul 2>&1
if !errorlevel! neq 0 (
    echo [错误] 未找到 Python，请确保 Python 已安装并添加到 PATH
    pause
    exit /b 1
)

REM 创建虚拟环境 (如果不存在)
if not exist ".venv" (
    echo [info] 创建虚拟环境 ^(.venv^)
    %PYTHON_BIN% -m venv .venv
    if !errorlevel! neq 0 (
        echo [错误] 创建虚拟环境失败
        pause
        exit /b 1
    )
)

REM 激活虚拟环境
echo [info] 激活虚拟环境
call .venv\Scripts\activate.bat
if !errorlevel! neq 0 (
    echo [错误] 激活虚拟环境失败
    pause
    exit /b 1
)

REM 升级 pip
echo [info] 升级 pip
python -m pip install --upgrade pip >nul

REM 安装依赖
echo [info] 安装项目依赖
pip install -r requirements.txt
if !errorlevel! neq 0 (
    echo [错误] 安装依赖失败
    pause
    exit /b 1
)

REM 显示当前数据库配置
echo [info] 检查数据库配置
python -c "from app.core.config import get_settings; s = get_settings(); print('[info] database_url =', s.database_url)"

REM 启动应用服务器
echo [info] 启动应用服务器 (http://localhost:8000)
echo [info] 按 Ctrl+C 停止服务器
echo [info] API文档: http://localhost:8000/docs
echo.
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

REM 如果服务器意外退出，暂停以查看错误信息
if !errorlevel! neq 0 (
    echo.
    echo [错误] 服务器启动失败，错误码: !errorlevel!
    pause
)