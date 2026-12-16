import test from 'node:test';
import assert from 'node:assert/strict';
import { createSources } from '../lib/sources.js';

function mockBackends() {
  const calls = [];
  const make = (key) => ({
    async callTool(name, params, opts) {
      calls.push({ backend: key, name, params, opts: opts || {} });
      if (params && params.query === 'BOOM') {
        return { content: [{ type: 'text', text: '后端炸了' }], isError: true };
      }
      return { content: [{ type: 'text', text: key + ':' + name + ':' + JSON.stringify(params || {}) }] };
    },
  });
  return {
    calls,
    backends: { mcdk: make('mcdk'), modsdk: make('modsdk'), guide: make('guide'), mslearn: make('mslearn'), wiki: make('wiki') },
  };
}

function setup() {
  const m = mockBackends();
  const { tools, handlers } = createSources(m.backends);
  return { ...m, tools, handlers };
}

test('只暴露 4 个命令式工具，每个只有一个 command 参数', () => {
  const { tools } = setup();
  assert.deepEqual(tools.map((t) => t.name), ['community_docs', 'netease_docs', 'microsoft_docs', 'wiki_docs']);
  for (const t of tools) {
    assert.deepEqual(Object.keys(t.inputSchema.properties), ['command']);
    assert.deepEqual(t.inputSchema.required, ['command']);
    assert.equal(typeof t.description, 'string');
    assert.ok(t.description.length > 20);
  }
});

test('community_docs 路由：mcdk 原样、search 转 all、sapi 转符号库', async () => {
  const { handlers, calls } = setup();
  await handlers.community_docs({ command: '/help' });
  assert.deepEqual(calls.at(-1), { backend: 'mcdk', name: 'minecraft_docs', params: { command: '/help' }, opts: {} });

  await handlers.community_docs({ command: 'search "minecraft food"' });
  assert.equal(calls.at(-1).name, 'minecraft_docs');
  assert.equal(calls.at(-1).params.command, 'all "minecraft food"');

  await handlers.community_docs({ command: 'sapi search "spawn entity"' });
  assert.equal(calls.at(-1).name, 'minecraft_sapi');
  assert.equal(calls.at(-1).params.command, 'search "spawn entity"');

  await handlers.community_docs({ command: 'sapi' });
  assert.equal(calls.at(-1).params.command, 'help');

  await assert.rejects(() => handlers.community_docs({ command: '  ' }), /需要 command/);
});

test('community_docs 把后端 isError 加来源前缀', async () => {
  const { handlers } = setup();
  const r = await handlers.community_docs({ command: 'all' });
  assert.equal(r.isError, undefined);
  const boom = await setup().handlers.wiki_docs({ command: 'search BOOM' });
  assert.equal(boom.isError, true);
  assert.match(boom.content[0].text, /^\[wiki\] 后端炸了/);
});

test('wiki_docs 参数映射与校验', async () => {
  const { handlers, calls } = setup();
  await handlers.wiki_docs({ command: 'search 红石比较器 --limit 5' });
  assert.deepEqual(calls.at(-1), { backend: 'wiki', name: 'mcwiki_search', params: { query: '红石比较器', limit: 5 }, opts: {} });

  await handlers.wiki_docs({ command: 'open --pageid 42' });
  assert.deepEqual(calls.at(-1).params, { pageid: 42 });

  await handlers.wiki_docs({ command: 'open 红石 比较器' });
  assert.deepEqual(calls.at(-1).params, { title: '红石 比较器' });

  await handlers.wiki_docs({ command: 'read #1 获取 --from 10 --to 20' });
  assert.equal(calls.at(-1).name, 'mcwiki_read');
  assert.deepEqual(calls.at(-1).params, { handle: '#1', section: '获取', from: 10, to: 20 });

  await handlers.wiki_docs({ command: 'find #1 充能 --limit 3 --context 2 --case-sensitive --per-line' });
  assert.equal(calls.at(-1).name, 'mcwiki_find');
  assert.deepEqual(calls.at(-1).params, { handle: '#1', pattern: '充能', limit: 3, context: 2, ignoreCase: false, perLine: true });

  const help = await handlers.wiki_docs({ command: 'help' });
  assert.match(help.content[0].text, /wiki_docs/);
  await assert.rejects(() => handlers.wiki_docs({ command: 'read #1 --from 9 --to 2' }), /行范围无效/);
  await assert.rejects(() => handlers.wiki_docs({ command: 'nope' }), /未知命令/);
});

test('microsoft_docs 参数映射、默认值与同步超时', async () => {
  const { handlers, calls } = setup();
  await handlers.microsoft_docs({ command: 'search 自定义武器 --limit 7' });
  assert.deepEqual(calls.at(-1), { backend: 'mslearn', name: 'mslearn_search', params: { query: '自定义武器', limit: 7 }, opts: {} });

  await handlers.microsoft_docs({ command: 'open scriptapi/minecraft/server/world' });
  assert.deepEqual(calls.at(-1).params, { path: 'scriptapi/minecraft/server/world' });

  await handlers.microsoft_docs({ command: 'read #2 --section Events --from 1 --to 80' });
  assert.deepEqual(calls.at(-1).params, { handle: '#2', section: 'Events', from: 1, to: 80 });

  await handlers.microsoft_docs({ command: 'find #2 "world.afterEvents" --limit 4 --context 1 --per-line' });
  assert.deepEqual(calls.at(-1).params, { handle: '#2', pattern: 'world.afterEvents', limit: 4, context: 1, perLine: true });

  await handlers.microsoft_docs({ command: 'list --prefix scriptapi --limit 50' });
  assert.deepEqual(calls.at(-1), { backend: 'mslearn', name: 'mslearn_list', params: { prefix: 'scriptapi', limit: 50 }, opts: {} });

  await handlers.microsoft_docs({ command: 'sync --full --force --concurrency 2' });
  const syncCall = calls.at(-1);
  assert.equal(syncCall.name, 'mslearn_sync');
  assert.deepEqual(syncCall.params, { full: true, force: true, concurrency: 2 });
  assert.equal(syncCall.opts.timeoutMs, 600000);

  await handlers.microsoft_docs({ command: 'status' });
  assert.equal(calls.at(-1).name, 'mslearn_status');

  const help = await handlers.microsoft_docs({ command: 'help' });
  assert.match(help.content[0].text, /microsoft_docs/);
  await assert.rejects(() => handlers.microsoft_docs({ command: 'search' }), /缺少参数/);
});

test('netease_docs search 合并三个来源', async () => {
  const { handlers, calls } = setup();
  const r = await handlers.netease_docs({ command: 'search 自定义武器 --limit 2' });
  assert.equal(r.isError, undefined);
  const text = r.content[0].text;
  assert.match(text, /官方 API\/事件索引/);
  assert.match(text, /官方 ModSDK 文档/);
  assert.match(text, /开发指南/);
  assert.deepEqual(calls.map((c) => c.backend + ':' + c.name), [
    'modsdk:search_api', 'modsdk:search_docs', 'guide:mcdevdocs_search',
  ]);
  assert.deepEqual(calls[0].params, { query: '自定义武器', entry_type: 'all', limit: 2 });
  assert.deepEqual(calls[1].params, { query: '自定义武器', limit: 2 });
  assert.deepEqual(calls[2].params, { query: '自定义武器', limit: 2 });

  const r2 = await handlers.netease_docs({ command: 'search 自定义武器' });
  assert.match(r2.content[0].text, /每个来源最多 3 条/);
  assert.equal(calls.at(-1).params.limit, 3);
});

test('netease_docs 合并搜索部分失败仍返回，全失败标 isError', async () => {
  const calls = [];
  const backend = (key) => ({
    async callTool(name) {
      calls.push(key + ':' + name);
      return key === 'guide'
        ? { content: [{ type: 'text', text: 'guide 离线' }], isError: true }
        : { content: [{ type: 'text', text: key + ' ok' }] };
    },
  });
  const { handlers } = createSources({ mcdk: backend('mcdk'), modsdk: backend('modsdk'), guide: backend('guide'), mslearn: backend('mslearn'), wiki: backend('wiki') });
  const r = await handlers.netease_docs({ command: 'search 测试' });
  assert.equal(r.isError, undefined);
  assert.match(r.content[0].text, /guide 离线/);

  const boom = await handlers.netease_docs({ command: 'search BOOM' });
  const calls2 = [];
  const allFail = (key) => ({ async callTool(name, params) { calls2.push(key); if (params && params.query === 'BOOM') return { content: [{ type: 'text', text: 'fail' }], isError: true }; return { content: [{ type: 'text', text: 'ok' }] }; } });
  const g2 = createSources({ mcdk: allFail('mcdk'), modsdk: allFail('modsdk'), guide: allFail('guide'), mslearn: allFail('mslearn'), wiki: allFail('wiki') });
  const bad = await g2.handlers.netease_docs({ command: 'search BOOM' });
  assert.equal(bad.isError, true);
  assert.match(bad.content[0].text, /搜索「BOOM」/);
});

test('netease_docs 官方子命令映射', async () => {
  const { handlers, calls } = setup();
  await handlers.netease_docs({ command: 'api SpawnItem --type event --limit 4' });
  assert.equal(calls.at(-1).name, 'search_api');
  assert.deepEqual(calls.at(-1).params, { query: 'SpawnItem', entry_type: 'event', limit: 4 });

  await handlers.netease_docs({ command: 'docs 自定义武器 --exact' });
  assert.deepEqual(calls.at(-1).params, { query: '自定义武器', fuzzy: false });

  await handlers.netease_docs({ command: 'detail GetPlayerPos' });
  assert.deepEqual(calls.at(-1), { backend: 'modsdk', name: 'get_api_detail', params: { name: 'GetPlayerPos' }, opts: {} });

  await handlers.netease_docs({ command: 'file docs/guide/a.md' });
  assert.deepEqual(calls.at(-1).params, { filepath: 'docs/guide/a.md' });

  await handlers.netease_docs({ command: 'section docs/a.md 第一节' });
  assert.deepEqual(calls.at(-1).params, { filepath: 'docs/a.md', section_title: '第一节' });

  await handlers.netease_docs({ command: 'tree docs/a.md' });
  assert.equal(calls.at(-1).name, 'get_document_structure');

  await handlers.netease_docs({ command: 'doclist' });
  assert.equal(calls.at(-1).name, 'list_documents');

  await handlers.netease_docs({ command: 'browse 人物 --type api' });
  assert.deepEqual(calls.at(-1).params, { category: '人物', entry_type: 'api' });

  await handlers.netease_docs({ command: 'version --section api --operation added --query Spawn --offset 10 --limit 5 --details' });
  assert.deepEqual(calls.at(-1).params, { section: 'api', operation: 'added', query: 'Spawn', offset: 10, limit: 5, include_details: true });

  await handlers.netease_docs({ command: 'guidance 修改玩家属性 --domain python --side server --version 3.10 --max 4' });
  assert.deepEqual(calls.at(-1).params, { goal: '修改玩家属性', domain: 'python', side: 'server', target_version: '3.10', max_rules: 4 });

  await handlers.netease_docs({ command: 'components 自定义物品 --type netease' });
  assert.deepEqual(calls.at(-1).params, { query: '自定义物品', component_type: 'netease' });

  await handlers.netease_docs({ command: 'component minecraft:item' });
  assert.deepEqual(calls.at(-1).params, { component_id: 'minecraft:item' });

  await handlers.netease_docs({ command: 'complist --type netease_item' });
  assert.deepEqual(calls.at(-1).params, { component_type: 'netease_item' });

  await handlers.netease_docs({ command: 'practice performance' });
  assert.deepEqual(calls.at(-1).params, { category: 'performance' });

  await handlers.netease_docs({ command: 'pattern event_driven' });
  assert.deepEqual(calls.at(-1).params, { pattern_name: 'event_driven' });

  await handlers.netease_docs({ command: 'reload' });
  assert.equal(calls.at(-1).name, 'reload_documents');

  await assert.rejects(() => handlers.netease_docs({ command: 'api x --type bogus' }), /只支持/);
});

test('netease_docs guide 子命令路由', async () => {
  const { handlers, calls } = setup();
  await handlers.netease_docs({ command: 'guide search 自定义武器 --limit 4' });
  assert.deepEqual(calls.at(-1), { backend: 'guide', name: 'mcdevdocs_search', params: { query: '自定义武器', limit: 4 }, opts: {} });

  await handlers.netease_docs({ command: 'guide open guide/a.html' });
  assert.deepEqual(calls.at(-1).params, { path: 'guide/a.html' });

  await handlers.netease_docs({ command: 'guide read #1 章节 --from 2 --to 9' });
  assert.deepEqual(calls.at(-1).params, { handle: '#1', section: '章节', from: 2, to: 9 });

  await handlers.netease_docs({ command: 'guide read guide/a.html --section 章节' });
  assert.deepEqual(calls.at(-1).params, { path: 'guide/a.html', section: '章节' });

  await handlers.netease_docs({ command: 'guide find #1 武器 --limit 2 --context 3' });
  assert.deepEqual(calls.at(-1).params, { handle: '#1', pattern: '武器', limit: 2, context: 3 });

  await handlers.netease_docs({ command: 'guide list 武器' });
  assert.deepEqual(calls.at(-1).params, { filter: '武器' });

  await handlers.netease_docs({ command: 'guide sync --force' });
  assert.deepEqual(calls.at(-1).params, { force: true });
  assert.equal(calls.at(-1).opts.timeoutMs, 300000);

  await handlers.netease_docs({ command: 'guide status' });
  assert.equal(calls.at(-1).name, 'mcdevdocs_status');

  const help = await handlers.netease_docs({ command: 'guide' });
  assert.match(help.content[0].text, /开发指南/);
  await assert.rejects(() => handlers.netease_docs({ command: 'guide nope' }), /未知 guide 子命令/);
});
