/**
 * 内容块渲染与章节切分。
 * blocks 结构见 lib/html.js：heading / paragraph / code / table / list / quote / callout / image。
 */

export function blockToText(b) {
  if (!b) return '';
  switch (b.type) {
    case 'heading': return '#'.repeat(b.level || 2) + ' ' + (b.text || '');
    case 'paragraph': return b.text || '';
    case 'quote': return '> ' + (b.text || '');
    case 'code': return '```' + (b.lang || '') + '\n' + (b.code || '') + '\n```';
    case 'table': return tableToText(b.rows || []);
    case 'list': return listToText(b);
    case 'callout': return calloutToText(b);
    case 'image': case 'figure': return '![' + (b.alt || '') + '](' + (b.src || '') + ')';
    default: return '';
  }
}

function tableToText(rows) {
  if (!rows.length) return '';
  const lines = [];
  const width = Math.max(...rows.map(r => r.length));
  rows.forEach((r, i) => {
    const cells = [];
    for (let c = 0; c < width; c++) cells.push(String(r[c] ?? '').replace(/\|/g, '\\|').replace(/\n/g, ' '));
    lines.push('| ' + cells.join(' | ') + ' |');
    if (i === 0) lines.push('|' + Array(width).fill(' --- |').join(''));
  });
  return lines.join('\n');
}

function partToText(p, depth) {
  if (typeof p === 'string') return p;
  if (!p || typeof p !== 'object') return '';
  if (p.type === 'text') return p.text || '';
  if (p.type === 'table') return tableToText(p.table || p.rows || []);
  if (p.type === 'code') return blockToText(p);
  if (p.type === 'list') return listToText(p, depth + 1);
  return '';
}

function listToText(list, depth = 0) {
  const out = [];
  const items = list.items || [];
  items.forEach((item, i) => {
    const pad = '  '.repeat(depth);
    const bullet = list.ordered ? (i + 1) + '. ' : '- ';
    if (typeof item === 'string') { out.push(pad + bullet + item); return; }
    if (item && item.table && !Array.isArray(item)) {
      out.push(pad + bullet + (item.label || ''));
      out.push(tableToText(item.table));
      return;
    }
    if (Array.isArray(item)) {
      const parts = item.map(p => partToText(p, depth)).filter(Boolean);
      const first = parts.shift() || '';
      out.push(pad + bullet + first);
      for (const rest of parts) for (const l of rest.split('\n')) out.push(pad + '  ' + l);
      return;
    }
    out.push(pad + bullet + JSON.stringify(item));
  });
  return out.join('\n');
}

function calloutToText(b) {
  const head = '> [' + (b.kind || 'note') + ']' + (b.title ? ' ' + b.title : '');
  const lines = [head];
  for (const c of b.content || []) {
    const t = partToText(c, 0);
    if (!t) continue;
    for (const l of t.split('\n')) lines.push('> ' + l);
  }
  return lines.join('\n');
}

export function blocksToText(blocks) {
  return (blocks || []).map(blockToText).filter(Boolean).join('\n\n');
}

/** 列出所有标题对应的章节范围（block 下标）。index 从 1 起，按标题出现顺序。 */
export function listSections(blocks) {
  const heads = [];
  (blocks || []).forEach((b, i) => {
    if (b.type === 'heading') heads.push({ pos: i, level: b.level || 2, title: b.text || '', anchor: b.id || '' });
  });
  const out = [];
  heads.forEach((h, k) => {
    let end = blocks.length;
    for (let j = k + 1; j < heads.length; j++) {
      if (heads[j].level <= h.level) { end = heads[j].pos; break; }
    }
    out.push({ index: k + 1, level: h.level, title: h.title, anchor: h.anchor, from: h.pos, to: end });
  });
  return out;
}

/** 按 index / 标题 / 锚点找章节；返回 { section, blocks } 或 null。 */
export function findSection(blocks, ref) {
  const sections = listSections(blocks);
  const key = String(ref ?? '').trim();
  if (!key) return null;
  let sec = null;
  if (/^\d+$/.test(key)) sec = sections.find(s => s.index === Number(key)) || null;
  const lower = key.toLowerCase();
  if (!sec) sec = sections.find(s => s.title.toLowerCase() === lower) || null;
  if (!sec) sec = sections.find(s => s.anchor.toLowerCase() === lower) || null;
  if (!sec) sec = sections.find(s => s.title.toLowerCase().includes(lower)) || null;
  if (!sec) return null;
  return { section: sec, blocks: blocks.slice(sec.from, sec.to) };
}
