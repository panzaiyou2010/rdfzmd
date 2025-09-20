from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from .core.config import get_settings
from contextlib import asynccontextmanager
from .api.routes import auth, users
from .api import deps
from .core.database import engine, Base
import asyncio

settings = get_settings()

from .core.database import AsyncSessionLocal  # 供 lifespan 使用

@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期：启动 -> 运行 -> 关闭
    1. 启动阶段：建表（演示环境），插入默认管理员
    2. 关闭阶段：释放数据库连接池
    """
    # 启动阶段
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # 默认管理员
    from sqlalchemy import select
    from .models.user import User
    from .core.security import get_password_hash
    async with AsyncSessionLocal() as session:
        res = await session.execute(select(User).where(User.username == "admin"))
        if not res.scalar_one_or_none():
            session.add(User(
                username="admin",
                email="admin@example.com",
                password_hash=get_password_hash("admin123"),
                role="admin",
                nickname="超级管理员",
                is_verified=True
            ))
            await session.commit()

    yield  # 应用运行期

    # 关闭阶段（可按需扩展）
    await engine.dispose()

# 创建FastAPI应用（合并参数，启用 lifespan）
app = FastAPI(
    root_path="/rdfz-md-server",
    title=settings.app_name,
    description="RDFZ MD Server API",
    version=getattr(settings, "VERSION", "0.1.0"),
    lifespan=lifespan,
    servers=[
        {"url": "http://127.0.0.1:8000/rdfz-md-server", "description": "Local with root_path"}
    ]
)


# 挂载静态文件
app.mount("/static", StaticFiles(directory="static"), name="static")

# 模板配置
templates = Jinja2Templates(directory="templates")

# CORS
if settings.backend_cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.backend_cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

## 启动逻辑已迁移到 lifespan，不再需要 on_startup 事件

@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    response = await call_next(request)
    return response

# Routers
app.include_router(auth.router)
app.include_router(users.router)

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    """首页路由，返回前端页面"""
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.get("/api-console", response_class=HTMLResponse)
async def api_console(request: Request):
    return templates.TemplateResponse("api_console.html", {"request": request})
