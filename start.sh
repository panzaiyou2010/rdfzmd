#!/usr/bin/env bash
set -euo pipefail

# 项目根目录为脚本所在上级
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="${SCRIPT_DIR}"
# 若仓库结构是 outer/rdfz-md (当前目录) 则保持

cd "$PROJECT_ROOT"

if [ -f .env ]; then
  echo "[info] loading .env"
  # shellcheck disable=SC2046
  export $(grep -v '^#' .env | grep -E '^[A-Za-z0-9_]+=' | xargs -0 2>/dev/null || grep -v '^#' .env | grep -E '^[A-Za-z0-9_]+=' | sed 's/\r$//') || true
fi

PYTHON_BIN="python3"
if command -v python3.12 >/dev/null 2>&1; then
  PYTHON_BIN="python3.12"
fi

if [ ! -d .venv ]; then
  echo "[info] creating virtual environment (.venv)"
  $PYTHON_BIN -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate

pip install --upgrade pip >/dev/null

echo "[info] installing dependencies"
pip install -r requirements.txt

# 显示当前使用的数据库URL
python - <<'PY'
from app.core.config import get_settings
s = get_settings()
print('[info] database_url =', s.database_url)
PY

# 启动应用
exec python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
