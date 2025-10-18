# 静态资源缓存管理工具

## 快速开始

### 问题
前端页面更新后，用户浏览器缓存旧的CSS和JS文件，必须手动清除缓存才能看到最新版本。

### 解决方案
自动为静态资源添加版本号，每次更新后浏览器会自动加载最新版本。

## 使用方法

### 方法一：一键发布（推荐）

**macOS/Linux:**
```bash
./scripts/release.sh
```

**Windows:**
```cmd
scripts\release.bat
```

这会自动：
1. 更新所有HTML文件中的静态资源版本号
2. 提交更改
3. 询问是否推送到远程仓库

### 方法二：手动更新版本号

```bash
python scripts/add_cache_buster.py
```

### 其他命令

```bash
# 试运行（不实际修改文件）
python scripts/add_cache_buster.py --dry-run

# 使用文件哈希作为版本号
python scripts/add_cache_buster.py --hash

# 清除所有版本号
python scripts/add_cache_buster.py --clean
```

## 工作原理

脚本会将：
```html
<link rel="stylesheet" href="css/style.css">
<script src="js/app.js"></script>
```

自动转换为：
```html
<link rel="stylesheet" href="css/style.css?v=20251018161938">
<script src="js/app.js?v=20251018161938">
```

版本号改变时，浏览器会认为这是新资源，自动下载最新版本。

## 推荐工作流程

1. **开发阶段**：使用浏览器"禁用缓存"功能
2. **测试阶段**：运行 `python scripts/add_cache_buster.py --dry-run` 检查
3. **发布阶段**：运行 `./scripts/release.sh` 一键发布

## 注意事项

- ✅ 外部CDN资源（http/https开头）会自动跳过
- ✅ 只影响本地CSS和JS文件
- ✅ 不影响SEO
- ✅ 完全兼容所有浏览器

## 更多信息

详细文档请查看: [docs/cache_buster_guide.md](../docs/cache_buster_guide.md)

## 常见问题

**Q: 需要每次修改都运行吗？**  
A: 只需在发布新版本时运行。开发时使用浏览器的"禁用缓存"功能。

**Q: 会影响网站性能吗？**  
A: 不会，反而能提升性能。浏览器可以安全地缓存资源，只在版本号变化时更新。

**Q: 已经部署的网站需要重新部署吗？**  
A: 是的，运行脚本后需要重新部署（git push），用户刷新页面即可看到新版本。
