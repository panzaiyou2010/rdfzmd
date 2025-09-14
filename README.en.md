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

## 7. Quick Start (Planned Python Backend)

以下为未来 Python FastAPI 实现参考（当前仓库仅含文档，代码结构示例）：

```bash
# 1. Clone
git clone <repo>
cd <repo>/backend

# 2. Create virtual env
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 3. Install dependencies (示例)
pip install fastapi uvicorn[standard] sqlalchemy[asyncio] alembic pydantic passlib[bcrypt] python-jose[cryptography] structlog redis aiofiles python-multipart

# 4. Env
cp .env.example .env
vi .env   # DATABASE_URL=mysql+aiomysql://user:pass@localhost:3306/rdfz  JWT_SECRET=...  ACCESS_TOKEN_EXPIRE_MINUTES=120

# 5. Alembic init & first migration (示例)
alembic init migrations
alembic revision --autogenerate -m "init schema"
alembic upgrade head

# 6. Run dev server
uvicorn app.main:app --reload

# 7. Open API docs
# http://localhost:8000/docs  or  /redoc
```

后端目录建议：`app/{core,models,schemas,repositories,services,api/routes,tasks}`，详见 `API接口协议.md` 附录 A。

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

## 11. License

待定（建议：MIT 或 Apache-2.0）

## 12. Acknowledgements

灵感来源：校园社群与 Minecraft 社区的综合互动需求。

---
若你正在实现后端，请先阅读：`需求文档.md`、`API接口协议.md`、`数据库结构.md`。

---
Generated documentation baseline. Further improvements welcome.
