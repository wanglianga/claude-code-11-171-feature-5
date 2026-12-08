# 内部值班诊断手册（不对普通访客开放）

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
