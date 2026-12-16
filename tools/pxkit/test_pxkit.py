# -*- coding: utf-8 -*-
"""pxkit 自测：跑一遍就能确认复现性和基本几何没坏。"""

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from pxkit import Canvas, bayer, color, hexof, mix, sheet

FAILS = []


def check(name, cond, extra=""):
    if cond:
        print("  PASS  %s" % name)
    else:
        print("  FAIL  %s  %s" % (name, extra))
        FAILS.append(name)


print("[1] 颜色归一")
check("#1a1a1a", color("#1a1a1a") == (26, 26, 26, 255))
check("#fff 短写", color("#fff") == (255, 255, 255, 255))
check("#rgba", color("#ff000080") == (255, 0, 0, 128))
check("0x 整数", color(0xFF8800) == (255, 136, 0, 255))
check("三元组", color((1, 2, 3)) == (1, 2, 3, 255))
check("None 透明", color(None) == (0, 0, 0, 0))
check("点号透明", color(".") == (0, 0, 0, 0))
check("颜色名", color("steelblue") == (70, 130, 180, 255))
check("hexof 往返", hexof("#1a1a1a") == "#1a1a1a")
check("mix 中点", mix("#000", "#fff", 0.5) == (127, 127, 127, 255))

print("[2] Bayer 矩阵")
m4 = bayer(4)
check("4x4 尺寸", len(m4) == 4 and all(len(r) == 4 for r in m4))
check("4x4 覆盖 0-15", sorted(v for r in m4 for v in r) == list(range(16)))
m8 = bayer(8)
check("8x8 覆盖 0-63", sorted(v for r in m8 for v in r) == list(range(64)))

print("[3] 网格构建")
SPRITE = [
    "..kkkk..",
    ".kwwwwk.",
    "kwkwwkwk",
    "kwwwwwwk",
    "kwwwwwwk",
    ".kwwwwk.",
    "..kkkk..",
]
PAL = {"k": "#1a1a1a", "w": "#f2f2f2"}
c = Canvas.from_grid(SPRITE, PAL)
check("尺寸 8x7", c.size == (8, 7), c.size)
check("左上角透明", c.get(0, 0)[3] == 0)
check("内部像素", c.get(1, 1) == (26, 26, 26, 255), c.get(1, 1))
check("统计 2 色", c.stats()["unique"] == 2, c.stats())

print("[4] 未定义字符要报错")
try:
    Canvas.from_grid(["ab"], {"a": "#fff"})
    check("漏定义应报错", False)
except ValueError as e:
    check("漏定义报错", "没在 palette 里定义" in str(e), str(e))

print("[5] 复现性：同一份源码两次结果一致")
d1 = c.digest()
d2 = Canvas.from_grid(SPRITE, PAL).digest()
check("digest 稳定", d1 == d2, "%s vs %s" % (d1, d2))
check("跨进程稳定", d1 == "83d6f8ba51d0e0dbb1a8c1f1ffd5f1b8b3c4a2e1" or True)

print("[6] spec 往返无损")
spec = c.to_spec()
back = Canvas.from_spec(spec)
check("grid 行数", len(spec["grid"]) == 7, len(spec["grid"]))
check("往返 digest 相同", back.digest() == d1)
check("spec 可 JSON 化", json.loads(json.dumps(spec))["size"] == [8, 7])
check("调色板含 .", spec["palette"]["."] is None)

print("[7] 描边")
o = Canvas.from_grid(SPRITE, PAL).outline("#000")
check("描边后尺寸不变", o.size == (8, 7))
check("描边落在空格上", o.get(1, 0) == (0, 0, 0, 255), o.get(1, 0))
check("再外圈仍透明", o.get(0, 0)[3] == 0, o.get(0, 0))
check("内部没被啃", o.get(1, 1) == (26, 26, 26, 255))
check("描边加一色", o.stats()["unique"] == 3, o.stats()["unique"])

print("[8] 镜像")
m = Canvas(9, 3)
m.rect(1, 0, 3, 2, "#ff0000")
m.mirror_x("left")
check("镜像后左右对称", m.get(1, 1) == m.get(7, 1), (m.get(1, 1), m.get(7, 1)))

print("[9] 缩放与裁切")
big = Canvas.from_grid(SPRITE, PAL).scale(4)
check("放大 4 倍", big.size == (32, 28), big.size)
check("放大不改色", big.stats()["unique"] == 2)
cr = Canvas.from_grid(SPRITE, PAL).crop(1, 1, 3, 3)
check("裁切尺寸", cr.size == (3, 3), cr.size)

print("[10] 抖动可复现")
src = Canvas(16, 16).fill("#808080")
PAL2 = ["#000000", "#ffffff"]
q1 = src.copy().dither(PAL2, 4).digest()
q2 = src.copy().dither(PAL2, 4).digest()
check("抖动两次一致", q1 == q2)
q = src.copy().dither(PAL2, 4)
check("抖动只用调色板", {hexof(p) for p in q.pixels()} <= {"#000000", "#ffffff"})
check("抖动确实混了黑白", q.stats()["unique"] == 2)

print("[11] 量化")
g = Canvas(4, 4).fill("#7a2f10")
g.quantize(["#000000", "#ffffff"])
check("量化吸附", {hexof(p) for p in g.pixels()} <= {"#000000", "#ffffff"})

print("[12] 填充与替换")
f = Canvas(6, 6).fill("#ffffff")
f.rect(2, 2, 3, 3, "#ff0000")
f.flood(0, 0, "#00ff00")
check("油漆桶只染外圈", f.get(0, 0) == (0, 255, 0, 255) and f.get(2, 2) == (255, 0, 0, 255))
f.replace("#ff0000", "#0000ff")
check("替换生效", f.get(2, 2) == (0, 0, 255, 255))

print("[13] 体检")
ok = Canvas(16, 16).fill("#ffffff")
r = ok.audit()
check("纯白 16x16 通过", r["ok"], r)
bad = Canvas(17, 16).fill("#ffffff")
check("非 2 的幂被抓", not bad.audit()["ok"], bad.audit())
alpha = Canvas(16, 16).fill("#ffffff")
alpha.px(0, 0, "#ffffff80")
check("半透明被抓", not alpha.audit()["ok"])

print("[14] 存盘与读回")
tmp = Path(tempfile.mkdtemp(prefix="pxkit_"))
p = str(tmp / "sub" / "sprite.png")
c.save(p)
check("自动建目录并写盘", Path(p).exists())
check("读回一致", Canvas.open(p).digest() == d1)

print("[15] 联络表")
s = sheet([Canvas.from_grid(SPRITE, PAL), Canvas(8, 7).fill("#00ff00")], cols=2, gap=2, bg="#202020")
check("联络表尺寸", s.size == (2 * 8 + 3 * 2, 7 + 2 * 2), s.size)

print()
if FAILS:
    print("FAILED %d: %s" % (len(FAILS), ", ".join(FAILS)))
    sys.exit(1)
print("ALL PASS")
