import { test } from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { normalizeHref, pageUrl, parseFrontMatter, parseToc, request } from '../lib/learn.js';
import { buildDoc, findSection, summarize } from '../lib/doc.js';
import { dataFile } from '../lib/sync.js';

test('normalizeHref 归一路径写法', function () {
  assert.equal(normalizeHref('/en-us/minecraft/creator/scriptapi/minecraft/server/world.md'), 'scriptapi/minecraft/server/world');
  assert.equal(normalizeHref('documents/game-dev/'), 'documents/game-dev');
  assert.equal(normalizeHref('./'), '');
  assert.equal(pageUrl('zh-cn', 'documents/gettingstarted'), '/zh-cn/minecraft/creator/documents/gettingstarted?accept=text/markdown');
});

test('parseFrontMatter 解析标量和列表', function () {
  const md = ['---', 'title: "minecraft/server Module | Microsoft Learn"', 'updated_at: 2026-12-09T17:16:00Z', 'monikers:', '  - minecraft-bedrock-experimental', '  - minecraft-bedrock-stable', '---', '# Body', 'text'].join('\n');
  const r = parseFrontMatter(md);
  assert.equal(r.frontMatter.title, 'minecraft/server Module | Microsoft Learn');
  assert.equal(r.frontMatter.updated_at, '2026-12-09T17:16:00Z');
  assert.deepEqual(r.frontMatter.monikers, ['minecraft-bedrock-experimental', 'minecraft-bedrock-stable']);
  assert.ok(r.body.startsWith('# Body'));
});

test('parseToc 跳过根节点与重复项，标题带路径', function () {
  const toc = { items: [
    { toc_title: 'Home', href: './' },
    { toc_title: 'Guide', children: [
      { toc_title: 'Getting Started', href: 'documents/gettingstarted' },
      { toc_title: 'Getting Started', href: 'documents/gettingstarted' },
    ] },
    { toc_title: 'Version', href: 'documents/gettingstarted', monikers: ['minecraft-bedrock-experimental'] },
  ] };
  const entries = parseToc(toc);
  assert.equal(entries.length, 1);
  assert.equal(entries[0].href, 'documents/gettingstarted');
  assert.equal(entries[0].title, 'Getting Started');
  assert.deepEqual(entries[0].trail, ['Guide', 'Getting Started']);
});

test('buildDoc 跳过代码块里的 #，章节带面包屑和行范围', function () {
  const fence = '```';
  const md = ['# Title', '', 'intro', '', '## Properties', '### **afterEvents**', 'text', '', fence + 'js', '# not a heading', fence, '', '## Properties', 'dup', '', '## Last', 'end'].join('\n');
  const doc = buildDoc(md);
  const titles = doc.headings.map(function (h) { return h.title; });
  assert.deepEqual(titles, ['Title', 'Properties', 'afterEvents', 'Properties', 'Last']);
  assert.equal(doc.sections.length, 4);
  assert.equal(doc.sections[0].title, 'Properties');
  assert.equal(doc.sections[1].breadcrumb, 'Properties > afterEvents');
  assert.equal(doc.sections[0].from, 5);
  assert.equal(doc.sections[0].to, 12);
  assert.equal(doc.sections[2].title, 'Properties');
  assert.equal(doc.sections[2].index, 3);
});

test('findSection 支持序号、标题、面包屑和包含', function () {
  const md = ['# T', '## A', '## B', '### A', '## C'].join('\n');
  const doc = buildDoc(md);
  assert.equal(findSection(doc, 2).title, 'B');
  assert.equal(findSection(doc, 'B > A').title, 'A');
  assert.equal(findSection(doc, 'B > A').index, 3);
  assert.equal(findSection(doc, '不存在'), null);
});

test('summarize 优先 description，否则取首个段落', function () {
  const lines = ['# Title', '', 'First paragraph here.', '', 'Second paragraph.'];
  assert.equal(summarize({ description: 'Desc' }, lines, ''), 'Desc');
  assert.equal(summarize({}, lines, ''), 'First paragraph here.');
});

test('dataFile 映射到 pages 目录', function () {
  const f = dataFile('/root', 'documents/gettingstarted');
  assert.equal(f, path.join('/root', 'pages', 'documents', 'gettingstarted.json'));
});

test('未配置数据源时不会发起请求', async function () {
  await assert.rejects(function () { return request('/unused'); }, /数据源地址未配置/);
});
