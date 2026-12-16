/** 本地文档索引：标题/正文检索、宽松路径匹配、章节数据。 */
import * as fs from 'node:fs/promises';
import { buildDoc, summarize } from './doc.js';
import { normalizeHref } from './learn.js';
import { readManifest, dataFile } from './sync.js';

function makeEntry(href, meta, rec) {
  const doc = buildDoc(rec.markdown);
  const fm = rec.frontMatter || {};
  const title = meta.title || rec.title || fm.title || href;
  const description = meta.description || rec.description || fm.description || '';
  const summary = summarize(fm, doc.lines, description);
  const headings = doc.headings.map(function (h) { return h.title; }).join('\n');
  const haystack = [title, description, headings, doc.text].join('\n').toLowerCase();
  return {
    href: href,
    meta: {
      path: href,
      url: meta.url || rec.url || '',
      title: title,
      description: description,
      summary: summary,
      updatedAt: meta.updatedAt || rec.updatedAt || fm.updated_at || '',
      canonicalUrl: meta.canonicalUrl || fm.canonicalUrl || '',
      chars: rec.markdown.length,
      lines: doc.lines.length,
      sections: doc.sections.length,
      checkedAt: meta.checkedAt || 0,
      etag: meta.etag || rec.etag || null,
      lastModified: meta.lastModified || rec.lastModified || null,
    },
    doc: doc,
    rec: rec,
    haystack: haystack,
  };
}

export class DocStore {
  constructor(root) {
    this.root = root;
    this.pages = new Map();
    this.byLower = new Map();
    this.manifest = null;
    this.locale = 'zh-cn';
  }

  get size() { return this.pages.size; }

  async load() {
    const mf = await readManifest(this.root);
    this.manifest = mf || { pages: {} };
    this.locale = (mf && mf.locale) || 'zh-cn';
    const pages = new Map();
    const byLower = new Map();
    const all = Object.entries((mf && mf.pages) || {});
    const ok = all.filter(function (kv) { return kv[1] && kv[1].status === 'ok'; });
    const BATCH = 32;
    for (let i = 0; i < ok.length; i += BATCH) {
      const chunk = ok.slice(i, i + BATCH);
      await Promise.all(chunk.map(async (kv) => {
        const href = kv[0];
        const meta = kv[1];
        try {
          const rec = JSON.parse(await fs.readFile(dataFile(this.root, href), 'utf8'));
          pages.set(href, makeEntry(href, meta, rec));
          byLower.set(href.toLowerCase(), href);
        } catch (e) { /* 缺文件或坏文件就跳过 */ }
      }));
    }
    this.pages = pages;
    this.byLower = byLower;
    return pages.size;
  }

  /** 宽松查找：完整 URL、带 locale、带 .html、大小写不同的写法都能认。 */
  get(input) {
    const raw = String(input == null ? '' : input).trim();
    if (!raw) return null;
    if (this.pages.has(raw)) return this.pages.get(raw);
    let norm = normalizeHref(raw);
    if (!norm) return null;
    norm = norm.replace(/^[a-z]{2}-[a-z]{2}\/minecraft\/creator\//i, '').replace(/^minecraft\/creator\//i, '').replace(/\.html?$/i, '').replace(/^\/+|\/+$/g, '').toLowerCase();
    if (this.pages.has(norm)) return this.pages.get(norm);
    const orig = this.byLower.get(norm);
    return orig ? (this.pages.get(orig) || null) : null;
  }

  search(query, opts) {
    opts = opts || {};
    const qRaw = String(query == null ? '' : query).trim();
    if (!qRaw) return [];
    const limit = Math.max(1, Math.min(Number(opts.limit) || 10, 50));
    const q = qRaw.toLowerCase();
    const tokens = q.split(/\s+/).filter(Boolean);
    const hits = [];
    for (const e of this.pages.values()) {
      let score = 0;
      const title = e.meta.title.toLowerCase();
      const p = e.href.toLowerCase();
      if (title === q) score += 300;
      if (title.includes(q)) score += 120;
      if (p.includes(q)) score += 40;
      const h = e.haystack;
      if (h.includes(q)) score += 50;
      let all = true;
      let per = 0;
      for (const t of tokens) {
        if (h.includes(t)) per += 5;
        else all = false;
      }
      if (all) score += 30;
      score += per;
      if (score <= 0) continue;
      const lowerText = e.doc.text.toLowerCase();
      let idx = lowerText.indexOf(q);
      if (idx < 0) idx = lowerText.indexOf(tokens[0] || q);
      let snippet = '';
      let line = null;
      if (idx >= 0) {
        line = lowerText.slice(0, idx).split('\n').length;
        const a = Math.max(0, idx - 100);
        const b = Math.min(e.doc.text.length, idx + q.length + 160);
        snippet = (a > 0 ? '…' : '') + e.doc.text.slice(a, b).replace(/\s+/g, ' ').trim() + (b < e.doc.text.length ? '…' : '');
      } else {
        snippet = e.meta.summary;
      }
      hits.push({
        title: e.meta.title, path: e.href, url: e.meta.url, updatedAt: e.meta.updatedAt,
        chars: e.meta.chars, lines: e.meta.lines, sections: e.meta.sections,
        snippet: snippet, line: line, score: score,
      });
    }
    hits.sort(function (a, b) { return b.score - a.score || a.path.localeCompare(b.path); });
    return hits.slice(0, limit);
  }

  list(opts) {
    opts = opts || {};
    const filter = String(opts.filter == null ? '' : opts.filter).trim().toLowerCase();
    const prefix = String(opts.prefix == null ? '' : opts.prefix).trim().toLowerCase().replace(/^\/+/, '');
    const limit = Math.max(1, Math.min(Number(opts.limit) || 200, 1000));
    const items = [];
    for (const e of this.pages.values()) {
      const pathLower = e.href.toLowerCase();
      if (prefix && !pathLower.startsWith(prefix)) continue;
      if (filter && !e.meta.title.toLowerCase().includes(filter) && !pathLower.includes(filter)) continue;
      items.push({
        title: e.meta.title, path: e.href, chars: e.meta.chars, lines: e.meta.lines,
        sections: e.meta.sections, updatedAt: e.meta.updatedAt,
      });
    }
    items.sort(function (a, b) { return a.path.localeCompare(b.path); });
    const total = items.length;
    return { total: total, shown: Math.min(total, limit), truncated: total > limit, pages: items.slice(0, limit) };
  }

  async reloadEntry(href) {
    const mf = await readManifest(this.root);
    if (!mf || !mf.pages) return false;
    this.manifest = mf;
    const meta = mf.pages[href];
    if (!meta || meta.status !== 'ok') {
      this.pages.delete(href);
      this.byLower.delete(String(href).toLowerCase());
      return false;
    }
    try {
      const rec = JSON.parse(await fs.readFile(dataFile(this.root, href), 'utf8'));
      this.pages.set(href, makeEntry(href, meta, rec));
      this.byLower.set(href.toLowerCase(), href);
      return true;
    } catch (e) {
      this.pages.delete(href);
      this.byLower.delete(href.toLowerCase());
      return false;
    }
  }
}
