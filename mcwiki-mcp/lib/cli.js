#!/usr/bin/env node
/**
 * mcwiki-mcp 的本地子命令：
 *   mcwiki-mcp export <标题> [-o 文件] [--json] [--html] [--pageid N]
 */
import fs from 'node:fs/promises';
import path from 'node:path';
import { loadPage, summarize } from './page.js';

function usage() {
  return [
    '用法：mcwiki-mcp export <标题> [-o 文件] [--json] [--html] [--pageid N]',
    '  默认导出结构化文本（.txt）；--json 带元信息与正文；--html 导出原始 Parsoid HTML。',
    '  不写 -o 时文件名取条目名，写到当前目录。',
  ].join('\n');
}

export async function runCli(argv) {
  const [cmd, ...rest] = argv;
  if (!cmd || cmd === 'help' || cmd === '--help' || cmd === '-h') {
    console.log(usage());
    return;
  }
  if (cmd !== 'export') throw new Error('未知子命令：' + cmd + '\n' + usage());

  let out;
  let json = false;
  let html = false;
  let pageid;
  const words = [];
  for (let i = 0; i < rest.length; i += 1) {
    const a = rest[i];
    if (a === '-o' || a === '--out' || a === '--output') out = rest[++i];
    else if (a === '--json') json = true;
    else if (a === '--html') html = true;
    else if (a === '--pageid') pageid = Number(rest[++i]);
    else if (a.startsWith('-')) throw new Error('未知选项：' + a + '\n' + usage());
    else words.push(a);
  }
  const title = words.join(' ').trim();
  if (!title && pageid === undefined) throw new Error('需要标题或 --pageid\n' + usage());

  const page = await loadPage({ title, pageid });
  const ext = html ? '.html' : json ? '.json' : '.txt';
  const safe = String(page.title || title || 'page').replace(/[\\/:*?"<>|]/g, '_');
  const target = path.resolve(out || safe + ext);

  let content;
  if (html) {
    content = page.html;
  } else if (json) {
    content = JSON.stringify({
      title: page.title,
      pageid: page.pageid,
      chars: page.text.length,
      lines: page.lines.length,
      summary: summarize(page.lines),
      sections: page.sections.map((s) => ({ index: s.index, title: s.title, level: s.level, from: s.from, to: s.to })),
      infoboxes: page.infoboxes,
      text: page.text,
    }, null, 2) + '\n';
  } else {
    content = page.text + '\n';
  }

  await fs.mkdir(path.dirname(target), { recursive: true });
  await fs.writeFile(target, content, 'utf8');
  console.log('已导出：' + target + '（' + content.length + ' 字符' + (html ? '' : '，' + page.lines.length + ' 行') + '）');
}
