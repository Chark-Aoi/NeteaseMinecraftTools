# 第三方声明

本仓库自身的代码采用 [MIT License](LICENSE)，Copyright (c) 2026 Chark-Aoi。

下面逐项登记仓库内出现或依赖的第三方内容：来源、版权、许可、使用方式，以及是否随本仓库分发。

判定口径只有一条：**随本仓库分发的内容必须保留其原始许可与版权声明；不随本仓库分发的内容在 README 里写清获取方式，不复制其代码。**

---

## 一、随本仓库分发

以下内容随本仓库分发，原始许可与版权声明一并保留：

- **git submodule**：`qu_mod_libs`、`mcdk-mcp-tracy`、`refs/*`，各自保留上游 `LICENSE` 文件；submodule 只记录上游提交号，不复制上游历史。
- **ModSDK 补全库**：`.venv/Lib/site-packages/` 下的 `mc-netease-sdk-nyrev` 与 `.venv27/Lib/site-packages/` 下的 `mc-netease-sdk`，以文件形式直接入库（仅补全库包本身与其 `dist-info` 元数据），虚拟环境的其余依赖不入库。

### qu_mod_libs

- 来源：https://gitee.com/bili_zero123/qu_mod_libs.git
- 固定提交：`a07430aaaa6dce5f1ef68de3fda52ea4b9366c2c`
- 版权：Copyright (c) 2024, Zero123
- 许可：BSD 3-Clause License（全文见 [qu_mod_libs/LICENSE](qu_mod_libs/LICENSE)）
- 使用方式：原样引入，未修改。`qumod-fetch` 从这里取 `Scripts/QuModLibs` 拷进行为包。

### mcdk-mcp-tracy

- 来源：https://github.com/lovelyXiaoQi/mcdk-mcp-tracy.git
- 固定提交：`be5e78616d49f3fbd0dbcc785fc07ee1419c844c`
- 版权：Copyright (c) 2026 lovely_xiaoqi
- 许可：MIT License（全文见 [mcdk-mcp-tracy/LICENSE](mcdk-mcp-tracy/LICENSE)）
- 使用方式：原样引入，未修改。作为 `tracy_*` 系列 MCP 工具的后端。

### refs/arrisFarmersDelight

- 来源：https://github.com/ArrisTeam/arrisFarmersDelight（本地 remote 经 gh-proxy 镜像）
- 固定提交：`9dd2a917f326e985340072e08d0a86eaa4c1325a`
- 版权：Copyright (c) 2025 lovely_xiaoqi
- 许可：MIT License（全文见 [refs/arrisFarmersDelight/LICENSE](refs/arrisFarmersDelight/LICENSE)）
- 使用方式：只读参考。`docs/JEI接口接入指南.md` 从该项目源码反推接口并改写示例，不是逐字复制。

### refs/netease-recipe-viewer

- 来源：https://github.com/Nothing-cell-bit/netease-recipe-viewer（本地 remote 经 gh-proxy 镜像）
- 固定提交：`87b0c477fd6f43ddec67610b01e704e68b1931b9`
- 许可：该项目自身声明「公开仓库不改变第三方内容的原有许可；独立适配部分本次未额外授予新的许可条款」，即适配部分未授予新许可，按只读参考处理。
- 其中 `LICENSE_JEI.txt` 为 JustEnoughItems 的许可：MIT License，Copyright (c) 2014-2015 mezz，上游 https://github.com/mezz/JustEnoughItems（提交 `80f4b64c27e136db5bed9ff4ea95e20bfd418c6a`），全文见 [refs/netease-recipe-viewer/LICENSE_JEI.txt](refs/netease-recipe-viewer/LICENSE_JEI.txt)。
- 使用方式：只读参考。作为 JEI 接口的备选实现出现在 `docs/JEI接口接入指南.md` 的「备选方案」一节，未验证。

### refs/neteaseOpenTrackingTrail

- 来源：https://github.com/ArrisTeam/neteaseOpenTrackingTrail（本地 remote 经 gh-proxy 镜像）
- 固定提交：`7744952a7ec56e297f79a4ef19fd7427ce654ed5`
- 版权：Copyright (c) 2025, lovely_xiaoqi
- 许可：BSD 3-Clause License（全文见 [refs/neteaseOpenTrackingTrail/LICENSE](refs/neteaseOpenTrackingTrail/LICENSE)）
- 使用方式：只读参考，未复制代码进本仓库。

### 补全库：mc-netease-sdk（官方）

- 文件位置：`.venv27/Lib/site-packages/`（`MC/`、`Meta/`、`Preset/`、`apolloCommon/`、`lobby/`、`lobbyGame/`、`master/`、`mod/`、`service/`、`mod_log.py` 与 `mc_netease_sdk-3.10.0.81573.dist-info/`）。
- 版本：3.10.0.81573；Author `mc_netease_sdk`，Author-email `mc_sdk@163.com`，Home-page `http://mc.163.com/dev/mcmanual/mc-dev/mcdocs`。
- 许可：**MIT Licence**（`dist-info/METADATA` 的 `License` 字段；该分发包内未附带独立的 LICENSE 文件，登记依据为 METADATA）。
- 使用方式：原样入库，未修改；作为 [docs/completion-diff](docs/completion-diff/) 报告的官方比对基线。

### 补全库：mc-netease-sdk-nyrev（社区修订版）

- 文件位置：`.venv/Lib/site-packages/`（`mod/`、`apolloCommon/`、`lobby/`、`lobbyGame/`、`master/`、`service/`、`mod_log.py` 与 `mc_netease_sdk_nyrev-3.10.0.81447.dist-info/`）。
- 版本：3.10.0.81447；上游 https://github.com/charminglee/mc-netease-sdk-nyrev；Author `Nuoyan`，Author-email `1279735247@qq.com`。
- 许可：**MIT**（全文见 [.venv/Lib/site-packages/mc_netease_sdk_nyrev-3.10.0.81447.dist-info/licenses/LICENSE](.venv/Lib/site-packages/mc_netease_sdk_nyrev-3.10.0.81447.dist-info/licenses/LICENSE)）。
- 使用方式：原样入库，未修改；作为 [docs/completion-diff](docs/completion-diff/) 报告的社区比对基线。

---

## 二、不随本仓库分发（本地自备）

以下内容体积大、或上游许可状况不适合同仓库分发，统一由使用者自行获取；本仓库只通过子进程或安装依赖的方式调用它们，不复制其代码。

### modsdk_mcp_server（网易 ModSDK 文档离线快照 + MCP 服务端）

- 许可：**GNU GPL v3**（该目录根 `LICENSE`）
- 版权：上游未在目录内署名具体作者，README 自述为「NetEase ModSDK MCP Server / Model Context Protocol Server for 我的世界中国版（网易）ModSDK 开发」
- 文档内容来源：网易官方开发者文档（`docs/` 中每条记录带 `source_url`，指向 `mc.163.com/dev/mcmanual/...`；`synced_from` 标记为官方站点）
- 使用方式：docs-gateway 通过 `start_mcp.py` 以**子进程**方式调用，不静态链接、不复制源码进本仓库。因此 GPL-3.0 的传染性不延伸到本仓库自身的 MIT 代码。
- 体积约 713 MB，含大量抓取到的图片/GIF 资源。

### mcdk-assistant

- 来源：https://github.com/GitHub-Zero123/mcdk-assistant
- 版权：Copyright (c) 2026, Zero123
- 许可：**BSD 3-Clause License**（上游仓库根目录 `LICENSE`；本地分发包内未附带该文件，据此登记）
- 内容：`mcdk-assistant.exe` 与 `knowledge/` 知识库（ModAPI、事件、枚举、教程、Bedrock Wiki、bedrock.dev、QuMod、网易旧资料、原版资产）
- 知识库内容来源：Bedrock Wiki（各页 frontmatter 带 `license: true` 标记与 `mentions` 作者列表）、bedrock.dev 格式文档、网易官方旧资料等公开站点
- 使用方式：以可执行文件形式被 `mcdk-cn-bridge` 调用，不复制其代码。目录体积约 160 MB，**不纳入版本管理**，由使用者自行获取。

> 说明：`.venv/` 与 `.venv27/` 里除上述两个补全库外，其余依赖（pip、setuptools、wheel、MCP 依赖等）均不随仓库分发。

### ModPC-MCP-Tool

- 许可：**上游未声明任何许可证**（README 只有功能介绍）
- 使用方式：本仓库不使用、不复制、不分发。README 中保留一行说明，仅记录「存在这样一个上游、因为无许可证所以不引入」。

### refs/pngquant

- 来源：https://pngquant.org（pngquant / libimagequant）
- 版权：pngquant © 2009-2018 Kornel Lesiński；原始代码衍生自 Jef Poskanzer 与 Greg Roelofs 的实现
- 许可：**GPL v3 or later**（目录内含 `COPYRIGHT`，但本地目录已被 `.gitignore` 排除，故不随本仓库分发）
- 使用方式：仅作为命令行工具被 `tools/pxkit/README.md` 提及（「造完再用 pngquant 做后续处理」），**本仓库代码不链接、不导入、不分发其代码或二进制**。GPL-3.0 的二进制再分发要求同时提供对应源码，因此该目录不入库，需要时自行从官网获取。

---

## 三、仅作文档来源引用（不复制代码）

### 网易官方 ModSDK 文档

- 来源：https://mc.163.com/dev/mcmanual/mc-dev/mcdocs
- 使用方式：`docs/` 与各 MCP 组件中的接口说明是对官方文档的整理与检索封装，未声明额外许可。转载或再分发前请自行确认官方条款。

### Microsoft Learn — Minecraft Creator 文档

- 上游仓库：https://github.com/MicrosoftDocs/minecraft-creator （构建源目录 `creator/`）
- 上游许可：`LICENSE` 为文档内容的 CC BY 4.0，`LICENSE-CODE` 为示例代码/脚本的 MIT，另有 `ThirdPartyNotices.md`；以仓库当前文件为准
- 来源：https://learn.microsoft.com/minecraft/creator/
- 使用方式：`mslearn-mcp` 在用户确认许可并填写数据源地址后手动同步，缓存在 `mslearn-mcp/data/`；**该缓存目录不纳入版本管理**。复用正文或代码时保留署名、许可与来源链接。

### 中文 Minecraft Wiki

- 来源：https://zh.minecraft.wiki
- 许可：CC BY-NC-SA（具体版本以站点页脚为准）
- 使用方式：`mcwiki-mcp` 默认禁用；用户在确认许可并显式启用、填写 API 后只读查询，仅做内存缓存，不落库到版本管理；引用时请保留署名与相同方式共享。

### bedrock.dev / Bedrock Wiki

- 来源：https://wiki.bedrock.dev、https://bedrock.dev
- 使用方式：经 `mcdk-assistant` 知识库检索，内容随该目录一起留在本地，不纳入版本管理。

---

## 四、维护约定

- 新增任何第三方内容前，先确认其许可，并在本文档补一条；无许可证的一律不纳入版本管理。
- 跑过文档同步（`node lib/cli.js sync`）后，`mcdevdocs-mcp/data/`、`mslearn-mcp/data/`、`mcdk-cn-bridge/cache/` 会产生大量抓取内容，**不要提交**。
- 开源版抓取代码不内置上游数据源 URL；本地测试如需填写地址，请留在未提交的本地修改中，不要通过 PR 提交回来。
- 引用上游代码片段时，在对应文件内就近标注出处，而不只是写在本文件里。