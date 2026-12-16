/**
 * 页面抓取与文本解析（MCP server 与 CLI 共用）。
 */
import { apiGet } from './api.js';
import { htmlToText, extractInfobox } from './text.js';

const DEFAULT_API = process.env.MCWIKI_API || '';
const DEFAULT_TIMEOUT = Number(process.env.MCWIKI_TIMEOUT_MS || 20000);

export function splitLines(text) {
  return text.split('\n');
}

/** 从文本里抽章节标题（## 开头）及其行号范围。 */
export function sectionRanges(lines) {
  const heads = [];
  for (let i = 0; i < lines.length; i += 1) {
    const m = /^(#{2,4})\s+(.+)$/.exec(lines[i]);
    if (m) heads.push({ line: i + 1, level: m[1].length, title: m[2].trim() });
  }
  const out = [];
  for (let k = 0; k < heads.length; k += 1) {
    const h = heads[k];
    let end = lines.length;
    for (let j = k + 1; j < heads.length; j += 1) {
      if (heads[j].level <= h.level) { end = heads[j].line - 1; break; }
    }
    out.push({ index: k + 1, title: h.title, level: h.level, from: h.line, to: end });
  }
  return out;
}

/** 摘要：取第一段非标题、非表格、非 Infobox 的正文，限制 max 字。 */
export function summarize(lines, max = 300) {
  let summary = '';
  for (const l of lines) {
    const s = l.trim();
    if (!s || s.startsWith('#') || s.startsWith('|') || s.startsWith('[') || s.startsWith('- ')) continue;
    summary += s + ' ';
    if (summary.length >= max) break;
  }
  return summary.trim().slice(0, max);
}

/**
 * 抓取条目并解析为结构化文本。
 * 返回 { pageid, title, html, text, lines, sections, infoboxes }。
 */
export async function loadPage({ title, pageid } = {}, { api = DEFAULT_API, timeoutMs = DEFAULT_TIMEOUT } = {}) {
  title = title ? String(title).trim().replace(/_/g, ' ') : undefined;
  pageid = pageid !== undefined && pageid !== null && pageid !== '' ? Number(pageid) : undefined;
  if (!title && pageid === undefined) throw new Error('title 或 pageid 必须给一个');

  const data = await apiGet({
    action: 'parse',
    ...(title ? { page: title } : { pageid }),
    prop: 'text', parsoid: 1, redirects: 1, disablelimitreport: 1,
  }, { api, timeoutMs });
  const parse = data?.parse;
  if (!parse) throw new Error('页面不存在：' + (title ?? pageid));

  const html = parse.text || '';
  const text = htmlToText(html);
  const lines = splitLines(text);
  const sections = sectionRanges(lines);
  const infoboxes = extractInfobox(html).map((b) => ({
    title: b.title,
    blocks: b.blocks.map((x) => ({ title: x.title, rows: x.rows })),
  }));
  return { pageid: parse.pageid, title: parse.title, html, text, lines, sections, infoboxes };
}
