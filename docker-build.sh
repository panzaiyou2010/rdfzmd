#!/bin/bash
# 构建 Docker 镜像
set -e
IMAGE_NAME="sandbox-backend:latest"
DOCKERFILE="Dockerfile"
CONTEXT="."

echo "[构建] 镜像名: $IMAGE_NAME"
docker build -t $IMAGE_NAME -f $DOCKERFILE $CONTEXT
