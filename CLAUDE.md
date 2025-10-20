# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a FastAPI-based campus and Minecraft community platform called "rdfz-md" that provides content creation, image gallery, events, forum, server monitoring, and unified permissions. The project includes both backend API and static frontend components.

## Development Commands

### Starting the Application
```bash
# Quick start with auto-setup
./start.sh

# Or manually:
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Testing
```bash
# Run all tests
pytest

# Run specific test file
pytest tests/test_auth.py

# Run with coverage (if installed)
pytest --cov=app
```

### Database Migration
```bash
# Create new migration
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head

# Database initialization with default admin user
python scripts/init_database.py
```

### Cache Management (Frontend)
```bash
# Update frontend cache busters (one-click release)
./scripts/release.sh          # macOS/Linux
scripts\release.bat           # Windows

# Manual cache buster update
python scripts/add_cache_buster.py

# Verify cache configuration
python scripts/verify_cache_buster.py
```

### Development Scripts
```bash
# Clean Python cache files
./scripts/clean_pycache.sh

# API smoke test
python scripts/api_smoke_test.py

# Test gallery permissions
python scripts/verify_gallery_permissions.py
```

## Architecture

### Backend Structure
- **FastAPI Application**: `app/main.py` - Main application with lifespan management, middleware, static file serving
- **Configuration**: `app/core/config.py` - Settings with MySQL/SQLite fallback using Pydantic
- **Database**: `app/core/database.py` - SQLAlchemy async setup
- **Models**: `app/models/` - SQLAlchemy ORM models (users, posts, events, forum, images, etc.)
- **API Routes**: `app/api/routes/` - FastAPI routers for different modules
- **Services**: `app/services/` - Business logic layer
- **Repositories**: `app/repositories/` - Data access layer
- **Schemas**: `app/schemas/` - Pydantic models for request/response

### Frontend Structure
- **Static Files**: `static/` directory served by FastAPI
- **Pages**: HTML files with automatic cache busting
- **Assets**: CSS, JS, images with version-controlled cache management

### Key Features
- **Authentication**: JWT with refresh tokens, role-based access (member/moderator/admin)
- **Content Management**: Posts, gallery images, events, forum topics with categories and tags
- **Permissions**: Unified role system with audit logging
- **API Conventions**: Consistent pagination, error handling, soft deletes

### Database
- **Default**: SQLite (`app.db`) for development
- **Production**: MySQL 8.x with UTF8MB4
- **Migration**: Alembic for schema versioning
- **Auto-setup**: Default admin user created on startup (username: admin, password: admin123)

### API Standards
- **Base Path**: `/rdfz-md-server`
- **Dual Routing**: Both `/api` prefixed and direct routes
- **Authentication**: Bearer token in Authorization header
- **Pagination**: `?page=1&limit=20` with `{data, pagination}` response
- **Error Format**: `{code, message, data, traceId}`
- **Soft Deletes**: `deleted_at IS NULL` filtering

### Configuration
- **Environment**: `.env` file for settings (see `.env.example`)
- **Database URL**: Auto-constructed from MYSQL_* vars or fallback to SQLite
- **CORS**: Configurable origins
- **Root Path**: `/rdfz-md-server` for reverse proxy deployment

### Static Frontend Access
- **Entry Point**: `http://localhost:8000/rdfz-md-server/`
- **API Docs**: `http://localhost:8000/rdfz-md-server/docs`
- **Main Pages**: login.html, register.html, users.html, activities.html, gallery.html, forum.html, profile.html

### Cache Management
The project includes automatic frontend cache busting to prevent user cache issues:
- Version numbers automatically added to CSS/JS resources
- One-click release scripts update all static resources
- No manual cache clearing required for users
- Cross-platform support (Windows/macOS/Linux)