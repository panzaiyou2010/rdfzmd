# rdfz-md (Sandbox Campus & Minecraft Community Platform)

Content creation · Image gallery · Events · Forum · Server status · Unified permissions & moderation

## 1. Overview

本项目旨在为校园与 Minecraft 社区提供一个统一门户：文章发布、图集分享、活动组织、论坛讨论、服务器监控与互动统一在一个可扩展平台中。支持角色分级 (member / moderator / admin)、内容审核、统一错误与分页规范、软删除与审计日志。

## 2. Core Features

- User & Auth: 注册 / 登录 / JWT / 刷新令牌（可选） / 角色权限 / 审计日志
- Posts: 分类、标签、全文索引、草稿/发布、评论、点赞、浏览量统计
- Gallery: 图片分类/标签、状态审核 (pending/approved/rejected)、精选、评论、点赞
- Events: 活动创建、报名、状态流转(upcoming/ongoing/ended/cancelled)、统计
- Forum: 分类、主题、回复、置顶、锁定、浏览统计
- Server Monitor: 服务器基础信息、在线玩家快照、历史统计
- Interaction: 统一多态点赞 (post/image/topic/event)
- Observability & Safety: 审计日志、软删除、统一错误响应、字段一致命名策略
- Extensibility: 预留通知、版本历史、国际化、多语言分类

## 3. Documentation

| 文档 | 描述 |
|------|------|
| `../需求文档.md` | 系统需求规格（SRS） |
| `../API接口协议.md` | REST API 规范与示例 |
| `../数据库结构.md` | MySQL 表结构与 DDL |

## 4. Tech & Conventions

- Backend: (待实现) 推荐 Node.js / TypeScript / NestJS 或 Spring Boot（未在此仓库）
- DB: MySQL 8.x，UTF8MB4，InnoDB，统一时间戳字段 (`created_at`/`updated_at`/`deleted_at`)
- Auth: JWT（访问令牌 + 刷新令牌）+ BCrypt 密码哈希
- API 统一：分页 `{ data, pagination{ page, limit, total, totalPages } }`；错误 `{ code, message, details, traceId }`
- 命名：API camelCase；DB snake_case；多态类型字段受控枚举

## 5. Database Entities (Excerpt)

主要表（详见 `../数据库结构.md`）：
`users`, `refresh_tokens`, `audit_logs`, `posts`, `post_categories`, `post_tags`, `post_tag_map`, `post_comments`, `images`, `image_categories`, `image_tags`, `image_tag_map`, `image_comments`, `events`, `event_categories`, `event_participants`, `forum_categories`, `forum_topics`, `forum_replies`, `content_likes`, `servers`, `server_stats`, `server_players`。

## 6. Directory (Current Repo)

```text
./
├── 需求文档.md
├── API接口协议.md
├── 数据库结构.md
├── img/
│   ├── image1.jpg
│   ├── image2.jpg
│   ├── image3.jpeg
│   └── image4.jpeg
├── rdfz-md/
│   └── README.en.md (当前文件)
└── logo.png
```

## 7. 快速开始（规划 Python 后端）

当前仓库仅包含文档，以下为未来 FastAPI 实现示例流程：

```bash
# 1. Clone
git clone <repo>
cd <repo>/backend

# 2. 创建虚拟环境
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 3. 安装依赖
pip install fastapi uvicorn[standard] sqlalchemy[asyncio] alembic pydantic passlib[bcrypt] python-jose[cryptography] structlog redis aiofiles python-multipart

# 4. 环境变量
cp .env.example .env
vi .env  # DATABASE_URL, JWT_SECRET, ACCESS_TOKEN_EXPIRE_MINUTES

# 5. 数据库迁移
alembic revision --autogenerate -m "init schema"
alembic upgrade head

# 6. 启动开发服务
uvicorn app.main:app --reload

# 7. 查看接口文档
# http://localhost:8000/docs  或  /redoc
```

目录建议：`app/{core,models,schemas,repositories,services,api/routes,tasks}`，详见 `API接口协议.md` 附录 A。

## 8. API Conventions Summary

| 项目 | 约定 |
|------|------|
| 认证 | Bearer Token (Authorization 头) |
| 分页请求 | `?page=1&limit=20` |
| 分页响应 | `data[] + pagination` 对象 |
| 错误格式 | `{ code, message, details, traceId }` |
| 软删除 | `deleted_at IS NULL` 过滤 |
| 点赞唯一 | `(user_id, content_type, content_id)` 唯一约束 |
| 时间 | 统一 `TIMESTAMP`（UTC 或指定时区） |

## 9. Contribution Guide

欢迎贡献：
 
1. Fork & Clone
2. 创建分支：`feat/<scope>` / `fix/<issue>`
3. 提交信息遵循 Conventional Commits（示例：`feat(post): add post search index`）
4. 提交 PR（描述变更 / 关联 issue / 截图如有 UI）

## 10. Roadmap (Snapshot)

- [ ] 用户体系后端实现
- [ ] 文章 & 图库接口实现 + 测试
- [ ] 活动与论坛模块落地
- [ ] 服务器监控采集任务
- [ ] 通知与 WebSocket 实时消息
- [ ] 国际化多语言支持

## 11. 认证与刷新机制 (当前实现摘要)

后端 FastAPI 已实现用户注册 / 登录 / 刷新 / 登出 / 软删除。

### Token 字段

返回统一驼峰：

- accessToken (短期访问令牌)
- refreshToken (长期刷新令牌，7 天有效，刷新时轮换)
- tokenType (bearer)

### 登录 & 注册

`POST /auth/login` 与 `POST /auth/register` 均返回 accessToken + refreshToken + user。

### 刷新

`POST /auth/refresh` 传 `{ "refreshToken": "..." }`：

- 校验与数据库 token_hash 比对；
- 成功后删除旧记录并颁发新对（一次性使用策略）；
- 失败 / 过期返回 401。

### 登出

`POST /auth/logout` 传 refreshToken，若存在即删除，返回 204（幂等且避免信息泄露）。

### 前端自动刷新策略

`index.html` 内封装 `makeRequest`：接口 401 且本地存在 refreshToken 时自动调用 `/auth/refresh`，成功后重试一次原请求。

### 建议后续强化

- 限制每用户 refresh token 最大数量 (设备多端控制)
- 定时清理过期 refresh token
- 注销账号时批量失效其全部 refresh token
- 记录 refresh token 的 UA / IP / 最后使用时间，提供安全面板
- 高敏操作二次验证（Re-auth / OTP）

## 11. License

待定（建议：MIT 或 Apache-2.0）

## 12. Acknowledgements

灵感来源：校园社群与 Minecraft 社区的综合互动需求。

---
若你正在实现后端，请先阅读：`需求文档.md`、`API接口协议.md`、`数据库结构.md`。

---
Generated documentation baseline. Further improvements welcome.
