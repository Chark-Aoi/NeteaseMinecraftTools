// 最小 MCP stdio 客户端：按行 JSON-RPC，懒启动、失败自动重启一次。
import { spawn } from 'node:child_process';
import readline from 'node:readline';

export class McpChild {
  constructor(label, { command, args = [], cwd, env = {}, timeoutMs = 120000 }) {
    this.label = label;
    this.command = command;
    this.args = args;
    this.cwd = cwd;
    this.env = env;
    this.timeoutMs = timeoutMs;
    this.child = null;
    this.initialized = false;
    this.startPromise = null;
    this.pending = new Map();
    this.nextId = 1;
    this.stderr = '';
  }

  log(msg) {
    process.stderr.write('[docs-gateway:' + this.label + '] ' + msg + '\n');
  }

  _connError(message) {
    const err = new Error(message);
    err.connection = true;
    return err;
  }

  async ensure() {
    if (this.child && this.initialized) return;
    if (!this.startPromise) {
      this.startPromise = this._start().catch((err) => {
        this.startPromise = null;
        const wrapped = err && err.connection ? err : this._connError('初始化失败：' + (err && err.message ? err.message : String(err)));
        this._terminate(wrapped);
        throw wrapped;
      });
    }
    return this.startPromise;
  }

  async _start() {
    this._spawn();
    await this._send('initialize', {
      protocolVersion: '2024-11-05',
      capabilities: {},
      clientInfo: { name: 'docs-gateway', version: '0.1.0' },
    }, 30000);
    this._notify('notifications/initialized', {});
    this.initialized = true;
  }

  _spawn() {
    const child = spawn(this.command, this.args, {
      cwd: this.cwd,
      env: { ...process.env, ...this.env },
      stdio: ['pipe', 'pipe', 'pipe'],
      windowsHide: true,
    });
    this.child = child;
    this.stderr = '';
    const rl = readline.createInterface({ input: child.stdout });
    rl.on('line', (line) => this._onLine(line));
    child.stderr.on('data', (d) => {
      this.stderr = (this.stderr + d.toString()).slice(-12000);
    });
    child.stdin.on('error', (err) => {
      if (this.child === child) this._terminate(this._connError('写入 ' + this.label + ' 后端失败：' + err.message));
    });
    child.on('error', (err) => {
      if (this.child === child) this._terminate(this._connError('启动 ' + this.label + ' 后端失败：' + err.message));
    });
    child.on('exit', (code, signal) => {
      if (this.child === child) {
        this._terminate(this._connError(this.label + ' 后端退出（code=' + code + (signal ? ', signal=' + signal : '') + '）：' + this.stderr.slice(-500)));
      }
    });
  }

  _write(obj) {
    if (!this.child) return;
    try {
      this.child.stdin.write(JSON.stringify(obj) + '\n', 'utf8');
    } catch (err) {
      this._terminate(this._connError('写入 ' + this.label + ' 后端失败：' + err.message));
    }
  }

  _notify(method, params) {
    this._write({ jsonrpc: '2.0', method, params });
  }

  _send(method, params, timeoutMs) {
    const child = this.child;
    if (!child) return Promise.reject(this._connError(this.label + ' 后端未启动'));
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        if (!this.pending.has(id)) return;
        this.pending.delete(id);
        const err = this._connError(this.label + ' 请求 ' + method + ' 超时（' + timeoutMs + 'ms）');
        reject(err);
        if (this.child) this._terminate(err);
      }, timeoutMs);
      this.pending.set(id, { resolve, reject, timer });
      this._write({ jsonrpc: '2.0', id, method, params });
    });
  }

  _onLine(line) {
    if (!line || !line.trim()) return;
    let msg;
    try { msg = JSON.parse(line); } catch {
      this.log('忽略非 JSON 输出：' + line.slice(0, 200));
      return;
    }
    if (msg.id !== undefined && msg.id !== null && this.pending.has(msg.id)) {
      const p = this.pending.get(msg.id);
      this.pending.delete(msg.id);
      clearTimeout(p.timer);
      if (msg.error) {
        const err = new Error('后端返回错误：' + (msg.error.message || JSON.stringify(msg.error)));
        err.rpc = msg.error;
        p.reject(err);
      } else {
        p.resolve(msg.result);
      }
      return;
    }
    if (msg.id !== undefined && msg.id !== null && msg.method) {
      this._write({ jsonrpc: '2.0', id: msg.id, error: { code: -32601, message: 'Method not found: ' + msg.method } });
    }
  }

  _terminate(err) {
    const child = this.child;
    this.child = null;
    this.initialized = false;
    this.startPromise = null;
    const pending = Array.from(this.pending.values());
    this.pending.clear();
    for (const p of pending) {
      clearTimeout(p.timer);
      p.reject(err);
    }
    if (child) {
      try { child.stdin.end(); } catch { /* ignore */ }
      try { child.kill(); } catch { /* ignore */ }
    }
  }

  async request(method, params, { timeoutMs = this.timeoutMs, retries = 1 } = {}) {
    let lastErr;
    for (let attempt = 0; attempt <= retries; attempt += 1) {
      try {
        await this.ensure();
        return await this._send(method, params, timeoutMs);
      } catch (err) {
        lastErr = err;
        if (!err || !err.connection || attempt >= retries) throw err;
        this.log('连接失败，重启后端重试：' + err.message);
        await new Promise((r) => setTimeout(r, 250));
      }
    }
    throw lastErr;
  }

  callTool(name, args = {}, opts = {}) {
    return this.request('tools/call', { name, arguments: args }, opts);
  }

  close() {
    this._terminate(this._connError(this.label + ' 后端已关闭'));
  }
}
