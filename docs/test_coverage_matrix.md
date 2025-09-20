# 已实现 API 单元测试覆盖矩阵

生成时间: 2025-09-20

基础前缀: (以 `app.main` 实际挂载为准，此处测试使用 BASE = `/rdfz-md-server`)

## 说明
- 状态列:
  - ✅ Tested: 有直接测试用例覆盖成功路径（可能尚未覆盖异常 / 权限 / 边界）
  - ⚠ Partial: 仅覆盖部分（如缺少失败/权限/参数错误分支）
  - ❌ Missing: 已实现但当前没有测试
- 推荐优先顺序：先补齐认证 & 用户关键安全分支，再拓展更多业务模块。

## 1. 认证 (auth)
| 方法 | 路径 | 描述 | 状态 | 备注 |
|------|------|------|------|------|
| POST | /auth/register | 注册 | ✅ | 覆盖重复注册 code=1，缺少字段验证失败、弱密码等 |
| POST | /auth/login | JSON 登录 | ✅ | 覆盖成功 + 错误密码；缺少不存在邮箱、锁定策略等 |
| POST | /auth/token | 表单登录 | ❌ | 未写测试；需 form-urlencoded |
| POST | /auth/refresh | 刷新令牌 | ✅ | 覆盖旧 token 失效；缺少伪造 / 过期 / 重放并发场景 |
| POST | /auth/logout | 注销 refresh token | ✅ | 缺少重复注销幂等性断言 |
| GET  | /auth/me | 当前用户 | ✅ | 覆盖有/无认证；缺少失效 token / 过期 token |

## 2. 用户 (users)
| 方法 | 路径 | 描述 | 状态 | 备注 |
|------|------|------|------|------|
| GET  | /users | 用户列表(管理员) | ✅ | 覆盖成功 + 非管理员访问 (401/403) |
| GET  | /users/{user_id} | 获取用户 | ❌ | 未测试 |
| PUT  | /users/{user_id} | 更新用户(本人或管理员) | ⚠ | 仅覆盖管理员改其它用户；缺少本人更新、自身越权403 |
| PUT  | /users/{user_id}/role | 更新角色(管理员) | ❌ | 未测试角色变更及非法角色值 |
| DELETE | /users/{user_id} | 删除用户(管理员) | ❌ | 未测试 |
| GET  | /users/me | 当前用户信息 | ❌ | 逻辑存在但测试里访问 `/users/me` 失败(404) => 真实端点存在; 需用此而不是 `/auth/me`? 两者都存在，应测试一致性 |
| PUT  | /users/me | 更新当前用户 | ⚠ | 已写测试但 404 -> 说明 BASE 或路由顺序/挂载冲突；暂未通过 |
| PUT  | /users/me/password | 修改当前用户密码 | ⚠ | 测试 422 因字段名错误，应使用 currentPassword/newPassword |
| DELETE | /users/me | 注销当前用户 | ❌ | 未测试 |

## 3. 其它业务模块
当前代码库仅包含 auth 与 users 路由，其它协议（posts/gallery/events/...）尚未实现，因此不做覆盖统计；待实现后添加。

## 4. 主要缺口与快速修复建议
1. 修复失败测试：
   - `/users/me` 相关：确认 `app.main` 中路由前缀与 BASE；若 BASE = `/rdfz-md-server`，确认是否 include_router(users.router, prefix="/users") 放在其它路径下；可能测试 BASE 错误。
   - 密码修改参数：改为 `currentPassword` 对应 `PasswordChange.current_password`。
2. 新增最小测试：
   - GET `/users/{id}` 成功 + 未认证 (401)
   - PUT `/users/{id}/role` 成功 + 非管理员 (403)
   - DELETE `/users/{id}` 成功 + 非管理员 (403)
   - PUT `/users/me/password` 旧密码错误 (401/400) 期望状态码视实现
   - POST `/auth/token` 表单登录（使用 data=, headers= 来模拟）
3. 安全/边界：
   - /auth/refresh：伪造 token 字符串、修改 payload、过期模拟（可临时 monkeypatch 过期时间或构造 exp 过去）
   - 分页：/users?page=2 超过总页数返回空 items。

## 5. 下一步行动（建议执行顺序）
1. 修复现有失败用例（修改测试参数 / BASE 路径）
2. 添加缺失的最小覆盖（角色更新、获取单个用户、删除、表单登录、注销当前用户）
3. 扩展异常与权限分支
4. 引入 coverage 工具（pytest-cov）并设定最低阈值（例如 70% 起步）

---
如需，我可以直接提交测试修复补丁与新增基础用例。请指示是否继续自动修复。
