# -*- coding: utf-8 -*-
"""冲突演示：只改南视图里的一条腿，看四条腿共用 UV 时会怎样。"""
import os, subprocess, sys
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

run("modelview.py", COW_GEO, COW_TEX, "-o", os.path.join(OUT, "c_cow"),
    "--scale", "10", "--dump", os.path.join(OUT, "c_cow.dump.json"))

# 只把南视图左下那条腿涂成蓝色
p = os.path.join(OUT, "c_cow_south.png")
a = np.asarray(Image.open(p).convert("RGBA")).copy()
h, w = a.shape[:2]
box = a[h - 90:h - 5, 20:45]
box[:, :, 0] = 60
box[:, :, 1] = 110
box[:, :, 2] = 230
Image.fromarray(a, "RGBA").save(os.path.join(OUT, "c_cow_south_blue.png"))
print("只改了 south 视图里的一条腿")

paths = [os.path.join(OUT, "c_cow_%s.png" % v) if v != "south" else os.path.join(OUT, "c_cow_south_blue.png") for v in VIEWS]

for pol in ("diff", "vote", "last"):
    out = os.path.join(OUT, "c_cow_%s_tex.png" % pol)
    print(run("redraw.py", os.path.join(OUT, "c_cow.dump.json"), *paths,
              "-o", out, "--base", COW_TEX, "--policy", pol).strip().splitlines()[-1])
    run("modelview.py", COW_GEO, out, "-o", os.path.join(OUT, "c_cow_%s_view" % pol),
        "--scale", "8", "--sheet")
