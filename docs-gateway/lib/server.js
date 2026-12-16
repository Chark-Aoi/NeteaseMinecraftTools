// docs-gateway：stdio MCP 服务器，只暴露 4 个命令式工具，按来源路由到各文档后端。
import readline from 'node:readline';
import { createBackends } from './backends.js';
import { createSources } from './sources.js';

const SERVER_INFO = { name: 'docs-gateway', version: '0.1.0' };
const PROTOCOL = '2024-11-05';

const INSTRUCTIONS = [
  '文档网关：查 Minecraft 基岩版开发文档时先按来源选工具，每个工具的 command 字段写子命令（先发 help 可看完整用法）。',
  'community_docs：社区文档库 mcdk（ModAPI/事件/枚举/教程/Bedrock Wiki 英文关键词/bedrock.dev 格式文档/QuMod/网易旧资料/原版资产；sapi 前缀走国际版 ScriptAPI 符号库）。',
  'netease_docs：网易 ModSDK 官方文档快照（权威签名、事件、版本差异、组件、最佳实践）+ 开发指南（本地镜像，手动同步）。',
  'microsoft_docs：微软 Learn 的 Minecraft Creator 文档（命令、脚本 API、参考，默认中文路径，未翻译页回退英文）。',
  'wiki_docs：中文 Minecraft Wiki 实时查询。',
  '常见流程：search 找候选 → open 拿句柄（#1 这类）→ read 读章节/行范围 → find 在已打开页面里找字面量。',
].join(' ');

export function createGateway(backends = createBackends()) {
  const { tools, handlers } = createSources(backends);
  const toolNames = new Set(tools.map((t) => t.name));

  async function handleRequest(msg) {
    const method = msg.method;
    if (method === 'initialize') {
      const requested = msg.params && typeof msg.params.protocolVersion === 'string'
        ? msg.params.protocolVersion
        : PROTOCOL;
      return {
        protocolVersion: requested,
        capabilities: { tools: { listChanged: false } },
        serverInfo: SERVER_INFO,
        instructions: INSTRUCTIONS,
      };
    }
    if (method === 'ping') return {};
    if (method === 'tools/list') return { tools };
    if (method === 'tools/call') {
      const params = msg.params || {};
      const name = params.name;
      if (!toolNames.has(name)) {
        return {
          content: [{ type: 'text', text: '未知工具：' + String(name) + '。可用：' + Array.from(toolNames).join('、') }],
          isError: true,
        };
      }
      const args = params.arguments && typeof params.arguments === 'object' ? params.arguments : {};
      try {
        return await handlers[name](args);
      } catch (err) {
        const text = err && err.message ? err.message : String(err);
        return { content: [{ type: 'text', text: '错误：' + text }], isError: true };
      }
    }
    if (method === 'resources/list') return { resources: [] };
    if (method === 'prompts/list') return { prompts: [] };
    const err = new Error('Method not found: ' + method);
    err.code = -32601;
    throw err;
  }

  return {
    tools,
    handlers,
    handleRequest,
    close() {
      for (const key of Object.keys(backends)) {
        try { backends[key].close(); } catch { /* ignore */ }
      }
    },
  };
}

export function startServer() {
  const gateway = createGateway();
  const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
  let chain = Promise.resolve();

  function send(obj) {
    process.stdout.write(JSON.stringify(obj) + '\n');
  }

  async function processMessage(msg) {
    if (!msg || typeof msg !== 'object') return;
    const isNotification = msg.id === undefined || msg.id === null;
    if (isNotification) {
      if (msg.method === 'notifications/initialized' || msg.method === 'notifications/cancelled') return;
      return;
    }
    try {
      const result = await gateway.handleRequest(msg);
      send({ jsonrpc: '2.0', id: msg.id, result });
    } catch (err) {
      send({
        jsonrpc: '2.0',
        id: msg.id,
        error: {
          code: err && typeof err.code === 'number' ? err.code : -32603,
          message: err && err.message ? err.message : String(err),
        },
      });
    }
  }

  rl.on('line', (line) => {
    if (!line || !line.trim()) return;
    let msg;
    try { msg = JSON.parse(line); } catch {
      process.stderr.write('[docs-gateway] 忽略非 JSON 输入：' + line.slice(0, 200) + '\n');
      return;
    }
    chain = chain.then(() => processMessage(msg)).catch((err) => {
      process.stderr.write('[docs-gateway] 处理请求失败：' + (err && err.message ? err.message : String(err)) + '\n');
    });
  });

  function shutdown() {
    try { gateway.close(); } catch { /* ignore */ }
  }
  rl.on('close', () => {
    chain.finally(() => {
      shutdown();
      process.exit(0);
    });
  });
  process.on('SIGINT', () => { shutdown(); process.exit(0); });
  process.on('SIGTERM', () => { shutdown(); process.exit(0); });
  process.on('uncaughtException', (err) => {
    process.stderr.write('[docs-gateway] uncaughtException：' + (err && err.stack ? err.stack : String(err)) + '\n');
  });
  process.on('unhandledRejection', (err) => {
    process.stderr.write('[docs-gateway] unhandledRejection：' + (err && err.stack ? err.stack : String(err)) + '\n');
  });
}

startServer();
