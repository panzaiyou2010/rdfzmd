from fastapi import FastAPI, Request, HTTPException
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
import uuid
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

def api_success(data=None, message="OK", code=0):
    return {"code": code, "message": message, "data": data}

class AppError(Exception):
    def __init__(self, message: str, code: int = 10000, status_code: int = 400, data=None):
        self.message = message
        self.code = code
        self.status_code = status_code
        self.data = data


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
    # 生成 traceId
    trace_id = str(uuid.uuid4())
    request.state.trace_id = trace_id
    response = await call_next(request)
    response.headers["X-Trace-Id"] = trace_id
    return response

# Routers
app.include_router(auth.router)
app.include_router(users.router)

@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    trace_id = getattr(request.state, 'trace_id', None)
    payload = {"code": exc.code, "message": exc.message, "data": (exc.data or {})}
    if isinstance(payload["data"], dict):
        payload["data"].setdefault("traceId", trace_id)
    else:
        payload["data"] = {"value": payload["data"], "traceId": trace_id}
    return JSONResponse(status_code=exc.status_code, content=payload)

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    trace_id = getattr(request.state, 'trace_id', None)
    return JSONResponse(status_code=exc.status_code, content={"code": exc.status_code, "message": exc.detail if exc.detail else "HTTP Error", "data": {"traceId": trace_id}})

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = []
    for e in exc.errors():
        errors.append({"loc": e.get("loc"), "msg": e.get("msg"), "type": e.get("type")})
    trace_id = getattr(request.state, 'trace_id', None)
    return JSONResponse(status_code=422, content={"code": 10001, "message": "Validation Failed", "data": {"errors": errors, "traceId": trace_id}})

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    """首页路由，返回前端页面"""
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/health")
async def health():
    return api_success({"status": "ok"})

@app.get("/api-console", response_class=HTMLResponse)
async def api_console(request: Request):
    return templates.TemplateResponse("api_console.html", {"request": request})
