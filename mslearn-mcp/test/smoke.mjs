import { spawn } from 'node:child_process';
import * as path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const server = path.join(HERE, '..', 'lib', 'server.js');
const child = spawn(process.execPath, [server], { stdio: ['pipe', 'pipe', 'inherit'] });
let buf = '';
const waiters = new Map();
let nextId = 1;
child.stdout.on('data', function (chunk) {
  buf += chunk;
  let idx;
  while ((idx = buf.indexOf('\n')) >= 0) {
    const line = buf.slice(0, idx);
    buf = buf.slice(idx + 1);
    if (!line.trim()) continue;
    let msg;
    try { msg = JSON.parse(line); } catch (e) { continue; }
    if (msg.id && waiters.has(msg.id)) { waiters.get(msg.id)(msg); waiters.delete(msg.id); }
    else console.error('[notify]', line.slice(0, 200));
  }
});
function rpc(method, params) {
  const id = nextId++;
  return new Promise(function (resolve, reject) {
    const timer = setTimeout(function () { waiters.delete(id); reject(new Error('timeout waiting for ' + method)); }, 120000);
    waiters.set(id, function (msg) { clearTimeout(timer); if (msg.error) reject(new Error(JSON.stringify(msg.error))); else resolve(msg.result); });
    child.stdin.write(JSON.stringify({ jsonrpc: '2.0', id: id, method: method, params: params || {} }) + '\n');
  });
}
async function call(name, args) {
  const r = await rpc('tools/call', { name: name, arguments: args || {} });
  const text = r && r.content && r.content[0] ? r.content[0].text : '';
  if (r && r.isError) throw new Error(text);
  return JSON.parse(text);
}
const t0 = Date.now();
const init = await rpc('initialize', { protocolVersion: '2024-11-05', clientInfo: { name: 'smoke', version: '0.1' }, capabilities: {} });
console.log('init:', init.serverInfo.name, init.serverInfo.version);
const st = await call('mslearn_status', {});
console.log('status:', JSON.stringify(st));
console.log('store load ms:', Date.now() - t0);
const s = await call('mslearn_search', { query: 'minecraft', limit: 5 });
console.log('search total:', s.total, 'hits:', s.hits.map(function (h) { return h.path + ' [' + h.chars + ']'; }).join(' | '));
const opened = await call('mslearn_open', { path: s.hits[0].path });
console.log('open:', opened.handle, opened.title, opened.chars, 'chars,', opened.sections.length, 'sections, warnings:', opened.warning || 'none');
const rd = await call('mslearn_read', { handle: opened.handle, from: 1, to: 12 });
console.log('read:', rd.from, '-', rd.to, '/', rd.totalLines, 'first:', JSON.stringify(rd.text.split('\n')[0]));
const fd = await call('mslearn_find', { handle: opened.handle, pattern: 'Minecraft', limit: 3, context: 1 });
console.log('find total:', fd.total, 'matches:', fd.matches.map(function (m) { return m.line + ':' + m.column + ' @ ' + m.section; }).join(' | '));
const ls = await call('mslearn_list', { prefix: 'documents/', limit: 3 });
console.log('list documents total:', ls.total, 'first:', ls.pages.map(function (p) { return p.path; }).join(' | '));
child.stdin.end();
