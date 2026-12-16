#!/usr/bin/env node
/** 手动命令行：node lib/cli.js <sync|status|search|list|export|help> [参数] */
import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import { fileURLToPath } from 'node:url';
import { DocStore } from './store.js';
import { syncToc, syncAll, readManifest } from './sync.js';
import { parseFrontMatter } from './learn.js';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = process.env.MSLEARN_ROOT || path.join(HERE, '..', 'data');
const LOCALE = process.env.MSLEARN_LOCALE || 'zh-cn';
const argv = process.argv.slice(2);

function parseArgs(list) {
  const flags = {};
  const rest = [];
  for (let i = 0; i < list.length; i += 1) {
    const a = list[i];
    if (a === '--full' || a === '--force') flags[a.slice(2)] = true;
    else if (a === '--locale' || a === '--concurrency' || a === '--limit' || a === '-o') {
      flags[a.replace(/^-+/, '')] = list[i + 1];
      i += 1;
    } else rest.push(a);
  }
  return { flags: flags, rest: rest, cmd: rest[0] };
}

function progressLogger() {
  let last = 0;
  return function (p) {
    const now = Date.now();
    if (p.done === p.total || now - last > 3000) {
      last = now;
      console.error('[sync] ' + p.phase + ' ' + p.done + '/' + p.total + (p.failed ? ' failed=' + p.failed : '') + (p.missing ? ' missing=' + p.missing : ''));
    }
  };
}

async function main() {
  const parsed = parseArgs(argv);
  const cmd = parsed.cmd;
  const flags = parsed.flags;
  const locale = flags.locale || LOCALE;
  const store = new DocStore(ROOT);

  if (!cmd || cmd === 'help' || cmd === '--help') {
    console.log([
      '用法: node lib/cli.js <命令> [参数]',
      '',
      '  sync [--full] [--force] [--concurrency N]  校验目录并抓取新增页；--full 对全部页面做条件校验',
      '  status                                    缓存状态',
      '  search <关键词> [--limit N]               搜索标题和正文',
      '  list [过滤词] [--limit N]                 列出页面',
      '  export <页面路径> [-o 文件]               导出页面 Markdown',
      '',
      '环境变量: MSLEARN_ROOT（默认 ../data）、MSLEARN_LOCALE（默认 zh-cn）',
    ].join('\n'));
    return;
  }
  if (cmd === 'sync') {
    const concurrency = Number(flags.concurrency) || 8;
    const onProgress = progressLogger();
    const r = flags.full
      ? await syncAll(ROOT, locale, { force: !!flags.force, concurrency: concurrency, onProgress: onProgress })
      : await syncToc(ROOT, locale, { force: !!flags.force, concurrency: concurrency, onProgress: onProgress });
    const summary = Object.assign({}, r, { added: r.added ? r.added.length : undefined });
    delete summary.added;
    if (Array.isArray(r.added)) summary.added = r.added.length;
    console.log(JSON.stringify(summary, null, 2));
    return;
  }
  if (cmd === 'status') {
    const mf = await readManifest(ROOT);
    await store.load();
    const pages = (mf && mf.pages) || {};
    const missing = Object.values(pages).filter(function (p) { return p.status === 'missing'; }).length;
    console.log(JSON.stringify({
      locale: (mf && mf.locale) || locale,
      pages: store.size,
      manifestPages: Object.keys(pages).length,
      missing: missing,
      syncedAt: (mf && mf.syncedAt) || null,
      tocEtag: (mf && mf.tocEtag) || null,
      tocLastModified: (mf && mf.tocLastModified) || null,
    }, null, 2));
    return;
  }
  if (cmd === 'search') {
    const q = parsed.rest.slice(1).join(' ').trim();
    if (!q) throw new Error('需要关键词');
    await store.load();
    const hits = store.search(q, { limit: Number(flags.limit) || 10 });
    for (const h of hits) console.log('[' + h.chars + '字/' + h.lines + '行] ' + h.title + ' — ' + h.path + '\n  ' + h.snippet.slice(0, 160));
    return;
  }
  if (cmd === 'list') {
    const filter = parsed.rest.slice(1).join(' ').trim();
    await store.load();
    const r = store.list({ filter: filter, limit: Number(flags.limit) || 200 });
    for (const p of r.pages) console.log(p.title + ' — ' + p.path);
    console.log('共 ' + r.total + ' 篇' + (r.truncated ? '（显示前 ' + r.shown + ' 篇）' : ''));
    return;
  }
  if (cmd === 'export') {
    const target = parsed.rest[1];
    if (!target) throw new Error('需要页面路径');
    await store.load();
    const entry = store.get(target);
    if (!entry) throw new Error('找不到页面：' + target);
    const fm = entry.rec.frontMatter || {};
    const head = ['---'];
    for (const k of ['title', 'description', 'canonicalUrl', 'updated_at', 'platformId']) {
      if (fm[k] != null && fm[k] !== '') head.push(k + ': ' + fm[k]);
    }
    head.push('---', '', '# ' + entry.meta.title, '');
    const out = flags.o || (entry.href.replace(/\//g, '_') + '.md');
    await fs.writeFile(out, head.join('\n') + entry.doc.text);
    console.log('已导出 ' + entry.meta.title + ' → ' + path.resolve(out));
    return;
  }
  throw new Error('未知命令：' + cmd);
}

main().catch(function (e) { console.error('错误：' + (e && e.message ? e.message : e)); process.exit(1); });
