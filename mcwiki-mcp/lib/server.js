#!/usr/bin/env node
/**
 * dsh-mcwiki MCP server（stdio，JSON-RPC 2.0）。
 *
 * 三层工具：
 *   mcwiki_search  关键词 → 来源（只回标题 + pageid）
 *   mcwiki_open    来源 → 条目索引（句柄、章节大纲、摘要、Infobox 概要）
 *   mcwiki_find    条目内 Ctrl+H 字面量查找（返回章节 + 行号 + 上下文）
 *   mcwiki_read    按句柄 + 章节/行范围读正文
 *
 * 条目正文缓存在内存里（按 handle），L2/L3 不再走网络。
 * 无第三方依赖，Node >= 20（自带 fetch）。
 */

import readline from 'node:readline';
import { apiGet } from './api.js';
import { loadPage, summarize } from './page.js';
import { runCli } from './cli.js';

const API = process.env.MCWIKI_API || '';
const ENABLED = process.env.MCWIKI_ENABLED === '1';
const TIMEOUT_MS = Number(process.env.MCWIKI_TIMEOUT_MS || 20000);
const CACHE_MAX_ENTRIES = Number(process.env.MCWIKI_CACHE_ENTRIES || 32);
const opts = { api: API, timeoutMs: TIMEOUT_MS };

/** handle -> { handle, pageid, title, text, lines, sections, infobox, fetchedAt } */
const entries = new Map();
let nextHandle = 1;

function log(...a) { process.stderr.write('[mcwiki-mcp] ' + a.join(' ') + '\n'); }

function send(msg) {
  process.stdout.write(JSON.stringify(msg) + '\n');
}

function reply(id, result) { send({ jsonrpc: '2.0', id, result }); }
function replyError(id, code, message) { send({ jsonrpc: '2.0', id, error: { code, message } }); }

function toolText(text) { return { content: [{ type: 'text', text }] }; }

// ---------------------------------------------------------------- 工具定义

const TOOLS = [
  {
    name: 'mcwiki_search',
    description: '在中文 Minecraft Wiki 全文搜索关键词，只返回来源标题和大小预览（size 字节 / sizeText / wordcount），Agent 自己决定读哪个。',
    inputSchema: {
      type: 'object',
      properties: {
        query: { type: 'string', description: '关键词，如「红石比较器」「附魔 锋利」' },
        limit: { type: 'number', description: '结果数，默认 8，最多 20' },
      },
      required: ['query'],
    },
  },
  {
    name: 'mcwiki_open',
    description: '打开一个条目，返回句柄、章节大纲（含行范围）、开头摘要和 Infobox 键名。正文留在服务端（带表头/合并单元格展开的结构化文本）。',
    inputSchema: {
      type: 'object',
      properties: {
        title: { type: 'string', description: '条目标题' },
        pageid: { type: 'number', description: 'pageid（可选，和 title 二选一）' },
      },
    },
  },
  {
    name: 'mcwiki_find',
    description: '在已打开条目里做 Ctrl+H 式字面量查找，返回命中的章节、行号和上下文。不联网。',
    inputSchema: {
      type: 'object',
      properties: {
        handle: { type: 'string', description: 'mcwiki_open 返回的句柄，如 #1' },
        pattern: { type: 'string', description: '要查的字面量' },
        limit: { type: 'number', description: '最多返回几处命中，默认 10' },
        context: { type: 'number', description: '每处上下文前后各几行，默认 1' },
        ignoreCase: { type: 'boolean', description: '默认 true' },
        perLine: { type: 'boolean', description: 'true = 每行只报第一处命中（省 token）；默认 false 按 Ctrl+H 逐处报' },
      },
      required: ['handle', 'pattern'],
    },
  },
  {
    name: 'mcwiki_read',
    description: '按句柄读正文：可给章节标题/index 或行范围 from/to。',
    inputSchema: {
      type: 'object',
      properties: {
        handle: { type: 'string', description: 'mcwiki_open 返回的句柄' },
        section: { type: 'string', description: '章节标题或 index（可选）' },
        from: { type: 'number', description: '起始行（1 起，可选）' },
        to: { type: 'number', description: '结束行（含，可选）' },
      },
      required: ['handle'],
    },
  },
];

// ---------------------------------------------------------------- 缓存

function cacheEntry(entry) {
  entries.set(entry.handle, entry);
  while (entries.size > CACHE_MAX_ENTRIES) {
    const oldest = entries.keys().next().value;
    entries.delete(oldest);
  }
}

function getEntry(handle) {
  const e = entries.get(String(handle));
  if (!e) throw new Error('句柄不存在：' + handle + '（先用 mcwiki_open 打开条目）');
  return e;
}

// ---------------------------------------------------------------- 工具实现

async function doSearch(args) {
  const q = String(args?.query ?? '').trim();
  if (!q) throw new Error('query 不能为空');
  const limit = Math.min(20, Math.max(1, Number(args?.limit ?? 8) || 8));
  const data = await apiGet({
    action: 'query', list: 'search', srsearch: q, srlimit: limit, srnamespace: 0,
    srprop: 'size|wordcount',
  }, opts);
  // 标题 + 大小预览：size 是 wikitext 字节数，sizeText 是人类可读的约值
  const fmtSize = (n) => {
    const v = Number(n) || 0;
    if (v >= 1024 * 1024) return (v / 1024 / 1024).toFixed(1) + ' MB';
    if (v >= 1024) return (v / 1024).toFixed(1) + ' KB';
    return v + ' B';
  };
  const hits = (data?.query?.search || []).map((h) => ({
    title: h.title, pageid: h.pageid, size: h.size ?? 0, sizeText: fmtSize(h.size), wordcount: h.wordcount ?? 0,
  }));
  const total = data?.query?.searchinfo?.totalhits ?? hits.length;
  return toolText(JSON.stringify({ query: q, total, hits }));
}

async function doOpen(args) {
  const page = await loadPage({ title: args?.title, pageid: args?.pageid }, opts);
  const { text, lines, sections, infoboxes } = page;
  const summary = summarize(lines, 300);

  const handle = '#' + (nextHandle++);
  const entry = {
    handle, pageid: page.pageid, title: page.title, text, lines, sections, infoboxes,
    fetchedAt: Date.now(),
  };
  cacheEntry(entry);

  const first = infoboxes[0];
  const infoKeys = first ? first.blocks.flatMap((b) => b.rows.map((r) => r[0])) : [];
  return toolText(JSON.stringify({
    handle,
    title: page.title,
    pageid: page.pageid,
    chars: text.length,
    lines: lines.length,
    summary,
    infobox: { count: infoboxes.length, title: first?.title ?? '', keys: infoKeys },
    sections: sections.map((s) => ({ index: s.index, title: s.title, lines: s.from + '-' + s.to })),
    usage: '用 mcwiki_find 精确查找，或 mcwiki_read 按章节/行范围读正文',
  }));
}

function findMatches(entry, pattern, { limit = 10, context = 1, ignoreCase = true, perLine = false } = {}) {
  const hay = ignoreCase ? entry.lines.map((l) => l.toLowerCase()) : entry.lines;
  const needle = ignoreCase ? pattern.toLowerCase() : pattern;
  const hits = [];
  let total = 0;
  for (let i = 0; i < hay.length; i += 1) {
    let pos = 0;
    const line = hay[i];
    while ((pos = line.indexOf(needle, pos)) !== -1) {
      total += 1;
      if (hits.length < limit) {
        const from = Math.max(0, i - context);
        const to = Math.min(entry.lines.length - 1, i + context);
        const snippet = [];
        for (let j = from; j <= to; j += 1) snippet.push((j === i ? '>' : ' ') + (j + 1) + ': ' + entry.lines[j]);
        hits.push({ line: i + 1, column: pos + 1, context: snippet.join('\n') });
      }
      if (perLine) break;
      pos += Math.max(1, needle.length);
    }
  }
  return { total, hits };
}

function doFind(args) {
  const entry = getEntry(args?.handle);
  const pattern = String(args?.pattern ?? '');
  if (!pattern) throw new Error('pattern 不能为空');
  const limit = Math.min(50, Math.max(1, Number(args?.limit ?? 10) || 10));
  const context = Math.min(5, Math.max(0, Number(args?.context ?? 1) || 0));
  const ignoreCase = args?.ignoreCase !== false;
  const { total, hits } = findMatches(entry, pattern, { limit, context, ignoreCase, perLine: args?.perLine === true });

  // 给每条命中标上所在章节
  for (const h of hits) {
    let sec = null;
    for (const s of entry.sections) if (s.from <= h.line && h.line <= s.to) sec = s;
    h.section = sec ? sec.title : null;
  }
  return toolText(JSON.stringify({
    handle: entry.handle, title: entry.title, pattern, total, shown: hits.length, hits,
  }));
}

function doRead(args) {
  const entry = getEntry(args?.handle);
  let from = 1;
  let to = entry.lines.length;
  if (args?.section !== undefined && args.section !== null && String(args.section) !== '') {
    const key = String(args.section).trim();
    let sec;
    if (/^\d+$/.test(key)) sec = entry.sections.find((s) => String(s.index) === key);
    else sec = entry.sections.find((s) => s.title === key || s.title.toLowerCase() === key.toLowerCase());
    if (!sec) throw new Error('找不到章节：' + key);
    from = sec.from;
    to = sec.to;
  }
  if (args?.from !== undefined) from = Math.max(1, Number(args.from) || 1);
  if (args?.to !== undefined) to = Math.min(entry.lines.length, Number(args.to) || entry.lines.length);
  if (to < from) throw new Error('行范围无效：' + from + '-' + to);
  const body = entry.lines.slice(from - 1, to).join('\n');
  return toolText(JSON.stringify({
    handle: entry.handle, title: entry.title, from, to, lines: to - from + 1,
    text: body,
  }));
}

// ---------------------------------------------------------------- JSON-RPC

const HANDLERS = {
  mcwiki_search: doSearch,
  mcwiki_open: doOpen,
  mcwiki_find: doFind,
  mcwiki_read: doRead,
};

async function handleMessage(msg) {
  const { id, method, params } = msg || {};
  try {
    if (method === 'initialize') {
      return reply(id, {
        protocolVersion: params?.protocolVersion || '2024-11-05',
        capabilities: { tools: {} },
        serverInfo: { name: 'dsh-mcwiki', version: '0.3.1' },
      });
    }
    if (method === 'notifications/initialized') return; // notification: no reply
    if (method === 'ping') return reply(id, {});
    if (method === 'tools/list') return reply(id, { tools: TOOLS });
    if (method === 'tools/call') {
      const name = params?.name;
      const fn = HANDLERS[name];
      if (!fn) return replyError(id, -32602, '未知工具：' + name);
      if (!ENABLED) throw new Error('mcwiki 后端默认禁用：请先确认目标站点条款、robots.txt 与内容许可，按 README 设置 MCWIKI_ENABLED=1 并填写 MCWIKI_API。');
      const result = await fn(params?.arguments || {});
      return reply(id, result);
    }
    if (id !== undefined) replyError(id, -32601, 'Method not found: ' + method);
  } catch (error) {
    if (id !== undefined) reply(id, {
      content: [{ type: 'text', text: '错误：' + (error?.message ?? String(error)) }],
      isError: true,
    });
  }
}

// 本地子命令（export / help）：有参数时不启动 stdio 服务
if (process.argv.length > 2) {
  runCli(process.argv.slice(2)).catch((e) => { process.stderr.write('错误：' + (e?.message ?? e) + '\n'); process.exit(1); });
} else {
  const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
  let queue = Promise.resolve();
  rl.on('line', (line) => {
    const trimmed = line.trim();
    if (!trimmed) return;
    let msg;
    try { msg = JSON.parse(trimmed); } catch { log('bad json'); return; }
    queue = queue.then(() => handleMessage(msg)).catch((e) => log('handler error', e?.message ?? e));
  });
  rl.on('close', () => { queue.finally(() => process.exit(0)); });
  log(ENABLED ? 'ready' : 'disabled (set MCWIKI_ENABLED=1 and MCWIKI_API after confirming permission)');
}
