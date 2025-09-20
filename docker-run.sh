#!/bin/bash
# 运行 Docker 容器
set -e
IMAGE_NAME="sandbox-backend:latest"
CONTAINER_NAME="sandbox-backend"
PORT=8000

echo "[运行] 容器名: $CONTAINER_NAME，端口映射: $PORT:8000"
docker run --rm -it -p $PORT:8000 --name $CONTAINER_NAME $IMAGE_NAME
