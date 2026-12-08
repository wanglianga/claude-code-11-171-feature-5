"""受控发布构建（纯标准库）。

输入：
  releases/<R>/frozen/   冻结浏览器构建样本（含原始映射，仅作构建输入，不进公开目录）
  source-tree/<R>/      按发布号单独供应的原始开发源树

输出：
  public/        唯一可被普通访客访问的发布根：两版入口、关联静态资源、历史别名；
                 不含任何 .map，JS 内 sourceMappingURL 引用一律剥除
  diagnostics/   发布根之外的内部值班诊断归档（R7/R8 映射 + 伴随源码 + 清单 + 手册），
                 递归总字节硬性限制 32 KiB

运行：/opt/python-3.12/bin/python3 build_release.py
"""
import hashlib
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "public"
DIAG = ROOT / "diagnostics"
SOURCE_TREE = ROOT / "source-tree"
ARCHIVE_LIMIT = 32 * 1024

# 发布定义：当前版 R8 与历史版 R7。script 为页面实际加载的发布脚本。
RELEASES = {
    "R8": {
        "entry": "index.html",
        "script": "home.js",
        "frozen_map": "home.js.map",
        "public_map_name": "home.js.map",
        "kind": "current",
        "aliases": [],
    },
    "R7": {
        "entry": "archive.html",
        "script": "archive.js",
        "frozen_map": "history/R7/browser.map",
        "public_map_name": "history/R7/browser.map",
        "kind": "history",
        # 旧书签可能直达的历史页/资源别名（构建期登记，托管侧据此内部改写）
        "aliases": [
            "history/R7/index.html",
            "history/R7/archive.html",
            "history/R7/archive.js",
        ],
    },
}

# 曾在公开站点泄露过的映射路径：修订后这些请求必须 404，绝不允许复活
LEGACY_MAP_PATHS = ["home.js.map", "archive.js.map", "history/R7/browser.map"]

SOURCING_URL_RE = re.compile(rb"[ \t]*//# sourceMappingURL=[^\r\n]*\r?\n?")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def strip_mapping_comment(js: bytes) -> tuple[bytes, bool]:
    cleaned, n = SOURCING_URL_RE.subn(b"", js)
    return cleaned, n > 0


def copy_public_asset(src: Path, dst: Path, script_name: str | None = None) -> dict:
    data = src.read_bytes()
    stripped = False
    if src.suffix == ".js":
        data, stripped = strip_mapping_comment(data)
        if b"sourceMappingURL" in data:
            raise RuntimeError(f"{src} 仍残留可用映射引用")
    elif src.suffix == ".html" and script_name:
        # 发布样本以站点根绝对路径引用脚本（src="/home.js"）；受控发布挂在 /knowledge
        # 下且存在历史别名目录，改为相对路径后正式入口与旧书签目录都能正确加载同版脚本。
        needle = f'src="/{script_name}"'.encode()
        if needle not in data:
            raise RuntimeError(f"{src} 未找到预期脚本引用 {needle!r}")
        data = data.replace(needle, f'src="./{script_name}"'.encode())
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(data)
    return {"bytes": len(data), "sha256": sha256_bytes(data),
            "mapping_reference_stripped": stripped}


def build() -> dict:
    if PUBLIC.exists():
        shutil.rmtree(PUBLIC)
    if DIAG.exists():
        shutil.rmtree(DIAG)
    PUBLIC.mkdir(parents=True)
    DIAG.mkdir(parents=True)

    # 公开版本索引仅登记访客本就可见的入口/脚本/别名；历史泄露路径不写入公开文件，
    # 由后端托管层的服务端常量统一拦截（见 backend/app/knowledge.py）。
    public_manifest: dict = {"releases": {}, "alias_targets": {}}
    diagnostics_index: dict = {"archive_limit_bytes": ARCHIVE_LIMIT, "releases": {}}

    for rev, spec in RELEASES.items():
        frozen = ROOT / "releases" / rev / "frozen"
        pub_rel = PUBLIC
        assets = {}
        for fname in (spec["entry"], spec["script"]):
            assets[fname] = copy_public_asset(
                frozen / fname, pub_rel / fname, script_name=spec["script"])

        # 历史别名在公开目录落地为同一受控资源的副本（同样无映射），
        # 旧书签直达时由托管侧按 alias_targets 内部改写到正式入口。
        alias_targets = {}
        for alias in spec["aliases"]:
            if alias.endswith("archive.html") or alias.endswith("index.html"):
                target = spec["entry"]
            else:
                target = spec["script"]
            alias_targets[alias] = target
            # 正式资源已通过受控检查，别名只做同内容副本
            (pub_rel / alias).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(pub_rel / target, pub_rel / alias)
        public_manifest["alias_targets"].update(alias_targets)

        map_src = frozen / spec["frozen_map"]
        map_bytes = map_src.read_bytes()
        map_data = json.loads(map_bytes.decode("utf-8"))

        # ---- 内部诊断归档（发布根之外）----
        d = DIAG / rev
        (d / "sources").mkdir(parents=True)
        map_dst = d / f"{spec['script']}.map"
        map_dst.write_bytes(map_bytes)

        source_files = []
        tree = SOURCE_TREE / rev / "src"
        for ts in sorted(tree.glob("*.ts")):
            text = ts.read_bytes()
            (d / "sources" / ts.name).write_bytes(text)
            source_files.append({
                "name": ts.name,
                "bytes": len(text),
                "sha256": sha256_bytes(text),
            })

        embedded = [s for s, c in zip(map_data["sources"],
                                      map_data.get("sourcesContent", []))
                    if c is not None]
        release_manifest = {
            "revision": rev,
            "kind": spec["kind"],
            "public_entry": spec["entry"],
            "public_script": spec["script"],
            "aliases": spec["aliases"],
            "internal_map": f"diagnostics/{rev}/{spec['script']}.map",
            "map": {
                "bytes": len(map_bytes),
                "sha256": sha256_bytes(map_bytes),
                "version": map_data["version"],
                "sources": map_data["sources"],
                "embedded_sources_content": embedded,
            },
            "source_files": source_files,
            "public_assets": assets,
            # 只有构建产物的工作站缺什么：映射与原始模块均不在公开产物中
            "missing_on_build_only_workstation": [
                f"diagnostics/{rev}/{spec['script']}.map（版本化 source map）",
                f"diagnostics/{rev}/sources/ 下的原始 TypeScript 模块（亦可凭发布号从 source-tree/{rev} 取用）",
            ],
        }
        (d / "manifest.json").write_text(
            json.dumps(release_manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")
        diagnostics_index["releases"][rev] = release_manifest

        public_manifest["releases"][rev] = {
            "kind": spec["kind"],
            "entry": spec["entry"],
            "script": spec["script"],
            "aliases": spec["aliases"],
            "script_sha256": assets[spec["script"]]["sha256"],
        }

    (PUBLIC / "knowledge-manifest.json").write_text(
        json.dumps(public_manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")

    handbook = """# 内部值班诊断手册（不对普通访客开放）

本目录位于发布根（public/）之外，仅由后端 /api/diagnostics/* 在校验值班身份后提供；
匿名访客与普通成员请求一律 401/403，公开站点也不存在任何指向本目录的 URL。

## 两版发布的同一故障栈定位

页面脚本暴露 `window.diagnosticProbe()`，调用后抛出 `Error: release diagnostic fixture`。
浏览器得到的发布坐标形如 `http://<站点>/knowledge/home.js:1:<列>`（R8）或
`.../knowledge/archive.js:1:<列>`（R7）。把行、列提交给：

    POST /api/diagnostics/releases/{R8|R7}/resolve   {"line":1,"column":<列>}

即可对应回原始模块与行号：
- R8 → src/highlight.ts 第 6 行 `throw new Error(...)`
- R7 → src/archive.ts 第 9 行 `throw new Error(...)`

## 每版归档内容

- `<R>/<script>.map`：版本化 source map（含 sourcesContent，仅供值班）
- `<R>/sources/`：与该发布号对应的伴随原始模块
- `<R>/manifest.json`：公开资源/映射/源码的字节与 SHA-256、别名、缺料说明

## 只有当前构建产物的工作站还缺什么

公开产物里没有映射、没有源码、也没有映射引用。仅凭 public/ 无法把发布坐标对应回
原始模块，必须另外取得（见各版 manifest.json 的 missing_on_build_only_workstation）：
1. 该发布号的 source map；2. 原始开发源树（可按发布号从 source-tree/<R> 取用）。
取得后同样通过 /api/diagnostics/releases/<R>/resolve 完成定位。
"""
    (DIAG / "STAFF-HANDBOOK.md").write_text(handbook, encoding="utf-8")
    (DIAG / "index.json").write_text(
        json.dumps(diagnostics_index, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")

    # ---- 硬性闸门 ----
    # index.json 自身也在计量内，而其字节数又取决于记录的 total 字段，
    # 用定点迭代让“记录值 == 递归实测值”收敛。
    index_path = DIAG / "index.json"
    total = sum(p.stat().st_size for p in DIAG.rglob("*") if p.is_file())
    for _ in range(8):
        diagnostics_index["archive_total_bytes"] = total
        index_path.write_text(
            json.dumps(diagnostics_index, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")
        actual = sum(p.stat().st_size for p in DIAG.rglob("*") if p.is_file())
        if actual == total:
            break
        total = actual
    else:
        raise SystemExit("诊断归档字节计量未能收敛")
    if total > ARCHIVE_LIMIT:
        raise SystemExit(f"诊断归档 {total} 字节超出 32 KiB 限制")
    for p in PUBLIC.rglob("*"):
        if p.is_file():
            if p.suffix == ".map":
                raise SystemExit(f"公开目录出现映射文件：{p}")
            if p.suffix in (".js", ".html") and b"sourceMappingURL" in p.read_bytes():
                raise SystemExit(f"公开资源残留映射引用：{p}")
    print(f"[build] public/ 受控发布根就绪：{sorted(str(p.relative_to(PUBLIC)) for p in PUBLIC.rglob('*') if p.is_file())}")
    print(f"[build] diagnostics/ 内部归档 {total} 字节（上限 {ARCHIVE_LIMIT}）")
    return diagnostics_index


if __name__ == "__main__":
    build()
