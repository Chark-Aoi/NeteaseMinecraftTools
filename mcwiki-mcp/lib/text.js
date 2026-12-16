/**
 * Parsoid HTML → Agent 可读的结构化文本（cheerio DOM 解析）。
 *
 * 输入：MediaWiki 的 Parsoid HTML（action=parse&parsoid=1 或 REST /html）。
 * 表格约定：行以 '| 格 | 格 |' 输出，首表头行后跟 '| --- |' 分隔；rowspan 覆盖格重复同值，
 * colspan 续格记 〃；[表：描述] 为 data-description；[内层表] 后紧跟内层表本体。
 * 输出：带章节标题、带表头的表格（colspan/rowspan 网格展开）、tabber 子节、
 *       Infobox 键值、合成格、脚注、图注、公式文本的行数组（join '\n'）。
 */

import * as cheerio from 'cheerio';

const SKIP_TAGS = new Set(['style', 'script', 'link', 'meta', 'title', 'noscript', 'img', 'audio', 'video', 'source', 'base']);
const SKIP_CLASS_RE = /(^|\s)(searchaux|navbox|navbox-navbar|navbar|mw-editsection|noprint|mcw-calc|mw-empty-elt|tabbernav|toc)(\s|$)/;
const BLOCK_TAGS = new Set(['ul', 'ol', 'dl', 'table', 'pre', 'figure', 'blockquote']);

function cls(el) { return (el && el.attribs && el.attribs.class) || ''; }
function skipEl(el) {
  if (!el || el.type !== 'tag') return false;
  if (el.attribs && el.attribs.id === 'toc') return true;
  if (SKIP_TAGS.has(el.name)) return true;
  if (SKIP_CLASS_RE.test(cls(el))) return true;
  const style = el.attribs && el.attribs.style;
  if (style && /display\s*:\s*none/i.test(style)) return true;
  return false;
}

// ---------------------------------------------------------------- 行内文本

function mathText($, el) {
  const t = $(el).text().replace(/\s+/g, ' ').trim();
  return t;
}

function inlineOf(nodes, ctx) {
  return rawInline(nodes, ctx).replace(/[\u00a0\t ]+/g, ' ').replace(/ ?\n ?/g, '\n').trim();
}

function rawInline(nodes, ctx) {
  const $ = ctx.$;
  let s = '';
  for (const n of nodes || []) {
    if (!n) continue;
    if (n.type === 'text') { s += n.data; continue; }
    if (n.type !== 'tag') continue;
    if (skipEl(n)) continue;
    const tag = n.name;
    if (tag === 'br') { s += ' '; continue; }
    if (tag === 'math') { s += ' ' + mathText($, n) + ' '; continue; }
    if (tag === 'figure') {
      const cap = $(n).find('figcaption').first().text().replace(/\s+/g, ' ').trim();
      if (cap) s += ' [图] ' + cap + ' ';
      continue;
    }
    if (tag === 'table') { if (ctx.innerTables) ctx.innerTables.push(n); s += ' [内层表] '; continue; }
    if (tag === 'span' && /(^|\s)mcui(\s|$)/.test(cls(n))) { s += ' ' + renderMcui($, n) + ' '; continue; }
    if (/(^|\s)treeview(\s|$)/.test(cls(n))) continue;
    if (tag === 'ul' || tag === 'ol') {
      const items = [];
      $(n).children('li').each((i, li) => {
        const t = rawInline(li.children, ctx);
        if (t) items.push(t);
      });
      if (items.length) s += ' ' + items.join(' / ') + ' ';
      continue;
    }
    if (tag === 'dl') { s += ' ' + rawInline(n.children, ctx) + ' '; continue; }
    let inner = rawInline(n.children, ctx);
    if (!inner.trim() && n.attribs && n.attribs.title && (tag === 'a' || tag === 'span') && $(n).closest('.sprite-file, .pixel-image, .sprite').length === 0) inner = '[' + n.attribs.title + ']';
    s += inner;
  }
  return s;
}

// ---------------------------------------------------------------- 合成格

function renderMcui($, el) {
  const rows = [];
  $(el).find('.mcui-input .mcui-row').each((i, row) => {
    const cells = [];
    $(row).children('.invslot').each((j, slot) => {
      const t = $(slot).find('.invslot-item').first().attr('title');
      cells.push(t ? t.trim() : '·');
    });
    if (cells.length) rows.push(cells.join(' '));
  });
  const outTitle = ($(el).find('.mcui-output .invslot-item').first().attr('title') || '').trim();
  return '[合成] ' + rows.join(' / ') + (outTitle ? ' → ' + outTitle : '');
}

// ---------------------------------------------------------------- 表格

function directRows($, t) {
  const rows = [];
  $(t).children().each((i, c) => {
    if (c.name === 'tr') rows.push(c);
    else if (c.name === 'tbody' || c.name === 'thead' || c.name === 'tfoot') {
      $(c).children('tr').each((j, r) => rows.push(r));
    }
  });
  return rows;
}

function cellText($, cell, innerTables) {
  const ctx = { $, innerTables };
  const inlineKids = [];
  const blocks = [];
  for (const c of cell.children || []) {
    if (!c) continue;
    if (c.type === 'text') { inlineKids.push(c); continue; }
    if (c.type !== 'tag') continue;
    if (skipEl(c)) continue;
    if (BLOCK_TAGS.has(c.name) || /(^|\s)treeview(\s|$)/.test(cls(c))) blocks.push(c);
    else inlineKids.push(c);
  }
  const parts = [];
  const txt = inlineOf(inlineKids, ctx);
  if (txt) parts.push(txt);
  for (const b of blocks) {
    if (b.name === 'table') { innerTables.push(b); parts.push('[内层表]'); continue; }
    if (b.name === 'ul' || b.name === 'ol') {
      const items = [];
      $(b).children('li').each((i, li) => { const s = inlineOf(li.children, ctx); if (s) items.push(s); });
      if (items.length) parts.push(items.join(' / '));
      continue;
    }
    if (b.name === 'dl') { const s = inlineOf(b.children, ctx); if (s) parts.push(s); continue; }
    if (b.name === 'figure') {
      const cap = $(b).find('figcaption').first().text().replace(/\s+/g, ' ').trim();
      if (cap) parts.push('[图] ' + cap);
      continue;
    }
    if (b.name === 'pre') { const s = $(b).text().replace(/\s+/g, ' ').trim(); if (s) parts.push(s); continue; }
    if (/(^|\s)treeview(\s|$)/.test(cls(b))) { const tv = []; renderTreeview($, b, tv); if (tv.length) parts.push(tv.join(' / ')); continue; }
    const s = inlineOf(b.children, ctx);
    if (s) parts.push(s);
  }
  return parts.join(' ').replace(/[\u00a0\s]+/g, ' ').trim();
}

function renderTable($, el, ctx, out) {
  if (!el || el.type !== 'tag') return;
  if (/(^|\s)navbox(\s|$)/.test(cls(el))) return;
  if (/(^|\s)schematic(\s|$)/.test(cls(el))) { out.push('[红石电路图]'); return; }
  if (/calculatorgadget-enabled/.test(cls(el))) {
    let target = '';
    try { target = JSON.parse($(el).attr('data-mw') || '{}')?.parts?.[0]?.template?.target?.wt || ''; } catch { /* ignore */ }
    out.push(target ? '[计算器] ' + target : '[计算器]');
    return;
  }
  const $t = $(el);
  const desc = ($t.attr('data-description') || '').trim();
  const rows = directRows($, el);
  if (!rows.length) return;

  // 单行单列且内容就是内层表（如默认数据组件）→ 直接展开内层表
  if (rows.length === 1) {
    const cells0 = $(rows[0]).children('td, th').toArray();
    if (cells0.length === 1) {
      const inner = $(cells0[0]).children('table').toArray();
      const otherText = inlineOf((cells0[0].children || []).filter((c) => !(c && c.type === 'tag' && c.name === 'table')), { $, innerTables: [] });
      if (inner.length && !otherText) {
        for (const it of inner) renderTable($, it, ctx, out);
        return;
      }
    }
  }

  const innerTables = [];
  const grid = [];
  let headerCount = 0;
  rows.forEach((tr, r) => {
    const cells = $(tr).children('td, th').toArray();
    if (!grid[r]) grid[r] = [];
    const allTh = cells.length > 0 && cells.every((c) => c.name === 'th');
    let c = 0;
    for (const cell of cells) {
      while (grid[r][c] !== undefined) c += 1;
      const cs = Math.max(1, Number($(cell).attr('colspan')) || 1);
      const rs = Math.max(1, Number($(cell).attr('rowspan')) || 1);
      const txt = cellText($, cell, innerTables);
      // 合并单元格：rowspan 重复同值（每行自包含）；colspan 后续格记 ↔（同左）
      for (let j = 0; j < rs; j += 1) {
        if (!grid[r + j]) grid[r + j] = [];
        for (let i = 0; i < cs; i += 1) grid[r + j][c + i] = i === 0 ? txt : '〃';
      }
      c += cs;
    }
    if (allTh && r === headerCount) headerCount += 1;
  });

  const lines = [];
  lines.push(desc ? '[表：' + desc + ']' : '[表]');
  const width = grid.reduce((m, row) => Math.max(m, row ? row.length : 0), 0);
  grid.forEach((row, r) => {
    const cells = [];
    for (let c = 0; c < width; c += 1) cells.push(row && row[c] !== undefined ? String(row[c]) : '');
    lines.push('| ' + cells.join(' | ') + ' |');
    if (r === headerCount - 1 && headerCount > 0) lines.push('|' + Array(width).fill(' --- |').join(''));
  });
  out.push(...lines);
  for (const inner of innerTables) renderTable($, inner, ctx, out);
}

// ---------------------------------------------------------------- 列表 / dl

function renderList($, el, ctx, out, depth) {
  $(el).children('li').each((i, li) => {
    const kids = (li.children || []).filter((c) => !(c && c.type === 'tag' && (c.name === 'ul' || c.name === 'ol' || c.name === 'dl')));
    const txt = inlineOf(kids, ctx);
    const prefix = '  '.repeat(depth) + '- ';
    if (txt) out.push(prefix + txt);
    for (const c of li.children || []) {
      if (c && c.type === 'tag') {
        if (c.name === 'ul' || c.name === 'ol') renderList($, c, ctx, out, depth + 1);
        else if (c.name === 'dl') renderDl($, c, ctx, out, depth + 1);
        else if (c.name === 'table') renderTable($, c, ctx, out);
      }
    }
  });
}

function renderDl($, el, ctx, out, depth = 0) {
  $(el).children().each((i, c) => {
    if (c.type !== 'tag') return;
    if (skipEl(c)) return;
    if (c.name === 'dt') {
      const t = inlineOf(c.children, ctx);
      if (t) out.push('  '.repeat(depth) + '- ' + t);
    } else if (c.name === 'dd') {
      const blocks = (c.children || []).filter((x) => x && x.type === 'tag' && (x.name === 'ul' || x.name === 'ol' || x.name === 'dl' || x.name === 'table' || x.name === 'pre'));
      const txt = inlineOf((c.children || []).filter((x) => !blocks.includes(x)), ctx);
      if (txt) out.push('  '.repeat(depth + 1) + txt);
      for (const b of blocks) {
        if (b.name === 'ul' || b.name === 'ol') renderList($, b, ctx, out, depth + 1);
        else if (b.name === 'dl') renderDl($, b, ctx, out, depth + 1);
        else if (b.name === 'table') renderTable($, b, ctx, out);
        else if (b.name === 'pre') { for (const l of $(b).text().split('\n')) out.push('  '.repeat(depth + 1) + l); }
      }
    } else if (c.name === 'ul' || c.name === 'ol') renderList($, c, ctx, out, depth + 1);
    else if (c.name === 'table') renderTable($, c, ctx, out);
  });
}

// ---------------------------------------------------------------- tabber / infobox / 脚注

function renderTabber($, el, ctx, out) {
  const tabs = $(el).children('.tabbertab');
  if (!tabs.length) {
    for (const c of el.children || []) renderBlock($, c, ctx, out);
    return;
  }
  tabs.each((i, tab) => {
    const title = ($(tab).attr('data-title') || '').trim();
    if (title) out.push('#### ' + title);
    for (const c of tab.children || []) renderBlock($, c, ctx, out);
  });
}

function readInfoboxRows($, tb) {
  const rows = [];
  directRows($, tb).forEach((tr) => {
    const cells = $(tr).children('td, th').toArray();
    if (cells.length >= 2) {
      const k = cellText($, cells[0], []);
      const v = cellText($, cells[1], []);
      if (k) rows.push([k, v]);
    } else if (cells.length === 1) {
      const k = cellText($, cells[0], []);
      if (k) rows.push([k, '']);
    }
  });
  return rows;
}

function infoboxBlocks($, el) {
  const blocks = [];
  const rowsTabber = $(el).find('.infobox-rows-tabber');
  if (rowsTabber.length) {
    rowsTabber.find('.tabbertab').each((i, tab) => {
      const t = ($(tab).attr('data-title') || '').trim();
      const rows = readInfoboxRows($, $(tab).find('table.infobox-rows').first().get(0));
      if (rows.length) blocks.push({ title: t, rows });
    });
  }
  $(el).find('table.infobox-rows').each((i, tb) => {
    if ($(tb).closest('.infobox-rows-tabber').length) return;
    const rows = readInfoboxRows($, tb);
    if (rows.length) blocks.push({ title: '', rows });
  });
  return blocks;
}

function renderInfobox($, el, ctx, out) {
  const title = $(el).find('.infobox-title').first().text().replace(/\s+/g, ' ').trim();
  if (title) out.push('[Infobox] ' + title);
  for (const b of infoboxBlocks($, el)) {
    if (b.title) out.push('[' + b.title + ']');
    for (const [k, v] of b.rows) out.push('- ' + k + (v ? '：' + v : ''));
  }
}

function renderRefs($, el, ctx, out) {
  const lis = $(el).find('ol li, ul li');
  if (!lis.length) return;
  out.push('[脚注]');
  lis.each((i, li) => {
    const t = inlineOf(li.children, ctx).replace(/^↑\s*/, '');
    if (t) out.push('- ' + t);
  });
}

// ---------------------------------------------------------------- 块级

/** NBT treeview：li 缩进列表，nbt-title 为字段名。 */
function renderTreeview($, el, out, depth = 0) {
  const walk = (ul, d) => {
    $(ul).children('li').each((i, li) => {
      const own = (li.children || []).filter((c) => !(c && c.type === 'tag' && (c.name === 'ul' || c.name === 'ol' || /nbt-collapsed/.test(cls(c)))));
      const title = $(li).children('.nowrap').children('.nbt-title').first().text().trim()
        || $(li).children('.nbt-title').first().text().trim();
      const body = inlineOf(own, { $, innerTables: [] });
      const txt = (title ? title + (body && body !== title ? '：' + body.replace(title, '').trim() : '') : body).trim();
      if (txt) out.push('  '.repeat(d) + '- ' + txt);
      for (const c of li.children || []) {
        if (!c || c.type !== 'tag') continue;
        if (c.name === 'ul' || c.name === 'ol') walk(c, d + 1);
      }
    });
  };
  $(el).children().each((i, c) => {
    if (!c || c.type !== 'tag') return;
    if (c.name === 'ul' || c.name === 'ol') walk(c, depth);
    else if (/nbt-collapsed/.test(cls(c))) {
      for (const x of c.children || []) if (x && x.type === 'tag' && (x.name === 'ul' || x.name === 'ol')) walk(x, depth);
    } else if (c.name === 'div') renderTreeview($, c, out, depth);
  });
}

function renderBlock($, el, ctx, out) {
  if (!el || el.type !== 'tag') return;
  if (skipEl(el)) return;
  const tag = el.name;

  if (tag === 'h1' || tag === 'h2' || tag === 'h3' || tag === 'h4' || tag === 'h5' || tag === 'h6') {
    const t = inlineOf(el.children, ctx);
    if (t) out.push('#'.repeat(Number(tag[1])) + ' ' + t);
    return;
  }
  if (tag === 'p') {
    const t = inlineOf(el.children, ctx);
    if (t) out.push(t);
    return;
  }
  if (tag === 'ul' || tag === 'ol') { renderList($, el, ctx, out, 0); return; }
  if (tag === 'dl') { renderDl($, el, ctx, out, 0); return; }
  if (tag === 'table') { renderTable($, el, ctx, out); return; }
  if (tag === 'figure') {
    const cap = $(el).find('figcaption').first().text().replace(/\s+/g, ' ').trim();
    if (cap) out.push('[图] ' + cap);
    return;
  }
  if (tag === 'pre') {
    for (const l of $(el).text().split('\n')) out.push(l.replace(/\s+$/, ''));
    return;
  }
  if (tag === 'blockquote') {
    const t = inlineOf(el.children, ctx);
    if (t) out.push('> ' + t);
    return;
  }
  if (tag === 'span' && /(^|\s)mcui(\s|$)/.test(cls(el))) { out.push(renderMcui($, el)); return; }
  if (tag === 'div' || tag === 'section' || tag === 'center' || tag === 'span' || tag === 'li' || tag === 'dd' || tag === 'dt') {
    const c = cls(el);
    if (/(^|\s)treeview(\s|$)/.test(c)) { renderTreeview($, el, out); return; }
    if (/nbt-collapsed/.test(c)) { for (const ch of el.children || []) renderBlock($, ch, ctx, out); return; }
    if (/(^|\s)tabber(\s|$)/.test(c) && !/tabbertab/.test(c)) { renderTabber($, el, ctx, out); return; }
    if (/(^|\s)infobox(\s|$)/.test(c)) { renderInfobox($, el, ctx, out); return; }
    if (/mw-references-wrap/.test(c)) { renderRefs($, el, ctx, out); return; }
    for (const ch of el.children || []) renderBlock($, ch, ctx, out);
    return;
  }
  // 其他行内/未知元素
  const t = inlineOf([el], ctx);
  if (t) out.push(t);
}

// ---------------------------------------------------------------- 对外 API

/** 主转换：Parsoid HTML → 结构化文本。 */
export function htmlToText(html) {
  const $ = cheerio.load(String(html || ''), null, false);
  const ctx = { $ };
  const out = [];
  const container = $('.mw-parser-output').get(0) || $.root().get(0);
  if (!container) return '';
  for (const ch of container.children || []) renderBlock($, ch, ctx, out);
  return out.join('\n').replace(/\n{3,}/g, '\n\n').trim();
}

/** 从 Parsoid HTML 抽 Infobox：{title, blocks:[{title, rows:[[k,v]]}]}。 */
export function extractInfobox(html) {
  const $ = cheerio.load(String(html || ''), null, false);
  const out = [];
  $('.infobox').each((i, el) => {
    const title = $(el).find('.infobox-title').first().text().replace(/\s+/g, ' ').trim();
    const blocks = infoboxBlocks($, el);
    if (title || blocks.length) out.push({ title, blocks });
  });
  return out;
}

/** 章节标题列表：h2–h4。 */
export function listHeadings(html) {
  const $ = cheerio.load(String(html || ''), null, false);
  const out = [];
  $('h2, h3, h4').each((i, el) => {
    const t = inlineOf(el.children, { $ });
    if (t) out.push({ level: Number(el.name[1]), title: t });
  });
  return out;
}

/** 粗读 wikitext：剥掉模板/链接/注释，留正文（保留给兜底/测试）。 */
export function wikitextToText(src) {
  let s = String(src || '');
  s = s.replace(/<!--[\s\S]*?-->/g, '');
  s = s.replace(/<ref[^>]*>[\s\S]*?<\/ref>/gi, '');
  s = s.replace(/<ref[^>]*\/>/gi, '');
  for (let k = 0; k < 8; k += 1) {
    const next = s.replace(/\{\{[^{}]*\}\}/g, '');
    if (next === s) break;
    s = next;
  }
  s = s.replace(/\[\[([^\[\]|]*)\|([^\[\]]*)\]\]/g, '$2');
  s = s.replace(/\[\[([^\[\]]*)\]\]/g, '$1');
  s = s.replace(/\[https?:\/\/[^\s\]]+ ([^\]]+)\]/g, '$1');
  s = s.replace(/\[https?:\/\/[^\s\]]+\]/g, '');
  s = s.replace(/'''?/g, '');
  s = s.replace(/^\{\|[\s\S]*?^\|\}/gm, '');
  s = s.replace(/\n{3,}/g, '\n\n');
  return s.trim();
}
