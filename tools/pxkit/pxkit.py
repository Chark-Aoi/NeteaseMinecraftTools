# -*- coding: utf-8 -*-
"""
pxkit —— 极简像素画工具箱（基于 Pillow）

为什么要有它
------------
mcdk 的贴图工具是「一条命令改一个像素」，同一张画每次都要重敲一遍，
没法当源码存，也没法复现。pxkit 把一块像素画压成两样东西：
**调色板 + 字符网格**。这段网格就是源码，存下来、diff、重跑，
出来的一定是同一张图。

三条约定
--------
1. 输入精简：一格一个字符，"." 和空格恒为透明。
2. 可复现：不用未播种的随机；抖动走有序 Bayer 矩阵；量化走固定调色板最近色。
3. 画布全程 RGBA，透明原样保留。

最小例子
--------
    from pxkit import Canvas

    Canvas.from_grid([
        "..kkkk..",
        ".kwwwwk.",
        "kwkwwkwk",
    ], {"k": "#1a1a1a", "w": "#f2f2f2"}).outline("#000").save("sprite.png")
"""

from __future__ import annotations

import hashlib
import os
from typing import Any, Iterable, Sequence

from PIL import Image, ImageColor, ImageDraw

__all__ = [
    "Canvas",
    "color",
    "hexof",
    "mix",
    "nearest",
    "bayer",
    "BAYER4",
    "BAYER8",
]

# 供 to_spec 使用：把颜色映射回字符时的字符池
_CHARS = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"


# ───────────────────────────── 颜色 ─────────────────────────────

def color(value: Any) -> tuple[int, int, int, int]:
    """把任意颜色写法归一成 RGBA 四元组。None / 空串 / "." 一律透明。

    接受：#rgb、#rgba、#rrggbb、#rrggbbaa、0xRRGGBB、0xRRGGBBAA、
    (r, g, b)、(r, g, b, a)、以及 PIL 认得的颜色名（red、steelblue…）。
    """
    if value is None:
        return (0, 0, 0, 0)
    if isinstance(value, (tuple, list)):
        vals = [int(v) for v in value]
        if len(vals) == 3:
            return (vals[0], vals[1], vals[2], 255)
        if len(vals) == 4:
            return (vals[0], vals[1], vals[2], vals[3])
        raise ValueError("颜色元组必须是 3 位或 4 位：%r" % (value,))
    if isinstance(value, int):
        if value < 0:
            raise ValueError("颜色整数不能为负：%r" % (value,))
        if value <= 0xFFFFFF:
            return ((value >> 16) & 255, (value >> 8) & 255, value & 255, 255)
        return ((value >> 24) & 255, (value >> 16) & 255, (value >> 8) & 255, value & 255)

    s = str(value).strip()
    if not s or s == ".":
        return (0, 0, 0, 0)
    if s[0] == "#":
        h = s[1:]
        try:
            if len(h) == 3:
                return tuple(int(c * 2, 16) for c in h) + (255,)
            if len(h) == 4:
                return tuple(int(c * 2, 16) for c in h)
            if len(h) == 6:
                return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,)
            if len(h) == 8:
                return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4, 6))
        except ValueError:
            pass
        raise ValueError("十六进制颜色格式不对：%r" % (value,))
    try:
        r, g, b = ImageColor.getrgb(s)
        return (r, g, b, 255)
    except ValueError:
        raise ValueError("无法识别的颜色：%r" % (value,))


def hexof(value: Any) -> str:
    """RGBA 转 #rrggbb，全不透明时省略 alpha；有透明度输出 #rrggbbaa。"""
    r, g, b, a = color(value)
    if a == 255:
        return "#%02x%02x%02x" % (r, g, b)
    return "#%02x%02x%02x%02x" % (r, g, b, a)


def _clamp(v: float) -> int:
    if v <= 0:
        return 0
    if v >= 255:
        return 255
    return int(v)


def mix(a: Any, b: Any, t: float) -> tuple[int, int, int, int]:
    """线性混色。t=0 得 a，t=1 得 b。"""
    ca, cb = color(a), color(b)
    t = 0.0 if t < 0 else (1.0 if t > 1 else float(t))
    return tuple(_clamp(ca[i] + (cb[i] - ca[i]) * t) for i in range(4))  # type: ignore[return-value]


def nearest(rgb: Sequence[int], palette: Iterable[Any], alpha: int = 255) -> tuple[int, int, int, int]:
    """在固定调色板里找欧氏距离最近的颜色；alpha 沿用调用方传入的值。"""
    r, g, b = int(rgb[0]), int(rgb[1]), int(rgb[2])
    best = None
    best_d = 1 << 30
    for entry in palette:
        p = color(entry)
        if p[3] == 0:
            continue
        d = (r - p[0]) ** 2 + (g - p[1]) ** 2 + (b - p[2]) ** 2
        if d < best_d:
            best_d = d
            best = p
    if best is None:
        return (0, 0, 0, 0)
    return (best[0], best[1], best[2], alpha)


# ───────────────────────────── 有序抖动矩阵 ─────────────────────────────

def bayer(n: int = 4) -> tuple[tuple[int, ...], ...]:
    """生成 n×n 的 Bayer 有序抖动矩阵，n 必须是 2 的幂。"""
    if n < 1 or (n & (n - 1)):
        raise ValueError("Bayer 矩阵边长必须是 2 的幂，收到 %r" % (n,))
    if n == 1:
        return ((0,),)
    half = bayer(n // 2)
    h = n // 2
    m = [[0] * n for _ in range(n)]
    for y in range(h):
        for x in range(h):
            v = 4 * half[y][x]
            m[y][x] = v
            m[y][x + h] = v + 2
            m[y + h][x] = v + 3
            m[y + h][x + h] = v + 1
    return tuple(tuple(row) for row in m)


BAYER4 = bayer(4)
BAYER8 = bayer(8)


# ───────────────────────────── 画布 ─────────────────────────────

class Canvas:
    """一块 RGBA 像素画布。所有绘制方法都原地修改并返回 self，可以链式调用。"""

    def __init__(self, w: int, h: int, fill: Any = None):
        w, h = int(w), int(h)
        if w <= 0 or h <= 0:
            raise ValueError("画布尺寸必须为正：%r x %r" % (w, h))
        self.img = Image.new("RGBA", (w, h), color(fill))

    # ── 基本信息 ──

    @property
    def w(self) -> int:
        return self.img.size[0]

    @property
    def h(self) -> int:
        return self.img.size[1]

    @property
    def size(self) -> tuple[int, int]:
        return self.img.size

    def __repr__(self) -> str:
        s = self.stats()
        return "<Canvas %dx%d, %d 色>" % (self.w, self.h, s["unique"])

    def copy(self) -> "Canvas":
        c = Canvas(1, 1)
        c.img = self.img.copy()
        return c

    # ── 构造 ──

    @classmethod
    def from_grid(cls, rows: Any, palette: dict | None = None, scale: int = 1) -> "Canvas":
        """从字符网格造画布。rows 可以是多行字符串，也可以是字符串列表。

        palette 里没定义的 "." 和空格自动当透明；其它未定义字符会报错，
        免得打错一个字母悄悄画空一片。
        """
        lines = _split_rows(rows)
        if not lines:
            raise ValueError("网格是空的")
        w = max(len(r) for r in lines)
        c = cls(w, len(lines))
        c.paint(lines, palette or {})
        if scale > 1:
            c.scale(scale)
        return c

    @classmethod
    def from_spec(cls, spec: dict) -> "Canvas":
        """从 dict 还原画布。spec 就是 to_spec() 的产物，可直接存 JSON。"""
        grid = spec.get("grid")
        size = spec.get("size")
        if size is None:
            if not grid:
                raise ValueError("spec 至少要给 size 或 grid")
            size = (max(len(r) for r in _split_rows(grid)), len(_split_rows(grid)))
        c = cls(int(size[0]), int(size[1]), spec.get("fill"))
        if grid:
            c.paint(_split_rows(grid), spec.get("palette") or {})
        return c

    @classmethod
    def open(cls, path: str) -> "Canvas":
        """读一张现成的图。"""
        c = cls(1, 1)
        c.img = Image.open(path).convert("RGBA")
        return c

    def to_spec(self) -> dict:
        """把当前画面导回「调色板 + 字符网格」，可直接 json.dumps。

        这一步是无损的：from_spec(to_spec(c)) 得到逐像素相同的画布。
        """
        w, h = self.img.size
        px = self.img.load()
        order: list[tuple[int, int, int, int]] = []
        seen: dict[tuple[int, int, int, int], str] = {}
        for y in range(h):
            for x in range(w):
                p = px[x, y]
                if p[3] == 0 or p in seen:
                    continue
                seen[p] = ""
                order.append(p)
        palette: dict[str, str | None] = {".": None}
        for i, p in enumerate(order):
            ch = _CHARS[i] if i < len(_CHARS) else chr(0x4E00 + i)
            seen[p] = ch
            palette[ch] = hexof(p)
        grid = [
            "".join("." if px[x, y][3] == 0 else seen[px[x, y]] for x in range(w))
            for y in range(h)
        ]
        return {"size": [w, h], "palette": palette, "grid": grid}

    # ── 单点与网格 ──

    def px(self, x: int, y: int, c: Any) -> "Canvas":
        self.img.putpixel((int(x), int(y)), color(c))
        return self

    def get(self, x: int, y: int) -> tuple[int, int, int, int]:
        return self.img.getpixel((int(x), int(y)))

    def paint(self, rows: Any, palette: dict, x: int = 0, y: int = 0) -> "Canvas":
        """在指定位置叠一块字符网格。超出画布的部分自动裁掉。"""
        lines = _split_rows(rows)
        lut = {}
        for ch, val in palette.items():
            lut[ch] = color(val)
        px = self.img.load()
        w, h = self.img.size
        for dy, line in enumerate(lines):
            ty = y + dy
            if ty < 0 or ty >= h:
                continue
            for dx, ch in enumerate(line):
                tx = x + dx
                if tx < 0 or tx >= w:
                    continue
                if ch in (" ", "."):
                    if ch in lut:
                        px[tx, ty] = lut[ch]
                    else:
                        px[tx, ty] = (0, 0, 0, 0)
                    continue
                if ch not in lut:
                    raise ValueError(
                        "网格里的字符 %r 没在 palette 里定义（第 %d 行第 %d 列）"
                        % (ch, dy, dx)
                    )
                px[tx, ty] = lut[ch]
        return self

    def fill(self, c: Any) -> "Canvas":
        """整块涂满。"""
        self.img.paste(color(c), (0, 0, self.w, self.h))
        return self

    # ── 线框 ──

    def hline(self, x0: int, x1: int, y: int, c: Any) -> "Canvas":
        a, b = sorted((int(x0), int(x1)))
        for x in range(a, b + 1):
            self.px(x, y, c)
        return self

    def vline(self, x: int, y0: int, y1: int, c: Any) -> "Canvas":
        a, b = sorted((int(y0), int(y1)))
        for y in range(a, b + 1):
            self.px(x, y, c)
        return self

    def rect(self, x0: int, y0: int, x1: int, y1: int, c: Any, fill: bool = True) -> "Canvas":
        """矩形。fill=False 只画边框。坐标含两端。"""
        x0, x1 = sorted((int(x0), int(x1)))
        y0, y1 = sorted((int(y0), int(y1)))
        if fill:
            col = color(c)
            for y in range(y0, y1 + 1):
                for x in range(x0, x1 + 1):
                    self.img.putpixel((x, y), col)
        else:
            self.hline(x0, x1, y0, c).hline(x0, x1, y1, c)
            self.vline(x0, y0, y1, c).vline(x1, y0, y1, c)
        return self

    def frame(self, x0: int, y0: int, x1: int, y1: int, c: Any) -> "Canvas":
        return self.rect(x0, y0, x1, y1, c, fill=False)

    def line(self, x0: int, y0: int, x1: int, y1: int, c: Any) -> "Canvas":
        ImageDraw.Draw(self.img).line(
            [(int(x0), int(y0)), (int(x1), int(y1))], fill=color(c)
        )
        return self

    def ellipse(self, cx: float, cy: float, rx: float, ry: float, c: Any, fill: bool = True) -> "Canvas":
        box = [int(cx - rx), int(cy - ry), int(cx + rx), int(cy + ry)]
        d = ImageDraw.Draw(self.img)
        if fill:
            d.ellipse(box, fill=color(c))
        else:
            d.ellipse(box, outline=color(c))
        return self

    def circle(self, cx: float, cy: float, r: float, c: Any, fill: bool = True) -> "Canvas":
        return self.ellipse(cx, cy, r, r, c, fill)

    def flood(self, x: int, y: int, c: Any) -> "Canvas":
        """油漆桶：从 (x, y) 起把同色连通区涂掉。四邻域，结果与遍历顺序无关。"""
        x, y = int(x), int(y)
        px = self.img.load()
        w, h = self.img.size
        if not (0 <= x < w and 0 <= y < h):
            return self
        target = px[x, y]
        new = color(c)
        if target == new:
            return self
        stack = [(x, y)]
        done = set()
        while stack:
            cx, cy = stack.pop()
            if (cx, cy) in done:
                continue
            if not (0 <= cx < w and 0 <= cy < h):
                continue
            done.add((cx, cy))
            if px[cx, cy] != target:
                continue
            px[cx, cy] = new
            stack.extend(((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)))
        return self

    def replace(self, old: Any, new: Any) -> "Canvas":
        """把某个颜色整体换成另一个。"""
        src = color(old)
        dst = color(new)
        px = self.img.load()
        w, h = self.img.size
        for y in range(h):
            for x in range(w):
                if px[x, y] == src:
                    px[x, y] = dst
        return self

    # ── 体积与描边 ──

    def outline(self, c: Any, diagonal: bool = False) -> "Canvas":
        """给所有不透明区域外侧补一圈描边。只填原本透明的位置，不啃掉原图。"""
        src = self.img.copy().load()
        out = self.img.load()
        w, h = self.img.size
        col = color(c)
        offs = [(-1, 0), (1, 0), (0, -1), (0, 1)]
        if diagonal:
            offs += [(-1, -1), (1, -1), (-1, 1), (1, 1)]
        hits = []
        for y in range(h):
            for x in range(w):
                if src[x, y][3] != 0:
                    continue
                for dx, dy in offs:
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < w and 0 <= ny < h and src[nx, ny][3] != 0:
                        hits.append((x, y))
                        break
        for x, y in hits:
            out[x, y] = col
        return self

    def bevel(self, light: Any = "#ffffff", dark: Any = "#000000", amount: float = 0.35) -> "Canvas":
        """给不透明区域的上下左右边缘打光/压暗，做出一点体积感。"""
        src = self.img.copy().load()
        out = self.img.load()
        w, h = self.img.size
        for y in range(h):
            for x in range(w):
                p = src[x, y]
                if p[3] == 0:
                    continue
                top = y == 0 or src[x, y - 1][3] == 0
                left = x == 0 or src[x - 1, y][3] == 0
                bottom = y == h - 1 or src[x, y + 1][3] == 0
                right = x == w - 1 or src[x + 1, y][3] == 0
                if top or left:
                    out[x, y] = mix(p, light, amount)
                elif bottom or right:
                    out[x, y] = mix(p, dark, amount)
        return self

    def shade(self, factor: float) -> "Canvas":
        """整体调亮或调暗，factor 是乘数（0.8 变暗，1.2 变亮）。"""
        px = self.img.load()
        w, h = self.img.size
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if a == 0:
                    continue
                px[x, y] = (_clamp(r * factor), _clamp(g * factor), _clamp(b * factor), a)
        return self

    # ── 调色板 ──

    def quantize(self, palette: Iterable[Any]) -> "Canvas":
        """把每个像素吸附到给定调色板里最近的颜色。"""
        pal = [color(p) for p in palette]
        if not pal:
            raise ValueError("调色板是空的")
        px = self.img.load()
        w, h = self.img.size
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if a == 0:
                    continue
                px[x, y] = nearest((r, g, b), pal, a)
        return self

    def dither(self, palette: Iterable[Any], matrix: int = 4, strength: float = 1.0, spread: int = 48) -> "Canvas":
        """有序抖动后吸附调色板。用 Bayer 矩阵，不用随机数，所以每次结果一致。"""
        pal = [color(p) for p in palette]
        if not pal:
            raise ValueError("调色板是空的")
        m = bayer(matrix)
        n = matrix
        px = self.img.load()
        w, h = self.img.size
        span = float(n * n)
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if a == 0:
                    continue
                t = (m[y % n][x % n] + 0.5) / span - 0.5
                off = t * strength * spread
                px[x, y] = nearest(
                    (_clamp(r + off), _clamp(g + off), _clamp(b + off)), pal, a
                )
        return self

    def pixels(self) -> list[tuple[int, int, int, int]]:
        """按行优先顺序列出全部像素，避开 Pillow 的 getdata 弃用接口。"""
        w, h = self.img.size
        px = self.img.load()
        return [px[x, y] for y in range(h) for x in range(w)]

    def colors(self) -> list[tuple[tuple[int, int, int, int], int]]:
        """列出用到的颜色和各自像素数，按数量从多到少。"""
        counts: dict[tuple[int, int, int, int], int] = {}
        for p in self.pixels():
            if p[3] == 0:
                continue
            counts[p] = counts.get(p, 0) + 1
        return sorted(counts.items(), key=lambda kv: (-kv[1], hexof(kv[0])))

    def stats(self) -> dict:
        cs = self.colors()
        transparent = sum(1 for p in self.pixels() if p[3] == 0)
        return {
            "size": self.img.size,
            "unique": len(cs),
            "transparent": transparent,
            "colors": [(hexof(c), n) for c, n in cs],
        }

    # ── 几何变换 ──

    def mirror_x(self, keep: str = "left") -> "Canvas":
        """把半边镜像到另一半。keep 决定保留哪半：left（默认）或 right。"""
        src = self.img.copy().load()
        out = self.img.load()
        w, h = self.img.size
        half = w // 2
        for y in range(h):
            for i in range(half):
                if keep == "left":
                    out[w - 1 - i, y] = src[i, y]
                else:
                    out[i, y] = src[w - 1 - i, y]
        return self

    def mirror_y(self, keep: str = "top") -> "Canvas":
        """把上半镜像到下半。keep 决定保留哪半：top（默认）或 bottom。"""
        src = self.img.copy().load()
        out = self.img.load()
        w, h = self.img.size
        half = h // 2
        for x in range(w):
            for i in range(half):
                if keep == "top":
                    out[x, h - 1 - i] = src[x, i]
                else:
                    out[x, i] = src[x, h - 1 - i]
        return self

    def sym(self, x: int, y: int, c: Any) -> "Canvas":
        """左右对称地画一对点。"""
        self.px(x, y, c)
        self.px(self.w - 1 - int(x), y, c)
        return self

    def flip_x(self) -> "Canvas":
        self.img = self.img.transpose(Image.FLIP_LEFT_RIGHT)
        return self

    def flip_y(self) -> "Canvas":
        self.img = self.img.transpose(Image.FLIP_TOP_BOTTOM)
        return self

    def rotate(self, quarter_turns: int = 1) -> "Canvas":
        """逆时针转 90° 的整数倍。"""
        k = int(quarter_turns) % 4
        if k == 1:
            self.img = self.img.transpose(Image.ROTATE_90)
        elif k == 2:
            self.img = self.img.transpose(Image.ROTATE_180)
        elif k == 3:
            self.img = self.img.transpose(Image.ROTATE_270)
        return self

    def scale(self, factor: int) -> "Canvas":
        """最近邻放大，factor 必须是正整数，不插值所以像素保持硬边。"""
        f = int(factor)
        if f < 1:
            raise ValueError("放大倍数必须 ≥ 1")
        if f > 1:
            self.img = self.img.resize(
                (self.w * f, self.h * f), Image.NEAREST
            )
        return self

    def crop(self, x0: int, y0: int, x1: int, y1: int) -> "Canvas":
        """裁一块出来，坐标含两端。"""
        x0, x1 = sorted((int(x0), int(x1)))
        y0, y1 = sorted((int(y0), int(y1)))
        self.img = self.img.crop((x0, y0, x1 + 1, y1 + 1))
        return self

    def pad(self, left: int = 0, top: int = 0, right: int = 0, bottom: int = 0, c: Any = None) -> "Canvas":
        """四边补空，c 为 None 时补透明。"""
        w, h = self.img.size
        out = Image.new(
            "RGBA", (w + int(left) + int(right), h + int(top) + int(bottom)), color(c)
        )
        out.paste(self.img, (int(left), int(top)))
        self.img = out
        return self

    # ── 输出 ──

    def preview(self, factor: int = 8) -> "Canvas":
        """放大一份看效果，不动原画布。"""
        return self.copy().scale(factor)

    def to_bytes(self) -> bytes:
        import io

        buf = io.BytesIO()
        self.img.save(buf, format="PNG")
        return buf.getvalue()

    def digest(self) -> str:
        """PNG 字节的 sha1。同一次输入重跑结果相同，可拿它断言复现性。"""
        return hashlib.sha1(self.to_bytes()).hexdigest()

    def save(self, path: str) -> str:
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        self.img.save(path, format="PNG")
        return path

    # ── 体检 ──

    def audit(self, max_colors: int = 256, binary_alpha: bool = True) -> dict:
        """按网易贴图的常见要求体检：尺寸、颜色数、alpha 是否只有 0/255。"""
        w, h = self.img.size
        issues = []
        if w & (w - 1) or h & (h - 1):
            issues.append("尺寸 %dx%d 不是 2 的幂" % (w, h))
        cs = self.colors()
        if len(cs) > max_colors:
            issues.append("用了 %d 色，超过上限 %d" % (len(cs), max_colors))
        graded = sorted({p[3] for p in self.pixels() if p[3] not in (0, 255)})
        if binary_alpha and graded:
            issues.append("存在半透明像素（alpha=%s）" % ", ".join(map(str, graded[:6])))
        return {
            "ok": not issues,
            "size": (w, h),
            "unique": len(cs),
            "issues": issues,
        }


# ───────────────────────────── 工具 ─────────────────────────────

def _split_rows(rows: Any) -> list[str]:
    """把多行字符串 / 字符串列表统一成行列表，顺手去掉首尾空行。"""
    if isinstance(rows, str):
        lines = rows.splitlines()
    else:
        lines = [str(r) for r in rows]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return lines


def sheet(canvases: Sequence[Canvas], cols: int = 4, gap: int = 2, bg: Any = None) -> Canvas:
    """把多张画布拼成一张联络表，方便一次看完。"""
    if not canvases:
        raise ValueError("没有画布可拼")
    cols = max(1, int(cols))
    cw = max(c.w for c in canvases)
    ch = max(c.h for c in canvases)
    rows = (len(canvases) + cols - 1) // cols
    out = Canvas(cols * cw + (cols + 1) * gap, rows * ch + (rows + 1) * gap, bg)
    for i, c in enumerate(canvases):
        cx = gap + (i % cols) * (cw + gap)
        cy = gap + (i // cols) * (ch + gap)
        out.img.alpha_composite(c.img, (cx, cy))
    return out
