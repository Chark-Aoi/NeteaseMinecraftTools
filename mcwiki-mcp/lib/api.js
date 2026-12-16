/**
 * MediaWiki API 客户端：全局串行 + 1s 间隔 + 超时 + 内存缓存。
 * 开源版不内置上游地址；使用者需按 README 自行填写 MCWIKI_API。
 * 只做只读查询，不抓整站。
 */

const USER_AGENT = 'mcwiki-mcp/0.3 (local documentation mirror; user-configured endpoint)';
const MIN_GAP_MS = 1000;
const CACHE_TTL_MS = 10 * 60 * 1000;
const CACHE_MAX = 300;
const MAX_REQUESTS_PER_PROCESS = 200;

const cache = new Map();
let chain = Promise.resolve();
let lastAt = 0;
let requestCount = 0;

function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

/** 全局串行 + 间隔，避免把站点打疼。 */
function throttle() {
  const run = async () => {
    const wait = MIN_GAP_MS - (Date.now() - lastAt);
    if (wait > 0) await sleep(wait);
    lastAt = Date.now();
  };
  chain = chain.then(run, run);
  return chain;
}

function assertEnabled() {
  if (process.env.MCWIKI_ENABLED !== '1') {
    throw new Error('mcwiki 后端默认禁用：请先确认目标站点条款、robots.txt 与内容许可，按 README 设置 MCWIKI_ENABLED=1 并填写 MCWIKI_API。');
  }
}

/** 通用 GET：带缓存、串行、超时。返回 JSON 或文本。 */
async function request(url, { timeoutMs = 20000, as = 'json' } = {}) {
  assertEnabled();
  const key = url.toString() + '|' + as;
  const hit = cache.get(key);
  if (hit && hit.expires > Date.now()) return hit.value;

  if (requestCount >= MAX_REQUESTS_PER_PROCESS) {
    throw new Error('本次进程已达 HTTP 请求上限（' + MAX_REQUESTS_PER_PROCESS + ' 次）：请停止并检查使用是否符合目标站点规则与许可。');
  }
  requestCount += 1;
  await throttle();

  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  let value;
  try {
    const res = await fetch(url, {
      headers: { 'user-agent': USER_AGENT, accept: as === 'json' ? 'application/json' : 'text/html' },
      signal: ctrl.signal,
    });
    const text = await res.text();
    if (!res.ok) {
      const retryAfter = res.headers.get('retry-after');
      throw new Error('HTTP ' + res.status + (retryAfter ? '（Retry-After: ' + retryAfter + '）' : '') + ' ' + text.slice(0, 200));
    }
    value = as === 'json' ? JSON.parse(text) : text;
  } catch (error) {
    if (error?.name === 'AbortError') throw new Error('请求超时（' + timeoutMs + 'ms）');
    throw error;
  } finally {
    clearTimeout(timer);
  }

  if (as === 'json' && value && value.error) {
    throw new Error('API 错误 ' + value.error.code + '：' + (value.error.info ?? ''));
  }

  if (cache.size >= CACHE_MAX) {
    const oldest = cache.keys().next().value;
    cache.delete(oldest);
  }
  cache.set(key, { value, expires: Date.now() + CACHE_TTL_MS });
  return value;
}

export async function apiGet(params, { api = process.env.MCWIKI_API || '', timeoutMs = 20000 } = {}) {
  assertEnabled();
  if (!api) throw new Error('数据源地址未配置：请阅读 README 的“本地镜像与数据源”一节，设置 MCWIKI_API（或在 mcwiki-mcp/lib/server.js / page.js 填写）。');
  const url = new URL(api);
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null) continue;
    url.searchParams.set(k, String(v));
  }
  url.searchParams.set('format', 'json');
  url.searchParams.set('formatversion', '2');
  return request(url, { timeoutMs, as: 'json' });
}

export function clearCache() {
  cache.clear();
}
