import * as cheerio from 'cheerio';

export function cleanText(s) {
  return String(s ?? '').replace(/\u200b/g, '').replace(/\s+/g, ' ').trim();
}

function inlineText($, el) {
  const $el = $(el);
  const clone = $el.clone();
  clone.find('button.copy, span.lang, .header-anchor').remove();
  clone.find('a[href]').each((i, a) => {
    const $a = $(a);
    const href = $a.attr('href') || '';
    if (!href || href.startsWith('#')) return;
    const txt = cleanText($a.text());
    if (txt) $a.replaceWith(txt + ' (' + href + ')');
  });
  clone.find('br').replaceWith(' ');
  return cleanText(clone.text());
}

function tableData($, table) {
  const rows = [];
  $(table).find('tr').each((ri, tr) => {
    const cells = [];
    $(tr).children('th,td').each((ci, cell) => {
      cells.push(inlineText($, cell));
    });
    if (cells.length) rows.push(cells);
  });
  return rows;
}

function codeBlock($, el) {
  const $el = $(el);
  const cls = ($el.attr('class') || '') + ' ' + ($el.find('pre').attr('class') || '');
  const m = cls.match(/language-([\w+-]+)/);
  const lang = m ? m[1].toLowerCase() : '';
  const pre = $el.find('pre').first();
  const code = (pre.length ? pre.text() : $el.text()).replace(/\u200b/g, '').replace(/^\n+|\n+$/g, '');
  return { type: 'code', lang, code };
}

function listData($, ul) {
  const ordered = (ul.tagName || '').toLowerCase() === 'ol';
  const items = [];
  $(ul).children('li').each((i, li) => {
    const $li = $(li);
    // split li into label + body: first p is label when there are nested structures
    const parts = [];
    const kids = $li.children();
    kids.each((j, k) => {
      const tag = (k.tagName || '').toLowerCase();
      const $k = $(k);
      if (tag === 'p') {
        const t = inlineText($, k);
        if (t) parts.push({ type: 'text', text: t });
      } else if (tag === 'table') {
        parts.push({ type: 'table', rows: tableData($, k) });
      } else if (tag === 'pre') {
        parts.push(codeBlock($, k));
      } else if (tag === 'ul' || tag === 'ol') {
        parts.push(listData($, k));
      } else if (tag === 'div' && /language-/.test($k.attr('class') || '')) {
        parts.push(codeBlock($, k));
      } else {
        const t = inlineText($, k);
        if (t) parts.push({ type: 'text', text: t });
      }
    });
    // nested <p> inside li when li itself has no children? handle text directly
    if (!parts.length) {
      const t = inlineText($, li);
      if (t) parts.push({ type: 'text', text: t });
    }
    // collapse: if single text part -> string; else array
    if (parts.length === 1 && parts[0].type === 'text') items.push(parts[0].text);
    else if (parts.length === 1 && parts[0].type === 'table') items.push({ label: '', table: parts[0].rows });
    else items.push(parts);
  });
  return { type: 'list', ordered, items };
}

export function parsePage(html) {
  const $ = cheerio.load(html);
  const doc = $('.vp-doc').first();
  if (!doc.length) return null;
  const blocks = [];
  const headings = [];
  const seenHeadings = new Set();
  let title = '';

  const emit = (b) => {
    if (!b) return;
    if (b.type === 'heading') {
      if (!title && b.level === 1) title = b.text;
      const key = b.level + '|' + b.id + '|' + b.text;
      if (seenHeadings.has(key)) return;
      seenHeadings.add(key);
      headings.push({ level: b.level, id: b.id, text: b.text });
    }
    if (b.type === 'paragraph' && !b.text) return;
    if (b.type === 'code' && !b.code) return;
    blocks.push(b);
  };

  const walk = (el) => {
    const tag = (el.tagName || el.name || '').toLowerCase();
    const $el = $(el);
    if (tag === 'h1' || tag === 'h2' || tag === 'h3' || tag === 'h4' || tag === 'h5' || tag === 'h6') {
      emit({ type: 'heading', level: parseInt(tag[1], 10), id: $el.attr('id') || '', text: inlineText($, el) });
      return;
    }
    if (tag === 'p') {
      const t = inlineText($, el);
      if (t) emit({ type: 'paragraph', text: t });
      return;
    }
    if (tag === 'pre') {
      emit(codeBlock($, el));
      return;
    }
    if (tag === 'table') {
      const rows = tableData($, el);
      if (rows.length) emit({ type: 'table', rows });
      return;
    }
    if (tag === 'ul' || tag === 'ol') {
      emit(listData($, el));
      return;
    }
    if (tag === 'blockquote') {
      const t = inlineText($, el);
      if (t) emit({ type: 'quote', text: t });
      return;
    }
    if (tag === 'div') {
      const cls = $el.attr('class') || '';
      if (/custom-block/.test(cls)) {
        const kinds = cls.split(/\s+/).filter(c => c && c !== 'custom-block');
        const kind = kinds.find(c => /^(tip|info|warning|danger|details|caution)$/.test(c)) || kinds[0] || '';
        const titleEl = $el.find('.custom-block-title').first();
        const ttl = cleanText(titleEl.text());
        titleEl.remove();
        // custom-block may contain p / table / list / code
        const inner = [];
        $el.children().each((i, c) => {
          const ctag = (c.tagName || '').toLowerCase();
          if (ctag === 'p') { const t = inlineText($, c); if (t) inner.push(t); }
          else if (ctag === 'table') inner.push(tableData($, c));
          else if (ctag === 'ul' || ctag === 'ol') inner.push(listData($, c));
          else if (ctag === 'pre') inner.push(codeBlock($, c));
          else if (ctag === 'div' && /language-/.test($(c).attr('class') || '')) inner.push(codeBlock($, c));
        });
        emit({ type: 'callout', kind, title: ttl, content: inner });
        return;
      }
      if (/language-/.test(cls)) {
        emit(codeBlock($, el));
        return;
      }
      // generic wrapper: descend
      $el.children().each((i, c) => walk(c));
      return;
    }
    if (tag === 'figure') {
      const alt = cleanText($el.find('figcaption').text());
      const src = $el.find('img').attr('src') || '';
      if (alt || src) emit({ type: 'figure', alt, src });
      return;
    }
    if (tag === 'hr') return;
    if (tag === 'img') {
      const alt = $el.attr('alt') || '';
      const src = $el.attr('src') || '';
      if (alt || src) emit({ type: 'image', alt, src });
      return;
    }
    if (tag === 'script' || tag === 'style' || tag === 'button') return;
    // default: descend if children else text
    if ($el.children().length) $el.children().each((i, c) => walk(c));
    else { const t = inlineText($, el); if (t) emit({ type: 'paragraph', text: t }); }
  };

  doc.children().each((i, c) => walk(c));
  return { title, headings, blocks };
}
