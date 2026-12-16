import { spawn } from 'node:child_process';
import readline from 'node:readline';
import assert from 'node:assert/strict';

const serverPath = new URL('../lib/server.js', import.meta.url);
const child = spawn(process.execPath, [serverPath.pathname.replace(/^\/([A-Za-z]:)/, '$1')], {
  stdio: ['pipe', 'pipe', 'pipe'],
  windowsHide: true,
});
let stderr = '';
child.stderr.on('data', (d) => { stderr += d.toString(); });
const rl = readline.createInterface({ input: child.stdout });
let nextId = 1;
const pending = new Map();
rl.on('line', (line) => {
  if (!line.trim()) return;
  const msg = JSON.parse(line);
  if (msg.id && pending.has(msg.id)) {
    const p = pending.get(msg.id);
    pending.delete(msg.id);
    clearTimeout(p.timer);
    if (msg.error) p.reject(new Error(msg.error.message));
    else p.resolve(msg.result);
  }
});
function request(method, params, timeoutMs = 180000) {
  const id = nextId++;
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => { pending.delete(id); reject(new Error(method + ' 超时')); }, timeoutMs);
    pending.set(id, { resolve, reject, timer });
    child.stdin.write(JSON.stringify({ jsonrpc: '2.0', id, method, params }) + '\n');
  });
}
async function call(name, command) {
  const r = await request('tools/call', { name, arguments: { command } });
  const text = (r.content || []).filter((c) => c.type === 'text').map((c) => c.text).join('\n');
  return { r, text };
}
function brief(s, n = 220) { return s.replace(/\s+/g, ' ').slice(0, n); }
function expectOk(label, r) {
  if (r.isError) throw new Error(label + ' 失败：' + brief(textOf(r), 500));
}
function textOf(r) {
  return (r.content || []).filter((c) => c.type === 'text').map((c) => c.text).join('\n');
}

try {
  const init = await request('initialize', { protocolVersion: '2024-11-05', capabilities: {}, clientInfo: { name: 'smoke', version: '0' } });
  assert.equal(init.serverInfo.name, 'docs-gateway');
  assert.match(init.instructions, /community_docs/);
  child.stdin.write(JSON.stringify({ jsonrpc: '2.0', method: 'notifications/initialized', params: {} }) + '\n');
  const list = await request('tools/list', {});
  assert.deepEqual(list.tools.map((t) => t.name), ['community_docs', 'netease_docs', 'microsoft_docs', 'wiki_docs']);
  console.log('tools:', list.tools.map((t) => t.name).join(', '));

  // 社区：mcdk
  const c = await call('community_docs', 'help');
  console.log('community help:', brief(c.text));
  assert.ok(c.text.length > 200);
  const s = await call('community_docs', 'sapi help');
  console.log('sapi help:', brief(s.text, 160));
  assert.match(s.text, /minecraft_sapi|search|symbol/i);

  // 网易：官方后端 + 开发指南
  const n = await call('netease_docs', 'search 自定义武器 --limit 1');
  console.log('netease search:', brief(n.text, 300));
  assert.match(n.text, /官方 API/);
  assert.match(n.text, /开发指南/);
  const d = await call('netease_docs', 'detail GetEntityUIExtraUniforms');
  console.log('netease detail:', brief(d.text, 200));
  assert.ok(d.text.length > 20);
  assert.doesNotMatch(d.text, /未找到/);
  const gs = await call('netease_docs', 'guide search 自定义武器 --limit 2');
  console.log('guide search:', brief(gs.text, 200));
  assert.ok(gs.text.length > 20);

  // 微软：本地索引（英文关键词）+ 文件句柄链路
  const m = await call('microsoft_docs', 'search custom weapon --limit 3');
  console.log('microsoft search:', brief(m.text, 300));
  assert.match(m.text, /"total":\s*[1-9]/);
  const mo = await call('microsoft_docs', 'open scriptapi/minecraft/server/world');
  console.log('microsoft open:', brief(mo.text, 200));
  assert.match(mo.text, /#\d+/);
  const handle = (mo.text.match(/#\d+/) || [])[0];
  const mr = await call('microsoft_docs', 'read ' + handle + ' --from 1 --to 20');
  console.log('microsoft read:', brief(mr.text, 160));
  assert.ok(mr.text.length > 20);
  const mf = await call('microsoft_docs', 'find ' + handle + ' Events --limit 3');
  console.log('microsoft find:', brief(mf.text, 160));
  assert.ok(mf.text.length > 20);

  // 中文 Wiki：网络实时
  const w = await call('wiki_docs', 'search 红石比较器 --limit 2');
  console.log('wiki search:', brief(w.text, 200));
  assert.match(w.text, /"total":\s*[1-9]/);
  const wo = await call('wiki_docs', 'open 红石比较器');
  console.log('wiki open:', brief(wo.text, 200));
  assert.match(wo.text, /#\d+/);
  const wh = (wo.text.match(/#\d+/) || [])[0];
  const wr = await call('wiki_docs', 'read ' + wh + ' --from 1 --to 12');
  console.log('wiki read:', brief(wr.text, 160));
  assert.ok(wr.text.length > 20);
  const wf = await call('wiki_docs', 'find ' + wh + ' 充能 --limit 3');
  console.log('wiki find:', brief(wf.text, 160));
  assert.ok(wf.text.length > 20);

  // 错误路径
  const bad = await call('wiki_docs', 'open');
  console.log('error path isError=' + Boolean(bad.r.isError) + ':', brief(bad.text));
  assert.equal(bad.r.isError, true);

  console.log('SMOKE OK');
} catch (err) {
  console.error('SMOKE FAILED:', err && err.stack ? err.stack : err);
  if (stderr) console.error('--- server stderr ---\n' + stderr.slice(-4000));
  process.exitCode = 1;
} finally {
  try { child.stdin.end(); } catch { /* ignore */ }
  setTimeout(() => { try { child.kill(); } catch { /* ignore */ } process.exit(process.exitCode || 0); }, 500);
}
