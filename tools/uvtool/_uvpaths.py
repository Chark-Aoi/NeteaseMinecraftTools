# -*- coding: utf-8 -*-
"""uvtool 演示/测试用的素材定位：全部可被环境变量覆盖。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
from _repo_paths import resolve_engine_version  # noqa: E402

REPO = TOOLS.parent
COW_GEO_REL = Path("mcdk-assistant") / "knowledge" / "GameAssets" / "resource_packs" / "vanilla" / "models" / "entity" / "cow.geo.json"
COW_TEX_REL = Path("data") / "resource_packs" / "vanilla" / "textures" / "entity" / "cow" / "cow.png"


def _require(path: Path, env_name: str, what: str) -> str:
    if path.is_file():
        return str(path)
    raise SystemExit("找不到%s：%s（可用 %s 指定）" % (what, path, env_name))


def cow_geo_path() -> str:
    env = os.environ.get("COW_GEO")
    return _require(Path(env) if env else REPO / COW_GEO_REL, "COW_GEO", "牛模型")


def cow_tex_path() -> str:
    env = os.environ.get("COW_TEX")
    if env:
        return _require(Path(env), "COW_TEX", "牛贴图")
    version = resolve_engine_version()
    if version is None:
        raise SystemExit("找不到网易引擎目录（设置 NETEASE_ENGINE 或 NETEASE_VERSION）")
    return _require(version / COW_TEX_REL, "COW_TEX", "牛贴图")
