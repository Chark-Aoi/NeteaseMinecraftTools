# 贡献指南

## 这个仓库是什么

网易 Minecraft 开发的 MCP 封装与本地工具集合：把官方文档、社区文档、Microsoft Learn、Minecraft Wiki 收敛成统一的 MCP 工具，另带若干离线工具（模型视图渲染、像素画、shader 检查）。

**它不包含游戏本体，也不包含 ModSDK 运行时。** 仓库内随带的内容只有一组 MCP/工具代码、submodule，以及两个用于比对的 ModSDK 补全库（MIT，放在 `.venv/` 与 `.venv27/` 的 `site-packages` 下）；其余第三方依赖不入库。相关边界见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

## 提交前自检

在仓库根执行：

```bash
python tools/check_deps.py
```

它会检查四件事：requirements.txt 能否解析、README 内链是否有效、是否残留占位符、submodule 是否已初始化。全部通过时最后一行输出 `OK`，退出码 0。

另外：

- 改到某个子项目时，在该目录跑一次它的启动命令（见各目录 README 的「入口」）。
- 改到 `tools/` 下的脚本时，至少用样例数据跑通一次，不要只做语法检查。
- 提交前 `git diff --check`，避免尾随空格与冲突标记。

## 提交信息

沿用现有的前缀风格，一句话说清改了什么：

```
feat: 给 docs-gateway 增加 xxx 后端
fix: 修 mcwiki-mcp 在重定向时的缓存键
docs: 补 JEI 指南第 3 节的出处
chore: 更新 requirements
```

## 不要提交的东西

| 路径 | 原因 |
|---|---|
| `mcdevdocs-mcp/data/`、`mslearn-mcp/data/`、`mcdk-cn-bridge/cache/` | 抓取到的第三方文档正文，含 CC BY-NC-SA / CC BY 4.0 内容 |
| `.venv/`、`.venv27/` | 本地环境，体积大且与机器绑定 |
| `modsdk_mcp_server/`、`mcdk-assistant/` | 大块第三方依赖，按 README 的「本地配套」自行获取 |
| `ModPC-MCP-Tool/` | 上游未声明许可证，不引入 |
| `_stage/`、`_gitbackup/` | 临时资源与备份 |

`.gitignore` 已经覆盖上述路径；如果发现某个该忽略的目录出现在 `git status` 里，请先修 `.gitignore` 而不是 `git add -f`。

## 引入新的第三方内容

1. 先确认上游许可；**没有许可证的一律不引入**。
2. 优先用 submodule 固定到具体提交，而不是把文件拷进来。
3. 在 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) 对应章节补一条：来源、固定提交、版权、许可、使用方式、是否随仓库分发。
4. 如果只在文档里引用上游实现（反推接口、改写示例），在**对应段落就近**标注出处，不要只写在总声明里。

## 文档风格

- 中文正文，技术名词保留英文原文。
- 代码块标明语言；命令给出可直接复制的完整形式（含工作目录）。
- 凡是推断而非来自官方文档的结论，正文里标出来。

## 报告问题

- 功能缺陷与功能请求：走 [Issue 模板](.github/ISSUE_TEMPLATE/bug_report.md)。
- 安全相关问题：不要开公开 Issue，见 [SECURITY.md](SECURITY.md)。