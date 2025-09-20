
FROM python:3.12-alpine

WORKDIR /app

# 设置清华 PyPI 镜像
ENV PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
ENV PIP_TRUSTED_HOST=pypi.tuna.tsinghua.edu.cn

# 复制 requirements 文件
COPY requirements.txt .

# 安装系统依赖和 Python 包
RUN apk add --no-cache --virtual .build-deps \
        gcc \
        musl-dev \
        libffi-dev \
        postgresql-dev \
        mariadb-connector-c-dev && \
    pip install --no-cache-dir -r requirements.txt && \
    apk del .build-deps

# 复制应用代码
COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]