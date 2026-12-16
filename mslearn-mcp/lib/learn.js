/**
 * Microsoft Learn Minecraft Creator 文档接口封装。
 *
 * - 目录：<locale>/minecraft/creator/toc.json（权威页面清单）
 * - 页面：<locale>/minecraft/creator/<href>?accept=text/markdown（返回 YAML front matter + Markdown）
 * - 增量：目录和页面都带 ETag / Last-Modified，可用 If-None-Match / If-Modified-Since 得到 304
 * - zh-cn 路径对未翻译页面会自动回退英文正文（canonicalUrl 指向 en-us）
 */

/** 开源版未内置上游地址。请阅读 README 的“本地镜像与数据源”一节，在下方 ORIGIN 填入自己确认允许的数据源地址。 */
export const ORIGIN = '';
export const CREATOR = 'minecraft/creator';
export const LOCALES = ['zh-cn', 'en-us'];
/** 目录清单一律用 en-us（zh-cn 的 toc 已陈旧）；页面正文仍按请求的 locale 抓取。 */
export const TOC_LOCALE = 'en-us';
export const USER_AGENT = 'mslearn-mcp/0.1 (local documentation mirror; user-configured endpoint)';

const MIN_REQUEST_GAP_MS = 1000;
const MAX_REQUESTS_PER_PROCESS = 200;
let requestCount = 0;
let lastRequestAt = 0;
let requestChain = Promise.resolve();

function waitForRequestSlot() {
  const run = async function () {
    const wait = MIN_REQUEST_GAP_MS - (Date.now() - lastRequestAt);
    if (wait > 0) await new Promise(function (r) { setTimeout(r, wait); });
    lastRequestAt = Date.now();
  };
  requestChain = requestChain.then(run, run);
  return requestChain;
}

function retryDelayFor(res, attempt, baseMs) {
  const raw = res.headers.get('retry-after');
  if (raw) {
    const secs = Number(raw);
    const until = Date.parse(raw);
    if (Number.isFinite(secs) && secs > 0) return Math.min(secs * 1000, 60000);
    if (Number.isFinite(until) && until > Date.now()) return Math.min(until - Date.now(), 60000);
  }
  return baseMs * attempt;
}

/** 把各种写法的页面地址归一成 toc 里的 href（例如 documents/gettingstarted）。外链返回空串。 */
export function normalizeHref(input) {
  let s = String(input == null ? '' : input).trim();
  if (!s) return '';
  s = s.split('#')[0].split('?')[0];
  if (/^https?:\/\//i.test(s)) {
    let u;
    try { u = new URL(s); } catch (e) { return ''; }
    const p = u.pathname;
    const at = p.toLowerCase().indexOf('/minecraft/creator');
    if (at < 0) return '';
    s = p.slice(at + '/minecraft/creator'.length);
  }
  try { s = decodeURIComponent(s); } catch (e) { /* keep raw */ }
  s = s.replace(/^\/+|\/+$/g, '').replace(/\/{2,}/g, '/');
  if (s === '.' || s === './') return '';
  const loc = s.match(/^[A-Za-z]{2}-[A-Za-z]{2}\/minecraft\/creator(?:\/|$)/);
  if (loc) s = s.slice(loc[0].length);
  s = s.replace(/^minecraft\/creator(?:\/|$)/i, '');
  if (s.toLowerCase().endsWith('.md')) s = s.slice(0, -3);
  s = s.replace(/\/+$/, '');
  return s;
}

export function tocUrl(locale) {
  return ORIGIN + '/' + locale + '/' + CREATOR + '/toc.json';
}

export function pageUrl(locale, href) {
  const h = normalizeHref(href);
  return ORIGIN + '/' + locale + '/' + CREATOR + '/' + h + '?accept=text/markdown';
}

export function stripLearnTitle(title) {
  return String(title == null ? '' : title).replace(/\s*\|\s*Microsoft Learn\s*$/i, '').trim();
}

/** 解析页首 YAML front matter（Learn 只用到简单标量和列表）。 */
export function parseFrontMatter(text) {
  const t = String(text == null ? '' : text).replace(/^\uFEFF/, '');
  const lines = t.split(/\r?\n/);
  if (lines.length === 0 || lines[0].trim() !== '---') return { frontMatter: {}, body: t };
  let end = -1;
  for (let i = 1; i < lines.length; i += 1) {
    if (lines[i].trim() === '---') { end = i; break; }
  }
  if (end < 0) return { frontMatter: {}, body: t };
  const fm = {};
  let listKey = null;
  const unquote = function (v) {
    const s = String(v).trim();
    if ((s.startsWith('"') && s.endsWith('"')) || (s.startsWith("'") && s.endsWith("'"))) {
      if (s.startsWith('"')) { try { return JSON.parse(s); } catch (e) { /* fallthrough */ } }
      return s.slice(1, -1);
    }
    return s;
  };
  for (let i = 1; i < end; i += 1) {
    const line = lines[i];
    if (!line.trim()) continue;
    const li = line.match(/^\s*-\s+(.*)$/);
    if (li && Array.isArray(fm[listKey])) { fm[listKey].push(unquote(li[1])); continue; }
    const kv = line.match(/^([A-Za-z0-9_.-]+):\s*(.*)$/);
    if (!kv) continue;
    const key = kv[1];
    const val = kv[2];
    if (val === '') { fm[key] = []; listKey = key; }
    else { fm[key] = unquote(val); listKey = null; }
  }
  return { frontMatter: fm, body: lines.slice(end + 1).join('\n') };
}

/** toc.json -> [{href,title,trail,monikers}]，跳过外链和根节点，按 href 去重。 */
export function parseToc(json) {
  const entries = [];
  const seen = new Set();
  const walk = function (nodes, trail) {
    for (const n of nodes || []) {
      const title = String(n.toc_title == null ? (n.name == null ? '' : n.name) : n.toc_title).replace(/\s+/g, ' ').trim();
      const t = title ? trail.concat([title]) : trail;
      if (n.href) {
        const raw = String(n.href);
        const external = /^https?:\/\//i.test(raw) && !/learn\.microsoft\.com\/[^/]+\/minecraft\/creator/i.test(raw);
        if (!external) {
          const href = normalizeHref(raw);
          if (href && !seen.has(href)) {
            seen.add(href);
            entries.push({ href: href, title: title || href, trail: t, monikers: Array.isArray(n.monikers) ? n.monikers : [] });
          }
        }
      }
      walk(n.children, t);
    }
  };
  walk(json && json.items ? json.items : [], []);
  return entries;
}

export async function request(url, options) {
  if (!ORIGIN) throw new Error('数据源地址未配置：请阅读 README 的“本地镜像与数据源”一节，在 mslearn-mcp/lib/learn.js 的 ORIGIN 填入自己确认允许的数据源地址。');
  const opts = options || {};
  const tries = opts.tries || 2;
  const timeoutMs = opts.timeoutMs || 30000;
  const retryDelayMs = opts.retryDelayMs == null ? 800 : opts.retryDelayMs;
  const headers = Object.assign({ 'user-agent': USER_AGENT }, opts.headers || {});
  let lastErr = null;
  for (let attempt = 1; attempt <= tries; attempt += 1) {
    if (requestCount >= MAX_REQUESTS_PER_PROCESS) {
      throw new Error('本次进程已达 HTTP 请求上限（' + MAX_REQUESTS_PER_PROCESS + ' 次）：请停止并检查使用是否符合目标站点规则与许可。');
    }
    requestCount += 1;
    await waitForRequestSlot();
    try {
      const res = await fetch(url, { headers: headers, redirect: 'follow', signal: AbortSignal.timeout(timeoutMs) });
      const status = res.status;
      const retryable = status === 408 || status === 425 || status === 429 || status >= 500;
      if (!retryable) {
        const text = await res.text();
        return { status: status, ok: status >= 200 && status < 300, text: text, etag: res.headers.get('etag'), lastModified: res.headers.get('last-modified'), finalUrl: res.url };
      }
      lastErr = new Error('HTTP ' + status);
      const waitMs = retryDelayFor(res, attempt, retryDelayMs);
      await res.text().catch(function () {});
      if (attempt < tries) await new Promise(function (r) { setTimeout(r, waitMs); });
    } catch (err) {
      lastErr = err;
      if (attempt < tries) await new Promise(function (r) { setTimeout(r, retryDelayMs * attempt); });
    }
  }
  throw lastErr || new Error('请求失败');
}

export async function fetchToc(locale, options) {
  const opts = options || {};
  const headers = { accept: 'application/json' };
  if (!opts.force && opts.etag) headers['if-none-match'] = opts.etag;
  if (!opts.force && opts.lastModified) headers['if-modified-since'] = opts.lastModified;
  const res = await request(tocUrl(TOC_LOCALE), { headers: headers, timeoutMs: opts.timeoutMs || 45000 });
  if (res.status === 304) return { notModified: true, etag: res.etag || opts.etag || null, lastModified: res.lastModified || opts.lastModified || null };
  if (res.status !== 200) throw new Error('获取目录失败：HTTP ' + res.status);
  let json;
  try { json = JSON.parse(res.text); } catch (e) { throw new Error('目录不是合法 JSON'); }
  return { notModified: false, entries: parseToc(json), etag: res.etag, lastModified: res.lastModified };
}

export async function fetchPage(locale, href, options) {
  const opts = options || {};
  const h = normalizeHref(href);
  const url = pageUrl(locale, h);
  const headers = { accept: 'text/markdown' };
  if (!opts.force && opts.etag) headers['if-none-match'] = opts.etag;
  if (!opts.force && opts.lastModified) headers['if-modified-since'] = opts.lastModified;
  const res = await request(url, { headers: headers, timeoutMs: opts.timeoutMs || 30000 });
  if (res.status === 304) return { status: 304, etag: res.etag || opts.etag || null, lastModified: res.lastModified || opts.lastModified || null };
  if (res.status === 404) return { status: 404 };
  if (res.status !== 200) throw new Error('HTTP ' + res.status);
  const text = res.text;
  if (/^\s*<!doctype html/i.test(text) || /^\s*<html/i.test(text)) throw new Error('返回的是 HTML 而不是 Markdown');
  const parsed = parseFrontMatter(text);
  const fm = parsed.frontMatter;
  let title = stripLearnTitle(fm.title || '');
  if (!title) {
    const m = parsed.body.match(/^#\s+(.+)$/m);
    title = m ? m[1].trim() : h;
  }
  const page = {
    href: h,
    locale: locale,
    url: url.replace(/\?accept=text\/markdown$/, ''),
    fetchedAt: new Date().toISOString(),
    etag: res.etag || null,
    lastModified: res.lastModified || null,
    frontMatter: fm,
    markdown: parsed.body,
    title: title,
    description: String(fm.description == null ? '' : fm.description).trim(),
    updatedAt: String(fm.updated_at == null ? '' : fm.updated_at).trim(),
  };
  return { status: 200, page: page };
}
