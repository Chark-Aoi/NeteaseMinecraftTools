// 四个来源的工具定义与命令分发：每个来源只暴露一个命令式工具。
import { tokenize, parseFlags, asBool, asString, asInt, oneOf } from './args.js';

function textOf(result) {
  if (!result) return '';
  if (typeof result === 'string') return result;
  const parts = [];
  for (const c of result.content || []) {
    if (c && c.type === 'text') parts.push(c.text == null ? '' : String(c.text));
    else if (c && c.type === 'image') parts.push('[image]');
    else if (c) parts.push(JSON.stringify(c));
  }
  if (!parts.length && result.structuredContent !== undefined) parts.push(JSON.stringify(result.structuredContent));
  return parts.join('\n');
}

function textResult(text, isError = false) {
  const r = { content: [{ type: 'text', text }] };
  if (isError) r.isError = true;
  return r;
}

function forward(result, label) {
  if (!result || !Array.isArray(result.content)) return textResult(textOf(result));
  if (result.isError) return textResult('[' + label + '] ' + textOf(result), true);
  return result;
}

async function call(backend, tool, params, label, opts) {
  let r;
  try {
    r = await backend.callTool(tool, params || {}, opts || {});
  } catch (err) {
    throw new Error(label + ' 调用 ' + tool + ' 失败：' + (err && err.message ? err.message : String(err)));
  }
  return forward(r, label);
}

async function safeText(backend, tool, params, opts) {
  try {
    const r = await backend.callTool(tool, params || {}, opts || {});
    const text = textOf(r);
    if (r && r.isError) return { ok: false, text };
    return { ok: true, text };
  } catch (err) {
    return { ok: false, text: (err && err.message) ? err.message : String(err) };
  }
}

function requirePositional(positional, usage) {
  const value = positional.join(' ').trim();
  if (!value) throw new Error('缺少参数，用法：' + usage);
  return value;
}

function takeString(flags, names) {
  for (const name of names) {
    if (flags[name] !== undefined) return asString(flags[name], name);
  }
  return undefined;
}

function takeBool(flags, names) {
  for (const name of names) {
    if (flags[name] !== undefined) return asBool(flags[name], true);
  }
  return undefined;
}

function ignoreCaseFlag(flags) {
  if (flags['case-sensitive'] !== undefined) return !asBool(flags['case-sensitive'], true);
  if (flags['ignore-case'] !== undefined) return asBool(flags['ignore-case'], true);
  return undefined;
}

function splitRaw(raw) {
  const trimmed = String(raw == null ? '' : raw).trim();
  if (!trimmed) throw new Error('需要 command，例如 "help"');
  const tokens = tokenize(trimmed);
  let cmd = (tokens.shift() || '').toLowerCase();
  if (cmd.startsWith('/')) cmd = cmd.slice(1);
  return { cmd, tokens };
}

// ---------------------------------------------------------------- 社区（mcdk）

const COMMUNITY_DESC = [
  '社区文档库（mcdk-assistant）。command 传 mcdk 原生命令（help 看完整帮助），或 "sapi ..." 走国际版 ScriptAPI 符号库。',
  '常用：help；api|event|enum <关键词>；wiki <英文关键词>（Bedrock Wiki，不是中文 wiki_docs）；dev <关键词>；qumod <关键词>；',
  'netease <关键词> / netease diff / netease jsonui；assets <关键词> [--bp|--rp]；all <关键词>；search <关键词>（等价 all）；',
  'read <文件路径> [--start N --end N]；list [目录]；modsdk-help。',
  'sapi：sapi help / sapi search "spawn entity" / sapi symbol Player / sapi module @minecraft/server。参数含空格用双引号。',
].join(' ');

const COMMUNITY_TOOL = {
  name: 'community_docs',
  description: COMMUNITY_DESC,
  inputSchema: {
    type: 'object',
    properties: {
      command: { type: 'string', description: 'mcdk 命令，如 "api GetPlayerPos"、"wiki minecraft:food"、"sapi help"' },
    },
    required: ['command'],
  },
};

function makeCommunity(backends) {
  async function handler(args) {
    const raw = String(args && args.command != null ? args.command : '').trim();
    if (!raw) throw new Error('需要 command，例如 "help" 或 "api GetPlayerPos"');
    const noSlash = raw.startsWith('/') ? raw.slice(1) : raw;
    const lower = noSlash.toLowerCase();
    if (lower === 'sapi') {
      return call(backends.mcdk, 'minecraft_sapi', { command: 'help' }, 'mcdk-sapi');
    }
    if (lower.startsWith('sapi ')) {
      const rest = noSlash.slice(5).trim();
      return call(backends.mcdk, 'minecraft_sapi', { command: rest || 'help' }, 'mcdk-sapi');
    }
    if (lower === 'search') {
      return call(backends.mcdk, 'minecraft_docs', { command: 'all' }, 'mcdk');
    }
    if (lower.startsWith('search ')) {
      const rest = noSlash.slice(7).trim();
      return call(backends.mcdk, 'minecraft_docs', { command: 'all ' + rest }, 'mcdk');
    }
    return call(backends.mcdk, 'minecraft_docs', { command: raw }, 'mcdk');
  }
  return { tool: COMMUNITY_TOOL, handler };
}

// ---------------------------------------------------------------- 中文 Wiki

const WIKI_DESC = [
  '中文 Minecraft Wiki（默认禁用；需按 README 配置后端数据源并设置 MCWIKI_ENABLED=1 后才可使用）。命令写在 command 字段：',
  'search <关键词> [--limit N]；open <标题> 或 open --pageid <id>；',
  'read <句柄> [章节标题] [--section 标题] [--from N] [--to N]；',
  'find <句柄> <字面量> [--limit N] [--context N] [--case-sensitive] [--per-line]；help。',
  '先用 search 找条目，open 拿句柄（#1 这类），再 read/find。注意：Bedrock Wiki 在 community_docs 的 wiki 子命令里。',
].join(' ');

const WIKI_HELP = [
  'wiki_docs — 中文 Minecraft Wiki（默认禁用，需先配置 MCWIKI_ENABLED 与 MCWIKI_API）',
  '用法：command="<子命令> ..."',
  '  search <关键词...> [--limit 1..20]        全文搜索，返回标题/pageid/大小',
  '  open <标题...> | open --pageid <id>       打开条目 → 句柄 + 章节大纲',
  '  read <句柄> [章节...] [--section 标题] [--from N] [--to N]',
  '  find <句柄> <字面量...> [--limit 1..50] [--context 0..5] [--case-sensitive] [--per-line]',
  '  help',
  '该后端默认禁用：请先按 README 确认站点条款、robots 与许可，在后端配置 MCWIKI_ENABLED=1 和 API 地址。',
  '参数含空格用引号；章节也可以用引号写在句柄后面。',
].join('\n');

const WIKI_TOOL = {
  name: 'wiki_docs',
  description: WIKI_DESC,
  inputSchema: {
    type: 'object',
    properties: {
      command: { type: 'string', description: 'wiki 命令，如 "search 红石比较器"、"open 红石比较器"、"read #1 获取"、"find #1 充能"' },
    },
    required: ['command'],
  },
};

function makeWiki(backends) {
  async function handler(args) {
    const raw = String(args && args.command != null ? args.command : '').trim();
    if (!raw) throw new Error('需要 command，例如 "search 红石比较器" 或 "help"');
    const tokens = tokenize(raw);
    let cmd = (tokens.shift() || '').toLowerCase();
    if (cmd.startsWith('/')) cmd = cmd.slice(1);
    if (!cmd || cmd === 'help' || cmd === '-h' || cmd === '--help') return textResult(WIKI_HELP);
    const { positional, flags } = parseFlags(tokens, ['case-sensitive', 'per-line', 'help']);
    if (flags.help) return textResult(WIKI_HELP);

    if (cmd === 'search') {
      const query = requirePositional(positional, 'search <关键词> [--limit N]');
      const params = { query };
      const limit = asInt(flags.limit, 'limit', { min: 1, max: 20 });
      if (limit !== null) params.limit = limit;
      return call(backends.wiki, 'mcwiki_search', params, 'wiki');
    }
    if (cmd === 'open') {
      const params = {};
      if (flags.pageid !== undefined) {
        const pageid = asInt(flags.pageid, 'pageid', { min: 1 });
        if (pageid === null) throw new Error('--pageid 需要一个数字');
        params.pageid = pageid;
      } else {
        params.title = requirePositional(positional, 'open <标题> | open --pageid <id>');
      }
      return call(backends.wiki, 'mcwiki_open', params, 'wiki');
    }
    if (cmd === 'read') {
      const pos = positional.slice();
      const handle = pos.shift();
      if (!handle) throw new Error('用法：read <句柄> [章节] [--section 标题] [--from N] [--to N]');
      const params = { handle };
      let section = asString(flags.section, 'section');
      if (section === undefined && pos.length) section = pos.join(' ');
      if (section) params.section = section;
      const from = asInt(flags.from, 'from', { min: 1 });
      const to = asInt(flags.to, 'to', { min: 1 });
      if (from !== null) params.from = from;
      if (to !== null) params.to = to;
      if (params.from !== undefined && params.to !== undefined && params.to < params.from) {
        throw new Error('行范围无效：' + params.from + '-' + params.to);
      }
      return call(backends.wiki, 'mcwiki_read', params, 'wiki');
    }
    if (cmd === 'find') {
      const pos = positional.slice();
      const handle = pos.shift();
      const pattern = pos.join(' ').trim();
      if (!handle || !pattern) throw new Error('用法：find <句柄> <字面量> [--limit N] [--context N] [--case-sensitive] [--per-line]');
      const params = { handle, pattern };
      const limit = asInt(flags.limit, 'limit', { min: 1, max: 50 });
      const context = asInt(flags.context, 'context', { min: 0, max: 5 });
      if (limit !== null) params.limit = limit;
      if (context !== null) params.context = context;
      const ignoreCase = ignoreCaseFlag(flags);
      if (ignoreCase !== undefined) params.ignoreCase = ignoreCase;
      if (flags['per-line'] !== undefined) params.perLine = asBool(flags['per-line'], true);
      return call(backends.wiki, 'mcwiki_find', params, 'wiki');
    }
    throw new Error('未知命令：' + cmd + '。可用：search / open / read / find / help');
  }
  return { tool: WIKI_TOOL, handler };
}

// ---------------------------------------------------------------- 微软 Learn

const MS_DESC = [
  '微软 Minecraft Creator 文档（本地镜像缓存；数据源地址需按 README 自行配置；默认不自动联网）。',
  '命令：search <关键词> [--limit N]；open <页面路径>；',
  'read <句柄> [章节] [--section 标题] [--from N] [--to N]（每次最多 400 行）；',
  'find <句柄> <字面量> [--limit N] [--context N] [--case-sensitive] [--per-line]；',
  'list [过滤词] [--prefix 路径] [--limit N]；sync [--full] [--force] [--concurrency N]；status；help。',
  '先 search 找路径，open 拿句柄，再 read/find。',
].join(' ');

const MS_HELP = [
  'microsoft_docs — 微软 Minecraft Creator 文档（Microsoft Learn）',
  '用法：command="<子命令> ..."',
  '  search <关键词...> [--limit 1..50]          本地索引搜索',
  '  open <页面路径>                            打开页面 → 句柄 + 章节大纲',
  '  read <句柄> [章节...] [--section 标题] [--from N] [--to N]',
  '  find <句柄> <字面量...> [--limit 1..50] [--context 0..5] [--case-sensitive] [--per-line]',
  '  list [过滤词] [--filter 词] [--prefix 路径] [--limit 1..1000]',
  '  sync [--full] [--force] [--concurrency 1..2]    手动校验目录/页面（需先配置数据源；单次最多 100 页）',
  '  status                                      缓存页数、数据年龄',
  '  help',
  '每次 read 最多 400 行；返回 nextFrom 时从那里接着读。',
].join('\n');

const MS_TOOL = {
  name: 'microsoft_docs',
  description: MS_DESC,
  inputSchema: {
    type: 'object',
    properties: {
      command: { type: 'string', description: '微软文档命令，如 "search 自定义武器"、"open scriptapi/minecraft/server/world"、"read #1 --from 1 --to 80"' },
    },
    required: ['command'],
  },
};

function makeMicrosoft(backends) {
  async function handler(args) {
    const raw = String(args && args.command != null ? args.command : '').trim();
    if (!raw) throw new Error('需要 command，例如 "search 自定义武器" 或 "help"');
    const tokens = tokenize(raw);
    let cmd = (tokens.shift() || '').toLowerCase();
    if (cmd.startsWith('/')) cmd = cmd.slice(1);
    if (!cmd || cmd === 'help' || cmd === '-h' || cmd === '--help') return textResult(MS_HELP);
    const { positional, flags } = parseFlags(tokens, ['full', 'force', 'case-sensitive', 'per-line', 'help']);
    if (flags.help) return textResult(MS_HELP);

    if (cmd === 'search') {
      const query = requirePositional(positional, 'search <关键词> [--limit N]');
      const params = { query };
      const limit = asInt(flags.limit, 'limit', { min: 1, max: 50 });
      if (limit !== null) params.limit = limit;
      return call(backends.mslearn, 'mslearn_search', params, 'mslearn');
    }
    if (cmd === 'open') {
      let page = takeString(flags, ['path']);
      if (page === undefined) page = requirePositional(positional, 'open <页面路径>');
      return call(backends.mslearn, 'mslearn_open', { path: page }, 'mslearn');
    }
    if (cmd === 'read') {
      const pos = positional.slice();
      const handle = pos.shift();
      if (!handle) throw new Error('用法：read <句柄> [章节] [--section 标题] [--from N] [--to N]');
      const params = { handle };
      let section = asString(flags.section, 'section');
      if (section === undefined && pos.length) section = pos.join(' ');
      if (section) params.section = section;
      const from = asInt(flags.from, 'from', { min: 1 });
      const to = asInt(flags.to, 'to', { min: 1 });
      if (from !== null) params.from = from;
      if (to !== null) params.to = to;
      if (params.from !== undefined && params.to !== undefined && params.to < params.from) {
        throw new Error('行范围无效：' + params.from + '-' + params.to);
      }
      return call(backends.mslearn, 'mslearn_read', params, 'mslearn');
    }
    if (cmd === 'find') {
      const pos = positional.slice();
      const handle = pos.shift();
      const pattern = pos.join(' ').trim();
      if (!handle || !pattern) throw new Error('用法：find <句柄> <字面量> [--limit N] [--context N] [--case-sensitive] [--per-line]');
      const params = { handle, pattern };
      const limit = asInt(flags.limit, 'limit', { min: 1, max: 50 });
      const context = asInt(flags.context, 'context', { min: 0, max: 5 });
      if (limit !== null) params.limit = limit;
      if (context !== null) params.context = context;
      const ignoreCase = ignoreCaseFlag(flags);
      if (ignoreCase !== undefined) params.ignoreCase = ignoreCase;
      if (flags['per-line'] !== undefined) params.perLine = asBool(flags['per-line'], true);
      return call(backends.mslearn, 'mslearn_find', params, 'mslearn');
    }
    if (cmd === 'list') {
      const params = {};
      let filter = takeString(flags, ['filter']);
      if (filter === undefined) filter = positional.join(' ').trim();
      if (filter) params.filter = filter;
      const prefix = takeString(flags, ['prefix']);
      if (prefix) params.prefix = prefix;
      const limit = asInt(flags.limit, 'limit', { min: 1, max: 1000 });
      if (limit !== null) params.limit = limit;
      return call(backends.mslearn, 'mslearn_list', params, 'mslearn');
    }
    if (cmd === 'sync') {
      const params = {};
      if (flags.full !== undefined) params.full = asBool(flags.full, true);
      if (flags.force !== undefined) params.force = asBool(flags.force, true);
      const concurrency = asInt(flags.concurrency, 'concurrency', { min: 1, max: 2 });
      if (concurrency !== null) params.concurrency = concurrency;
      return call(backends.mslearn, 'mslearn_sync', params, 'mslearn', { timeoutMs: 600000, retries: 0 });
    }
    if (cmd === 'status') {
      return call(backends.mslearn, 'mslearn_status', {}, 'mslearn');
    }
    throw new Error('未知命令：' + cmd + '。可用：search / open / read / find / list / sync / status / help');
  }
  return { tool: MS_TOOL, handler };
}

// ---------------------------------------------------------------- 网易

const NETEASE_DESC = [
  '网易文档（官方 ModSDK 3.10 / BE 1.21.130 离线快照 + 开发指南 154 篇本地镜像缓存；指南需手动同步）。',
  '命令：search <关键词> [--limit N]（同时搜 API/事件索引、官方文档、开发指南，每源默认 3 条）；',
  'api <关键词> [--type all|api|event]；docs <关键词> [--exact]；detail <API/事件名>；file <路径>；section <路径> <章节>；tree <路径>；doclist；browse [分类]；',
  'version [--query ...] [--section ...] [--details]；guidance <目标> [--domain --side --version --max]；',
  'components <关键词> / component <id> / complist [--type ...]；practice [分类]；pattern [名称]；',
  'guide search|open|read|find|list|sync|status ...；reload；help。',
].join(' ');

const NETEASE_HELP = [
  'netease_docs — 网易文档网关（官方 ModSDK 快照 + 开发指南）',
  '用法：command="<子命令> ..."',
  '',
  '【统一搜索】',
  '  search <关键词...> [--limit 1..20]          同时搜 API/事件索引、官方文档、开发指南（每源默认 3 条）',
  '',
  '【官方 ModSDK（3.10 / BE 1.21.130 离线快照）】',
  '  api <关键词...> [--type all|api|event] [--limit N]',
  '  docs <关键词...> [--limit N] [--exact]',
  '  detail <API 或事件名>                       完整签名、说明、示例',
  '  file <文档路径>                             读文档（大文档会返回目录）',
  '  section <文档路径> <章节标题>               读指定章节',
  '  tree <文档路径>                             文档章节目录',
  '  doclist                                     列出全部官方文档',
  '  browse [分类路径] [--type all|api|event]     按分类浏览 API/事件（不传分类返回目录树）',
  '  version [--section ...] [--operation all|added|removed|changed] [--query ...] [--offset N] [--limit 1..50] [--details]',
  '  guidance <目标...> [--domain ...] [--side ...] [--version ...] [--max 1..12]',
  '  components <关键词...> [--type all|item|block|entity|netease]',
  '  component <组件 ID>；complist [--type all|item|block|entity|netease_item|netease_block]',
  '  practice [分类]；pattern [名称]',
  '  reload                                      重新加载官方文档',
  '',
  '【开发指南（154 篇本地镜像，手动同步）】',
  '  guide search <关键词...> [--limit 1..30]',
  '  guide open <页面路径>',
  '  guide read <句柄|页面路径> [章节...] [--section 标题] [--from N] [--to N]',
  '  guide find <句柄|页面路径> <字面量...> [--limit N] [--context N] [--case-sensitive]',
  '  guide list [过滤词]；guide sync [--force]（手动同步，需先配置数据源）；guide status',
  '',
  '参数含空格用引号；官方文档与开发指南是两个独立后端，搜索时会合并展示。',
].join('\n');

const NETEASE_TOOL = {
  name: 'netease_docs',
  description: NETEASE_DESC,
  inputSchema: {
    type: 'object',
    properties: {
      command: { type: 'string', description: '网易文档命令，如 "search 自定义武器"、"api GetPlayerPos"、"detail SpawnItemToPlayerInv"、"guide search 自定义武器"' },
    },
    required: ['command'],
  },
};

const GUIDANCE_DOMAINS = ['auto', 'python', 'architecture', 'api_event', 'json_content', 'json_ui', 'performance', 'multiplayer'];
const GUIDANCE_SIDES = ['auto', 'client', 'server', 'common', 'cross_side'];
const PRACTICE_CATEGORIES = ['all', 'python27_compatibility', 'client_server_separation', 'performance', 'ui_development', 'modsdk_38_migration', 'modsdk_39_migration', 'modsdk_310_migration'];
const VERSION_SECTIONS = ['overview', 'api', 'event', 'enum', 'documents', 'release_notes', 'repository_reconciliation'];
const VERSION_OPERATIONS = ['all', 'added', 'removed', 'changed'];

function makeNetease(backends) {
  async function handleGuide(tokens) {
    const sub = (tokens.shift() || '').toLowerCase();
    if (!sub || sub === 'help' || sub === '-h' || sub === '--help') return textResult(NETEASE_HELP);
    const { positional, flags } = parseFlags(tokens, ['case-sensitive', 'per-line', 'force', 'help']);
    if (flags.help) return textResult(NETEASE_HELP);

    if (sub === 'search') {
      const query = requirePositional(positional, 'guide search <关键词> [--limit N]');
      const params = { query };
      const limit = asInt(flags.limit, 'limit', { min: 1, max: 30 });
      if (limit !== null) params.limit = limit;
      return call(backends.guide, 'mcdevdocs_search', params, 'guide');
    }
    if (sub === 'open') {
      let page = takeString(flags, ['path']);
      if (page === undefined) page = requirePositional(positional, 'guide open <页面路径>');
      return call(backends.guide, 'mcdevdocs_open', { path: page }, 'guide');
    }
    if (sub === 'read') {
      const pos = positional.slice();
      const ref = pos.shift();
      if (!ref) throw new Error('用法：guide read <句柄|页面路径> [章节] [--section 标题] [--from N] [--to N]');
      const params = ref.startsWith('#') ? { handle: ref } : { path: ref };
      let section = asString(flags.section, 'section');
      if (section === undefined && pos.length) section = pos.join(' ');
      if (section) params.section = section;
      const from = asInt(flags.from, 'from', { min: 1 });
      const to = asInt(flags.to, 'to', { min: 1 });
      if (from !== null) params.from = from;
      if (to !== null) params.to = to;
      if (params.from !== undefined && params.to !== undefined && params.to < params.from) {
        throw new Error('行范围无效：' + params.from + '-' + params.to);
      }
      return call(backends.guide, 'mcdevdocs_read', params, 'guide');
    }
    if (sub === 'find') {
      const pos = positional.slice();
      const ref = pos.shift();
      const pattern = pos.join(' ').trim();
      if (!ref || !pattern) throw new Error('用法：guide find <句柄|页面路径> <字面量> [--limit N] [--context N] [--case-sensitive]');
      const params = ref.startsWith('#') ? { handle: ref, pattern } : { path: ref, pattern };
      const limit = asInt(flags.limit, 'limit', { min: 1, max: 50 });
      const context = asInt(flags.context, 'context', { min: 0, max: 5 });
      if (limit !== null) params.limit = limit;
      if (context !== null) params.context = context;
      const ignoreCase = ignoreCaseFlag(flags);
      if (ignoreCase !== undefined) params.ignoreCase = ignoreCase;
      return call(backends.guide, 'mcdevdocs_find', params, 'guide');
    }
    if (sub === 'list') {
      const params = {};
      let filter = takeString(flags, ['filter']);
      if (filter === undefined) filter = positional.join(' ').trim();
      if (filter) params.filter = filter;
      return call(backends.guide, 'mcdevdocs_list', params, 'guide');
    }
    if (sub === 'sync') {
      const params = { force: asBool(flags.force, false) };
      return call(backends.guide, 'mcdevdocs_sync', params, 'guide', { timeoutMs: 300000, retries: 0 });
    }
    if (sub === 'status') {
      return call(backends.guide, 'mcdevdocs_status', {}, 'guide');
    }
    throw new Error('未知 guide 子命令：' + sub + '。可用：search / open / read / find / list / sync / status / help');
  }

  async function handler(args) {
    const raw = String(args && args.command != null ? args.command : '').trim();
    if (!raw) throw new Error('需要 command，例如 "search 自定义武器" 或 "help"');
    const { cmd, tokens } = splitRaw(raw);
    if (!cmd || cmd === 'help' || cmd === '-h' || cmd === '--help') return textResult(NETEASE_HELP);
    if (cmd === 'guide') return handleGuide(tokens);
    const { positional, flags } = parseFlags(tokens, ['details', 'include-details', 'include_details', 'exact', 'force', 'help']);
    if (flags.help) return textResult(NETEASE_HELP);

    if (cmd === 'search') {
      const query = requirePositional(positional, 'search <关键词> [--limit N]');
      const limit = asInt(flags.limit, 'limit', { min: 1, max: 20, fallback: 3 });
      const [api, docs, guide] = await Promise.all([
        safeText(backends.modsdk, 'search_api', { query, entry_type: 'all', limit }),
        safeText(backends.modsdk, 'search_docs', { query, limit }),
        safeText(backends.guide, 'mcdevdocs_search', { query, limit }),
      ]);
      const out = [
        '搜索「' + query + '」：每个来源最多 ' + limit + ' 条',
        '=== 官方 API/事件索引（search_api） ===',
        api.text || '（无输出）',
        '=== 官方 ModSDK 文档（search_docs） ===',
        docs.text || '（无输出）',
        '=== 开发指南（mcdevdocs） ===',
        guide.text || '（无输出）',
      ].join('\n\n');
      const okCount = (api.ok ? 1 : 0) + (docs.ok ? 1 : 0) + (guide.ok ? 1 : 0);
      return textResult(out, okCount === 0);
    }
    if (cmd === 'api') {
      const query = requirePositional(positional, 'api <关键词> [--type all|api|event] [--limit N]');
      const params = { query };
      const type = oneOf(takeString(flags, ['type', 'entry-type']), ['all', 'api', 'event'], 'type');
      if (type !== undefined) params.entry_type = type;
      const limit = asInt(flags.limit, 'limit', { min: 1, max: 30 });
      if (limit !== null) params.limit = limit;
      return call(backends.modsdk, 'search_api', params, 'modsdk');
    }
    if (cmd === 'docs') {
      const query = requirePositional(positional, 'docs <关键词> [--limit N] [--exact]');
      const params = { query };
      const limit = asInt(flags.limit, 'limit', { min: 1, max: 30 });
      if (limit !== null) params.limit = limit;
      let fuzzy = takeBool(flags, ['fuzzy']);
      if (flags.exact !== undefined) fuzzy = !asBool(flags.exact, true);
      if (fuzzy !== undefined) params.fuzzy = fuzzy;
      return call(backends.modsdk, 'search_docs', params, 'modsdk');
    }
    if (cmd === 'detail') {
      const name = requirePositional(positional, 'detail <API 或事件名>');
      return call(backends.modsdk, 'get_api_detail', { name }, 'modsdk');
    }
    if (cmd === 'file') {
      let filepath = takeString(flags, ['path', 'file']);
      if (filepath === undefined) filepath = requirePositional(positional, 'file <文档路径>');
      return call(backends.modsdk, 'get_document', { filepath }, 'modsdk');
    }
    if (cmd === 'section') {
      const pos = positional.slice();
      let filepath = takeString(flags, ['path', 'file']);
      if (filepath === undefined) filepath = pos.shift();
      let title = takeString(flags, ['title', 'section']);
      if (title === undefined) title = pos.join(' ');
      filepath = (filepath || '').trim();
      title = (title || '').trim();
      if (!filepath || !title) throw new Error('用法：section <文档路径> <章节标题>');
      return call(backends.modsdk, 'get_document_section', { filepath, section_title: title }, 'modsdk');
    }
    if (cmd === 'tree') {
      let filepath = takeString(flags, ['path', 'file']);
      if (filepath === undefined) filepath = requirePositional(positional, 'tree <文档路径>');
      return call(backends.modsdk, 'get_document_structure', { filepath }, 'modsdk');
    }
    if (cmd === 'doclist' || cmd === 'list') {
      return call(backends.modsdk, 'list_documents', {}, 'modsdk');
    }
    if (cmd === 'browse' || cmd === 'category') {
      let category = takeString(flags, ['category']);
      if (category === undefined) category = positional.join(' ').trim();
      const params = {};
      if (category) params.category = category;
      const type = oneOf(takeString(flags, ['type', 'entry-type']), ['all', 'api', 'event'], 'type');
      if (type !== undefined) params.entry_type = type;
      return call(backends.modsdk, 'browse_api_category', params, 'modsdk');
    }
    if (cmd === 'version') {
      const params = {};
      const section = oneOf(asString(flags.section, 'section'), VERSION_SECTIONS, 'section');
      if (section !== undefined) params.section = section;
      const operation = oneOf(asString(flags.operation, 'operation'), VERSION_OPERATIONS, 'operation');
      if (operation !== undefined) params.operation = operation;
      const query = asString(flags.query, 'query');
      if (query !== undefined) params.query = query;
      const offset = asInt(flags.offset, 'offset', { min: 0 });
      if (offset !== null) params.offset = offset;
      const limit = asInt(flags.limit, 'limit', { min: 1, max: 50 });
      if (limit !== null) params.limit = limit;
      const details = takeBool(flags, ['details', 'include-details', 'include_details']);
      if (details !== undefined) params.include_details = details;
      return call(backends.modsdk, 'get_version_changes', params, 'modsdk');
    }
    if (cmd === 'guidance') {
      let goal = takeString(flags, ['goal']);
      if (goal === undefined) goal = positional.join(' ').trim();
      if (!goal) throw new Error('用法：guidance <目标> [--domain ...] [--side ...] [--version ...] [--max N]');
      const params = { goal };
      const domain = oneOf(takeString(flags, ['domain']), GUIDANCE_DOMAINS, 'domain');
      if (domain !== undefined) params.domain = domain;
      const side = oneOf(takeString(flags, ['side']), GUIDANCE_SIDES, 'side');
      if (side !== undefined) params.side = side;
      let targetVersion = takeString(flags, ['version']);
      if (targetVersion === undefined) targetVersion = takeString(flags, ['target-version']);
      if (targetVersion !== undefined) params.target_version = targetVersion;
      const maxRules = asInt(flags.max !== undefined ? flags.max : flags['max-rules'], 'max', { min: 1, max: 12 });
      if (maxRules !== null) params.max_rules = maxRules;
      return call(backends.modsdk, 'get_development_guidance', params, 'modsdk');
    }
    if (cmd === 'components') {
      const query = requirePositional(positional, 'components <关键词> [--type all|item|block|entity|netease]');
      const params = { query };
      const type = oneOf(takeString(flags, ['type', 'component-type']), ['all', 'item', 'block', 'entity', 'netease'], 'type');
      if (type !== undefined) params.component_type = type;
      return call(backends.modsdk, 'search_components', params, 'modsdk');
    }
    if (cmd === 'component') {
      let id = takeString(flags, ['id']);
      if (id === undefined) id = requirePositional(positional, 'component <组件 ID>');
      return call(backends.modsdk, 'get_component_details', { component_id: id }, 'modsdk');
    }
    if (cmd === 'complist') {
      let type = takeString(flags, ['type', 'component-type']);
      if (type === undefined) type = positional.join(' ').trim();
      if (!type) type = 'all';
      type = oneOf(type, ['all', 'item', 'block', 'entity', 'netease_item', 'netease_block'], 'type');
      return call(backends.modsdk, 'list_components', { component_type: type }, 'modsdk');
    }
    if (cmd === 'practice') {
      let category = takeString(flags, ['category']);
      if (category === undefined) category = positional.join(' ').trim();
      if (!category) category = 'all';
      category = oneOf(category, PRACTICE_CATEGORIES, 'category');
      return call(backends.modsdk, 'get_best_practices', { category }, 'modsdk');
    }
    if (cmd === 'pattern') {
      let name = takeString(flags, ['name', 'pattern']);
      if (name === undefined) name = positional.join(' ').trim();
      return call(backends.modsdk, 'get_architecture_pattern', name ? { pattern_name: name } : {}, 'modsdk');
    }
    if (cmd === 'reload') {
      return call(backends.modsdk, 'reload_documents', {}, 'modsdk');
    }
    throw new Error('未知命令：' + cmd + '。可用：search / api / docs / detail / file / section / tree / doclist / browse / version / guidance / components / component / complist / practice / pattern / guide / reload / help');
  }

  return { tool: NETEASE_TOOL, handler };
}

// ---------------------------------------------------------------- 工具表

export function createSources(backends) {
  const sources = [
    makeCommunity(backends),
    makeNetease(backends),
    makeMicrosoft(backends),
    makeWiki(backends),
  ];
  const tools = [];
  const handlers = {};
  for (const s of sources) {
    tools.push(s.tool);
    handlers[s.tool.name] = s.handler;
  }
  return { tools, handlers };
}
