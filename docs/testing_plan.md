接口测试用例矩阵 (初版)
=========================

Root Path: /rdfz-md-server

Auth 模块
----------

1. POST /auth/register
   - 成功: 新用户 -> code=0, data.accessToken/refreshToken 非空, user.role=member
   - 已存在: 相同 email -> HTTP 200, code=1, tokens 为空
   - 校验失败: 缺字段/邮箱格式 -> 422, code=10001

2. POST /auth/login (JSON)
   - 成功: 返回 code=0 token 字段 camelCase
   - 失败: 密码错误 -> 401 code=401
   - 失败: 用户不存在 -> 401

3. POST /auth/token (表单)
   - 成功: 返回 access_token / refresh_token (snake_case, 兼容 OAuth2)
   - 失败: 同 login 失败场景

4. POST /auth/refresh
   - 成功: 旧 refreshToken 删除, 返回新 token 对
   - 失败: 使用已刷新过的旧 token -> 401
   - 失败: 伪造或格式错误 -> 401
   - 失败: 过期 (需构造 exp 已过期 token)

5. POST /auth/logout
   - 成功: code=0 即使 token 不存在
   - 连续两次登出同一 token：第二次仍 code=0

6. GET /auth/me
   - 成功: Bearer 有效 accessToken -> 用户数据
   - 失败: 无 Authorization -> 401
   - 失败: 过期 accessToken -> 401

Users 模块
----------

1. GET /users
   - 成功: 管理员 -> 列表 pagination 字段完整 camelCase
   - 失败: 普通用户访问 -> 403/401 (当前依赖 get_current_admin, 未登录 401, 普通用户 403)

2. GET /users/{user_id}
   - 成功: 自己或管理员 -> 用户信息
   - 失败: 未登录 -> 401

3. PUT /users/{user_id}
   - 成功: 自己修改 -> 返回更新后
   - 成功: 管理员修改他人 -> OK
   - 失败: 其他普通用户修改他人 -> 403

4. PUT /users/{user_id}/role
   - 成功: 管理员更改角色
   - 失败: 普通用户 -> 403

5. GET /users/me
   - 成功: 登录用户返回自身
   - 失败: 未登录 -> 401

6. PUT /users/me
   - 成功: 正常字段变更
   - 失败: 未登录 -> 401

7. PUT /users/me/password
   - 成功: 正确旧密码 + 新密码
   - 失败: 旧密码错误 -> 400/401 (视实现)
   - 失败: 未登录 -> 401

8. DELETE /users/me
   - 成功: code=0 用户软删除，可再次登录? (如逻辑禁止需补测试)

9. DELETE /users/{user_id}
   - 成功: 管理员删除
   - 失败: 普通用户 -> 403

后续补充
--------

- 增加更多模块后扩展测试矩阵。
- 为密码策略、速率限制、审计日志补充用例。
