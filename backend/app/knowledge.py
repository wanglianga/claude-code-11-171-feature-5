"""精选知识受控发布的静态托管。

普通访客的公开边界：
- 发布根 public/ 内不存在任何 .map；曾泄露过的映射 URL 与任何 .map 请求一律 404；
- 响应绝不携带 SourceMap / X-SourceMap 头（样本中 archive.js 曾以 SourceMap 头指向
  /history/R7/browser.map，常规检查只看当前页因而漏掉历史版）；
- 公开 JS/HTML 已在构建期剥除 sourceMappingURL，这里再做一次运行时防线；
- 历史别名（旧书签）内部改写到同版正式入口，改写后仍走同一套受控检查；
- 安全响应头：nosniff + no-store，诊断材料不进浏览器缓存。
内部诊断材料位于发布根之外（diagnostics/），由 /api/diagnostics/* 单独鉴权提供。
"""
import json
import os
from pathlib import Path

from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import JSONResponse, Response
from starlette.staticfiles import StaticFiles

# 修订前普通访客仍能取到映射的全部路径（含历史别名目录），修订后必须持续 404。
BLOCKED_MAP_PATHS = frozenset({
    "home.js.map",
    "archive.js.map",
    "history/R7/browser.map",
})

_MAP_HEADER_NAMES = ("sourcemap", "x-sourcemap")


def _public_root() -> Path:
    return Path(os.environ.get(
        "KNOWLEDGE_PUBLIC_DIR",
        "/app/feature-knowledge/public",
    ))


def load_alias_targets() -> dict[str, str]:
    """从公开版本索引读取历史别名 → 正式资源的改写表。"""
    manifest = _public_root() / "knowledge-manifest.json"
    if not manifest.is_file():
        return {}
    data = json.loads(manifest.read_text(encoding="utf-8"))
    return dict(data.get("alias_targets", {}))


class ControlledKnowledgeFiles(StaticFiles):
    """带映射拦截、别名改写与响应头净化的 StaticFiles。"""

    def __init__(self, directory: str | os.PathLike[str]):
        # html=True：/knowledge/ 与 /knowledge/history/R7/ 这类目录请求回落到索引页，
        # 旧书签无论带不带 index.html 都能打开同版页面。
        super().__init__(directory=directory, html=True, check_dir=True)
        self._aliases = load_alias_targets()

    @staticmethod
    def _is_map_request(rel_path: str) -> bool:
        return rel_path in BLOCKED_MAP_PATHS or rel_path.endswith(".map")

    async def get_response(self, path: str, scope):
        rel = path.lstrip("/")
        if self._is_map_request(rel):
            return JSONResponse(
                status_code=404,
                content={"detail": "该发布不提供源码映射材料"},
            )
        # 旧书签直达历史别名：改写到同版正式资源，URL 保持书签原样
        target = self._aliases.get(rel)
        if target is not None:
            scope = dict(scope)
            scope["path"] = "/" + target
            scope["raw_path"] = ("/" + target).encode("utf-8")
            rel = target
        try:
            response = await super().get_response(rel, scope)
        except StarletteHTTPException as exc:
            return JSONResponse(status_code=exc.status_code,
                                content={"detail": exc.detail})
        # 运行时第二道防线：任何映射引用头都不得随公开资源发出
        for header in _MAP_HEADER_NAMES:
            if header in response.headers:
                del response.headers[header]
        if isinstance(response, Response):
            response.headers.setdefault("X-Content-Type-Options", "nosniff")
            response.headers["Cache-Control"] = "no-store"
        return response
