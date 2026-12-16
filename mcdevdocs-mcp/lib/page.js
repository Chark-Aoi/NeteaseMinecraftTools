import { blockToText, blocksToText } from './render.js';

/** 把一页 blocks 渲染成带行号的行数组 + 章节范围（行号从 1 起）。 */
export function buildDoc(page) {
  const blocks = page.blocks || [];
  const lines = [];
  const blockRanges = [];
  let lineNo = 1;
  blocks.forEach((b) => {
    const t = blockToText(b) || '';
    if (!t) { blockRanges.push({ start: 0, end: 0 }); return; }
    if (lines.length) { lines.push(''); lineNo += 1; }
    const ls = t.split('\n');
    const start = lineNo;
    for (const l of ls) { lines.push(l); lineNo += 1; }
    blockRanges.push({ start, end: lineNo - 1 });
  });
  const text = lines.join('\n');

  const headingIdx = [];
  blocks.forEach((b, i) => { if (b.type === 'heading') headingIdx.push(i); });
  const sections = [];
  headingIdx.forEach((bi, k) => {
    const b = blocks[bi];
    const level = b.level || 2;
    let endBlock = blocks.length - 1;
    for (let j = k + 1; j < headingIdx.length; j += 1) {
      if ((blocks[headingIdx[j]].level || 2) <= level) { endBlock = headingIdx[j] - 1; break; }
    }
    const from = blockRanges[bi].start || 1;
    const to = blockRanges[endBlock]?.end || from;
    sections.push({ index: k + 1, level, title: b.text || '', anchor: b.id || '', from, to });
  });
  return { lines, text, sections };
}

export function summarize(page, maxChars = 300) {
  for (const b of page.blocks || []) {
    if (b.type === 'paragraph' && b.text && b.text.length > 10) {
      const t = b.text.replace(/\s+/g, ' ').trim();
      return t.length > maxChars ? t.slice(0, maxChars) + '…' : t;
    }
  }
  return '';
}

export { blocksToText };
