# RDFZ Sandbox 前端项目

这是 RDFZ 沙盒社的前端项目，基于原有页面参考重新构建，实现了完整的用户管理和活动系统。

## 项目结构

```
sandbox/
├── js/
│   ├── config.js          # 配置文件（API端点、存储键等）
│   ├── api.js             # API服务层（封装所有HTTP请求）
│   ├── utils.js           # 工具函数（日期、验证、DOM操作等）
│   └── app.js             # 全局应用逻辑
├── css/
│   └── style.css          # 自定义样式（补充Tailwind CSS）
├── index.html             # 首页
├── login.html             # 登录页面
├── register.html          # 注册页面
├── users.html             # 用户列表页面
├── profile.html           # 个人中心页面
└── activities.html        # 活动中心页面
```

## 功能特性

### 用户认证系统
- ✅ 用户注册（邮箱验证、密码强度检查）
- ✅ 用户登录（记住登录状态）
- ✅ JWT令牌管理（自动刷新）
- ✅ 退出登录

### 用户管理
- ✅ 用户列表展示
- ✅ 搜索和筛选用户
- ✅ 用户信息分页显示
- ✅ 个人资料查看和编辑
- ✅ 用户统计信息

### 活动系统
- ✅ 活动列表展示
- ✅ 活动搜索和筛选
- ✅ 活动详情查看
- ✅ 活动报名功能
- ✅ 活动状态管理

### 技术栈
- **前端框架**: 原生JavaScript ES6+
- **CSS框架**: Tailwind CSS
- **图标库**: Font Awesome
- **状态管理**: localStorage + Session管理
- **HTTP请求**: Fetch API + 封装的ApiService

## API 接口

项目连接到后端API：`http://36.111.150.146:8888/rdfz-md-server`

### 主要接口

#### 认证相关
- `POST /auth/register` - 用户注册
- `POST /auth/login` - 用户登录
- `POST /auth/logout` - 用户退出
- `POST /auth/refresh` - 刷新令牌

#### 用户相关
- `GET /users` - 获取用户列表
- `GET /users/me` - 获取当前用户信息
- `PUT /users/:id` - 更新用户信息

#### 活动相关
- `GET /activities` - 获取活动列表
- `POST /activities/:id/join` - 参与活动

## 页面说明

### 首页 (index.html)
- 展示网站介绍和最新活动
- 响应式导航栏
- 用户登录状态显示

### 登录页面 (login.html)
- 用户登录表单
- 输入验证和错误提示
- 记住登录状态
- 重定向处理

### 注册页面 (register.html)
- 用户注册表单
- 实时密码强度检查
- 邮箱格式验证
- 表单数据验证

### 用户列表 (users.html)
- 分页展示所有用户
- 搜索用户功能
- 按角色和验证状态筛选
- 用户统计信息

### 个人中心 (profile.html)
- 查看个人信息
- 编辑个人资料
- 查看参与的活动
- 数据导出功能

### 活动中心 (activities.html)
- 活动列表展示
- 活动搜索和筛选
- 活动详情模态框
- 活动报名功能

## 使用方法

1. **部署**：将整个 `sandbox` 目录部署到Web服务器
2. **配置**：根据需要修改 `js/config.js` 中的API地址
3. **访问**：通过浏览器访问 `index.html`

## 开发说明

### 配置修改
如需修改API地址或其他配置，请编辑 `js/config.js` 文件：

```javascript
const CONFIG = {
    API_BASE_URL: 'http://your-api-server:port/api-prefix',
    // ... 其他配置
};
```

### 样式自定义
自定义样式可以在 `css/style.css` 中添加，该文件补充了Tailwind CSS没有的样式。

### 功能扩展
- 新增页面：参考现有页面结构创建
- API集成：使用 `apiService` 进行API调用
- 工具函数：在 `utils.js` 中添加通用工具函数

## 兼容性

- 现代浏览器（Chrome 60+, Firefox 60+, Safari 12+）
- 移动端响应式设计
- 支持触摸设备

## 注意事项

1. 确保后端API服务正常运行
2. 检查CORS配置允许前端域名访问
3. JWT令牌过期会自动尝试刷新
4. 本地存储用于保持登录状态

## 更新日志

### v1.0.0 (2024-01-01)
- 完成基础用户认证系统
- 实现用户列表和个人中心
- 添加活动管理功能
- 响应式设计优化