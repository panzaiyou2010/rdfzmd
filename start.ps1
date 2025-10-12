# RDFZ-MD Backend PowerShell 启动脚本
# 项目根目录为脚本所在目录

param(
    [string]$Port = "8000",
    [string]$Host = "0.0.0.0",
    [switch]$Help
)

if ($Help) {
    Write-Host "RDFZ-MD Backend 启动脚本"
    Write-Host ""
    Write-Host "用法:"
    Write-Host "  .\start.ps1 [-Port <端口>] [-Host <主机>] [-Help]"
    Write-Host ""
    Write-Host "参数:"
    Write-Host "  -Port    指定服务器端口 (默认: 8000)"
    Write-Host "  -Host    指定绑定主机 (默认: 0.0.0.0)"
    Write-Host "  -Help    显示此帮助信息"
    Write-Host ""
    Write-Host "示例:"
    Write-Host "  .\start.ps1"
    Write-Host "  .\start.ps1 -Port 8080"
    Write-Host "  .\start.ps1 -Port 8080 -Host 127.0.0.1"
    exit 0
}

# 错误处理
$ErrorActionPreference = "Stop"

# 获取脚本目录
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$ProjectRoot = $ScriptDir

Write-Host "[info] 切换到项目目录: $ProjectRoot" -ForegroundColor Green
Set-Location $ProjectRoot

# 加载 .env 文件 (如果存在)
$EnvFile = Join-Path $ProjectRoot ".env"
if (Test-Path $EnvFile) {
    Write-Host "[info] 加载 .env 配置文件" -ForegroundColor Green
    Get-Content $EnvFile | Where-Object { 
        $_ -match '^\s*[A-Za-z0-9_]+=.*' -and $_ -notmatch '^\s*#'
    } | ForEach-Object {
        $parts = $_ -split '=', 2
        if ($parts.Length -eq 2) {
            [Environment]::SetEnvironmentVariable($parts[0].Trim(), $parts[1].Trim(), 'Process')
        }
    }
}

# 寻找可用的 Python 可执行文件
$PythonBin = "python"

$PythonCandidates = @("python3.12", "python3.11", "python3", "python")
foreach ($candidate in $PythonCandidates) {
    try {
        $null = Get-Command $candidate -ErrorAction Stop
        $PythonBin = $candidate
        Write-Host "[info] 使用 $candidate" -ForegroundColor Green
        break
    }
    catch {
        continue
    }
}

# 检查 Python 是否可用
try {
    $PythonVersion = & $PythonBin --version 2>&1
    Write-Host "[info] Python 版本: $PythonVersion" -ForegroundColor Green
}
catch {
    Write-Host "[错误] 未找到 Python，请确保 Python 已安装并添加到 PATH" -ForegroundColor Red
    Read-Host "按 Enter 键退出"
    exit 1
}

# 创建虚拟环境 (如果不存在)
$VenvPath = Join-Path $ProjectRoot ".venv"
if (-not (Test-Path $VenvPath)) {
    Write-Host "[info] 创建虚拟环境 (.venv)" -ForegroundColor Green
    try {
        & $PythonBin -m venv .venv
    }
    catch {
        Write-Host "[错误] 创建虚拟环境失败: $_" -ForegroundColor Red
        Read-Host "按 Enter 键退出"
        exit 1
    }
}

# 激活虚拟环境
$ActivateScript = Join-Path $VenvPath "Scripts\Activate.ps1"
if (Test-Path $ActivateScript) {
    Write-Host "[info] 激活虚拟环境" -ForegroundColor Green
    try {
        & $ActivateScript
    }
    catch {
        Write-Host "[错误] 激活虚拟环境失败: $_" -ForegroundColor Red
        Write-Host "提示: 如果遇到执行策略问题，请以管理员身份运行:" -ForegroundColor Yellow
        Write-Host "Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser" -ForegroundColor Yellow
        Read-Host "按 Enter 键退出"
        exit 1
    }
} else {
    Write-Host "[错误] 找不到虚拟环境激活脚本: $ActivateScript" -ForegroundColor Red
    Read-Host "按 Enter 键退出"
    exit 1
}

# 升级 pip
Write-Host "[info] 升级 pip" -ForegroundColor Green
try {
    python -m pip install --upgrade pip --quiet
}
catch {
    Write-Host "[警告] pip 升级失败，继续安装依赖" -ForegroundColor Yellow
}

# 安装依赖
Write-Host "[info] 安装项目依赖" -ForegroundColor Green
try {
    pip install -r requirements.txt
}
catch {
    Write-Host "[错误] 安装依赖失败: $_" -ForegroundColor Red
    Read-Host "按 Enter 键退出"
    exit 1
}

# 显示当前数据库配置
Write-Host "[info] 检查数据库配置" -ForegroundColor Green
try {
    $DbConfig = python -c "from app.core.config import get_settings; s = get_settings(); print(s.database_url)" 2>&1
    Write-Host "[info] database_url = $DbConfig" -ForegroundColor Green
}
catch {
    Write-Host "[警告] 无法获取数据库配置" -ForegroundColor Yellow
}

# 启动应用服务器
Write-Host ""
Write-Host "===============================================" -ForegroundColor Cyan
Write-Host "  RDFZ-MD Backend 服务器启动中..." -ForegroundColor Cyan
Write-Host "  服务地址: http://localhost:$Port" -ForegroundColor Cyan
Write-Host "  API文档: http://localhost:$Port/docs" -ForegroundColor Cyan
Write-Host "  ReDoc文档: http://localhost:$Port/redoc" -ForegroundColor Cyan
Write-Host "  按 Ctrl+C 停止服务器" -ForegroundColor Cyan
Write-Host "===============================================" -ForegroundColor Cyan
Write-Host ""

try {
    python -m uvicorn app.main:app --reload --host $Host --port $Port
}
catch {
    Write-Host ""
    Write-Host "[错误] 服务器启动失败: $_" -ForegroundColor Red
    Read-Host "按 Enter 键退出"
    exit 1
}
finally {
    Write-Host ""
    Write-Host "[info] 服务器已停止" -ForegroundColor Yellow
}