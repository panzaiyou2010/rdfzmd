# Git 配置文件说明

本项目已添加完善的 Git 提交过滤配置文件，用于规范代码提交和版本控制。

## 配置文件列表

### 1. `.gitignore` - Git 忽略文件配置

该文件定义了不需要提交到版本库的文件和目录，包括：

#### Python 相关
- `__pycache__/` - Python 字节码缓存目录
- `*.pyc`, `*.pyo` - Python 编译文件
- `.venv/`, `venv/`, `ENV/` - 虚拟环境目录
- `*.egg-info/` - Python 包信息
- `.pytest_cache/` - Pytest 缓存
- `.mypy_cache/` - MyPy 类型检查缓存

#### 数据库相关
- `*.db`, `*.sqlite`, `*.sqlite3` - SQLite 数据库文件
- `app.db` - 应用数据库

#### IDE 和编辑器
- `.vscode/` - VS Code 配置
- `.idea/` - PyCharm 配置
- `*.swp`, `*.swo` - Vim 临时文件

#### 操作系统
- `.DS_Store` - macOS 文件系统元数据
- `Thumbs.db` - Windows 缩略图缓存
- `desktop.ini` - Windows 桌面配置

#### 环境变量
- `.env` - 环境变量文件（包含敏感信息）
- `.env.local`, `.env.*.local` - 本地环境变量

#### 用户上传文件
- `static/uploads/*` - 用户上传的文件（保留目录结构）

#### 日志和临时文件
- `*.log` - 日志文件
- `*.tmp`, `*.temp` - 临时文件
- `*.bak`, `*.backup` - 备份文件

#### 其他
- `node_modules/` - Node.js 依赖（如果有）
- `.coverage` - 测试覆盖率数据
- `htmlcov/` - 覆盖率报告

### 2. `.gitattributes` - Git 属性配置

该文件定义了文件的提交属性和行为，包括：

#### 行尾符规范化
- **LF (Unix)**: Python、Shell、HTML、CSS、JS、Markdown 等文本文件
- **CRLF (Windows)**: `.bat`, `.cmd`, `.ps1` 等 Windows 脚本
- **Auto**: 其他文本文件自动检测

#### 文件类型标记
- **文本文件**: 
  - 代码文件 (`.py`, `.js`, `.html`, `.css`)
  - 配置文件 (`.yml`, `.json`, `.toml`, `.ini`)
  - 脚本文件 (`.sh`, `.bash`)
  - 文档文件 (`.md`, `.sql`)

- **二进制文件**:
  - 图片 (`.png`, `.jpg`, `.gif`, `.ico`)
  - 数据库 (`.db`, `.sqlite`)
  - 压缩包 (`.zip`, `.tar`, `.gz`)
  - 字体 (`.ttf`, `.woff`, `.woff2`)
  - 文档 (`.pdf`, `.docx`)

#### Diff 优化
- Python 文件使用 Python diff 驱动
- HTML 文件使用 HTML diff 驱动

#### Linguist 语言检测
- 标记检测的语言：Markdown, Python, JavaScript
- 标记第三方代码：`static/js/vendor/*`, `static/css/vendor/*`

### 3. `static/uploads/.gitkeep`

保留用户上传目录的结构，但不提交其中的文件内容。

## 使用建议

### 添加新的忽略规则
如需添加新的忽略规则，编辑 `.gitignore` 文件：

```bash
# 忽略某个特定文件
path/to/specific-file.txt

# 忽略某个目录
path/to/directory/

# 忽略某种类型的文件
*.extension
```

### 强制添加被忽略的文件
如果需要提交被 `.gitignore` 忽略的文件，使用：

```bash
git add -f path/to/file
```

### 检查哪些文件被忽略
查看特定文件是否被忽略：

```bash
git check-ignore -v path/to/file
```

查看所有被忽略的文件：

```bash
git status --ignored
```

### 清理已被忽略但已提交的文件
如果某些文件已经被提交但现在想忽略它们：

```bash
# 从 Git 中删除但保留本地文件
git rm --cached path/to/file

# 提交更改
git commit -m "Remove tracked files now in .gitignore"
```

## 重要提示

⚠️ **敏感信息保护**
- `.env` 文件包含数据库密码、密钥等敏感信息，已被忽略
- 永远不要提交包含密码、密钥、令牌等敏感信息的文件
- 使用 `.env.example` 作为配置模板

⚠️ **数据库文件**
- 数据库文件（`app.db`）不应提交到版本库
- 使用数据库迁移脚本（Alembic）来管理数据库结构变更

⚠️ **用户上传文件**
- 用户上传的图片、文档等不应提交到版本库
- 建议使用对象存储服务（如 OSS）来存储用户文件

## 参考资源

- [GitHub .gitignore 模板](https://github.com/github/gitignore)
- [Git 官方文档 - gitignore](https://git-scm.com/docs/gitignore)
- [Git 官方文档 - gitattributes](https://git-scm.com/docs/gitattributes)

## 更新日期

2025年10月18日
