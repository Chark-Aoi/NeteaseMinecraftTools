# -*- coding: utf-8 -*-
"""pxkit 示例：画一块 16x16 方块贴图和一枚 16x16 物品图标。"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from pxkit import Canvas, sheet, mix, hexof

OUT = Path(__file__).parent / "demo"
OUT.mkdir(exist_ok=True)

# ── 1. 方块贴图：草方块顶面 ──
# 先铺底色，再用固定种子的伪随机撒深浅斑，最后描一圈暗边。
GRASS = ["#4a7a2e", "#5c8f3a", "#3f6a27", "#6ba344"]

def noise_canvas(size, palette, density=0.45, seed=7):
    c = Canvas(size, size, palette[0])
    n = len(palette)
    h = seed
    for y in range(size):
        for x in range(size):
            h = (h * 1103515245 + 12345) & 0x7FFFFFFF   # 固定线性同余，结果可复现
            if (h >> 16) % 1000 < density * 1000:
                c.px(x, y, palette[1 + (h >> 8) % (n - 1)])
    return c

grass = noise_canvas(16, GRASS, 0.5, seed=7)
grass.rect(0, 0, 15, 0, mix(GRASS[0], "#ffffff", 0.15))   # 顶部受光
grass.rect(0, 15, 15, 15, mix(GRASS[0], "#000000", 0.3))  # 底部压暗
grass.save(str(OUT / "block_grass_top.png"))

# ── 2. 物品图标：一颗宝石，用字符网格直接画 ──
GEM = [
    "....dddddd....",
    "..ddlllllldd..",
    ".dllwwwwwwlld.",
    "dlwwrrrrrrwwld",
    "dlwrrrrrrrrwld",
    "dlwrrrrrrrrwld",
    "dlwwrrrrrrwwld",
    ".dlwwrrrrwwld.",
    "..dlwwrrwwld..",
    "...dlwwwwld...",
    "....dlwwld....",
    ".....dlld.....",
    "......dd......",
]
gem = Canvas.from_grid(GEM, {
    "d": "#7a1f1f",   # 深红边
    "l": "#c0392b",   # 主体
    "w": "#e8746a",   # 亮面
    "r": "#ff9e94",   # 高光
}).pad(1, 1, 1, 2)   # 补到 16x16，物品图标的标准尺寸
gem.save(str(OUT / "item_gem.png"))

# ── 3. 存成 spec，这就是可复现的源码 ──
spec = gem.to_spec()
(OUT / "item_gem.spec.json").write_text(
    json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8"
)

# ── 4. 从 spec 重建，确认逐像素一致 ──
back = Canvas.from_spec(json.loads((OUT / "item_gem.spec.json").read_text(encoding="utf-8")))
assert back.digest() == gem.digest(), "spec 往返不一致"

# ── 5. 联络表：8 倍放大看细节 ──
sheet([grass, gem], cols=2, gap=3, bg="#2b2b2b").preview(8).save(str(OUT / "preview.png"))

print("grass  ", grass.digest(), grass.audit())
print("gem    ", gem.digest(), gem.audit())
print("spec   ", len(spec["palette"]), "色 /", len(spec["grid"]), "行")
print("往返一致")
