from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, FileResponse
from .core.config import get_settings
from contextlib import asynccontextmanager
from .api.routes import auth, users, activities, points, points_vouchers, gallery, forum
from .api import deps
from .core.database import engine, Base
import asyncio
import uuid
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pathlib import Path

def api_success(data=None, message="OK", code=0):
    return {"code": code, "message": message, "data": data}

class AppError(Exception):
    def __init__(self, message: str, code: int = 10000, status_code: int = 400, data=None):
        self.message = message
        self.code = code
        self.status_code = status_code
        self.data = data


settings = get_settings()

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
FAVICON_FILENAME = "favicon.ico"
FRONTEND_PAGES = {
    "index",
    "activities",
    "login",
    "register",
    "profile",
    "users",
    "vouchers",
    "about",
    "forum",
    "gallery",
    "forum_post",
    "privacy",
    "terms",
    "404",
}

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
                role="super_admin",
                nickname="超级管理员",
                is_verified=True
            ))
            await session.commit()

    yield  # 应用运行期

    # 关闭阶段（可按需扩展）
    await engine.dispose()

# 创建FastAPI应用（合并参数，启用 lifespan）
app = FastAPI(
    root_path=settings.root_path,
    title=settings.app_name,
    description="RDFZ MD Server API",
    version=getattr(settings, "VERSION", "0.1.0"),
    lifespan=lifespan,
    servers=[
        {"url": "http://127.0.0.1:8000/rdfz-md-server", "description": "Local with root_path"}
    ]
)


# 挂载静态文件目录
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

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

# 静态文件路由 - 必须在API路由之前
@app.get("/css/{file_path:path}", include_in_schema=False)
async def serve_css(file_path: str):
    css_file = STATIC_DIR / "css" / file_path
    if css_file.exists() and css_file.is_file():
        return FileResponse(css_file, media_type="text/css")
    raise HTTPException(status_code=404)

@app.get("/js/{file_path:path}", include_in_schema=False)
async def serve_js(file_path: str):
    js_file = STATIC_DIR / "js" / file_path
    if js_file.exists() and js_file.is_file():
        return FileResponse(js_file, media_type="application/javascript")
    raise HTTPException(status_code=404)

@app.get("/images/{file_path:path}", include_in_schema=False)
async def serve_images(file_path: str):
    img_file = STATIC_DIR / "images" / file_path
    if img_file.exists() and img_file.is_file():
        return FileResponse(img_file)
    raise HTTPException(status_code=404)

@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    favicon_path = STATIC_DIR / "images" / FAVICON_FILENAME
    if favicon_path.exists():
        return FileResponse(favicon_path)
    # 返回一个空的ico文件避免404错误
    return (
        FileResponse(STATIC_DIR / "images" / FAVICON_FILENAME)
        if (STATIC_DIR / "images" / FAVICON_FILENAME).exists()
        else ""
    )

# API Routers
app.include_router(auth.router)
app.include_router(auth.router, prefix="/api")

app.include_router(users.router)
app.include_router(users.router, prefix="/api")

app.include_router(activities.router)
app.include_router(activities.router, prefix="/api")

app.include_router(points.router)
app.include_router(points.router, prefix="/api")
app.include_router(points.admin_router)
app.include_router(points.admin_router, prefix="/api")
app.include_router(points_vouchers.router)
app.include_router(points_vouchers.router, prefix="/api")
app.include_router(gallery.router)
app.include_router(gallery.router, prefix="/api")
app.include_router(forum.router)
app.include_router(forum.router, prefix="/api")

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

@app.exception_handler(404)
async def not_found_handler(request: Request, exc: HTTPException):
    """全局404处理器，返回404.html页面"""
    # 检查请求路径是否以.html结尾或者是前端页面
    path = request.url.path
    if path.endswith('.html') or path in ['/', '/index.html'] or any(path.startswith(f'/{page}') for page in FRONTEND_PAGES):
        return FileResponse(STATIC_DIR / "404.html", status_code=404)
    else:
        # 对于API请求，返回JSON格式的404响应
        trace_id = getattr(request.state, 'trace_id', None)
        return JSONResponse(
            status_code=404, 
            content={"code": 404, "message": "Not Found", "data": {"traceId": trace_id}}
        )

@app.get("/", include_in_schema=False)
async def serve_index():
    """首页路由，返回静态前端页面"""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/index.html", include_in_schema=False)
async def serve_index_html():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/{page_name}.html", include_in_schema=False)
async def serve_frontend_page(page_name: str):
    if page_name not in FRONTEND_PAGES:
        raise HTTPException(status_code=404, detail="Page not found")
    return FileResponse(STATIC_DIR / f"{page_name}.html")

@app.get("/health")
async def health():
    return api_success({"status": "ok"})


