# -*- coding: utf-8 -*-
"""验证 z-buffer 方向：上下两个错开的方块，各用一种颜色。"""
import json, os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from modelview import load_model, render_view, FACES

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
os.makedirs(OUT, exist_ok=True)

# 贴图：north 面在 (0,0) 涂红，east 在 (20,0) 涂绿……
# 两块 cube 用不同颜色区分上下
LOW = (255, 0, 0)    # 低位块
HIGH = (0, 0, 255)   # 高位块

tex = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
def fill(x, y, w, h, c):
    for yy in range(y, y + h):
        for xx in range(x, x + w):
            tex.putpixel((xx, yy), c + (255,))
fill(0, 0, 8, 8, LOW)
fill(10, 0, 8, 8, HIGH)
tex.save(os.path.join(OUT, "depth_tex.png"))

def box(origin, uvx):
    uv = {n: {"uv": [uvx, 0], "uv_size": [8, 8]} for n in FACES}
    return {"origin": origin, "size": [4, 2, 4], "uv": uv}

geo = {
    "format_version": "1.12.0",
    "minecraft:geometry": [{
        "description": {"identifier": "geometry.depth",
                        "texture_width": 64, "texture_height": 64},
        "bones": [{
            "name": "root",
            "cubes": [box([-2, 0, -2], 0), box([-2, 10, -2], 10)],
        }],
    }],
}
p = os.path.join(OUT, "depth.geo.json")
json.dump(geo, open(p, "w", encoding="utf-8"), indent=2)

quads, tw, th, ident = load_model(p)
texarr = np.asarray(tex, dtype=np.uint8)

FAILS = []
def check(name, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + name + ("  " + str(extra) if not cond else ""))
    if not cond:
        FAILS.append(name)

def dominant(img):
    arr = np.asarray(img, dtype=np.uint8).reshape(-1, 4)
    arr = arr[arr[:, 3] > 0]
    if not len(arr):
        return None
    vals, counts = np.unique(arr[:, :3], axis=0, return_counts=True)
    return tuple(int(v) for v in vals[counts.argmax()])

print("[深度方向] 上方看应该看到高位块，下方看应该看到低位块")
up = render_view(quads, texarr, "up", px_per_unit=6)
check("up 看到高位块(蓝)", dominant(up) == HIGH, dominant(up))
dn = render_view(quads, texarr, "down", px_per_unit=6)
check("down 看到低位块(红)", dominant(dn) == LOW, dominant(dn))
n = render_view(quads, texarr, "north", px_per_unit=6)
arr = np.asarray(n, dtype=np.uint8).reshape(-1, 4)
arr = arr[arr[:, 3] > 0]
present = {tuple(int(v) for v in row) for row in arr[:, :3]}
check("north 两块都可见", LOW in present and HIGH in present, present)

# 前后遮挡：两个等大的方块一前一后，近的那个必须盖住远的
geo2 = {
    "format_version": "1.12.0",
    "minecraft:geometry": [{
        "description": {"identifier": "geometry.occl",
                        "texture_width": 64, "texture_height": 64},
        "bones": [{"name": "root", "cubes": [
            box([-2, 0, 4], 0),      # 远（z 大）
            box([-2, 0, -8], 10),    # 近（z 小），正对 north 相机
        ]}],
    }],
}
p2 = os.path.join(OUT, "occl.geo.json")
json.dump(geo2, open(p2, "w", encoding="utf-8"), indent=2)
q2, _, _, _ = load_model(p2)
occ = render_view(q2, texarr, "north", px_per_unit=6)
check("north 近块盖住远块", dominant(occ) == HIGH, dominant(occ))

print()
if FAILS:
    print("FAILED: %s" % ", ".join(FAILS))
    sys.exit(1)
print("ALL PASS")
