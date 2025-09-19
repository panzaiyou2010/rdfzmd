# 基于官方 Python 镜像（推荐 slim/bullseye 以减小体积）
FROM python:3.12-slim

# 设置工作目录
WORKDIR /app

# 安装系统依赖（如需编译 bcrypt/greenlet/aiomysql）
RUN apt-get update && \
    apt-get install -y build-essential gcc libffi-dev libpq-dev default-libmysqlclient-dev && \
    rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements.txt ./

# 安装 Python 依赖
RUN pip install --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# 复制项目代码
COPY . .

# 暴露端口
EXPOSE 8000

# 启动命令（可用 start.sh 或直接 uvicorn）
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
