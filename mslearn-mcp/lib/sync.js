/** 同步：目录清单（toc.json）+ 页面 Markdown，全程 ETag 条件请求。 */
import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import { fetchToc, fetchPage, normalizeHref, LOCALES } from './learn.js';
import { buildDoc } from './doc.js';

/** 单次同步的硬上限：避免一次调用顺带请求整站。 */
const MAX_PAGES_PER_SYNC = 100;

export function dataFile(root, href) {
  const h = normalizeHref(href);
  const parts = (h || 'index').split('/').map(function (s) { return encodeURIComponent(s); });
  return path.join(root, 'pages', ...parts) + '.json';
}

export async function readManifest(root) {
  try {
    const raw = await fs.readFile(path.join(root, 'manifest.json'), 'utf8');
    return JSON.parse(raw);
  } catch (e) { return null; }
}

export async function writeManifest(root, mf) {
  await fs.mkdir(root, { recursive: true });
  const target = path.join(root, 'manifest.json');
  const tmp = target + '.tmp-' + process.pid + '-' + Math.random().toString(36).slice(2);
  const data = JSON.stringify(mf);
  await fs.writeFile(tmp, data);
  try { await fs.rename(tmp, target); }
  catch (e) { await fs.writeFile(target, data); await fs.rm(tmp, { force: true }).catch(function () {}); }
}

export async function writePage(root, page) {
  const file = dataFile(root, page.href);
  await fs.mkdir(path.dirname(file), { recursive: true });
  const tmp = file + '.tmp-' + process.pid + '-' + Math.random().toString(36).slice(2);
  const data = JSON.stringify(page);
  await fs.writeFile(tmp, data);
  try { await fs.rename(tmp, file); }
  catch (e) { await fs.writeFile(file, data); await fs.rm(tmp, { force: true }).catch(function () {}); }
}

function entryFromPage(page, prev) {
  const doc = buildDoc(page.markdown);
  const fm = page.frontMatter || {};
  return {
    href: page.href,
    path: page.href,
    url: page.url || (prev && prev.url) || '',
    title: page.title || (prev && prev.title) || page.href,
    description: page.description || (prev && prev.description) || '',
    updatedAt: page.updatedAt || (prev && prev.updatedAt) || '',
    canonicalUrl: fm.canonicalUrl || (prev && prev.canonicalUrl) || '',
    etag: page.etag || null,
    lastModified: page.lastModified || null,
    checkedAt: Date.now(),
    chars: page.markdown.length,
    lines: doc.lines.length,
    sections: doc.sections.length,
    status: 'ok',
  };
}

export async function runPool(items, concurrency, fn) {
  let index = 0;
  const n = Math.max(1, Math.min(Number(concurrency) || 2, 2));
  const workers = [];
  for (let w = 0; w < n; w += 1) {
    workers.push((async function () {
      while (true) {
        const i = index;
        index += 1;
        if (i >= items.length) return;
        await fn(items[i], i);
      }
    })());
  }
  await Promise.all(workers);
}

/**
 * 校验目录并抓取新增页面。目录未变（304）时只更新 syncedAt。
 * 返回 {ok, notModified, added, removed, fetched, failed, missing, durationMs, pages}。
 */
export async function syncToc(root, locale, opts) {
  opts = opts || {};
  const force = !!opts.force;
  const concurrency = opts.concurrency || 8;
  const onProgress = opts.onProgress || null;
  const startedAt = Date.now();
  if (!LOCALES.includes(locale)) throw new Error('不支持的语言：' + locale + '（可用：' + LOCALES.join('、') + '）');
  await fs.mkdir(root, { recursive: true });
  let mf = await readManifest(root);
  if (!mf) mf = { locale: locale, tocEtag: null, tocLastModified: null, syncedAt: null, pages: {} };
  if (!mf.pages) mf.pages = {};
  if (mf.locale && mf.locale !== locale) {
    return { ok: false, error: '数据目录已属于语言 ' + mf.locale + '，当前请求为 ' + locale + '；请换 MSLEARN_ROOT 或先清空该目录', added: [], removed: [], fetched: 0, failed: [], missing: [], durationMs: Date.now() - startedAt };
  }
  mf.locale = locale;
  let toc;
  try {
    toc = await fetchToc(locale, { etag: mf.tocEtag, lastModified: mf.tocLastModified, force: force });
  } catch (err) {
    return { ok: false, error: '获取目录失败：' + (err && err.message ? err.message : String(err)), added: [], removed: [], fetched: 0, failed: [], missing: [], durationMs: Date.now() - startedAt };
  }
  if (toc.notModified) {
    mf.syncedAt = new Date().toISOString();
    await writeManifest(root, mf);
    return { ok: true, notModified: true, added: [], removed: [], fetched: 0, failed: [], missing: [], durationMs: Date.now() - startedAt, pages: Object.keys(mf.pages).length };
  }
  const entries = toc.entries || [];
  const remote = new Map();
  for (const e of entries) remote.set(e.href, e);
  const removed = [];
  for (const href of Object.keys(mf.pages)) {
    if (!remote.has(href)) {
      removed.push(href);
      delete mf.pages[href];
      await fs.rm(dataFile(root, href), { force: true }).catch(function () {});
    }
  }
  const queue = [];
  for (const e of entries) if (!mf.pages[e.href]) queue.push(e);
  const batch = queue.slice(0, MAX_PAGES_PER_SYNC);
  const added = batch.map(function (e) { return e.href; });
  const total = batch.length;
  const deferred = queue.length - batch.length;
  let done = 0;
  const failed = [];
  const missing = [];
  await runPool(batch, concurrency, async function (e) {
    try {
      const r = await fetchPage(locale, e.href);
      if (r.status === 200) {
        await writePage(root, r.page);
        mf.pages[e.href] = entryFromPage(r.page, { title: e.title });
        if (!mf.pages[e.href].title) mf.pages[e.href].title = e.title;
      } else if (r.status === 404) {
        mf.pages[e.href] = {
          href: e.href, path: e.href, url: '', title: e.title, description: '', updatedAt: '',
          canonicalUrl: '', etag: null, lastModified: null, checkedAt: Date.now(),
          chars: 0, lines: 0, sections: 0, status: 'missing',
        };
        missing.push(e.href);
      } else {
        failed.push({ href: e.href, error: 'HTTP ' + r.status });
      }
    } catch (err) {
      failed.push({ href: e.href, error: err && err.message ? err.message : String(err) });
    }
    done += 1;
    if (onProgress) onProgress({ phase: 'toc', done: done, total: total, href: e.href, fetched: done - failed.length - missing.length, failed: failed.length, missing: missing.length });
  });
  mf.tocEtag = toc.etag || null;
  mf.tocLastModified = toc.lastModified || null;
  mf.syncedAt = new Date().toISOString();
  await writeManifest(root, mf);
  return {
    ok: true, notModified: false, added: added, removed: removed, fetched: added.length - failed.length - missing.length,
    failed: failed, missing: missing, deferred: deferred, durationMs: Date.now() - startedAt, pages: Object.keys(mf.pages).length,
  };
}

/**
 * 全量校验：先校验目录，再对所有页面做条件请求（ETag 未变就是 304，不重下正文）。
 * force=true 时忽略 ETag 强制重抓。
 */
export async function syncAll(root, locale, opts) {
  opts = opts || {};
  const force = !!opts.force;
  const concurrency = opts.concurrency || 8;
  const onProgress = opts.onProgress || null;
  const startedAt = Date.now();
  const tocRes = await syncToc(root, locale, { force: false, concurrency: concurrency, onProgress: onProgress });
  if (!tocRes.ok) return tocRes;
  const mf = await readManifest(root);
  if (!mf || !mf.pages) return { ok: false, error: '没有本地清单' };
  const hrefs = Object.keys(mf.pages).filter(function (h) { return mf.pages[h].status === 'ok' || mf.pages[h].status === 'missing'; });
  const batch = hrefs.slice(0, MAX_PAGES_PER_SYNC);
  const deferredPages = hrefs.length - batch.length;
  let done = 0;
  let updated = 0;
  let notModified = 0;
  let saveCounter = 0;
  const missing = [];
  const failed = [];
  await runPool(batch, concurrency, async function (href) {
    const prev = mf.pages[href];
    try {
      const r = await fetchPage(locale, href, { etag: force ? null : prev.etag, lastModified: force ? null : prev.lastModified, force: force });
      if (r.status === 304) {
        prev.checkedAt = Date.now();
        notModified += 1;
      } else if (r.status === 200) {
        await writePage(root, r.page);
        mf.pages[href] = entryFromPage(r.page, prev);
        updated += 1;
      } else if (r.status === 404) {
        prev.status = 'missing';
        prev.checkedAt = Date.now();
        await fs.rm(dataFile(root, href), { force: true }).catch(function () {});
        missing.push(href);
      } else {
        failed.push({ href: href, error: 'HTTP ' + r.status });
      }
    } catch (err) {
      failed.push({ href: href, error: err && err.message ? err.message : String(err) });
    }
    done += 1;
    saveCounter += 1;
    if (saveCounter >= 50) {
      saveCounter = 0;
      mf.syncedAt = new Date().toISOString();
      await writeManifest(root, mf).catch(function () {});
    }
    if (onProgress) onProgress({ phase: 'pages', done: done, total: batch.length, href: href, updated: updated, notModified: notModified, failed: failed.length, missing: missing.length });
  });
  mf.syncedAt = new Date().toISOString();
  await writeManifest(root, mf);
  return {
    ok: true, full: true, notModified: tocRes.notModified, added: tocRes.added, removed: tocRes.removed,
    fetched: tocRes.fetched, updated: updated, unchanged: notModified, missing: missing, failed: failed,
    durationMs: Date.now() - startedAt, pages: hrefs.length, deferred: (tocRes.deferred || 0) + deferredPages,
  };
}

/** 按需校验单个页面：ETag 未变（304）只更新 checkedAt，变了重写本地页面文件。 */
export async function refreshPage(root, locale, href, opts) {
  opts = opts || {};
  const force = !!opts.force;
  const h = normalizeHref(href);
  const mf = await readManifest(root);
  if (!mf || !mf.pages) throw new Error('本地没有缓存清单，请先运行同步');
  const prev = mf.pages[h];
  if (prev && prev.status === 'missing' && !force) return { status: 'missing', changed: false };
  const r = await fetchPage(locale, h, { etag: force ? null : (prev && prev.etag), lastModified: force ? null : (prev && prev.lastModified), force: force });
  if (r.status === 304) {
    if (prev) { prev.checkedAt = Date.now(); await writeManifest(root, mf); }
    return { status: 'notModified', changed: false };
  }
  if (r.status === 200) {
    await writePage(root, r.page);
    mf.pages[h] = entryFromPage(r.page, prev);
    await writeManifest(root, mf);
    return { status: 'updated', changed: true, entry: mf.pages[h] };
  }
  if (r.status === 404) {
    if (prev) { prev.status = 'missing'; prev.checkedAt = Date.now(); await writeManifest(root, mf); }
    await fs.rm(dataFile(root, h), { force: true }).catch(function () {});
    return { status: 'missing', changed: true };
  }
  throw new Error('HTTP ' + r.status);
}
