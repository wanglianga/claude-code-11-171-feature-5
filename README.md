# 兴趣社区讨论与跨社区分享应用（共享稿成稿关系）＋ 精选知识受控发布

一个完整的全栈演示系统：成员申请加入社区、经社区主批准后发帖，值班审核员按本社区**明示规则**先审再公开；
作者可修改、撤回本人内容；跨社区分享严格隔离讨论、回复、引用、搜索、通知与举报可见性。

在此之上，本交付整改了一套**转发精选正文的受控发布**（当前校订版 R8 与历史归档 R7）：
公开发布的前端文件不再向普通访客泄露源码映射或构建前模块，内部值班人员仍可把发布故障栈
对应回原始模块与行号。详见第八节。

- **前端**：React 18 + TypeScript + Vite（纯函数组件 + Hooks，无 UI 框架依赖）
- **后端**：FastAPI + SQLAlchemy 2 + Pydantic 2
- **持久化**：SQLite（单文件，命名卷持久化）
- **时间**：可手动推进的**逻辑日历**（整数日），不使用真实时间戳，不预填更新时间
- **数据**：全部为虚构账号、虚构内容；不接任何社交平台，不做自动内容识别

## 一、成稿关系的选择（题目允许二选一，本系统实现第一种）

题目允许两种结构，本系统实现并完整交付 **A. 共享稿（多个社区共用一份作者正文）**：

| 维度 | 本系统实现（共享稿） |
| --- | --- |
| 作者正文 | 多个社区共用同一份来源稿（`Post` + 不可变 `PostVersion`），作者只改这一份 |
| 各区讨论 | 每个社区一条 `Share`，讨论回复、审核记录彼此独立，绝不合并 |
| 新版本生效 | **新正文须所有在区（ACTIVE）社区都批准才共同替换**；慢社区拖住其他处 |
| 对外承诺 | 任意时刻只有一个“当前承诺版本”= 所有在区社区已批准版本号的最小值 |
| 每区新文 | 始终先审后公开；批准永远钉住提交时的不可变文本快照，**批准不跨区通用** |
| 旧文确认有误 | 立即停止错文作为现行指引、改挂“待更正说明”，不为等审批继续展示错内容，也不自动猜地址 |
| 撤回/删源 | 撤回只停本人在该区的公开内容并保留合法回复占位；删来源不静默删他区已获准内容，转为只读快照并标明来源状态 |

> 题目中的另一种“独立稿（按社区生成独立稿、先批处先更新、需维护多份正文与更正去向）”**未实现**，
> 按题目要求“只须实现选定成稿结构”。单区发帖、多区分享、回复引用、作者改删、举报、版务理由及通知均已完整实现。

## 二、一键启动（Docker，推荐）

```bash
cd /workspace/171-feature-5
docker compose up --build        # 首次构建并启动，浏览器打开 http://localhost:8000
```

- Dockerfile 为三阶段：① Node 构建 React 前端（`sourcemap:false`）；② Python 运行
  `feature-knowledge/build_release.py` 生成剥离映射的 `public/` 与发布根之外的
  `diagnostics/`（冻结映射输入 `releases/*/frozen/` 与原始 `source-tree/` 不进运行镜像）；
  ③ FastAPI 同时托管 API、父应用前端与 `/knowledge` 受控发布。
- 容器入口 `backend/entrypoint.sh`：首次启动自动播种虚构数据（逻辑日第 1 日）；数据库已存在则保留演示进度。
- 重置演示：`docker compose down -v && docker compose up --build`
- SQLite 数据位于命名卷 `app-data`（容器内 `/app/data/app.db`）。
- 同一容器同时提供 API 与前端页面；FastAPI 自带交互式文档：`http://localhost:8000/docs`。

> 说明：本交付所在容器未安装 Docker，无法在此处实际执行镜像构建；
> 已在本机用同一套命令逐阶段模拟构建（`build_release.py` 实际运行、产物路径与
> Dockerfile 的 COPY 目标逐项核对），`entrypoint.sh` 通过 `sh -n` 语法检查，
> 全部运行期行为由真实浏览器与 HTTP 在 uvicorn 上复验（见第六、八节）。

## 三、本地开发启动（无需 Docker）

要求使用仓库约定的运行时（Python 3.12、Node 22）。

```bash
# 1) 后端
cd /workspace/171-feature-5
/opt/python-3.12/bin/python3 -m venv .venv
.venv/bin/pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r backend/requirements.txt
cd backend
../.venv/bin/python seed_data.py                 # 初始化 SQLite 到第 1 日基线

# 2) 精选知识受控发布（生成 public/ 与发布根之外的 diagnostics/，纯标准库）
cd ../feature-knowledge
/opt/python-3.12/bin/python3 build_release.py

# 3) 启动后端（同时托管父应用前端 dist 与 /knowledge 受控发布）
cd ../backend
STATIC_DIR=../frontend/dist \
KNOWLEDGE_PUBLIC_DIR=../feature-knowledge/public \
KNOWLEDGE_DIAG_DIR=../feature-knowledge/diagnostics \
../.venv/bin/python -m uvicorn app.main:app --port 8000

# 4) 前端（另开终端，热更新）
cd /workspace/171-feature-5/frontend
/opt/node-22/bin/npm install --registry=https://registry.npmmirror.com
/opt/node-22/bin/npm run dev                     # http://localhost:5173 ，/api 代理到 8000
```

也可只构建前端后由后端统一托管：`npm run build` 后用上面的 `STATIC_DIR` 方式访问 `http://localhost:8000`。

真实浏览器复验（要求后端已在 8000 运行；Playwright 与 Chromium 已预装于运行时）：

```bash
cd /workspace/171-feature-5/feature-knowledge
NODE_PATH=/opt/node-22/lib/node_modules /opt/node-22/bin/node verify_browser.mjs
# 30 项检查一次跑完，明细写入 verify-report.json
```

## 四、测试账号（全部虚构，密码统一 `pass1234`）

| 账号 | 身份 | 资格 |
| --- | --- | --- |
| `alice` | 林安安，活动作者 | 甲、乙、丙成员（**不是**丁区成员） |
| `modjia` / `modyi` / `modbing` / `modding` | 甲/乙/丙/丁 社区主兼审核员 | 各自社区 |
| `karen` | 甲区审核员 | 甲（可演示授岗/撤岗） |
| `ella` | 乙区审核员 | 乙 |
| `frank` | 房克明 | 甲 + 乙成员 |
| `gina` | 金娜 | 乙成员 |
| `henry` | 韩磊 | 丙成员 |
| `ivan` | 艾文 | 甲 + **丁（私密）**成员 |
| `dana` | 达娜 | 丁区成员 |
| `admin` | 平台管理员 | 全局审计 |

种子基线（第 1 日）：同一作者 `alice` 的 **100 字活动说明**（含错误地址“旧街十七号”）已在甲、乙、丙三社区分别审批公开；
丁区有一条私密书单帖；另有拼车征集帖（用于源稿删除）与甲区版务值班帖（用于本人帖举报回避）。

## 五、题目演示场景的页面操作路径

顶栏可随时“推进 1 日 / 2 日”。建议按下列顺序切换账号复现：

1. **新稿未齐而旧地址已知错误（样例主时间线）**
   - 登录 `alice` → 我的共享稿 → 《周六手作聚会活动说明》→ 版本/改稿：正文改为“新园路八号”，
     勾选“旧版本已确认有误”并填写待更正说明 → 提交。
   - 立即用 `frank/gina/henry` 查看三社区：**错文停展，只见待更正说明**。
   - 第 1 日由甲、丙审核员批准（审核队列）；乙不处理 → 三处对外承诺仍停在 v1。
   - 顶栏推进到第 3 日，乙审核员批准 → **三处共同替换**为新地址 v2，待更正解除。
2. **乙拒批**：任一作者向乙区发帖，`modyi/ella` 在审核队列拒批（必填理由）；本区保持待办不公开，不自动猜内容，
   作者通知中可见版务理由。
3. **源稿删除**：`alice` 打开《周末拼车征集》→ 删除来源稿（填原因）；甲、乙两区帖子变为**只读快照**并标明来源状态，
   合法回复保留，不会被静默删除。
4. **只一处撤成员资格**：`modyi` 在乙社区成员页对 `frank` 撤资格（填理由）；`frank` 立刻无法读乙区，
   但其甲区资格与内容完全不受影响。
5. **引用私密社区**：甲区帖内 `ivan` 的回复引用了丁区回复。`frank`（无丁区资格）只看到“无正文来源提示”；
   切换 `ivan/dana` 可看到引用正文。无权限者尝试引用他区回复会被后端拒绝。
6. **作者改文时另区刚通过**：在多区共享稿上提交修订，先在一个社区批准，查看其他社区仍展示旧当前承诺，
   “我的共享稿”页清楚显示每区“本区已批 / 待审 / 对外当前承诺”。
7. **审核员不办本人帖举报 & 撤岗即失权**：`frank` 举报《甲区版务值班安排》，`modjia` 处理会被拒（本人帖回避），
   换 `karen` 可结案；社区主撤销 `karen` 审核员后，其旧审核页面上的任何审批在后端直接 403。
8. **作者不能删他人合法回复**：帖子内只有本人回复可“本人撤回”；他人回复仅版务可带理由移除。
9. **分区搜索/通知不泄露**：用 `frank` 搜索“书单”无丁区结果；通知中心只收到本人或有权社区的消息。

## 六、验证方式与实际验证结论

以下均为本次交付中**实际执行过**的命令与结果（在 `backend/` 目录）：

| 验证 | 命令 | 实际结果 |
| --- | --- | --- |
| 领域规则端到端（55 个断言，覆盖 A–P 全部场景） | `../.venv/bin/python verify_scenarios.py` | **55/55 通过** |
| HTTP 路由/认证/权限码冒烟（17 项） | `../.venv/bin/python verify_http.py` | **全部通过** |
| 真实 HTTP 端口主时间线（待更正→拖住→共同替换） | `../.venv/bin/python verify_http_timeline.py` | **5 个检查点全部 OK** |
| 前端类型检查与生产构建 | `npm run build`（`tsc -b && vite build`） | **零错误**，产出 `frontend/dist`，无 `.map`、无 `sourceMappingURL` |
| 精选知识受控发布（真实 Chromium，30 项，单次同场） | `node verify_browser.mjs`（见第八节） | **30/30 通过**，报告 `feature-knowledge/verify-report.json` |
| 100 字基线 | 种子脚本输出 | v1/v2 正文均为 **100 字符** |
| 容器入口 | `sh -n entrypoint.sh` | 语法 OK（已修正基线 CRLF 行尾），首启自动播种 13 用户、逻辑日 1 |

关键可追查能力：

- **读取记录**：普通成员打开分区帖才记录“人 × 分享 × 实际读到的版本 × 逻辑日”，同版本去重；
  前端“我的读取记录”与作者侧“成员读取追查”均可查。
- **审计**：申请、批准/拒批理由、撤岗、撤回、举报处置、待更正标记全部落 `audit_events`，
  社区版务可看本区审计，`admin` 可看全局审计。
- **快照核对**：审批项冻结提交文本；若快照与不可变版本不一致，审批返回 409 `snapshot_mismatch`。

## 七、目录结构

```
.
├── Dockerfile                 # 三阶段：Node 构建前端 → Python 生成受控发布 → FastAPI 运行时
├── docker-compose.yml         # 一键启动 + 命名卷持久化 + 健康检查
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI 入口、/knowledge 受控挂载、父应用静态托管、SPA 回退
│   │   ├── knowledge.py       # 受控静态托管：.map 拦截、SourceMap 头净化、历史别名改写、安全头
│   │   ├── sourcemap.py       # 纯标准库 Source Map V3 解码（VLQ/mappings），发布坐标→原始行列
│   │   ├── routers/diagnostics.py  # /api/diagnostics/* 内部值班端点（鉴权 + 审计 + no-store）
│   │   ├── models.py          # ORM（用户/社区/共享稿/版本/分享/审核/回复/引用/举报/通知/审计/读取记录）
│   │   ├── services.py        # 全部领域规则与权限边界
│   │   ├── deps.py            # get_current_user / get_staff_user（平台管理员、社区主、在岗审核员）
│   │   └── routers/           # communities / posts / moderation / misc / diagnostics
│   ├── seed_data.py           # 虚构种子（重建基线）
│   ├── verify_scenarios.py    # 55 项领域场景断言
│   ├── verify_http.py / verify_http_timeline.py
│   └── entrypoint.sh
├── frontend/                  # React 18 + TS + Vite（vite.config 显式 sourcemap:false）
│   └── src/（pages、components、api.ts、state.tsx、types.ts、styles.css；登录页含精选知识入口）
└── feature-knowledge/         # 精选知识受控发布
    ├── build_release.py       # 纯标准库构建：frozen → public/（剥映射）+ diagnostics/（≤32KiB）
    ├── verify_browser.mjs     # Playwright 真实 Chromium 一体化复验（30 项，输出 verify-report.json）
    ├── releases/<R>/frozen/   # 冻结浏览器构建样本（含原始 .map，仅构建输入，不进运行镜像公开根）
    ├── source-tree/<R>/       # 按发布号单独供应的原始开发源树（值班取用，不进运行镜像）
    ├── public/                # 唯一公开根：两版入口/脚本 + 历史别名，无 .map、无映射引用
    └── diagnostics/           # 发布根之外：R7/R8 版本化映射、伴随源码、manifest、值班手册
```

## 八、精选知识受控发布（本题整改主体）

### 8.1 整改前普通访客仍能取得的诊断材料（基于实际部署响应查清）

发布样本含两个发布入口（R8 `index.html`/`home.js`、R7 `archive.html`/`archive.js`）、
关联静态资源与历史别名（`history/R7/`），旧书签可直达历史页。整改前实测泄露面：

| 普通访客请求 | 泄露内容 | 为何常规检查漏掉 |
| --- | --- | --- |
| `GET /home.js.map`（由 `home.js` 尾部 `//# sourceMappingURL=/home.js.map` 指示） | 完整 source map，`sourcesContent` 内嵌 R8 构建前模块 `highlight.ts`、`entry.ts` | 当前页检查只确认 R8 已处理，未核对映射文件是否仍可公开下载 |
| `GET /history/R7/browser.map`（由 `archive.js` 的 **`SourceMap` 响应头**指示，见样本 `lab.json`） | R7 source map，内嵌历史版 `archive.ts`、`entry.ts` | 只看当前页，未检查历史版响应头与历史别名目录 |
| 浏览器开发者工具 | 自动按映射引用/响应头拉取映射，直接显示 TypeScript 原始模块与行号 | 发布检查未覆盖浏览器实际加载产物 |

### 8.2 整改措施（沿用父应用的来源与公开范围）

- **公开根只放剥离后的产物**：`build_release.py` 从冻结样本生成 `public/`，删除全部
  `sourceMappingURL` 注释、不复制任何 `.map`；公开 HTML 的脚本引用改为相对路径，
  正式入口与 `history/R7/` 旧书签目录都加载同版无映射脚本。
- **服务端运行时第二道防线**（`backend/app/knowledge.py`，挂载于父应用同域 `/knowledge`）：
  任何 `.map` 请求与三个历史泄露路径一律 404（**即使携带值班令牌**，公开路径也不给映射）；
  剥离响应中的 `SourceMap`/`X-SourceMap` 头；历史别名内部改写为同版正式资源；
  统一 `X-Content-Type-Options: nosniff`、`Cache-Control: no-store`。
- **诊断材料移到发布根之外**：版本化 source map、伴随原始模块、清单与值班手册只存在于
  `diagnostics/`，不经任何静态挂载暴露，仅由 `/api/diagnostics/*` 提供。
- **沿用父应用身份边界**：诊断端点复用父应用不透明 Bearer 令牌；`get_staff_user`
  仅放行平台管理员、社区主（`Community.owner_id`）与在岗审核员（approved + moderator），
  普通成员 403、匿名 401；每次访问写 `audit_events`，响应 `no-store`。
- **父应用自身**：`vite.config.ts` 显式 `build.sourcemap = false`，构建产物无 `.map`、
  无映射引用；登录页提供同域“精选知识”公开入口（无需登录即可浏览 R8/R7）。

### 8.3 同一故障栈的双版定位（真实浏览器取得的发布坐标）

页面脚本暴露 `window.diagnosticProbe()`，调用即抛 `Error: release diagnostic fixture`。
真实 Chromium 执行后从 `error.stack` 取发布坐标，再由值班端点对应回原始模块：

| 发布 | 浏览器中的发布坐标 | 值班解析结果 | 原始行 |
| --- | --- | --- | --- |
| R8（当前） | `http://<host>/knowledge/home.js:1:42` | `../src/highlight.ts:6:9` | `throw new Error('release diagnostic fixture');` |
| R7（历史，含旧书签别名页） | `http://<host>/knowledge/archive.js:1:42` | `../src/archive.ts:9:9` | 同上（R7 该 throw 位于第 9 行） |

值班接口：`POST /api/diagnostics/releases/{R8|R7}/resolve`，请求体 `{"line":1,"column":42}`，
返回原始模块、原始行列、源码行与 5 行上下文；另有 `.../map`、`.../sources/{文件}`、
`.../manifest`、`/overview`、`/handbook`，源码端点按清单白名单取值并拒绝目录穿越。

### 8.4 只有当前构建产物的工作站缺什么

公开产物里没有映射、没有源码、也没有任何映射引用，仅凭 `public/` 无法把发布坐标对应回
原始模块。各版 `manifest.json` 的 `missing_on_build_only_workstation` 明确列出还需另外取得：
① 该发布号的版本化 source map；② 原始开发源树——可按发布号从单独供应的
`source-tree/<R>/` 取用（不与公开产物混放）。取得后经同一 `resolve` 端点即可定位。

### 8.5 资源量与一次同场复验

- 诊断归档按 `diagnostics/` 递归展开全部文件实际字节求和（映射、伴随源码、索引、报告、
  手册均在计量内）：实测 **9 993 字节 ≤ 32 768（32 KiB）**，`index.json` 记录值与文件系统
  实测、`/api/diagnostics/overview` 返回值三者一致；构建脚本内置超限即失败的硬闸门。
- `verify_browser.mjs` 在**同一次运行**里用真实 Chromium 与实际部署响应联合检查：
  公共入口、旧版别名（含目录形式）、两版校订版 DOM、浏览器未自动拉取任何 `.map`、
  历史泄露路径（含值班令牌）持续 404、无 `SourceMap` 头与映射引用、诊断鉴权
  （401/403/200）、双版故障栈定位连续性、源码白名单、归档字节与缺料说明——**30/30 通过**，
  明细见 `feature-knowledge/verify-report.json`。

### 8.6 公开入口与账号速查

- 公开（无需登录）：`http://localhost:8000/knowledge/index.html`（R8）、
  `http://localhost:8000/knowledge/archive.html`（R7）、
  旧书签 `http://localhost:8000/knowledge/history/R7/index.html`。
- 诊断接口账号沿用第四节测试账号：值班可用 `admin`、`modjia`（社区主）、`karen`（在岗审核员）；
  普通成员 `frank` 应被 403；不携带令牌为 401。密码统一 `pass1234`。
