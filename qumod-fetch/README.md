# qumod-fetch

QuMod 拉取工具。维护一份本地 `qu_mod_libs` 仓库，每次从它把 `Scripts/QuModLibs` 拷进行为包脚本目录。

本地仓库默认为仓库根下的 `qu_mod_libs/`。不存在时首次自动 clone，之后每次 `git pull --ff-only` 更新。

## 安装

```
pip install -e .
```

## 用法

```
qumod fetch                 # 更新本地仓库 → 装进脚本目录
qumod fetch --dest ./Scripts  # 指定装到哪
qumod fetch --force         # 覆盖已装好的
qumod update                # 只更新本地仓库，不安装
qumod list                  # 看仓库位置与版本
```

更新遇到未提交改动或 detached HEAD 就跳过并说明，不硬来。

装完在 `modMain.py` 里接上：

```python
from .QuModLibs.QuMod import *
myMod = EasyMod()
myMod.Server("Server")
myMod.Client("Client")
```
