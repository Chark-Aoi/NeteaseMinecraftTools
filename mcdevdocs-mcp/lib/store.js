/**
 * 本地文档库：启动时把 data/pages 读进内存建索引，搜索全在内存里做。
 * 站点没有搜索接口，所以搜索只能靠本地索引；索引随增量同步刷新。
 */

import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import { buildDoc, summarize } from './page.js';
import { blocksToText } from './render.js';

export class DocStore {
  constructor(root) {
    this.root = root;
    this.pagesDir = path.join(root, 'pages');
    this.docs = new Map(); // pagePath -> { meta, doc, haystack }
    this.loadedAt = null;
  }

  async load() {
    this.docs.clear();
    let files = [];
    try { files = await walk(this.pagesDir); } catch { files = []; }
    for (const f of files) {
      try {
        const raw = JSON.parse(await fs.readFile(f, 'utf8'));
        this.addPage(raw);
      } catch {}
    }
    this.loadedAt = new Date();
    return this.docs.size;
  }

  addPage(page) {
    const doc = buildDoc(page);
    const headingsText = (page.headings || []).map(h => h.text).join(' ');
    const haystack = [page.title, headingsText, doc.text].join('\n').toLowerCase();
    this.docs.set(page.path, {
      meta: {
        path: page.path,
        url: page.url,
        title: page.title,
        updatedAt: page.updatedAt || '',
        chars: page.stats?.chars ?? doc.text.length,
        blocks: page.blocks?.length ?? 0,
        sections: doc.sections.length,
        summary: summarize(page),
      },
      page,
      doc,
      haystack,
    });
  }

  removePage(pagePath) {
    this.docs.delete(pagePath);
  }

  get size() { return this.docs.size; }

  list() {
    return [...this.docs.values()].map(d => d.meta).sort((a, b) => a.title.localeCompare(b.title, 'zh'));
  }

  get(pagePath) {
    const hit = this.docs.get(pagePath);
    if (hit) return hit;
    // 宽松匹配：允许省略 /newdev/docs 前缀或 .html 后缀
    const norm = normalizePath(pagePath);
    for (const [k, v] of this.docs) if (normalizePath(k) === norm) return v;
    return null;
  }

  search(query, { limit = 10 } = {}) {
    const q = String(query || '').trim().toLowerCase();
    if (!q) return [];
    const tokens = q.split(/\s+/).filter(Boolean);
    const results = [];
    for (const entry of this.docs.values()) {
      const { meta, haystack } = entry;
      const title = meta.title.toLowerCase();
      let score = 0;
      if (title === q) score += 200;
      else if (title.includes(q)) score += 80;
      const idx = haystack.indexOf(q);
      if (idx >= 0) score += 40;
      let tokenHits = 0;
      for (const t of tokens) if (haystack.includes(t)) tokenHits += 1;
      if (tokens.length && tokenHits === tokens.length) score += 20;
      score += tokenHits * 3;
      if (!score) continue;
      results.push({ ...meta, score, snippet: this.snippet(entry, tokens[0] || q) });
    }
    results.sort((a, b) => b.score - a.score || a.title.localeCompare(b.title, 'zh'));
    return results.slice(0, Math.min(50, Math.max(1, limit)));
  }

  snippet(entry, needle) {
    const { doc, page } = entry;
    const n = String(needle || '').toLowerCase();
    const at = n ? doc.text.toLowerCase().indexOf(n) : -1;
    if (at >= 0) {
      const from = Math.max(0, at - 80);
      return doc.text.slice(from, at + 160).replace(/\s+/g, ' ').trim();
    }
    return summarize(page, 160);
  }
}

function normalizePath(p) {
  return String(p || '').replace(/^https?:\/\/mc\.163\.com/, '').replace(/^\/newdev\/docs/, '').replace(/\.html$/, '').replace(/^\//, '');
}

async function walk(dir) {
  const out = [];
  for (const e of await fs.readdir(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) out.push(...await walk(p));
    else if (e.name.endsWith('.json')) out.push(p);
  }
  return out;
}
