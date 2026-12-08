# syntax=docker/dockerfile:1

# ===== 阶段一：构建 React + TypeScript 前端 =====
FROM node:22-alpine AS frontend
WORKDIR /build
COPY frontend/package*.json ./
RUN npm install --registry=https://registry.npmmirror.com
COPY frontend/ ./
# 受控发布：vite.config 显式 sourcemap:false，公开产物不含映射或映射引用
RUN npm run build

# ===== 阶段二：构建精选知识受控发布（纯标准库，剥离映射、生成内部诊断归档）=====
FROM python:3.12-slim AS knowledge
WORKDIR /release
COPY feature-knowledge/ ./
RUN python build_release.py
# 此阶段产物仅 public/ 与 diagnostics/；frozen 原始映射与 source-tree 不进入运行镜像

# ===== 阶段三：FastAPI 运行时（同时托管前端静态产物与受控发布） =====
FROM python:3.12-slim AS runtime
WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    STATIC_DIR=/app/frontend/dist \
    KNOWLEDGE_PUBLIC_DIR=/app/feature-knowledge/public \
    KNOWLEDGE_DIAG_DIR=/app/feature-knowledge/diagnostics \
    APP_DB_PATH=/app/data/app.db

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt

COPY backend/ ./
COPY --from=frontend /build/dist ./frontend/dist
# 只带入受控公开根与发布根之外的内部诊断归档（不含 frozen/ 与 source-tree/）
COPY --from=knowledge /release/public ./feature-knowledge/public
COPY --from=knowledge /release/diagnostics ./feature-knowledge/diagnostics
RUN chmod +x ./entrypoint.sh && mkdir -p /app/data

EXPOSE 8000
ENTRYPOINT ["./entrypoint.sh"]
