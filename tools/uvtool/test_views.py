# -*- coding: utf-8 -*-
"""用六面颜色各异的立方体验证六个视图方向是否正确。"""
import json, os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from modelview import load_model, render_view, FACES

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
os.makedirs(OUT, exist_ok=True)

# 贴图：64x64，每个面在固定位置涂一种颜色
COLORS = {
    "north": (255, 0, 0),      # 红
    "east":  (0, 255, 0),      # 绿
    "south": (0, 0, 255),      # 蓝
    "west":  (255, 255, 0),    # 黄
    "up":    (255, 0, 255),    # 品红
    "down":  (0, 255, 255),    # 青
}
SLOT = {n: (i * 10, 0) for i, n in enumerate(FACES)}   # 每面占 10x10

tex = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
for n, (x, y) in SLOT.items():
    for yy in range(y, y + 10):
        for xx in range(x, x + 10):
            tex.putpixel((xx, yy), COLORS[n] + (255,))
tex.save(os.path.join(OUT, "probe_tex.png"))

# 模型：一个 4x4x4 的 cube，逐面 UV 指向各自的色块
uv = {n: {"uv": [SLOT[n][0], SLOT[n][1]], "uv_size": [10, 10]} for n in FACES}
geo = {
    "format_version": "1.12.0",
    "minecraft:geometry": [{
        "description": {"identifier": "geometry.probe",
                        "texture_width": 64, "texture_height": 64},
        "bones": [{
            "name": "root",
            "pivot": [0, 0, 0],
            "cubes": [{
                "origin": [-2, -2, -2],
                "size": [4, 4, 4],
                "uv": uv,
            }],
        }],
    }],
}
geo_path = os.path.join(OUT, "probe.geo.json")
with open(geo_path, "w", encoding="utf-8") as fh:
    json.dump(geo, fh, indent=2)

quads, tw, th, ident = load_model(geo_path)
texarr = np.asarray(tex, dtype=np.uint8)

FAILS = []
def check(name, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + name + ("  " + str(extra) if not cond else ""))
    if not cond:
        FAILS.append(name)

def dominant(img):
    """取不透明像素里出现最多的颜色。"""
    arr = np.asarray(img, dtype=np.uint8).reshape(-1, 4)
    arr = arr[arr[:, 3] > 0]
    if not len(arr):
        return None
    vals, counts = np.unique(arr[:, :3], axis=0, return_counts=True)
    return tuple(int(v) for v in vals[counts.argmax()])

print("[立方体验证] 每个视图应该只看到对应那一面的颜色")
for view in FACES:
    img = render_view(quads, texarr, view, px_per_unit=6)
    got = dominant(img)
    want = COLORS[view]
    check("%-6s 期望 %s" % (view, want), got == want, "实际 %s" % (got,))

print()
if FAILS:
    print("FAILED %d: %s" % (len(FAILS), ", ".join(FAILS)))
    sys.exit(1)
print("ALL PASS")
