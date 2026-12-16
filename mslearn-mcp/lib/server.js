#!/usr/bin/env node
/**
 * mslearn-mcp：微软 Minecraft Creator 文档（Microsoft Learn）本地镜像 MCP 服务。
 * 通过 stdio 提供 7 个工具：search / open / read / find / list / sync / status。
 * 数据来自 toc.json（en-us 为权威清单）+ 页面 Markdown（?accept=text/markdown），ETag 条件请求增量刷新。
 */
import readline from 'node:readline';
import * as path from 'node:path';
import { fileURLToPath } from 'node:url';
import { DocStore } from './store.js';
import { syncToc, syncAll } from './sync.js';
import { findSection } from './doc.js';
import { parseFrontMatter, LOCALES } from './learn.js';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = process.env.MSLEARN_ROOT || path.join(HERE, '..', 'data');
const LOCALE = process.env.MSLEARN_LOCALE || 'zh-cn';
const MAX_HANDLES = Math.max(1, Number(process.env.MSLEARN_HANDLES) || 24);
const VERSION = '0.1.0';
const MAX_READ_LINES = 400;

if (!LOCALES.includes(LOCALE)) {
  process.stderr.write('[mslearn-mcp] 不支持的 MSLEARN_LOCALE：' + LOCALE + '（可用：' + LOCALES.join('、') + '）\n');
  process.exit(1);
}

const store = new DocStore(ROOT);
const handles = new Map();
let handleSeq = 0;
let ready = null;
let inFlight = null;
let lastSyncError = null;

// ---------- 本地缓存与手动同步 ----------
// 开源版不自动联网：同步只能在调用方明确调用 mslearn_sync 时发生。

ready = (async function () {
  try { await store.load(); } catch (err) { lastSyncError = '读取本地缓存失败：' + (err && err.message ? err.message : String(err)); }
})();

async function ensureFresh() {
  await ready;
  if (lastSyncError) return '当前使用本地缓存（' + lastSyncError + '）';
  return null;
}

function decorate(out, warnings) {
  out.locale = LOCALE;
  if (store.manifest && store.manifest.syncedAt) {
    out.syncedAt = store.manifest.syncedAt;
    const t = Date.parse(store.manifest.syncedAt);
    if (!isNaN(t)) out.dataAgeSeconds = Math.max(0, Math.round((Date.now() - t) / 1000));
  }
  if (inFlight) out.syncing = true;
  const w = (warnings || []).filter(Boolean).join('；');
  if (w) out.warning = w;
  return out;
}

// ---------- 句柄 ----------

function remember(href) {
  handleSeq += 1;
  const key = '#' + handleSeq;
  handles.set(key, href);
  while (handles.size > MAX_HANDLES) {
    const first = handles.keys().next().value;
    handles.delete(first);
  }
  return key;
}

function resolveHandle(h) {
  const raw = String(h == null ? '' : h).trim();
  const key = raw.startsWith('#') ? raw : '#' + raw;
  if (!handles.has(key)) throw new Error('无效或已过期的句柄：' + raw + '（请重新用 mslearn_open 打开页面）');
  const href = handles.get(key);
  const entry = store.pages.get(href);
  if (!entry) {
    handles.delete(key);
    throw new Error('句柄指向的页面已不存在：' + raw + '（请重新打开或同步）');
  }
  handles.delete(key);
  handles.set(key, href);
  return entry;
}

function sectionAt(doc, line) {
  let best = null;
  for (const s of doc.sections) {
    if (line >= s.from && line <= s.to) best = s;
  }
  return best ? (best.breadcrumb || best.title) : null;
}

// ---------- 工具实现 ----------

function listCap(arr, n) {
  const a = Array.isArray(arr) ? arr : [];
  return { count: a.length, items: a.slice(0, n) };
}

function summarizeSync(r) {
  const out = {
    ok: !!r.ok,
    notModified: !!r.notModified,
    pages: r.pages,
    fetched: r.fetched || 0,
    updated: r.updated || 0,
    unchanged: r.unchanged || 0,
    durationMs: r.durationMs,
    deferred: r.deferred || 0,
  };
  if (r.full) out.full = true;
  if (r.error) out.error = r.error;
  if (r.added) out.added = listCap(r.added, 30);
  if (r.removed) out.removed = listCap(r.removed, 30);
  if (r.missing) out.missing = listCap(r.missing, 30);
  if (r.failed) out.failed = listCap(r.failed, 20);
  return out;
}

async function toolSearch(args) {
  const query = String(args && args.query != null ? args.query : '').trim();
  if (!query) throw new Error('需要搜索关键词 query');
  const warning = await ensureFresh();
  const limit = Math.max(1, Math.min(Number(args && args.limit) || 10, 50));
  const hits = store.search(query, { limit: limit });
  const out = { query: query, total: hits.length, hits: hits };
  if (store.size === 0) out.hint = '本地还没有可用页面：请阅读 README，在 mslearn-mcp/lib/learn.js 填入自己确认允许的数据源地址，再手动调用 mslearn_sync。';
  return decorate(out, [warning]);
}

async function toolOpen(args) {
  const input = String((args && (args.path || args.page || args.href || args.url)) || '').trim();
  if (!input) throw new Error('需要页面路径 path（例如 documents/gettingstarted，可用 mslearn_search 查到）');
  const warnings = [];
  const w1 = await ensureFresh();
  if (w1) warnings.push(w1);
  let entry = store.get(input);
  if (!entry) {
    throw new Error('找不到页面：' + input + '。可先用 mslearn_search 或 mslearn_list 查找路径' + (inFlight ? '（首次同步仍在进行中）' : ''));
  }
  entry = store.pages.get(entry.href) || null;
  if (!entry) throw new Error('页面已不存在（本地镜像可能未抓取该页）：' + input);
  const handle = remember(entry.href);
  const secs = entry.doc.sections.map(function (s) {
    const o = { index: s.index, level: s.level, title: s.title, from: s.from, to: s.to };
    if (s.level >= 3 && s.breadcrumb && s.breadcrumb !== s.title) o.breadcrumb = s.breadcrumb;
    return o;
  });
  const sectionsTotal = secs.length;
  const sections = secs.slice(0, 200);
  const out = {
    handle: handle,
    title: entry.meta.title,
    path: entry.href,
    url: entry.meta.url,
    description: entry.meta.description,
    summary: entry.meta.summary,
    updatedAt: entry.meta.updatedAt,
    canonicalUrl: entry.meta.canonicalUrl,
    chars: entry.meta.chars,
    lines: entry.meta.lines,
    sectionsTotal: sectionsTotal,
    sections: sections,
    usage: '用 mslearn_read(handle, section|from/to) 读正文，或 mslearn_find(handle, pattern) 做字面量查找',
  };
  if (sections.length < sectionsTotal) out.sectionsNote = '章节太多，只列前 200 个；可用 mslearn_read({handle, from: 1, to: 1}) 或逐段读取';
  return decorate(out, warnings);
}

async function toolRead(args) {
  const warning = await ensureFresh();
  const entry = resolveHandle(args && args.handle);
  const doc = entry.doc;
  const total = doc.lines.length;
  if (total === 0) return decorate({ handle: args.handle, title: entry.meta.title, path: entry.href, from: 0, to: 0, totalLines: 0, text: '' }, [warning]);
  let from = 1;
  let to = total;
  let section = null;
  const secArg = args && args.section != null && String(args.section).trim() !== '' ? String(args.section) : null;
  if (secArg != null) {
    const s = findSection(doc, secArg);
    if (!s) throw new Error('找不到章节：' + secArg + '。可用 mslearn_open 返回的章节标题或序号');
    section = { index: s.index, title: s.title, level: s.level, from: s.from, to: s.to };
    from = s.from;
    to = s.to;
  } else if (args && (args.from != null || args.to != null)) {
    from = Math.max(1, Math.min(Number(args.from) || 1, total));
    to = Math.max(from, Math.min(Number(args.to) || (from + 199), total));
  } else {
    to = Math.min(total, MAX_READ_LINES);
  }
  const capped = to - from + 1 > MAX_READ_LINES;
  if (capped) to = from + MAX_READ_LINES - 1;
  const text = doc.lines.slice(from - 1, to).join('\n');
  const out = {
    handle: args.handle,
    title: entry.meta.title,
    path: entry.href,
    from: from,
    to: to,
    totalLines: total,
    truncated: to < total,
    text: text,
  };
  if (to < total && (capped || section || (args && args.to != null))) out.nextFrom = to + 1;
  if (section) out.section = section;
  if (!secArg && !(args && (args.from != null || args.to != null))) out.note = '未指定范围时只返回前 ' + MAX_READ_LINES + ' 行；可用 section 或 from/to 分段读取';
  return decorate(out, [warning]);
}

async function toolFind(args) {
  const pattern = String(args && args.pattern != null ? args.pattern : '');
  if (!pattern) throw new Error('需要查找的字面量 pattern');
  const warning = await ensureFresh();
  const entry = resolveHandle(args && args.handle);
  const lines = entry.doc.lines;
  const limit = Math.max(1, Math.min(Number(args && args.limit) || 10, 50));
  const context = Math.max(0, Math.min(Number(args && args.context) || 0, 5));
  const ignoreCase = args && args.ignoreCase === false ? false : true;
  const perLine = !!(args && args.perLine);
  const needle = ignoreCase ? pattern.toLowerCase() : pattern;
  let total = 0;
  const matches = [];
  for (let i = 0; i < lines.length; i += 1) {
    const hay = ignoreCase ? lines[i].toLowerCase() : lines[i];
    let pos = 0;
    let first = true;
    while (pos <= hay.length) {
      const idx = hay.indexOf(needle, pos);
      if (idx < 0) break;
      total += 1;
      if (!perLine || first) {
        first = false;
        if (matches.length < limit) {
          const a = Math.max(0, i - context);
          const b = Math.min(lines.length - 1, i + context);
          const ctx = [];
          for (let k = a; k <= b; k += 1) ctx.push((k === i ? '>' : ' ') + (k + 1) + ': ' + lines[k]);
          matches.push({
            line: i + 1,
            column: idx + 1,
            section: sectionAt(entry.doc, i + 1),
            context: ctx.join('\n'),
          });
        }
      }
      pos = idx + Math.max(1, needle.length);
    }
  }
  return decorate({
    handle: args.handle,
    title: entry.meta.title,
    path: entry.href,
    pattern: pattern,
    total: total,
    shown: matches.length,
    truncated: total > matches.length,
    matches: matches,
  }, [warning]);
}

async function toolList(args) {
  const warning = await ensureFresh();
  const out = store.list({
    filter: args && args.filter,
    prefix: args && args.prefix,
    limit: args && args.limit,
  });
  return decorate(Object.assign({}, out), [warning]);
}

async function toolSync(args) {
  await ready;
  if (inFlight) await inFlight;
  const full = !!(args && args.full === true);
  const force = !!(args && args.force === true);
  const concurrency = Math.max(1, Math.min(Number(args && args.concurrency) || 2, 2));
  const r = full
    ? await syncAll(ROOT, LOCALE, { force: force, concurrency: concurrency })
    : await syncToc(ROOT, LOCALE, { force: force, concurrency: concurrency });
  if (r && r.ok) {
    lastSyncError = null;
    await store.load();
  } else {
    lastSyncError = (r && r.error) || '同步失败';
  }
  return decorate(summarizeSync(r || {}), []);
}

async function toolStatus() {
  await ready;
  const mf = store.manifest || { pages: {} };
  const pages = mf.pages || {};
  const missing = Object.values(pages).filter(function (p) { return p.status === 'missing'; }).length;
  return {
    locale: LOCALE,
    root: ROOT,
    pages: store.size,
    manifestPages: Object.keys(pages).length,
    missing: missing,
    syncedAt: mf.syncedAt || null,
    tocEtag: mf.tocEtag || null,
    tocLastModified: mf.tocLastModified || null,
    autoSync: false,
    handles: handles.size,
    syncing: !!inFlight,
    lastSyncError: lastSyncError,
  };
}

const TOOLS = [
  {
    name: 'mslearn_search',
    description: '搜索本地镜像缓存中的微软 Minecraft Creator 文档（标题/正文）。返回标题、路径、字数、行数、更新时间和命中片段；用返回的 path 调 mslearn_open。',
    inputSchema: { type: 'object', properties: { query: { type: 'string', description: '关键词，可多个词用空格分隔' }, limit: { type: 'integer', minimum: 1, maximum: 50, description: '返回条数，默认 10' } }, required: ['query'] },
  },
  {
    name: 'mslearn_open',
    description: '打开一个本地镜像页面，返回句柄、摘要、章节大纲（含行范围）。本工具不会自动联网；之后用句柄调 mslearn_read / mslearn_find。',
    inputSchema: { type: 'object', properties: { path: { type: 'string', description: '页面路径（如 documents/gettingstarted），也可传完整 URL' } }, required: ['path'] },
  },
  {
    name: 'mslearn_read',
    description: '按句柄读取页面正文：可指定 section（章节序号或标题）或 from/to 行范围；每次最多 400 行。',
    inputSchema: { type: 'object', properties: { handle: { type: 'string', description: 'mslearn_open 返回的句柄，如 #1' }, section: { type: ['string', 'integer'], description: '章节序号或标题' }, from: { type: 'integer', minimum: 1 }, to: { type: 'integer', minimum: 1 } }, required: ['handle'] },
  },
  {
    name: 'mslearn_find',
    description: '在已打开页面的正文里做字面量查找（Ctrl+F 式），返回行号、列号、所在章节和上下文；不联网。',
    inputSchema: { type: 'object', properties: { handle: { type: 'string' }, pattern: { type: 'string', description: '要查找的字面量' }, limit: { type: 'integer', minimum: 1, maximum: 50, description: '最多返回多少处，默认 10' }, context: { type: 'integer', minimum: 0, maximum: 5, description: '每处前后各几行上下文，默认 0' }, ignoreCase: { type: 'boolean', description: '默认 true' }, perLine: { type: 'boolean', description: 'true 时每行只报第一处，默认 false' } }, required: ['handle', 'pattern'] },
  },
  {
    name: 'mslearn_list',
    description: '列出本地目录里的页面（按路径排序），可按 filter 过滤标题/路径，或按 prefix 限定前缀（如 scriptapi/minecraft/server）。',
    inputSchema: { type: 'object', properties: { filter: { type: 'string' }, prefix: { type: 'string' }, limit: { type: 'integer', minimum: 1, maximum: 1000, description: '默认 200' } } },
  },
  {
    name: 'mslearn_sync',
    description: '手动同步本地镜像（默认不自动联网）。请先按 README 在 lib/learn.js 的 ORIGIN 填入自己确认允许的数据源地址。默认校验目录并抓取新增页；full=true 对所有页面做条件校验，force=true 强制重下。单次最多 100 页，并发上限 2，请求间隔约 1 秒。',
    inputSchema: { type: 'object', properties: { full: { type: 'boolean' }, force: { type: 'boolean' }, concurrency: { type: 'integer', minimum: 1, maximum: 2 } } },
  },
  {
    name: 'mslearn_status',
    description: '查看本地镜像状态：语言、页面数、缺失数、上次同步时间、目录 ETag、句柄数。',
    inputSchema: { type: 'object', properties: {} },
  },
];

const HANDLERS = {
  mslearn_search: toolSearch,
  mslearn_open: toolOpen,
  mslearn_read: toolRead,
  mslearn_find: toolFind,
  mslearn_list: toolList,
  mslearn_sync: toolSync,
  mslearn_status: toolStatus,
};

// ---------- stdio MCP 循环 ----------

function send(obj) {
  process.stdout.write(JSON.stringify(obj) + '\n');
}

async function handleMessage(msg) {
  if (!msg || typeof msg !== 'object') return;
  const isRequest = msg.id !== undefined && msg.id !== null;
  if (!isRequest) return; // 通知（notifications/initialized 等）不响应
  try {
    if (msg.method === 'initialize') {
      const requested = msg.params && typeof msg.params.protocolVersion === 'string' ? msg.params.protocolVersion : '2024-11-05';
      send({
        jsonrpc: '2.0',
        id: msg.id,
        result: {
          protocolVersion: requested,
          capabilities: { tools: {} },
          serverInfo: { name: 'mslearn', version: VERSION },
          instructions: '微软 Minecraft Creator 文档的本地镜像服务器。开源版不内置数据源地址，也不会自动联网；请先按 README 在 lib/learn.js 的 ORIGIN 填入自己确认允许的数据源，再手动调用 mslearn_sync。推荐流程：mslearn_search 找页面 → mslearn_open 拿句柄和大纲 → mslearn_read 读章节或 mslearn_find 字面量查找。',
        },
      });
      return;
    }
    if (msg.method === 'ping') { send({ jsonrpc: '2.0', id: msg.id, result: {} }); return; }
    if (msg.method === 'tools/list') { send({ jsonrpc: '2.0', id: msg.id, result: { tools: TOOLS } }); return; }
    if (msg.method === 'tools/call') {
      const params = msg.params || {};
      const name = params.name;
      const fn = HANDLERS[name];
      if (!fn) { send({ jsonrpc: '2.0', id: msg.id, error: { code: -32602, message: '未知工具：' + name } }); return; }
      const args = params.arguments && typeof params.arguments === 'object' ? params.arguments : {};
      try {
        const result = await fn(args);
        send({ jsonrpc: '2.0', id: msg.id, result: { content: [{ type: 'text', text: JSON.stringify(result, null, 2) }] } });
      } catch (err) {
        send({ jsonrpc: '2.0', id: msg.id, result: { content: [{ type: 'text', text: '错误：' + (err && err.message ? err.message : String(err)) }], isError: true } });
      }
      return;
    }
    send({ jsonrpc: '2.0', id: msg.id, error: { code: -32601, message: 'Method not found: ' + msg.method } });
  } catch (err) {
    send({ jsonrpc: '2.0', id: msg.id, error: { code: -32603, message: err && err.message ? err.message : String(err) } });
  }
}

const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
let queue = Promise.resolve();
rl.on('line', function (line) {
  const text = line.trim();
  if (!text) return;
  queue = queue.then(function () {
    let msg;
    try { msg = JSON.parse(text); } catch (e) { send({ jsonrpc: '2.0', id: null, error: { code: -32700, message: 'Parse error' } }); return; }
    return handleMessage(msg);
  }).catch(function (err) {
    process.stderr.write('[mslearn-mcp] ' + (err && err.stack ? err.stack : String(err)) + '\n');
  });
});
rl.on('close', function () { process.exit(0); });
process.stderr.write('[mslearn-mcp] ready, root=' + ROOT + ', locale=' + LOCALE + ', autoSync=false\n');
