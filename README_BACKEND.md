# Sandbox 后端 (FastAPI)

## 快速开始

### 1. 克隆与进入
```
# 已在仓库内略
```

### 2. 创建虚拟环境 (可选)
```
python3 -m venv .venv
source .venv/bin/activate
```

### 3. 安装依赖
```
pip install -r requirements.txt
```

### 4. 启动开发服务器
```bash
uvicorn app.main:app --reload
```
访问: http://127.0.0.1:8000/docs

或使用一键脚本（自动创建虚拟环境 + 安装依赖 + 读取 .env）:
```bash
chmod +x scripts/start.sh
./scripts/start.sh
```

### 5. 环境变量 (.env 可选)
```env
# 如使用 MySQL（优先按 MYSQL_* 组装 URL）
MYSQL_HOST=36.111.150.146
MYSQL_PORT=3306
MYSQL_USER=rdfz-md
MYSQL_PASSWORD=***
MYSQL_DB=rdfz_md
MYSQL_CHARSET=utf8mb4

# 或直接指定（指定后忽略单项变量）
# DATABASE_URL=mysql+aiomysql://rdfz-md:***@36.111.150.146:3306/rdfz_md?charset=utf8mb4

# SQLite 回退（未提供 MySQL 信息时）
# DATABASE_URL=sqlite+aiosqlite:///./app.db

JWT_SECRET_KEY=change_me
ACCESS_TOKEN_EXPIRE_MINUTES=120
```

### 6. 目录结构
```
app/
  core/
  models/
  schemas/
  repositories/
  services/
  api/
    routes/
  main.py
```

### 7. 已实现模块
- 通用约定：分页结构、错误格式（基础版）
- 认证接口：注册 / 登录 / 当前用户
- 用户接口：列表（管理员）、获取、更新、改密码、删除

### 8. 后续
- 引入 Alembic 迁移
- 统一异常处理（更多错误码）
- 增加刷新 Token / 权限中间件
- 其它业务模块按 SRS 继续扩展

## 示例请求
注册:
```
POST /auth/register
{"username":"alice","email":"a@b.com","password":"pass123"}
```
登录:
```
POST /auth/login
{"email":"a@b.com","password":"pass123"}
```
