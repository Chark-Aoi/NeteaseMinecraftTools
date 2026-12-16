# -*- coding: utf-8 -*-
"""逆向的往返测试：原样还原应无损；改了视图应落到对应贴图位置。"""
import json, os, subprocess, sys
import numpy as np
from PIL import Image
from _uvpaths import cow_geo_path, cow_tex_path

HERE = os.path.dirname(os.path.abspath(__file__))
COW_GEO = cow_geo_path()
COW_TEX = cow_tex_path()
OUT = os.path.join(HERE, "out")
VIEWS = ["north", "south", "east", "west", "up", "down"]

def run(*a):
    r = subprocess.run([sys.executable, "-X", "utf8"] + list(a), cwd=HERE,
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout, r.stderr)
        raise SystemExit(1)
    return r.stdout

print("[1] 正向出图 + 存数据")
run("modelview.py", COW_GEO, COW_TEX, "-o", os.path.join(OUT, "t_cow"),
    "--scale", "10", "--dump", os.path.join(OUT, "t_cow.dump.json"))

print("[2] 原样还原应无损")
paths = [os.path.join(OUT, "t_cow_%s.png" % v) for v in VIEWS]
run("redraw.py", os.path.join(OUT, "t_cow.dump.json"), *paths,
    "-o", os.path.join(OUT, "t_cow_back.png"), "--base", COW_TEX)
orig = np.asarray(Image.open(COW_TEX).convert("RGBA"), int)
back = np.asarray(Image.open(os.path.join(OUT, "t_cow_back.png")).convert("RGBA"), int)
d = np.abs(orig - back).sum(2)
print("    不一致 texel:", int((d > 0).sum()), "最大差:", int(d.max()))
assert d.max() == 0, "原样还原有损"

print("[3] 改视图里的一处，看是否落到贴图上")
north = Image.open(paths[0]).convert("RGBA")
a = np.asarray(north).copy()
# 找一块不透明的身体像素改成纯红
h, w = a.shape[:2]
done = False
for y in range(h // 3, 2 * h // 3):
    for x in range(w // 3, 2 * w // 3):
        if a[y, x, 3] == 255 and tuple(a[y, x][:3]) != (255, 0, 0):
            a[y, x] = (255, 0, 0, 255)
            done = True
            break
    if done:
        break
assert done
Image.fromarray(a, "RGBA").save(os.path.join(OUT, "t_cow_north.png"))
print("    改了 north 的像素 (%d, %d)" % (x, y))

run("redraw.py", os.path.join(OUT, "t_cow.dump.json"), *paths,
    "-o", os.path.join(OUT, "t_cow_edit.png"), "--base", COW_TEX, "--policy", "diff")
ed = np.asarray(Image.open(os.path.join(OUT, "t_cow_edit.png")).convert("RGBA"), int)
dd = np.abs(orig - ed).sum(2)
ys, xs = np.nonzero(dd > 0)
print("    贴图上变了 %d 个 texel" % len(ys))
print("    变化区域 x[%d,%d] y[%d,%d]" % (xs.min(), xs.max(), ys.min(), ys.max()))
assert len(ys) > 0, "改了图但贴图没变"
assert (ed[ys, xs][:, :3] == (255, 0, 0)).all(), "还原出来的不是红色"

print("[4] 冲突策略都跑得通")
for pol in ("diff", "vote", "first", "last"):
    run("redraw.py", os.path.join(OUT, "t_cow.dump.json"), *paths,
        "-o", os.path.join(OUT, "t_cow_%s.png" % pol), "--base", COW_TEX, "--policy", pol)
    print("    %-6s ok" % pol)

print()
print("ALL PASS")
