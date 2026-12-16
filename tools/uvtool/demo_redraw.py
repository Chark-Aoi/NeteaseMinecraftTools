# -*- coding: utf-8 -*-
"""逆向用法演示：在六视图上改色，再还原回贴图，然后重新渲染确认。

这条链路的意义是：直接改 UV 图集很难看出改的是哪个部位，
而在视图上「哪块是背、哪块是腿」一目了然。
"""
import json, os, subprocess, sys
import numpy as np
from PIL import Image
from _uvpaths import cow_geo_path, cow_tex_path

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
COW_GEO = cow_geo_path()
COW_TEX = cow_tex_path()
VIEWS = ["north", "south", "east", "west", "up", "down"]

def run(*a):
    r = subprocess.run([sys.executable, "-X", "utf8"] + list(a), cwd=HERE,
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout, r.stderr); raise SystemExit(1)
    return r.stdout

print("1) 正向出六视图 + 转换数据")
run("modelview.py", COW_GEO, COW_TEX, "-o", os.path.join(OUT, "d_cow"),
    "--scale", "10", "--sheet", "--dump", os.path.join(OUT, "d_cow.dump.json"))

print("2) 在视图上把牛身涂成深红（保留明暗）")
edited = []
for v in VIEWS:
    p = os.path.join(OUT, "d_cow_%s.png" % v)
    a = np.asarray(Image.open(p).convert("RGBA")).astype(np.float64)
    opaque = a[:, :, 3] > 0
    lum = a[:, :, :3].mean(axis=2, keepdims=True) / 255.0
    tint = np.array([0.75, 0.18, 0.16]) * 255.0
    a[:, :, :3] = np.clip(tint * (0.35 + lum * 0.9), 0, 255)
    a[~opaque] = 0
    out_p = os.path.join(OUT, "d_cow_%s_red.png" % v)
    Image.fromarray(a.astype(np.uint8), "RGBA").save(out_p)
    edited.append(out_p)

print("3) 还原回贴图（diff 策略，以原贴图为底）")
print(run("redraw.py", os.path.join(OUT, "d_cow.dump.json"), *edited,
          "-o", os.path.join(OUT, "d_cow_red_tex.png"), "--base", COW_TEX,
          "--policy", "diff", "--cover").strip())

print("4) 用还原出的贴图重新渲染，确认改到了模型上")
run("modelview.py", COW_GEO, os.path.join(OUT, "d_cow_red_tex.png"),
    "-o", os.path.join(OUT, "d_cow_verify"), "--scale", "10", "--sheet")

o = np.asarray(Image.open(COW_TEX).convert("RGBA"), int)
n = np.asarray(Image.open(os.path.join(OUT, "d_cow_red_tex.png")).convert("RGBA"), int)
d = np.abs(o - n).sum(2)
print("贴图上改了 %d/%d texel" % (int((d > 0).sum()), d.size))
