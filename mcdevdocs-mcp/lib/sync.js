/**
 * 增量同步：以站点的 hashmap.json 为唯一变更信号。
 *
 * hashmap.json 是 VitePress 构建产物，键是源 md 路径（下划线分隔），值是内容 chunk 哈希。
 * 页面内容一变哈希就变，所以「拉 72KB 的 hashmap + 比对本地记录」就能知道哪些页需要重抓。
 * 另带 ETag 缓存：内容没变时服务端回 304，连 72KB 都不用传。
 */

import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import * as cheerio from 'cheerio';
import { parsePage, cleanText } from './html.js';

/** 开源版未内置上游地址。请阅读 README 的“本地镜像与数据源”一节，在下方 BASE 填入自己确认允许的数据源地址。 */
export const BASE = '';
export const DOCS = BASE + '/newdev/docs';
export const CATEGORY_PREFIX = 'guide_';
export const CATEGORY_PATH = '/newdev/docs/guide/';

const UA = 'mcdevdocs-mcp/0.1 (local documentation mirror; user-configured endpoint)';

const MIN_REQUEST_GAP_MS = 1000;
const MAX_PAGES_PER_SYNC = 50;
const MAX_REQUESTS_PER_PROCESS = 200;
let requestCount = 0;
let lastRequestAt = 0;
let requestChain = Promise.resolve();

function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

function waitForRequestSlot() {
  const run = async function () {
    const wait = MIN_REQUEST_GAP_MS - (Date.now() - lastRequestAt);
    if (wait > 0) await sleep(wait);
    lastRequestAt = Date.now();
  };
  requestChain = requestChain.then(run, run);
  return requestChain;
}

function retryAfterMs(raw) {
  if (!raw) return null;
  const secs = Number(raw);
  const until = Date.parse(raw);
  if (Number.isFinite(secs) && secs > 0) return Math.min(secs * 1000, 60000);
  if (Number.isFinite(until) && until > Date.now()) return Math.min(until - Date.now(), 60000);
  return null;
}


export function keyToPath(key) {
  const stem = String(key).replace(new RegExp('^' + CATEGORY_PREFIX), '').replace(/\.md$/, '');
  return CATEGORY_PATH + stem.replace(/_/g, '/') + '.html';
}

export function pathToFile(root, pagePath) {
  const rel = String(pagePath).replace(/^\/newdev\/docs\//, '').replace(/\.html$/, '');
  return path.join(root, 'pages', rel + '.json');
}

async function fetchWithRetry(url, { headers = {}, tries = 2, timeoutMs = 20000 } = {}) {
  let lastErr;
  for (let i = 0; i < tries; i += 1) {
    if (requestCount >= MAX_REQUESTS_PER_PROCESS) {
      throw new Error('本次进程已达 HTTP 请求上限（' + MAX_REQUESTS_PER_PROCESS + ' 次）：请停止并检查使用是否符合目标站点规则与许可。');
    }
    requestCount += 1;
    await waitForRequestSlot();
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), timeoutMs);
    try {
      const res = await fetch(url, { headers: { 'user-agent': UA, ...headers }, signal: ctrl.signal });
      clearTimeout(timer);
      if ((res.status === 429 || res.status >= 500) && i < tries - 1) {
        const ms = retryAfterMs(res.headers.get('retry-after'));
        await res.text().catch(() => {});
        await sleep(ms == null ? 500 * (i + 1) : ms);
        continue;
      }
      return res;
    } catch (e) {
      clearTimeout(timer);
      lastErr = e;
      if (i < tries - 1) await sleep(500 * (i + 1));
    }
  }
  throw lastErr || new Error('请求失败');
}

function pageMeta(html) {
  const $ = cheerio.load(html);
  const docTitle = cleanText($('title').text().replace(/\|.*$/, ''));
  const updatedAt = $('time').attr('datetime') || '';
  return { docTitle, updatedAt };
}

function countChars(blocks) {
  return blocks.reduce((n, b) => {
    if (b.type === 'paragraph' || b.type === 'quote') return n + (b.text || '').length;
    if (b.type === 'code') return n + (b.code || '').length;
    if (b.type === 'table') return n + (b.rows || []).reduce((m, r) => m + r.join(' ').length, 0);
    if (b.type === 'list' || b.type === 'callout') return n + JSON.stringify(b.items || b.content || '').length;
    return n + (b.text || '').length;
  }, 0);
}

/** 抓一页并写成 JSON；失败返回 null（不写坏数据）。 */
export async function fetchPage(pagePath) {
  const res = await fetchWithRetry(BASE + pagePath);
  if (!res.ok) throw new Error('HTTP ' + res.status + ' ' + pagePath);
  const html = await res.text();
  const parsed = parsePage(html);
  if (!parsed) throw new Error('没有找到 .vp-doc 正文：' + pagePath);
  const meta = pageMeta(html);
  return {
    url: BASE + pagePath,
    path: pagePath,
    title: parsed.title || meta.docTitle,
    docTitle: meta.docTitle,
    updatedAt: meta.updatedAt,
    headings: parsed.headings,
    blocks: parsed.blocks,
    stats: { blocks: parsed.blocks.length, chars: countChars(parsed.blocks) },
  };
}

/**
 * 同步一次。
 * @returns {{ok:boolean, changed:string[], added:string[], removed:string[], fetched:number, failed:Array, notModified:boolean, durationMs:number, error?:string}}
 */
export async function syncOnce(root, { force = false, concurrency = 2, onLog = () => {} } = {}) {
  const t0 = Date.now();
  if (!BASE) return { ok: false, error: '数据源地址未配置：请阅读 README 的“本地镜像与数据源”一节，在 mcdevdocs-mcp/lib/sync.js 的 BASE 填入自己确认允许的数据源地址。', changed: [], added: [], removed: [], fetched: 0, failed: [], notModified: false, durationMs: Date.now() - t0 };
  const manifestPath = path.join(root, 'manifest.json');
  let manifest;
  try { manifest = JSON.parse(await fs.readFile(manifestPath, 'utf8')); }
  catch { manifest = { category: 'guide', pages: {} }; }
  manifest.pages = manifest.pages || {};

  const headers = {};
  if (!force && manifest.hashmapEtag) headers['if-none-match'] = manifest.hashmapEtag;

  let res;
  try {
    res = await fetchWithRetry(DOCS + '/hashmap.json', { headers });
  } catch (e) {
    return { ok: false, changed: [], added: [], removed: [], fetched: 0, failed: [], notModified: false, durationMs: Date.now() - t0, error: '拉取 hashmap 失败：' + (e?.message ?? e) };
  }

  if (res.status === 304) {
    manifest.syncedAt = new Date().toISOString();
    await fs.writeFile(manifestPath, JSON.stringify(manifest, null, 2));
    return { ok: true, changed: [], added: [], removed: [], fetched: 0, failed: [], notModified: true, durationMs: Date.now() - t0 };
  }
  if (!res.ok) {
    return { ok: false, changed: [], added: [], removed: [], fetched: 0, failed: [], notModified: false, durationMs: Date.now() - t0, error: 'hashmap HTTP ' + res.status };
  }

  const etag = res.headers.get('etag');
  const lastModified = res.headers.get('last-modified');
  const hashmap = await res.json();

  const remote = new Map();
  for (const [key, hash] of Object.entries(hashmap)) {
    if (!key.startsWith(CATEGORY_PREFIX)) continue;
    remote.set(keyToPath(key), { key, hash });
  }

  const added = [];
  const changed = [];
  for (const [pagePath, info] of remote) {
    const local = manifest.pages[pagePath];
    if (!local) added.push(pagePath);
    else if (local.hash !== info.hash) changed.push(pagePath);
  }
  const removed = Object.keys(manifest.pages).filter(p => !remote.has(p));

  const allQueued = [...added, ...changed];
  const queue = allQueued.slice(0, MAX_PAGES_PER_SYNC);
  const deferred = allQueued.length - queue.length;
  const failed = [];
  let fetched = 0;
  let idx = 0;
  const workerCount = Math.max(1, Math.min(Number(concurrency) || 2, 2));
  const workers = Array.from({ length: workerCount }, async () => {
    while (true) {
      const i = idx++;
      if (i >= queue.length) break;
      const pagePath = queue[i];
      try {
        const page = await fetchPage(pagePath);
        const target = pathToFile(root, pagePath);
        await fs.mkdir(path.dirname(target), { recursive: true });
        await fs.writeFile(target, JSON.stringify(page));
        manifest.pages[pagePath] = {
          key: remote.get(pagePath).key,
          hash: remote.get(pagePath).hash,
          title: page.title,
          chars: page.stats.chars,
          updatedAt: page.updatedAt || '',
        };
        fetched += 1;
        onLog('fetched ' + pagePath);
      } catch (e) {
        failed.push({ path: pagePath, error: String(e?.message ?? e) });
      }
    }
  });
  await Promise.all(workers);

  for (const pagePath of removed) {
    try { await fs.rm(pathToFile(root, pagePath), { force: true }); } catch {}
    delete manifest.pages[pagePath];
  }
  // 远端有但这次抓失败的页面：保留旧记录，等下次重试
  for (const [pagePath, info] of remote) {
    if (!manifest.pages[pagePath] && !failed.some(f => f.path === pagePath)) {
      // 抓取队列里没有它（理论上不会发生），补一条占位
    }
    if (!manifest.pages[pagePath]) {
      manifest.pages[pagePath] = { key: info.key, hash: '', title: '', chars: 0, updatedAt: '' };
    }
  }

  manifest.syncedAt = new Date().toISOString();
  manifest.hashmapEtag = etag || null;
  manifest.hashmapLastModified = lastModified || null;
  manifest.pageCount = Object.keys(manifest.pages).length;
  await fs.writeFile(manifestPath, JSON.stringify(manifest, null, 2));

  return { ok: failed.length === 0, added, changed, removed, fetched, failed, notModified: false, durationMs: Date.now() - t0, deferred };
}
