/** Markdown 文档处理：行、标题、章节（带面包屑）、摘要。 */

export function cleanInline(text) {
  return String(text == null ? '' : text)
    .replace(/!\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/[*_~]/g, '')
    .replace(/ +/g, ' ')
    .trim();
}

/**
 * 把 Markdown 切成行并计算标题章节。
 * 跳过代码块里的 # 行；第一节 H1 当作页面标题，不列为章节；章节带 breadcrumb 用于消歧。
 */
export function buildDoc(markdown) {
  const raw = String(markdown == null ? '' : markdown).split(/\r?\n/);
  let end = raw.length;
  while (end > 0 && raw[end - 1].trim() === '') end -= 1;
  const lines = raw.slice(0, end);
  const headings = [];
  let fence = null;
  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i];
    const fm = line.match(/^\s*(?:\x60\x60\x60+|~~~+)/);
    if (fm) {
      const ch = fm[0].trim()[0];
      if (!fence) fence = ch;
      else if (fence === ch) fence = null;
      continue;
    }
    if (fence) continue;
    const hm = line.match(/^(#{1,6})\s+(.+?)\s*#*\s*$/);
    if (hm) headings.push({ line: i + 1, level: hm[1].length, title: cleanInline(hm[2]) || '(无标题)' });
  }
  const sections = [];
  const stack = [];
  let skippedTitle = false;
  for (let i = 0; i < headings.length; i += 1) {
    const h = headings[i];
    if (!skippedTitle && i === 0 && h.level === 1) { skippedTitle = true; continue; }
    while (stack.length && stack[stack.length - 1].level >= h.level) stack.pop();
    stack.push({ level: h.level, title: h.title });
    let to = lines.length;
    for (let j = i + 1; j < headings.length; j += 1) {
      if (headings[j].level <= h.level) { to = headings[j].line - 1; break; }
    }
    sections.push({
      index: sections.length + 1,
      level: h.level,
      title: h.title,
      breadcrumb: stack.map(function (s) { return s.title; }).join(' > '),
      from: h.line,
      to: to,
    });
  }
  return { lines: lines, text: lines.join('\n'), chars: String(markdown == null ? '' : markdown).length, headings: headings, sections: sections };
}

export function findSection(doc, key) {
  const k = String(key == null ? '' : key).trim().replace(/^#+\s*/, '');
  if (!k) return null;
  if (/^\d+$/.test(k)) {
    const byIndex = doc.sections.find(function (s) { return s.index === Number(k); });
    if (byIndex) return byIndex;
  }
  const lower = k.toLowerCase();
  const tests = [
    function (s) { return s.title.toLowerCase() === lower; },
    function (s) { return s.breadcrumb.toLowerCase() === lower; },
    function (s) { return s.title.toLowerCase().includes(lower); },
    function (s) { return s.breadcrumb.toLowerCase().includes(lower); },
  ];
  for (const test of tests) {
    const hit = doc.sections.find(test);
    if (hit) return hit;
  }
  return null;
}

export function summarize(frontMatter, lines, description) {
  const desc = String(description || (frontMatter && frontMatter.description) || '').trim();
  if (desc) return desc.length > 500 ? desc.slice(0, 500) + '…' : desc;
  const para = [];
  let fence = false;
  for (const line of lines || []) {
    const t = line.trim();
    if (/^(?:\x60\x60\x60|~~~)/.test(t)) { fence = !fence; continue; }
    if (fence) continue;
    if (!t) { if (para.length) break; continue; }
    if (/^#{1,6}\s/.test(t) || t.startsWith('|') || t.startsWith('---') || t.startsWith('![') || t.startsWith('>') || /^[-*+]\s/.test(t) || /^\d+\.\s/.test(t)) {
      if (para.length) break;
      continue;
    }
    para.push(t);
    if (para.join(' ').length > 400) break;
  }
  const s = cleanInline(para.join(' '));
  return s.length > 500 ? s.slice(0, 500) + '…' : s;
}
