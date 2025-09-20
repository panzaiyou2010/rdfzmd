#!/usr/bin/env bash
# 删除仓库中所有 __pycache__ 目录以及 *.pyc 文件（默认排除 .venv）
# 使用方式：bash scripts/clean_pycache.sh  (在仓库根目录执行)
# 可加 -a 参数包含 .venv 目录： bash scripts/clean_pycache.sh -a
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INCLUDE_VENV=false
if [[ "${1:-}" == "-a" ]]; then
  INCLUDE_VENV=true
fi

echo "[clean_pycache] root: $ROOT_DIR"
if $INCLUDE_VENV; then
  # 删除 __pycache__
  find "$ROOT_DIR" -type d -name __pycache__ -prune -print -exec rm -rf {} +
  # 删除散落的 .pyc
  find "$ROOT_DIR" -type f -name '*.pyc' -print -delete
else
  # 删除（排除 .venv）
  find "$ROOT_DIR" -path "*/.venv/*" -prune -o -type d -name __pycache__ -print -exec rm -rf {} +
  find "$ROOT_DIR" -path "*/.venv/*" -prune -o -type f -name '*.pyc' -print -delete
fi

echo "[clean_pycache] done."
