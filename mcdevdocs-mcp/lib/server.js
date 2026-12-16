#!/usr/bin/env node
/**
 * mcdevdocs-mcp —— 网易《我的世界》中国版开发者文档（开发指南栏目）MCP 服务端。
 *
 * 与官方 modsdk_mcp_server 的分工：官方那份是离线快照，没有「开发指南」栏目；
 * 这里只做开发指南（guide/），数据实时跟随站点更新。
 *
 * 更新机制：站点 hashmap.json 是 VitePress 构建产物，键是源 md、值是内容 chunk 哈希，
 * 内容一变哈希就变。所以每次校验只拉 72KB 的 hashmap（带 ETag，未变时 304），
 * 只重抓哈希变了的页面，删掉的从索引移除。
 *
 * 工具：
 *   mcdevdocs_search  关键词 → 页面列表（标题、大小、章节数、摘要）
 *   mcdevdocs_open    页面 → 句柄 + 章节大纲 + 开头摘要
 *   mcdevdocs_read    按句柄读正文（整页 / 章节 / 行范围）
 *   mcdevdocs_find    页内字面量查找（章节 + 行号 + 上下文）
 *   mcdevdocs_list    列出全部开发指南页面
 *   mcdevdocs_sync    立即校验更新（可选 force）
 *   mcdevdocs_status  数据年龄、页数、上次同步结果
 */

import readline from 'node:readline';
import * as path from 'node:path';
import { fileURLToPath } from 'node:url';
import { DocStore } from './store.js';
import { syncOnce } from './sync.js';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = process.env.MCDEVDOCS_ROOT || path.join(HERE, '..', 'data');
const TTL_MS = Number(process.env.MCDEVDOCS_TTL_MS || 5 * 60 * 1000);
const HANDLE_LIMIT = Number(process.env.MCDEVDOCS_HANDLES || 24);

const store = new DocStore(ROOT);
const handles = new Map();
let nextHandle = 1;

let lastSyncAt = 0;
let lastSyncResult = null;
let syncing = null;

function log(...a) { process.stderr.write('[mcdevdocs-mcp] ' + a.join(' ') + '\n'); }
function send(msg) { process.stdout.write(JSON.stringify(msg) + '\n'); }
function reply(id, result) { send({ jsonrpc: '2.0', id, result }); }
function replyError(id, code, message) { send({ jsonrpc: '2.0', id, error: { code, message } }); }
function toolText(text) { return { content: [{ type: 'text', text }] }; }

function ageText(ms) {
  if (!ms) return '未知';
  const s = Math.round(ms / 1000);
  if (s < 60) return s + ' 秒前';
  if (s < 3600) return Math.round(s / 60) + ' 分钟前';
  if (s < 86400) return (s / 3600).toFixed(1) + ' 小时前';
  return (s / 86400).toFixed(1) + ' 天前';
}

/** 拉一次更新；并发调用共用同一个 Promise。 */
async function doSync({ force = false } = {}) {
  if (syncing) return syncing;
  syncing = (async () => {
    const result = await syncOnce(ROOT, { force });
    lastSyncAt = Date.now();
    lastSyncResult = result;
    if (result.ok) {
      if (result.fetched || result.removed.length) {
        const n = await store.load();
        log('reloaded', n, 'pages after sync');
      }
    } else {
      log('sync failed:', result.error || JSON.stringify(result.failed.slice(0, 3)));
    }
    return result;
  })();
  try { return await syncing; } finally { syncing = null; }
}

/**
 * 返回缓存年龄提示；开源版不会在这里自动联网或校验。
 */
async function ensureFresh() {
  const age = lastSyncAt ? Date.now() - lastSyncAt : Infinity;
  if (age < TTL_MS) return { stale: false, age, warning: null };
  return {
    stale: true,
    age,
    warning: '本服务不会自动联网校验；本地缓存可能已过期。请先按 README 确认目标站点规则与许可、填写数据源地址，再手动调用 mcdevdocs_sync。',
  };
}

function cacheHandle(entry) {
  const handle = '#' + nextHandle++;
  handles.set(handle, { handle, pagePath: entry.meta.path, at: Date.now() });
  while (handles.size > HANDLE_LIMIT) handles.delete(handles.keys().next().value);
  return handle;
}

function resolveEntry(args) {
  if (args?.handle) {
    const h = handles.get(String(args.handle));
    if (!h) throw new Error('句柄不存在或已过期：' + args.handle + '（重新用 mcdevdocs_open 打开）');
    const entry = store.get(h.pagePath);
    if (!entry) throw new Error('页面已被移除：' + h.pagePath);
    return entry;
  }
  const p = args?.path || args?.url;
  if (!p) throw new Error('需要 path 或 handle');
  const entry = store.get(String(p));
  if (!entry) throw new Error('找不到页面：' + p + '（先用 mcdevdocs_search 找 path）');
  return entry;
}

// ---------------------------------------------------------------- 工具定义

const TOOLS = [
  {
    name: 'mcdevdocs_search',
    description: '搜索网易 MC 开发者文档的「开发指南」栏目（154 篇）。返回页面标题、路径、字符数、章节数和命中摘要。文档内容来自实时抓取的官方站，本地缓存按站点哈希自动更新。',
    inputSchema: {
      type: 'object',
      properties: {
        query: { type: 'string', description: '关键词，支持中文与英文，如「自定义武器」「Apollo 框架」' },
        limit: { type: 'number', description: '返回条数，默认 8，最多 30' },
      },
      required: ['query'],
    },
  },
  {
    name: 'mcdevdocs_open',
    description: '打开一篇开发指南，返回句柄、章节大纲（含行范围）、开头摘要和页面元信息。正文留在服务端，再用 mcdevdocs_read / mcdevdocs_find 取。',
    inputSchema: {
      type: 'object',
      properties: {
        path: { type: 'string', description: '页面路径，如 /newdev/docs/guide/custom-weapons.html' },
      },
      required: ['path'],
    },
  },
  {
    name: 'mcdevdocs_read',
    description: '读取页面正文。可给 handle（来自 mcdevdocs_open）或 path；给 section 只读该章节，或给 from/to 行范围。不传范围时整页返回（可能较长）。',
    inputSchema: {
      type: 'object',
      properties: {
        handle: { type: 'string', description: 'mcdevdocs_open 返回的句柄，如 #1' },
        path: { type: 'string', description: '页面路径（和 handle 二选一）' },
        section: { type: 'string', description: '章节标题、序号（1 起）或锚点' },
        from: { type: 'number', description: '起始行（1 起）' },
        to: { type: 'number', description: '结束行（含）' },
      },
    },
  },
  {
    name: 'mcdevdocs_find',
    description: '在页面内做 Ctrl+H 式字面量查找，返回命中所在章节、行号和上下文。',
    inputSchema: {
      type: 'object',
      properties: {
        handle: { type: 'string', description: '句柄' },
        path: { type: 'string', description: '页面路径（和 handle 二选一）' },
        pattern: { type: 'string', description: '要查找的字面量' },
        limit: { type: 'number', description: '最多返回几处，默认 10，最多 50' },
        context: { type: 'number', description: '每处前后各几行，默认 1，最多 5' },
        ignoreCase: { type: 'boolean', description: '默认 true' },
      },
      required: ['pattern'],
    },
  },
  {
    name: 'mcdevdocs_list',
    description: '列出全部开发指南页面（标题 + 路径 + 字符数），用于浏览目录结构。',
    inputSchema: {
      type: 'object',
      properties: {
        filter: { type: 'string', description: '可选：按标题或路径关键词过滤' },
      },
    },
  },
  {
    name: 'mcdevdocs_sync',
    description: '手动同步本地镜像（默认不自动联网）。请先按 README 在 lib/sync.js 的 BASE 填入自己确认允许的数据源地址。默认按 hashmap 只重抓变更页面；单次最多 50 页，并发上限 2，请求间隔约 1 秒。',
    inputSchema: {
      type: 'object',
      properties: {
        force: { type: 'boolean', description: '忽略 ETag，强制拉取完整 hashmap' },
      },
    },
  },
  {
    name: 'mcdevdocs_status',
    description: '查看缓存状态：页面数、数据年龄、上次同步的增删改结果。',
    inputSchema: { type: 'object', properties: {} },
  },
];

// ---------------------------------------------------------------- 工具实现

async function doSearch(args) {
  const q = String(args?.query ?? '').trim();
  if (!q) throw new Error('query 不能为空');
  const limit = Math.min(30, Math.max(1, Number(args?.limit ?? 8) || 8));
  const fresh = await ensureFresh();
  const hits = store.search(q, { limit });
  return toolText(JSON.stringify({
    query: q,
    total: hits.length,
    dataAge: lastSyncAt ? ageText(Date.now() - lastSyncAt) : '未知',
    ...(fresh.warning ? { warning: fresh.warning } : {}),
    hits,
    next: '用 mcdevdocs_open 打开其中一篇，再用 mcdevdocs_read 读正文',
  }, null, 2));
}

async function doOpen(args) {
  const fresh = await ensureFresh();
  const p = args?.path || args?.url;
  if (!p) throw new Error('需要 path');
  const entry = store.get(String(p));
  if (!entry) throw new Error('找不到页面：' + p);
  const handle = cacheHandle(entry);
  return toolText(JSON.stringify({
    handle,
    path: entry.meta.path,
    url: entry.meta.url,
    title: entry.meta.title,
    updatedAt: entry.meta.updatedAt,
    chars: entry.meta.chars,
    lines: entry.doc.lines.length,
    summary: entry.meta.summary,
    sections: entry.doc.sections.map(s => ({ index: s.index, level: s.level, title: s.title, lines: s.from + '-' + s.to })),
    dataAge: lastSyncAt ? ageText(Date.now() - lastSyncAt) : '未知',
    ...(fresh.warning ? { warning: fresh.warning } : {}),
    usage: '用 mcdevdocs_read 按章节/行范围读正文，或 mcdevdocs_find 精确查找',
  }, null, 2));
}

async function doRead(args) {
  await ensureFresh();
  const entry = resolveEntry(args);
  const { doc } = entry;
  let from = 1;
  let to = doc.lines.length;
  if (args?.section !== undefined && args.section !== null && String(args.section).trim() !== '') {
    const key = String(args.section).trim();
    let sec = null;
    if (/^\d+$/.test(key)) sec = doc.sections.find(s => s.index === Number(key));
    if (!sec) sec = doc.sections.find(s => s.title === key || s.anchor === key);
    if (!sec) sec = doc.sections.find(s => s.title.toLowerCase() === key.toLowerCase());
    if (!sec) sec = doc.sections.find(s => s.title.includes(key));
    if (!sec) throw new Error('找不到章节：' + key);
    from = sec.from;
    to = sec.to;
  }
  if (args?.from !== undefined) from = Math.max(1, Number(args.from) || 1);
  if (args?.to !== undefined) to = Math.min(doc.lines.length, Number(args.to) || doc.lines.length);
  if (to < from) throw new Error('行范围无效：' + from + '-' + to);
  const body = doc.lines.slice(from - 1, to).join('\n');
  return toolText(JSON.stringify({
    path: entry.meta.path,
    title: entry.meta.title,
    url: entry.meta.url,
    range: from + '-' + to,
    totalLines: doc.lines.length,
    text: body,
  }, null, 2));
}

async function doFind(args) {
  await ensureFresh();
  const entry = resolveEntry(args);
  const pattern = String(args?.pattern ?? '');
  if (!pattern) throw new Error('pattern 不能为空');
  const limit = Math.min(50, Math.max(1, Number(args?.limit ?? 10) || 10));
  const context = Math.min(5, Math.max(0, Number(args?.context ?? 1) || 0));
  const ignoreCase = args?.ignoreCase !== false;
  const needle = ignoreCase ? pattern.toLowerCase() : pattern;
  const lines = ignoreCase ? entry.doc.lines.map(l => l.toLowerCase()) : entry.doc.lines;
  const hits = [];
  let total = 0;
  for (let i = 0; i < lines.length; i += 1) {
    const at = lines[i].indexOf(needle);
    if (at < 0) continue;
    total += 1;
    if (hits.length >= limit) continue;
    const a = Math.max(0, i - context);
    const b = Math.min(lines.length - 1, i + context);
    const snippet = [];
    for (let j = a; j <= b; j += 1) snippet.push((j === i ? '>' : ' ') + (j + 1) + ': ' + entry.doc.lines[j]);
    const sec = entry.doc.sections.find(s => s.from <= i + 1 && i + 1 <= s.to);
    hits.push({ line: i + 1, column: at + 1, section: sec ? sec.title : null, context: snippet.join('\n') });
  }
  return toolText(JSON.stringify({
    path: entry.meta.path,
    title: entry.meta.title,
    pattern,
    total,
    shown: hits.length,
    hits,
  }, null, 2));
}

async function doList(args) {
  await ensureFresh();
  const filter = String(args?.filter ?? '').trim().toLowerCase();
  let items = store.list();
  if (filter) items = items.filter(i => i.title.toLowerCase().includes(filter) || i.path.toLowerCase().includes(filter));
  return toolText(JSON.stringify({ total: items.length, pages: items }, null, 2));
}

async function doSyncTool(args) {
  const result = await doSync({ force: args?.force === true });
  return toolText(JSON.stringify({
    ok: result.ok,
    error: result.error || null,
    notModified: result.notModified,
    fetched: result.fetched,
    deferred: result.deferred || 0,
    added: result.added,
    changed: result.changed,
    removed: result.removed,
    failed: result.failed,
    durationMs: result.durationMs,
    pages: store.size,
  }, null, 2));
}

async function doStatus() {
  const manifest = await readManifest();
  return toolText(JSON.stringify({
    pages: store.size,
    root: ROOT,
    dataAge: lastSyncAt ? ageText(Date.now() - lastSyncAt) : '本次会话尚未同步',
    syncedAt: manifest.syncedAt || null,
    hashmapEtag: manifest.hashmapEtag || null,
    lastSync: lastSyncResult ? {
      ok: lastSyncResult.ok,
      fetched: lastSyncResult.fetched,
      added: lastSyncResult.added.length,
      changed: lastSyncResult.changed.length,
      removed: lastSyncResult.removed.length,
      failed: lastSyncResult.failed.length,
      durationMs: lastSyncResult.durationMs,
    } : null,
    ttlMs: TTL_MS,
  }, null, 2));
}

async function readManifest() {
  try {
    const fs = await import('node:fs/promises');
    return JSON.parse(await fs.readFile(path.join(ROOT, 'manifest.json'), 'utf8'));
  } catch { return {}; }
}

// ---------------------------------------------------------------- JSON-RPC

const HANDLERS = {
  mcdevdocs_search: doSearch,
  mcdevdocs_open: doOpen,
  mcdevdocs_read: doRead,
  mcdevdocs_find: doFind,
  mcdevdocs_list: doList,
  mcdevdocs_sync: doSyncTool,
  mcdevdocs_status: doStatus,
};

async function handleMessage(msg) {
  const { id, method, params } = msg || {};
  try {
    if (method === 'initialize') {
      return reply(id, {
        protocolVersion: params?.protocolVersion || '2024-11-05',
        capabilities: { tools: {} },
        serverInfo: { name: 'mcdevdocs-mcp', version: '0.1.0' },
      });
    }
    if (method === 'notifications/initialized') return;
    if (method === 'ping') return reply(id, {});
    if (method === 'tools/list') return reply(id, { tools: TOOLS });
    if (method === 'tools/call') {
      const name = params?.name;
      const fn = HANDLERS[name];
      if (!fn) return replyError(id, -32602, '未知工具：' + name);
      return reply(id, await fn(params?.arguments || {}));
    }
    if (id !== undefined) replyError(id, -32601, 'Method not found: ' + method);
  } catch (error) {
    if (id !== undefined) reply(id, {
      content: [{ type: 'text', text: '错误：' + (error?.message ?? String(error)) }],
      isError: true,
    });
  }
}

async function main() {
  const n = await store.load();
  const manifest = await readManifest();
  const syncedAt = manifest && manifest.syncedAt ? Date.parse(manifest.syncedAt) : 0;
  if (Number.isFinite(syncedAt)) lastSyncAt = syncedAt;
  log('loaded', n, 'pages from', ROOT, '(autoSync=false)');

  const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
  let queue = Promise.resolve();
  rl.on('line', (line) => {
    const trimmed = line.trim();
    if (!trimmed) return;
    let msg;
    try { msg = JSON.parse(trimmed); } catch { log('bad json'); return; }
    queue = queue.then(() => handleMessage(msg)).catch(e => log('handler error', e?.message ?? e));
  });
  rl.on('close', () => { queue.finally(() => process.exit(0)); });
  log('ready');
}

main();
