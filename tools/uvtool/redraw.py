# -*- coding: utf-8 -*-
"""逆向：从几张视图还原原贴图。

正向是「模型 → 视图」，这里反过来「视图 → 贴图」。
改完视图再还原回贴图，就等于直接在 UV 布局上动刀。
"""
import argparse
import json
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from modelview import CONFLICT_POLICIES, SCHEMA, rebuild_texture


def main() -> int:
    ap = argparse.ArgumentParser(description="从视图还原原贴图")
    ap.add_argument("dump", help="modelview.py --dump 生成的 json")
    ap.add_argument("views", nargs="+", help="视图 png，文件名须含视图名（north/south/...）")
    ap.add_argument("-o", "--out", default="redraw.png", help="输出贴图")
    ap.add_argument("--base", help="底图：没被任何视图覆盖到的 texel 保留它的内容")
    ap.add_argument("--policy", default="diff", choices=CONFLICT_POLICIES,
                    help="多面共用同一块 UV 且颜色不同时留谁，默认 diff")
    ap.add_argument("--cover", action="store_true", help="额外导出覆盖图")
    args = ap.parse_args()

    with open(args.dump, encoding="utf-8") as fh:
        dump = json.load(fh)
    if dump.get("schema") != SCHEMA:
        print("schema 不匹配：%s" % dump.get("schema"), file=sys.stderr)
        return 2

    base = None
    if args.base:
        base = np.asarray(Image.open(args.base).convert("RGBA"), dtype=np.uint8)

    images = {}
    for p in args.views:
        stem = os.path.splitext(os.path.basename(p))[0]
        # 文件名里出现哪个视图名就算哪张，不要求它出现在末尾
        hits = [v for v in dump["views"] if v in stem]
        if not hits:
            print("跳过 %s：文件名里找不到已知视图名（%s）" %
                  (p, ", ".join(dump["views"])), file=sys.stderr)
            continue
        # 同时命中多个时取最长的那个，避免 down 误吃 downspout 之类
        name = max(hits, key=len)
        images[name] = np.asarray(Image.open(p).convert("RGBA"), dtype=np.uint8)
        print("%-6s %s  %dx%d" % (name, p, images[name].shape[1], images[name].shape[0]))

    if not images:
        print("没有可用的视图", file=sys.stderr)
        return 2

    tex, hits, rep = rebuild_texture(dump, images, base=base, policy=args.policy)

    parent = os.path.dirname(os.path.abspath(args.out))
    if parent:
        os.makedirs(parent, exist_ok=True)
    Image.fromarray(tex, mode="RGBA").save(args.out)

    tw, th = tex.shape[1], tex.shape[0]
    print("贴图   %s  %dx%d" % (args.out, tw, th))
    print("覆盖   %d/%d texel (%.1f%%)" %
          (rep["texels"], tw * th, rep["texels"] * 100.0 / (tw * th)))
    print("冲突   策略 %s，被多个面看到的 texel %d 个，颜色不一致的 %d 个" %
          (rep["policy"], rep["multi"], rep["conflicted"]))

    if args.cover:
        Image.fromarray(np.clip(hits * 60, 0, 255).astype(np.uint8), mode="L") \
             .save(os.path.splitext(args.out)[0] + "_cover.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
