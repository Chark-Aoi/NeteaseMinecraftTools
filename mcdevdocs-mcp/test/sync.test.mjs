import test from 'node:test';
import assert from 'node:assert/strict';
import * as fs from 'node:fs/promises';
import * as os from 'node:os';
import * as path from 'node:path';
import { keyToPath, pathToFile, syncOnce } from '../lib/sync.js';
import { buildDoc } from '../lib/page.js';
import { DocStore } from '../lib/store.js';

test('hashmap key 映射成页面路径', () => {
  assert.equal(keyToPath('guide_custom-content.md'), '/newdev/docs/guide/custom-content.html');
  assert.equal(keyToPath('guide_a_b_c.md'), '/newdev/docs/guide/a/b/c.html');
});

test('页面路径映射成数据文件', () => {
  assert.equal(pathToFile('/root', '/newdev/docs/guide/a/b.html'), path.join('/root', 'pages', 'guide', 'a', 'b.json'));
});

test('blocks 渲染出行号与章节范围', () => {
  const page = {
    blocks: [
      { type: 'heading', level: 1, id: 'top', text: '标题' },
      { type: 'paragraph', text: '第一段' },
      { type: 'heading', level: 2, id: 'a', text: '小节 A' },
      { type: 'code', lang: 'python', code: 'print(1)\nprint(2)' },
      { type: 'heading', level: 2, id: 'b', text: '小节 B' },
      { type: 'paragraph', text: '最后一段' },
    ],
  };
  const doc = buildDoc(page);
  assert.ok(doc.lines.length > 5);
  assert.equal(doc.sections.length, 3);
  assert.equal(doc.sections[0].title, '标题');
  assert.equal(doc.sections[2].title, '小节 B');
  // 章节范围连续且不重叠
  for (let i = 1; i < doc.sections.length; i += 1) {
    assert.ok(doc.sections[i].from > doc.sections[i - 1].from);
  }
});

test('DocStore 搜索与路径宽松匹配', async () => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'mcdevdocs-'));
  const pagesDir = path.join(dir, 'pages', 'guide');
  await fs.mkdir(pagesDir, { recursive: true });
  const page = {
    url: '',
    path: '/newdev/docs/guide/demo.html',
    title: '自定义武器与工具',
    updatedAt: '2026-01-01T00:00:00.000Z',
    headings: [{ level: 1, id: 'top', text: '自定义武器与工具' }],
    blocks: [
      { type: 'heading', level: 1, id: 'top', text: '自定义武器与工具' },
      { type: 'paragraph', text: '用 netease:weapon 组件创建武器。' },
    ],
    stats: { blocks: 2, chars: 30 },
  };
  await fs.writeFile(path.join(pagesDir, 'demo.json'), JSON.stringify(page));
  const store = new DocStore(dir);
  const n = await store.load();
  assert.equal(n, 1);
  const hits = store.search('netease:weapon');
  assert.equal(hits.length, 1);
  assert.equal(hits[0].title, '自定义武器与工具');
  // 省略前缀和后缀也能取到
  assert.ok(store.get('guide/demo'));
  assert.ok(store.get('/newdev/docs/guide/demo.html'));
  assert.equal(store.get('guide/nope'), null);
  await fs.rm(dir, { recursive: true, force: true });
});

test('未配置数据源时 syncOnce 不发起请求', async () => {
  const r = await syncOnce(path.join(os.tmpdir(), 'mcdevdocs-unused'), {});
  assert.equal(r.ok, false);
  assert.match(r.error, /数据源地址未配置/);
  assert.equal(r.fetched, 0);
});
