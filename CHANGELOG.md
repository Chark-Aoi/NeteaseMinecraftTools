# 变更记录

格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [Unreleased]

### Added

- `CONTRIBUTING.md`、`SECURITY.md`、`CHANGELOG.md` 与 `.github/` 下的 Issue / PR 模板。
- `tools/check_deps.py`：仓库自检脚本，检查 requirements 解析、README 内链、占位符残留、submodule 初始化状态。
- `docs/completion-diff/`：三份 SDK 比对报告的正式归档（`sdk-diff.md`、`docs-coverage.md`、`undocumented-apis.md`）与生成脚本 `inventory.py`。（三份报告与脚本已于 2026-12-18 删除，仅保留 `whitelisted-apis.md`）
- 把两个 ModSDK 补全库随仓库入库：`.venv/Lib/site-packages/` 下的 `mc-netease-sdk-nyrev` 3.10.0.81447 与 `.venv27/Lib/site-packages/` 下的 `mc-netease-sdk` 3.10.0.81573（各带 `dist-info` 元数据与许可）；虚拟环境的其余内容仍排除，`.venv27/.gitignore` 改为只放行这两个包。

### Changed

- 文档后端按“本地镜像”口径改造：抓取代码移除上游数据源 URL，默认不自动同步，加入请求间隔、并发、单次页数与进程请求上限；`mcwiki-mcp` 默认禁用并移除 REST 辅助函数，同时更新 README、组件文档与 `DISCLAIMER.md`。
- 记录 `mslearn-mcp` 的公开上游仓库 MicrosoftDocs/minecraft-creator 及 CC BY 4.0 / MIT 许可信息。
- `THIRD_PARTY_NOTICES.md` 扩写为完整登记表：按「随仓库分发 / 本地自备 / 仅作文档来源」三档，逐项记录来源、固定提交、版权、许可与使用方式。
- `qu_mod_libs`、`mcdk-mcp-tracy`、`refs/arrisFarmersDelight`、`refs/netease-recipe-viewer`、`refs/neteaseOpenTrackingTrail` 改为 git submodule，克隆后需 `git submodule update --init --recursive`。
- `refs/` 不再整体忽略，只保留 `refs/pngquant/`（GPL-3.0+ 二进制，不分发）。
- `README.md` 增加 submodule 表、`.venv27/` 说明、文档成果表，以及「不要提交缓存」「报告口径」两条约定。
- `check_deps.py` 从 `_stage/` 移入 `tools/` 并纳入版本管理，修掉 Windows 上按 GBK 读取 UTF-8 `requirements.txt` 导致的 `UnicodeDecodeError`。
- 三个 `package.json` 补齐 `repository` / `author` / `bugs` 字段。

### Fixed

- `tools/check_deps.py` 在中文 Windows 上无法解析 `requirements.txt` 的问题。

## [0.1.0] - 2026-12-16

### Added

- 初始工作区：docs-gateway 与 5 个文档后端、modsdk-facade、qumod-fetch、mcdk-cn-bridge。
- 本地工具：uvtool（模型六视图渲染）、pxkit（字符网格像素画）、shaderlab（GLSL 离线检查与 Mali 成本估算）。
- 根 `requirements.txt` 聚合 Python 依赖，MIT 许可，第三方声明见 `THIRD_PARTY_NOTICES.md`。