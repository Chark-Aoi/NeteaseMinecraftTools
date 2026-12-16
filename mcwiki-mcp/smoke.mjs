import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const serverPath = path.resolve(process.argv[1], '../lib/server.js');
const child = spawn(process.execPath, [serverPath], { stdio: ['pipe', 'pipe', 'inherit'] });
let buf = '';
const pending = new Map();
child.stdout.on('data', (d) => {
  buf += d.toString();
  let i;
  while ((i = buf.indexOf('\n')) >= 0) {
    const line = buf.slice(0, i).trim();
    buf = buf.slice(i + 1);
    if (!line) continue;
    const msg = JSON.parse(line);
    if (msg.id !== undefined && pending.has(msg.id)) { pending.get(msg.id)(msg); pending.delete(msg.id); }
  }
});
let id = 1;
function call(method, params) {
  const myId = id++;
  return new Promise((resolve) => {
    pending.set(myId, resolve);
    child.stdin.write(JSON.stringify({ jsonrpc: '2.0', id: myId, method, params }) + '\n');
  });
}
function notify(method, params) {
  child.stdin.write(JSON.stringify({ jsonrpc: '2.0', method, params }) + '\n');
}

const init = await call('initialize', { protocolVersion: '2024-11-05', capabilities: {}, clientInfo: { name: 'smoke', version: '1' } });
notify('notifications/initialized', {});
console.log('init:', init.result?.serverInfo);
const list = await call('tools/list', {});
console.log('tools:', list.result?.tools.map((t) => t.name).join(', '));

const search = await call('tools/call', { name: 'mcwiki_search', arguments: { query: '红石比较器', limit: 5 } });
console.log('search:', search.result?.content?.[0]?.text?.slice(0, 400));

const open = await call('tools/call', { name: 'mcwiki_open', arguments: { title: '红石比较器' } });
const openText = open.result?.content?.[0]?.text || '';
console.log('open:', openText.slice(0, 700));
const handle = JSON.parse(openText).handle;

const find = await call('tools/call', { name: 'mcwiki_find', arguments: { handle, pattern: '红石火把', limit: 3, context: 0 } });
console.log('find:', find.result?.content?.[0]?.text?.slice(0, 700));

const read = await call('tools/call', { name: 'mcwiki_read', arguments: { handle, section: '合成' } });
console.log('read:', read.result?.content?.[0]?.text?.slice(0, 600));

child.stdin.end();
