"""FastAPI 入口。前端由容器内静态构建产物托管，开发期可用 Vite 代理。"""
import os
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from .database import Base, engine
from .routers import communities, posts, moderation, misc, diagnostics
from .knowledge import ControlledKnowledgeFiles

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="兴趣社区讨论与跨社区分享 API",
    version="1.0.0",
    description="共享稿成稿关系：一份作者正文、逐区审批、分区讨论与严格跨区隔离。",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(communities.router, prefix="/api", tags=["社区与成员"])
app.include_router(posts.router, prefix="/api", tags=["共享稿与审核"])
app.include_router(moderation.router, prefix="/api", tags=["回复与举报"])
app.include_router(misc.router, prefix="/api", tags=["搜索/通知/审计"])
# 内部值班诊断：沿用父应用令牌，仅平台管理员/在岗审核员可用，材料在发布根之外
app.include_router(diagnostics.router, prefix="/api/diagnostics",
                   tags=["内部值班诊断（精选知识）"])


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    return JSONResponse(status_code=500,
                        content={"detail": f"服务器内部错误：{exc.__class__.__name__}: {exc}"})


# 精选知识受控发布：/knowledge 下只提供剥离映射的公开产物；
# 诊断归档（diagnostics/）在发布根之外，不经静态挂载暴露。
_knowledge_public = os.environ.get(
    "KNOWLEDGE_PUBLIC_DIR", "/app/feature-knowledge/public")
if os.path.isdir(_knowledge_public):
    app.mount("/knowledge", ControlledKnowledgeFiles(directory=_knowledge_public),
              name="feature-knowledge")

# 生产容器：托管前端构建产物（目录不存在时跳过，便于纯后端开发）
_static_dir = os.environ.get("STATIC_DIR", "/app/frontend/dist")
if os.path.isdir(_static_dir):
    app.mount("/assets", StaticFiles(directory=os.path.join(_static_dir, "assets")),
              name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        from fastapi.responses import FileResponse
        index = os.path.join(_static_dir, "index.html")
        if full_path.startswith("api/"):
            return JSONResponse(status_code=404, content={"detail": "not found"})
        return FileResponse(index)
