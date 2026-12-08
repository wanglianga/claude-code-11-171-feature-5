"""内部值班诊断路由（精选知识受控发布）。

全部端点沿用父应用的登录令牌，并通过 get_staff_user 限制为值班人员
（平台管理员或在岗社区审核员）。普通成员 403、匿名 401；
材料物理上位于发布根之外，公开站点不存在任何能取到它们的路径。
每次访问写审计事件，响应一律 no-store。
"""
import json
import os
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_staff_user
from .. import models as m
from .. import services as svc
from ..sourcemap import SourceMapIndex

router = APIRouter()


def _diag_root() -> Path:
    return Path(os.environ.get(
        "KNOWLEDGE_DIAG_DIR",
        "/app/feature-knowledge/diagnostics",
    ))


def _load_index() -> dict:
    # 文件很小且发布重建后需立即生效，不做进程内缓存
    return json.loads((_diag_root() / "index.json").read_text(encoding="utf-8"))


def _release_dir(rev: str) -> Path:
    if rev not in _load_index()["releases"]:
        raise HTTPException(status_code=404, detail=f"未知发布号：{rev}")
    return _diag_root() / rev


def _release_manifest(rev: str) -> dict:
    return json.loads(
        (_release_dir(rev) / "manifest.json").read_text(encoding="utf-8"))


def _audit(db: Session, user: m.User, action: str, details: dict) -> None:
    db.add(m.AuditEvent(
        community_id=None, actor_id=user.id, action=action,
        details=details, day=svc.current_day(db),
    ))
    db.commit()


def _no_store(headers: dict[str, str]) -> dict[str, str]:
    headers["Cache-Control"] = "no-store"
    headers["X-Content-Type-Options"] = "nosniff"
    return headers


class ResolveIn(BaseModel):
    line: int = Field(ge=1)
    column: int = Field(ge=1)


@router.get("/overview")
def overview(db: Session = Depends(get_db),
             user: m.User = Depends(get_staff_user)):
    """两版诊断连续性总览：归档字节、每版入口/脚本/映射/伴随源码与缺料说明。"""
    index = _load_index()
    _audit(db, user, "diagnostics_access", {"scope": "overview"})
    releases = {}
    for rev, manifest in index["releases"].items():
        releases[rev] = {
            "kind": manifest["kind"],
            "public_entry": manifest["public_entry"],
            "public_script": manifest["public_script"],
            "aliases": manifest["aliases"],
            "internal_map": manifest["internal_map"],
            "map": manifest["map"],
            "source_files": manifest["source_files"],
            "missing_on_build_only_workstation":
                manifest["missing_on_build_only_workstation"],
        }
    return {
        "archive_limit_bytes": index["archive_limit_bytes"],
        "archive_total_bytes": index["archive_total_bytes"],
        "within_limit": index["archive_total_bytes"] <= index["archive_limit_bytes"],
        "releases": releases,
    }


@router.get("/releases/{rev}/manifest")
def release_manifest(rev: str, db: Session = Depends(get_db),
                     user: m.User = Depends(get_staff_user)):
    _audit(db, user, "diagnostics_access", {"scope": "manifest", "revision": rev})
    return _release_manifest(rev)


@router.get("/releases/{rev}/map")
def release_map(rev: str, db: Session = Depends(get_db),
                user: m.User = Depends(get_staff_user)):
    manifest = _release_manifest(rev)
    map_path = _diag_root() / rev / Path(manifest["internal_map"]).name
    data = json.loads(map_path.read_text(encoding="utf-8"))
    _audit(db, user, "diagnostics_access", {"scope": "sourcemap", "revision": rev})
    from fastapi.responses import JSONResponse
    return JSONResponse(data, headers=_no_store({}))


@router.get("/releases/{rev}/sources/{name}")
def release_source(rev: str, name: str, db: Session = Depends(get_db),
                   user: m.User = Depends(get_staff_user)):
    manifest = _release_manifest(rev)
    allowed = {f["name"] for f in manifest["source_files"]}
    if name not in allowed:  # 白名单防目录穿越
        raise HTTPException(status_code=404, detail="该发布号下没有这份原始模块")
    text = (_diag_root() / rev / "sources" / name).read_text(encoding="utf-8")
    _audit(db, user, "diagnostics_access",
           {"scope": "source", "revision": rev, "file": name})
    from fastapi.responses import PlainTextResponse
    return PlainTextResponse(text, headers=_no_store({}))


@router.post("/releases/{rev}/resolve")
def resolve_coordinate(payload: ResolveIn, rev: str,
                       db: Session = Depends(get_db),
                       user: m.User = Depends(get_staff_user)):
    """把发布构建坐标（1 基行、列）对应回原始模块、原始行列与源码上下文。"""
    manifest = _release_manifest(rev)
    map_path = _diag_root() / rev / Path(manifest["internal_map"]).name
    index = SourceMapIndex.from_file(map_path)
    try:
        result = index.resolve(payload.line, payload.column)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    result.update({
        "revision": rev,
        "generated_coordinate": {
            "script": "/" + manifest["public_script"],
            "line": payload.line,
            "column": payload.column,
        },
    })
    _audit(db, user, "diagnostics_resolve", {
        "revision": rev, "line": payload.line, "column": payload.column,
        "source": result["source"], "original_line": result["original_line"],
    })
    from fastapi.responses import JSONResponse
    return JSONResponse(result, headers=_no_store({}))


@router.get("/handbook")
def handbook(db: Session = Depends(get_db),
             user: m.User = Depends(get_staff_user)):
    text = (_diag_root() / "STAFF-HANDBOOK.md").read_text(encoding="utf-8")
    _audit(db, user, "diagnostics_access", {"scope": "handbook"})
    from fastapi.responses import PlainTextResponse
    return PlainTextResponse(text, headers=_no_store({}))
