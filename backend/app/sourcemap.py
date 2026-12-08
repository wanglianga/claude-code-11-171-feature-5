"""Source Map（revision 3）纯标准库解码与发布坐标解析。

仅供内部值班诊断使用：把发布构建中的（脚本 URL、行、列）对应回原始模块、
原始行列与源码片段。公开站点不托管任何可被普通访客取用的映射材料。
"""
import json
from pathlib import Path
from typing import Any

_B64 = {c: i for i, c in enumerate(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/")}


def decode_vlq(segment: str) -> list[int]:
    """解码一个 VLQ 段为整数序列（字段增量）。"""
    values: list[int] = []
    shift = 0
    value = 0
    for ch in segment:
        digit = _B64[ch]
        continued = digit & 32
        digit &= 31
        value += digit << shift
        if continued:
            shift += 5
            continue
        negative = value & 1
        value >>= 1
        values.append(-value if negative else value)
        value = 0
        shift = 0
    return values


def decode_mappings(mappings: str) -> list[list[dict[str, int]]]:
    """展开 mappings，返回每行（0 基）的段列表，字段均已还原为绝对值。"""
    lines: list[list[dict[str, int]]] = []
    source_idx = 0
    orig_line = 0
    orig_col = 0
    name_idx = 0
    for line in mappings.split(";"):
        gen_col = 0
        segments: list[dict[str, int]] = []
        if line:
            for raw in line.split(","):
                if not raw:
                    continue
                fields = decode_vlq(raw)
                gen_col += fields[0]
                record: dict[str, int] = {"gen_col": gen_col}
                if len(fields) >= 4:
                    source_idx += fields[1]
                    orig_line += fields[2]
                    orig_col += fields[3]
                    record.update(source_idx=source_idx,
                                  orig_line=orig_line, orig_col=orig_col)
                    if len(fields) >= 5:
                        name_idx += fields[4]
                        record["name_idx"] = name_idx
                segments.append(record)
        lines.append(segments)
    return lines


class SourceMapIndex:
    """一份 source map 的可查询索引。"""

    def __init__(self, map_data: dict[str, Any],
                 external_sources: dict[str, str] | None = None):
        self.data = map_data
        self.sources: list[str] = list(map_data.get("sources", []))
        self._contents: dict[str, str | None] = {
            src: (map_data.get("sourcesContent") or [None] * len(self.sources))[i]
            for i, src in enumerate(self.sources)
        }
        for src, text in (external_sources or {}).items():
            # 外部原始源树只在映射内嵌内容缺失时补位
            if self._contents.get(src) is None:
                self._contents[src] = text
        self._lines = decode_mappings(map_data["mappings"])
        names = map_data.get("names") or []
        self._names = names

    @classmethod
    def from_file(cls, path: str | Path,
                  external_sources: dict[str, str] | None = None) -> "SourceMapIndex":
        return cls(json.loads(Path(path).read_text(encoding="utf-8")),
                   external_sources)

    def source_text(self, source: str) -> str | None:
        return self._contents.get(source)

    def resolve(self, gen_line: int, gen_col: int) -> dict[str, Any]:
        """gen_line/gen_col 均为 1 基。返回原始模块定位与源码上下文。"""
        line_idx = gen_line - 1
        if not (0 <= line_idx < len(self._lines)):
            raise ValueError(f"生成行 {gen_line} 超出映射范围（共 {len(self._lines)} 行）")
        match: dict[str, int] | None = None
        for segment in self._lines[line_idx]:
            if segment["gen_col"] <= gen_col - 1 and "source_idx" in segment:
                match = segment
        if match is None:
            raise ValueError(f"第 {gen_line} 行第 {gen_col} 列没有可对应的原始位置")
        source = self.sources[match["source_idx"]]
        original_line = match["orig_line"] + 1
        original_col = match["orig_col"] + 1
        name = None
        if "name_idx" in match and match["name_idx"] < len(self._names):
            name = self._names[match["name_idx"]]
        result: dict[str, Any] = {
            "source": source,
            "original_line": original_line,
            "original_column": original_col,
            "name": name,
        }
        text = self.source_text(source)
        if text is not None:
            source_lines = text.splitlines()
            result["source_line_text"] = (
                source_lines[original_line - 1]
                if 0 < original_line <= len(source_lines) else None)
            start = max(0, original_line - 3)
            result["context"] = [
                {"line": start + i + 1, "text": source_lines[start + i]}
                for i in range(min(5, len(source_lines) - start))
            ]
        return result
