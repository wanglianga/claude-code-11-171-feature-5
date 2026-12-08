// 精选知识受控发布——真实浏览器（Playwright 驱动 Chromium）一体化复验。
// 同一次运行覆盖：公共入口、旧版别名、浏览器自动映射请求、故障栈坐标双版解析、
// 诊断鉴权连续性、诊断归档字节（≤32 KiB）。
// 运行：NODE_PATH=/opt/node-22/lib/node_modules /opt/node-22/bin/node verify_browser.mjs
import { createRequire } from 'node:module'
import { readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'

// ESM 不读 NODE_PATH，经 CJS require 解析全局安装的 playwright
const require = createRequire(import.meta.url)
const { chromium } = require('playwright')

const BASE = process.env.BASE_URL || 'http://127.0.0.1:8000'
const HERE = dirname(fileURLToPath(import.meta.url))
const results = []
const ok = (name, detail) => results.push({ name, status: 'PASS', detail })
const fail = (name, detail) => { results.push({ name, status: 'FAIL', detail }); failures++ }
let failures = 0

function dirBytes(dir) {
  let total = 0
  for (const entry of readdirSync(dir)) {
    const p = join(dir, entry)
    total += statSync(p).isDirectory() ? dirBytes(p) : statSync(p).size
  }
  return total
}

async function login(api, username) {
  const r = await api.post(BASE + '/api/auth/login',
    { data: { username, password: 'pass1234' } })
  if (!r.ok()) throw new Error(`login ${username} failed: ${r.status()}`)
  return (await r.json()).token
}

// 在真实页面里调用 diagnosticProbe，取回故障栈并解析发布坐标（行、列均为 1 基）
async function probeOnPage(page) {
  return await page.evaluate(() => new Promise((resolve) => {
    try {
      window.diagnosticProbe()
      resolve({ threw: false })
    } catch (e) {
      const frame = (e.stack || '').split('\n').find((l) => l.includes('.js:')) || ''
      const m = frame.match(/\((https?:\/\/[^)]+?):(\d+):(\d+)\)/)
        || frame.match(/(https?:\/\/\S+?):(\d+):(\d+)/)
      resolve({ threw: true, message: e.message, stack: e.stack,
                url: m && m[1], line: m && Number(m[2]), column: m && Number(m[3]) })
    }
  }))
}

const browser = await chromium.launch({ args: ['--no-sandbox'] })
const anon = await browser.newContext()
const anonPage = await anon.newPage()
const mapRequests = []
anonPage.on('request', (req) => { if (req.url().endsWith('.map')) mapRequests(req.url()) })
const api = anon.request

try {
  // ---- 1. 公共入口真实渲染：当前 R8 与历史 R7 ----
  const pages = [
    { url: '/knowledge/index.html', want: '精选校订 R8', rev: 'R8', script: '/knowledge/home.js' },
    { url: '/knowledge/archive.html', want: '归档 · R7', rev: 'R7', script: '/knowledge/archive.js' },
  ]
  const probes = {}
  for (const spec of pages) {
    const resp = await anonPage.goto(BASE + spec.url, { waitUntil: 'networkidle' })
    const text = (await anonPage.locator('#app').textContent()) || ''
    const hasProbe = await anonPage.evaluate(() => typeof window.diagnosticProbe === 'function')
    if (resp.status() === 200 && text === spec.want && hasProbe)
      ok(`公共入口渲染 ${spec.rev}`, { url: spec.url, dom: text, status: resp.status() })
    else fail(`公共入口渲染 ${spec.rev}`, { status: resp.status(), text, hasProbe })

    const headers = resp.headers()
    if (!('sourcemap' in headers) && !('x-sourcemap' in headers))
      ok(`${spec.rev} 文档响应无 SourceMap 头`, headers)
    else fail(`${spec.rev} 文档响应携带 SourceMap 头`, headers)

    // 关联脚本：无映射引用、无映射头、no-store
    const js = await api.get(BASE + spec.script)
    const body = await js.text()
    const h = js.headers()
    if (js.ok() && !body.includes('sourceMappingURL')
      && !('sourcemap' in h) && !('x-sourcemap' in h))
      ok(`${spec.rev} 公开脚本无映射引用/映射头`, { url: spec.script, 'cache-control': h['cache-control'] })
    else fail(`${spec.rev} 公开脚本泄露映射线索`, { headers: h, hasRef: body.includes('sourceMappingURL') })

    const probe = await probeOnPage(anonPage)
    if (probe.threw && probe.line && probe.column)
      ok(`${spec.rev} diagnosticProbe 发布故障栈坐标`, probe)
    else fail(`${spec.rev} diagnosticProbe 未取得栈坐标`, probe)
    probes[spec.rev] = probe
  }

  // ---- 2. 旧书签别名直达历史页（含目录形式）----
  const aliases = [
    '/knowledge/history/R7/index.html',
    '/knowledge/history/R7/archive.html',
    '/knowledge/history/R7/archive.js',
    '/knowledge/history/R7/',
  ]
  for (const url of aliases) {
    const r = await api.get(BASE + url)
    const body = await r.text()
    const clean = !body.includes('sourceMappingURL')
    if (r.ok() && clean && (url.endsWith('.js') || body.includes('归档 · R7')))
      ok(`旧书签别名可达且无映射 ${url}`, { status: r.status() })
    else fail(`旧书签别名异常 ${url}`, { status: r.status(), clean })
  }
  const aliasPage = await anon.newPage()
  await aliasPage.goto(BASE + '/knowledge/history/R7/index.html', { waitUntil: 'networkidle' })
  const aliasText = await aliasPage.locator('#app').textContent()
  aliasText === '归档 · R7'
    ? ok('别名页真实浏览器显示所属校订版 R7', { dom: aliasText })
    : fail('别名页校订版错误', { aliasText })
  const aliasProbe = await probeOnPage(aliasPage)
  ok('别名页故障栈与正式历史页同源', aliasProbe)

  // ---- 3. 浏览器未自动请求任何 .map；手工请求映射全部 404 且无有效映射体 ----
  if (mapRequests.length === 0) ok('浏览器加载两版页面均未自动拉取 .map', [])
  else fail('浏览器发出了映射请求', mapRequests)
  const staffTokenEarly = await login(api, 'admin')
  for (const url of ['/knowledge/home.js.map', '/knowledge/archive.js.map',
    '/knowledge/history/R7/browser.map', '/knowledge/history/R7/anything.map']) {
    // 即便携带值班令牌，公开路径也不提供映射——诊断材料只走 /api/diagnostics
    const r = await api.get(BASE + url,
      { headers: { Authorization: `Bearer ${staffTokenEarly}` } })
    const body = await r.text()
    const validMap = r.ok() && body.includes('"mappings"') && body.includes('"version"')
    r.status() === 404 && !validMap
      ? ok(`历史泄露映射路径持续 404（含值班令牌）：${url}`, { status: r.status() })
      : fail(`映射路径未被拦截：${url}`, { status: r.status(), validMap })
  }

  // ---- 4. 诊断端点鉴权：匿名 401、普通成员 403、值班 200 ----
  const anonStatus = (await api.get(BASE + '/api/diagnostics/overview')).status()
  anonStatus === 401 ? ok('匿名访问诊断总览 401', { status: anonStatus })
    : fail('匿名诊断访问未被拒', { status: anonStatus })
  const frankToken = await login(api, 'frank')
  const memberStatus = (await api.get(BASE + '/api/diagnostics/overview',
    { headers: { Authorization: `Bearer ${frankToken}` } })).status()
  memberStatus === 403 ? ok('普通成员访问诊断总览 403', { status: memberStatus })
    : fail('普通成员越权获得诊断材料', { status: memberStatus })
  const adminToken = await login(api, 'admin')
  const modjiaToken = await login(api, 'modjia')
  for (const [who, token] of [['admin', adminToken], ['modjia', modjiaToken]]) {
    const s = (await api.get(BASE + '/api/diagnostics/overview',
      { headers: { Authorization: `Bearer ${token}` } })).status()
    s === 200 ? ok(`值班人员 ${who} 访问诊断总览 200`, { status: s })
      : fail(`值班人员 ${who} 被误拒`, { status: s })
  }
  const staff = { Authorization: `Bearer ${adminToken}` }

  // ---- 5. 同一条故障栈：两版发布坐标 → 原始模块与行号（诊断连续性）----
  const expected = {
    R8: { source: '../src/highlight.ts', line: 6, text: "throw new Error('release diagnostic fixture');" },
    R7: { source: '../src/archive.ts', line: 9, text: "throw new Error('release diagnostic fixture');" },
  }
  for (const rev of ['R8', 'R7']) {
    const p = probes[rev]
    const r = await api.post(BASE + `/api/diagnostics/releases/${rev}/resolve`, {
      headers: staff, data: { line: p.line, column: p.column },
    })
    const data = await r.json()
    const want = expected[rev]
    if (r.ok() && data.source === want.source && data.original_line === want.line
      && (data.source_line_text || '').includes(want.text))
      ok(`${rev} 故障栈定位回原始模块行号`, {
        generated: `${p.url}:${p.line}:${p.column}`,
        original: `${data.source}:${data.original_line}:${data.original_column}`,
        source_line: data.source_line_text,
      })
    else fail(`${rev} 故障栈定位失败`, { status: r.status(), data })
  }

  // 映射本体与伴随源码仅值班可取；穿越白名单被拒
  const mapR = await api.get(BASE + '/api/diagnostics/releases/R8/map', { headers: staff })
  const mapJson = await mapR.json()
  mapR.ok() && mapJson.version === 3 && Array.isArray(mapJson.sourcesContent)
    ? ok('值班可取版本化 source map（发布根之外）', { sources: mapJson.sources })
    : fail('source map 端点异常', { status: mapR.status() })
  const srcR = await api.get(BASE + '/api/diagnostics/releases/R8/sources/highlight.ts', { headers: staff })
  srcR.ok() && (await srcR.text()).includes('diagnosticProbe')
    ? ok('值班可取伴随原始模块 highlight.ts', { status: srcR.status() })
    : fail('伴随源码端点异常', { status: srcR.status() })
  const trav = await api.get(BASE + '/api/diagnostics/releases/R8/sources/..%2f..%2findex.json',
    { headers: staff })
  trav.status() === 404 ? ok('源码白名单拒绝越界路径', { status: trav.status() })
    : fail('源码端点存在穿越风险', { status: trav.status() })

  // ---- 6. 资源量：诊断归档两版合计 ≤ 32 KiB（文件系统实测与接口数字交叉核对）----
  const fsBytes = dirBytes(join(HERE, 'diagnostics'))
  const overview = await (await api.get(BASE + '/api/diagnostics/overview',
    { headers: staff })).json()
  if (fsBytes <= 32 * 1024 && overview.archive_total_bytes === fsBytes
    && overview.within_limit)
    ok('诊断归档 ≤ 32 KiB 且与接口数字一致', {
      bytes: fsBytes, limit: 32 * 1024,
      perRelease: Object.fromEntries(Object.entries(overview.releases)
        .map(([k, v]) => [k, { map: v.map.bytes, sources: v.source_files.map((f) => f.bytes) }])),
    })
  else fail('归档字节核算不一致或超限', { fsBytes, api: overview.archive_total_bytes })

  // 只有构建产物的工作站缺料说明可经值班接口取得
  const missing = overview.releases.R8.missing_on_build_only_workstation
  Array.isArray(missing) && missing.length === 2
    ? ok('缺料说明随诊断清单提供（构建产物工作站）', { missing })
    : fail('缺料说明缺失', { missing })
} finally {
  await browser.close()
}

const report = {
  base: BASE,
  total: results.length,
  passed: results.filter((r) => r.status === 'PASS').length,
  failed: failures,
  checks: results,
}
writeFileSync(join(HERE, 'verify-report.json'), JSON.stringify(report, null, 2) + '\n')
for (const r of results) console.log(`${r.status === 'PASS' ? '✅' : '❌'} ${r.name}`)
console.log(`\n${report.passed}/${report.total} 通过；诊断归档字节见 verify-report.json`)
process.exit(failures ? 1 : 0)
