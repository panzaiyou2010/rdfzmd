# RDFZ-MD 项目 Windows 10 开发环境搭建指南

## 项目概述

本项目是基于 FastAPI + SQLAlchemy 的后端API服务，支持论坛、活动、积分商店等功能。

## 系统要求

- **操作系统**: Windows 10 (64位) 或更高版本
- **Python 版本**: Python 3.11 或 3.12 (推荐 3.11.x)
- **内存**: 建议 4GB 以上
- **磁盘空间**: 建议 2GB 以上可用空间

## 1. 安装 Python

### 1.1 下载 Python

访问 [Python官网](https://www.python.org/downloads/windows/) 下载 Python 3.11.x 版本（推荐）

**重要事项**:
- ✅ 选择 "Windows installer (64-bit)" 版本
- ✅ 安装时勾选 "Add Python to PATH"
- ✅ 选择 "Install for all users" (可选)

### 1.2 验证安装

打开 **命令提示符** (cmd) 或 **PowerShell**，执行：

```cmd
python --version
pip --version
```

应该显示类似：
```
Python 3.11.x
pip 23.x.x from ...
```

## 2. 安装 Git

### 2.1 下载安装 Git

访问 [Git官网](https://git-scm.com/download/win) 下载并安装 Git for Windows

### 2.2 验证安装

```cmd
git --version
```

## 3. 克隆项目代码

选择一个合适的目录（如 `C:\Projects`），然后克隆项目：

```cmd
cd C:\Projects
git clone https://github.com/your-username/rdfz-md.git
cd rdfz-md
```

## 4. 创建虚拟环境

### 4.1 创建虚拟环境

在项目根目录执行：

```cmd
python -m venv .venv
```

### 4.2 激活虚拟环境

**命令提示符 (CMD):**
```cmd
.venv\Scripts\activate
```

**PowerShell:**
```powershell
.venv\Scripts\Activate.ps1
```

**注意**: 如果 PowerShell 报错执行策略问题，请以管理员身份运行 PowerShell 并执行：
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

### 4.3 验证虚拟环境

激活成功后，命令行提示符前应该显示 `(.venv)`

## 5. 安装项目依赖

### 5.1 升级 pip

```cmd
python -m pip install --upgrade pip
```

### 5.2 安装依赖包

```cmd
pip install -r requirements.txt
```

## 6. 数据库配置

项目支持两种数据库配置：

### 6.1 使用 SQLite (推荐用于开发)

无需额外配置，项目会自动使用 SQLite 数据库文件 `app.db`。

### 6.2 使用 MySQL (生产环境)

如需使用 MySQL，请：

1. **安装 MySQL Server**
   - 下载 [MySQL Community Server](https://dev.mysql.com/downloads/mysql/)
   - 安装并设置 root 密码

2. **创建数据库**
   ```sql
   CREATE DATABASE rdfz_sandbox CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```

3. **配置环境变量**
   创建 `.env` 文件：
   ```env
   MYSQL_HOST=localhost
   MYSQL_PORT=3306
   MYSQL_USER=root
   MYSQL_PASSWORD=your_password
   MYSQL_DB=rdfz_sandbox
   ```

## 7. 运行项目

### 7.1 使用启动脚本 (推荐)

```cmd
start.bat
```

### 7.2 手动启动

```cmd
# 激活虚拟环境 (如未激活)
.venv\Scripts\activate

# 启动服务器
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 7.3 验证运行

启动成功后，可以访问：

- **API 文档**: http://localhost:8000/docs
- **ReDoc 文档**: http://localhost:8000/redoc
- **健康检查**: http://localhost:8000/health

## 8. IDE 配置建议

### 8.1 Visual Studio Code

推荐安装以下扩展：
- **Python** (Microsoft)
- **Pylance** (Microsoft)
- **Python Docstring Generator**
- **REST Client** (用于测试API)

### 8.2 PyCharm

可使用 PyCharm Community Edition (免费) 或 Professional。

配置 Python 解释器路径为：`项目目录\.venv\Scripts\python.exe`

## 9. 开发工具和测试

### 9.1 代码格式化和检查

安装开发工具：
```cmd
pip install black flake8 pytest pytest-asyncio
```

### 9.2 运行测试

```cmd
# 运行所有测试
pytest

# 运行指定测试文件
pytest tests/test_auth.py

# 带覆盖率报告
pytest --cov=app tests/
```

### 9.3 格式化代码

```cmd
# 格式化所有Python文件
black app/ tests/

# 检查代码风格
flake8 app/
```

## 10. 常见问题解决

### 10.1 Python 版本问题

如果系统安装了多个 Python 版本：
```cmd
# 使用特定版本创建虚拟环境
py -3.11 -m venv .venv
```

### 10.2 pip 安装失败

如果依赖安装失败，尝试：
```cmd
# 清理pip缓存
pip cache purge

# 使用国内镜像源
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

### 10.3 端口占用

如果 8000 端口被占用：
```cmd
# 查找占用端口的进程
netstat -ano | findstr :8000

# 终止进程 (替换 PID)
taskkill /PID <PID> /F

# 或使用其他端口
python -m uvicorn app.main:app --reload --port 8001
```

### 10.4 SQLite 权限问题

如果 SQLite 数据库无法创建：
```cmd
# 确保项目目录有写入权限
icacls . /grant %USERNAME%:(F)
```

## 11. 部署相关

### 11.1 Docker 部署 (可选)

如果安装了 Docker Desktop for Windows：

```cmd
# 构建镜像
docker build -t rdfz-backend .

# 运行容器
docker run -p 8000:8000 rdfz-backend
```

### 11.2 生产环境配置

生产环境建议：
- 使用 MySQL 数据库
- 配置环境变量文件
- 使用 Gunicorn 或其他 ASGI 服务器
- 配置反向代理 (Nginx)

## 12. 项目结构说明

```
rdfz-md/
├── app/                    # 主应用目录
│   ├── api/               # API 路由
│   ├── core/              # 核心配置
│   ├── models/            # 数据库模型
│   ├── repositories/      # 数据访问层
│   ├── schemas/           # Pydantic 模型
│   ├── services/          # 业务逻辑层
│   └── static/            # 静态文件
├── tests/                 # 测试文件
├── docs/                  # 文档
├── static/               # 前端静态文件
├── requirements.txt      # Python 依赖
├── start.bat            # Windows 启动脚本
└── README.md            # 项目说明
```

## 13. 获取帮助

- **项目文档**: 查看 `docs/` 目录下的相关文档
- **API 文档**: 启动服务后访问 `/docs` 端点
- **问题反馈**: 通过项目 Issue 页面提交问题

---

**注意事项**:
1. 建议使用 Python 3.11.x 版本以获得最佳兼容性
2. 开发过程中保持虚拟环境激活状态
3. 定期更新依赖包：`pip install --upgrade -r requirements.txt`
4. 生产环境请务必修改默认的 JWT 密钥和数据库密码