#!/usr/bin/env node
/** 手动命令行：node lib/cli.js <sync|status|search|list> [参数] */
import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import { fileURLToPath } from 'node:url';
import { DocStore } from './store.js';
import { syncOnce } from './sync.js';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = process.env.MCDEVDOCS_ROOT || path.join(HERE, '..', 'data');
const [cmd, ...rest] = process.argv.slice(2);

const store = new DocStore(ROOT);

async function main() {
  if (!cmd || cmd === 'help' || cmd === '--help') {
    console.log(['用法: node lib/cli.js <命令>', '', '  sync [--force]   向官方站校验更新', '  status           缓存状态', '  search <关键词>  搜索指南', '  list [过滤词]    列出全部页面'].join('\n'));
    return;
  }
  if (cmd === 'sync') {
    const r = await syncOnce(ROOT, { force: rest.includes('--force') });
    console.log(JSON.stringify(r, null, 2));
    return;
  }
  if (cmd === 'status') {
    let mf = {};
    try { mf = JSON.parse(await fs.readFile(path.join(ROOT, 'manifest.json'), 'utf8')); } catch {}
    await store.load();
    console.log(JSON.stringify({ pages: store.size, syncedAt: mf.syncedAt || null, etag: mf.hashmapEtag || null }, null, 2));
    return;
  }
  if (cmd === 'search') {
    const q = rest.join(' ').trim();
    if (!q) throw new Error('需要关键词');
    await store.load();
    for (const h of store.search(q, { limit: 10 })) console.log('[' + h.chars + '字/' + h.sections + '节] ' + h.title + ' — ' + h.path + '\n  ' + h.snippet.slice(0, 120));
    return;
  }
  if (cmd === 'list') {
    const f = rest.join(' ').trim().toLowerCase();
    await store.load();
    const items = store.list().filter(i => !f || i.title.toLowerCase().includes(f) || i.path.includes(f));
    for (const i of items) console.log(i.title + ' — ' + i.path);
    console.log('共 ' + items.length + ' 篇');
    return;
  }
  throw new Error('未知命令：' + cmd);
}

main().catch(e => { console.error('错误：' + (e?.message ?? e)); process.exit(1); });
