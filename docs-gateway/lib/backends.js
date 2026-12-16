// 五个文档后端：社区 mcdk、网易官方 ModSDK、网易开发指南、微软 Learn、中文 Wiki。
// 全部懒启动；路径默认按仓库位置推导，可用 DOCS_GATEWAY_* 环境变量覆盖。
import fs from 'node:fs';
import * as path from 'node:path';
import { fileURLToPath } from 'node:url';
import { McpChild } from './mcp-client.js';

const HERE = path.dirname(fileURLToPath(import.meta.url));
export const REPO_ROOT = process.env.DOCS_GATEWAY_ROOT || path.resolve(HERE, '..', '..');
const NODE = process.env.DOCS_GATEWAY_NODE || process.execPath;

function pickFile(preferred, fallback) {
  if (preferred && fs.existsSync(preferred)) return preferred;
  return fallback;
}

export function createBackends() {
  const mcdkPython = pickFile(
    process.env.DOCS_GATEWAY_MCDK_PYTHON || path.join(REPO_ROOT, '.venv', 'Scripts', 'python.exe'),
    'python',
  );
  const modsdkPython = pickFile(
    process.env.DOCS_GATEWAY_MODSDK_PYTHON || path.join(REPO_ROOT, '.venv', 'Scripts', 'python.exe'),
    'python',
  );
  const mcdkBridge = process.env.DOCS_GATEWAY_MCDK_BRIDGE || path.join(REPO_ROOT, 'mcdk-cn-bridge', 'bridge.py');
  const mcdkExe = process.env.DOCS_GATEWAY_MCDK_EXE || path.join(REPO_ROOT, 'mcdk-assistant', 'mcdk-assistant.exe');
  const modsdkServer = process.env.DOCS_GATEWAY_MODSDK_SERVER || path.join(REPO_ROOT, 'modsdk_mcp_server', 'start_mcp.py');
  const guideServer = process.env.DOCS_GATEWAY_MCDEVDOCS_SERVER || path.join(REPO_ROOT, 'mcdevdocs-mcp', 'lib', 'server.js');
  const guideRoot = process.env.MCDEVDOCS_ROOT || path.join(REPO_ROOT, 'mcdevdocs-mcp', 'data');
  const mslearnServer = process.env.DOCS_GATEWAY_MSLEARN_SERVER || path.join(REPO_ROOT, 'mslearn-mcp', 'lib', 'server.js');
  const mslearnRoot = process.env.MSLEARN_ROOT || path.join(REPO_ROOT, 'mslearn-mcp', 'data');
  const wikiServer = process.env.DOCS_GATEWAY_MCWIKI_SERVER || path.join(REPO_ROOT, 'mcwiki-mcp', 'lib', 'server.js');

  return {
    mcdk: new McpChild('mcdk', {
      command: mcdkPython,
      args: [mcdkBridge],
      cwd: path.join(REPO_ROOT, 'mcdk-cn-bridge'),
      env: { MCDK_ASSISTANT_EXE: mcdkExe },
      timeoutMs: 180000,
    }),
    modsdk: new McpChild('modsdk', {
      command: modsdkPython,
      args: [modsdkServer],
      cwd: path.join(REPO_ROOT, 'modsdk_mcp_server'),
      env: { PYTHONUTF8: '1', PYTHONIOENCODING: 'utf-8' },
      timeoutMs: 120000,
    }),
    guide: new McpChild('guide', {
      command: NODE,
      args: [guideServer],
      cwd: path.join(REPO_ROOT, 'mcdevdocs-mcp'),
      env: { MCDEVDOCS_ROOT: guideRoot },
      timeoutMs: 120000,
    }),
    mslearn: new McpChild('mslearn', {
      command: NODE,
      args: [mslearnServer],
      cwd: path.join(REPO_ROOT, 'mslearn-mcp'),
      env: {
        MSLEARN_ROOT: mslearnRoot,
        MSLEARN_LOCALE: process.env.MSLEARN_LOCALE || 'zh-cn',
      },
      timeoutMs: 180000,
    }),
    wiki: new McpChild('wiki', {
      command: NODE,
      args: [wikiServer],
      cwd: path.join(REPO_ROOT, 'mcwiki-mcp'),
      env: {},
      timeoutMs: 90000,
    }),
  };
}
