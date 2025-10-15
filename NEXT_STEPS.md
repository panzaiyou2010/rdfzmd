# 图库模块完善 - 下一步操作指南

## 当前状态 ✅

图库模块的权限控制功能已经完成后端实现，包括：

1. ✅ **数据模型** - 新增审核历史和浏览记录表
2. ✅ **服务层** - 实现权限过滤、浏览计数、审核历史等功能
3. ✅ **API层** - 更新所有端点以支持权限控制
4. ✅ **数据库迁移** - Alembic配置完成，迁移脚本已生成
5. ✅ **测试框架** - 编写了完整的测试用例

## 立即执行的验证步骤

### 1. 运行验证脚本（5分钟）

```bash
cd /Users/zujipan/feiyanggit/rdfz-md
python scripts/verify_gallery_permissions.py
```

这个脚本会：
- 创建测试数据（用户和图片）
- 验证权限控制逻辑
- 生成测试报告
- 可选清理测试数据

**预期结果**：所有测试通过 ✓

### 2. 手动测试API（10分钟）

启动服务器：
```bash
./start.sh
# 或
python -m uvicorn app.main:app --reload
```

使用浏览器或Postman测试：

#### 测试1：未登录用户访问
```bash
curl http://localhost:8000/gallery
```
✓ 应该只返回 `status: "approved"` 的图片

#### 测试2：普通用户尝试访问待审核图片
```bash
# 先登录获取token
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=testuser&password=testpass"

# 使用token访问待审核图片
curl http://localhost:8000/gallery/{pending_image_id} \
  -H "Authorization: Bearer YOUR_TOKEN"
```
✓ 如果不是图片所有者，应该返回 `403 Forbidden`

#### 测试3：管理员查看统计
```bash
curl http://localhost:8000/gallery/admin/stats \
  -H "Authorization: Bearer ADMIN_TOKEN"
```
✓ 应该返回各种状态的图片统计

### 3. 检查数据库表（2分钟）

```bash
python -c "
import sqlite3
conn = sqlite3.connect('app.db')
cursor = conn.cursor()

print('=== 检查新表 ===')
cursor.execute(\"SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'image_%'\")
for row in cursor.fetchall():
    print(f'✓ 表 {row[0]} 存在')

print('\n=== 检查审核历史记录 ===')
cursor.execute('SELECT COUNT(*) FROM image_review_history')
print(f'审核历史记录数: {cursor.fetchone()[0]}')

print('\n=== 检查浏览记录 ===')
cursor.execute('SELECT COUNT(*) FROM image_view_logs')
print(f'浏览记录数: {cursor.fetchone()[0]}')
"
```

## 后续开发任务

### 阶段1：前端基础适配（预计2-3小时）

**文件：** `static/js/gallery.js`

1. **添加错误处理** (30分钟)
   ```javascript
   // 在 gallery.js 中添加
   async function handleApiResponse(response) {
       if (response.status === 403) {
           showToast('您没有权限查看此内容', 'error');
           return null;
       }
       // ... 其他错误处理
   }
   ```

2. **添加状态徽章** (30分钟)
   - 为pending/rejected图片添加视觉标识
   - 参考：`docs/gallery_frontend_updates_todo.md` 第2.2节

3. **测试基本功能** (1小时)
   - 普通用户登录查看图库
   - 尝试访问未审核图片
   - 验证错误提示正常显示

### 阶段2：管理员功能（预计4-6小时）

**详细步骤见：** `docs/gallery_frontend_updates_todo.md`

1. 状态过滤器（1小时）
2. 批量审核UI（2小时）
3. 统计仪表板（1小时）
4. 审核历史查看（1-2小时）

### 阶段3：测试与优化（预计2-3小时）

1. **运行自动化测试**
   ```bash
   pytest tests/test_gallery_permissions.py -v
   ```

2. **性能测试**
   - 测试1000+图片的列表加载速度
   - 测试批量操作性能

3. **用户体验优化**
   - 加载动画
   - 操作反馈
   - 错误恢复

## 重要提醒 ⚠️

### 数据库相关
- ✅ 数据库迁移已完成，新表已创建
- ✅ Alembic已配置并标记为最新版本
- ⚠️  如果需要修改模型，使用：
  ```bash
  alembic revision --autogenerate -m "描述"
  alembic upgrade head
  ```

### 权限逻辑
- **普通用户**：只能看到 `status=approved` 的图片
- **管理员**：可以看到所有状态的图片
- **图片所有者**：可以查看自己的图片（任何状态）
- **未登录用户**：同普通用户，只看approved

### API端点变更
所有图库API端点现在都支持可选认证：
- 不传token → 当作未登录用户处理
- 传token → 根据用户角色判断权限

## 文档参考

| 文档 | 用途 |
|------|------|
| `docs/gallery_improvements.md` | 完整的功能总结和技术细节 |
| `docs/gallery_frontend_updates_todo.md` | 前端开发详细清单 |
| `tests/test_gallery_permissions.py` | pytest测试用例 |
| `scripts/verify_gallery_permissions.py` | 快速验证脚本 |

## 遇到问题？

### 验证脚本失败
1. 检查数据库连接：确保 `app.db` 存在
2. 检查导入错误：确保所有依赖已安装
3. 查看详细错误信息：脚本会打印完整的traceback

### API测试失败
1. 确认服务器正在运行：`ps aux | grep uvicorn`
2. 检查端口：默认是8000，可能被占用
3. 查看日志：服务器会输出详细的错误信息

### 权限不工作
1. 确认用户角色正确：查询数据库 `SELECT id, username, role FROM users`
2. 确认token有效：解码JWT查看payload
3. 启用调试模式：在 `app/core/config.py` 设置 `DEBUG=True`

## 联系支持

如需帮助，请提供：
1. 验证脚本的完整输出
2. API测试的请求和响应
3. 数据库表结构检查结果
4. 服务器日志中的错误信息

---

**祝开发顺利！** 🚀
