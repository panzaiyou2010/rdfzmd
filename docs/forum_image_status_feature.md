# 论坛图片审核状态显示功能

## 功能概述
在论坛发帖时上传的图片，实现以下可见性规则：
1. **帖子作者**：可以看到自己帖子中的所有图片（无论审核状态）
2. **管理员**：可以看到所有图片（无论审核状态）
3. **其他用户**：只能看到已审核通过（approved）的图片

对于未审核的图片，帖子作者和管理员可以看到状态标签：
- **审核中（pending）**：黄色标签
- **未通过（rejected）**：红色标签

## 修改文件

### 1. 前端文件修改

#### `static/js/forum.js`
- 修改 `renderPostImage(image, post)` 方法
  - 添加权限检查逻辑：检查当前用户是否为管理员或帖子作者
  - 为未审核的图片添加状态标签显示
  
- 新增 `getImageStatusBadge(status, isAdmin, isPostAuthor)` 方法
  - 根据图片状态返回相应的标签HTML
  - `pending` → 黄色"审核中"标签
  - `rejected` → 红色"未通过"标签
  - `approved` → 不显示标签

#### `static/js/forum_post.js`
- 修改 `renderPostImage(image, post)` 方法（同 forum.js）
- 新增 `getImageStatusBadge(status, isAdmin, isPostAuthor)` 方法（同 forum.js）

### 2. 图片渲染逻辑

```javascript
// 权限检查
const isAdmin = currentUser && (currentUser.role === 'admin' || currentUser.role === 'super_admin');
const isPostAuthor = post && currentUser && currentUser.id === post.author?.id;

// 未审核图片的可见性
if (image.status && image.status !== 'approved') {
    if (!isAdmin && !isPostAuthor) {
        return ''; // 普通用户看不到未审核的图片
    }
}
```

### 3. 状态标签样式

状态标签位于图片右上角，采用绝对定位：

```html
<div class="absolute top-2 right-2 bg-yellow-500 text-white text-xs font-bold px-2 py-1 rounded-full shadow-lg">
    <i class="fa fa-clock-o mr-1"></i>审核中
</div>
```

## 用户体验

### 帖子作者视角
1. 发帖上传图片后，立即可以在自己的帖子中看到所有图片
2. 未审核的图片会显示"审核中"黄色标签，清楚地知道图片状态
3. 如果图片被拒绝，会显示"未通过"红色标签

### 普通用户视角
1. 只能看到已审核通过的图片
2. 未审核或被拒绝的图片完全不可见

### 管理员视角
1. 可以看到所有状态的图片
2. 未审核的图片会显示状态标签，方便审核管理

## 技术实现要点

1. **前端状态判断**：通过 `image.status` 字段判断图片审核状态
2. **权限控制**：检查 `currentUser.role` 和 `post.author.id` 实现细粒度权限控制
3. **视觉反馈**：使用 Font Awesome 图标和颜色编码提供直观的状态提示
4. **响应式设计**：标签使用绝对定位，不影响图片布局

## 状态类型说明

- `approved`：已审核通过（默认状态，不显示标签）
- `pending`：待审核（黄色"审核中"标签）
- `rejected`：审核未通过（红色"未通过"标签）

## 测试建议

1. 以普通用户身份发帖并上传图片，验证能否看到自己的未审核图片
2. 以其他用户身份访问该帖子，验证是否看不到未审核的图片
3. 以管理员身份访问，验证是否能看到所有图片及其状态
4. 审核图片后，验证其他用户是否能正常看到已审核的图片

## 更新日期
2025年10月20日
