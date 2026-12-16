# -*- coding: utf-8 -*-
"""
uvtool —— 从模型 UV 还原出整图

模型文件里只写着「这个面的贴图从 (18,4) 开始取 12×18 那么大一块」，
真正的画面在贴图里，而且被拆成散落的矩形。uvtool 按 UV 把这些矩形
重新拼回来，给你一张看得懂的整图。

三种输出
--------
unfold  每个 cube 一行，六个面并排摆开，标上名字。看结构用这个。
box     每个 cube 用它原本的展开矩形（贴图里长什么样就长什么样）。
map     在原贴图上描出每个面占的位置，顺便算贴图用了多少。

支持两种 UV 写法
----------------
- box UV：`"uv": [18, 4]`，一个坐标按标准展开铺开六个面（format 1.8 常见）
- 逐面 UV：`"uv": {"north": {"uv": [0, 20], "uv_size": [16, 1]}, ...}`（1.12+）

用法
----
    python uvtool.py cow.geo.json cow.png --mode unfold -o out.png
    python uvtool.py model.geo.json tex.png --mode map --scale 8
    python uvtool.py model.geo.json --mode box --report
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass, field
from typing import Any

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
from _repo_paths import cjk_font_candidates  # noqa: E402

# 六个面的固定顺序，排版和报告都按这个来
FACES = ("north", "east", "south", "west", "up", "down")
FACE_CN = {
    "north": "北", "east": "东", "south": "南",
    "west": "西", "up": "上", "down": "下",
}


# ───────────────────────────── 数据结构 ─────────────────────────────

@dataclass
class Rect:
    x: float
    y: float
    w: float
    h: float

    @property
    def x1(self) -> float:
        return self.x + self.w

    @property
    def y1(self) -> float:
        return self.y + self.h

    def as_tuple(self) -> tuple[int, int, int, int]:
        return (int(round(self.x)), int(round(self.y)),
                int(round(self.x1)), int(round(self.y1)))

    def overlaps(self, other: "Rect") -> bool:
        return not (self.x1 <= other.x or other.x1 <= self.x
                    or self.y1 <= other.y or other.y1 <= self.y)

    def same_as(self, other: "Rect") -> bool:
        """完全重合。四条腿共用一块贴图是原版常见做法，这不算错。"""
        return (abs(self.x - other.x) < 1e-6 and abs(self.y - other.y) < 1e-6
                and abs(self.w - other.w) < 1e-6 and abs(self.h - other.h) < 1e-6)

    def contains(self, other: "Rect") -> bool:
        """一块整包住另一块。也是共用，不算错。"""
        return (self.x <= other.x + 1e-6 and self.y <= other.y + 1e-6
                and self.x1 >= other.x1 - 1e-6 and self.y1 >= other.y1 - 1e-6)

    def area(self) -> float:
        return max(0.0, self.w) * max(0.0, self.h)


@dataclass
class Face:
    name: str
    rect: Rect
    flip_x: bool = False
    flip_y: bool = False


@dataclass
class Cube:
    bone: str
    index: int
    origin: tuple[float, float, float]
    size: tuple[float, float, float]
    faces: list[Face] = field(default_factory=list)

    @property
    def label(self) -> str:
        return "%s#%d" % (self.bone, self.index)


@dataclass
class Model:
    path: str
    identifier: str
    tex_w: int
    tex_h: int
    cubes: list[Cube]

    def all_faces(self) -> list[tuple[Cube, Face]]:
        return [(c, f) for c in self.cubes for f in c.faces]


# ───────────────────────────── 解析 ─────────────────────────────

def _num(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def load_geo(path: str) -> Model:
    """读 geo.json。1.8 的 geometry.xxx 和 1.12+ 的 minecraft:geometry 都认。"""
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)

    if "minecraft:geometry" in data:
        entry = data["minecraft:geometry"][0]
        desc = entry.get("description", {})
        tex_w = int(_num(desc.get("texture_width", 64), 64))
        tex_h = int(_num(desc.get("texture_height", 64), 64))
        identifier = str(desc.get("identifier", "geometry.unknown"))
        bones = entry.get("bones", [])
    else:
        key = next((k for k in data if k != "format_version"), None)
        if key is None:
            raise ValueError("这个 json 里找不到 geometry 段：%s" % path)
        entry = data[key]
        tex_w = int(_num(entry.get("texturewidth", 64), 64))
        tex_h = int(_num(entry.get("textureheight", 64), 64))
        identifier = key
        bones = entry.get("bones", [])

    cubes: list[Cube] = []
    for bone in bones:
        bone_name = str(bone.get("name", "?"))
        for i, raw in enumerate(bone.get("cubes", []) or []):
            cubes.append(_parse_cube(bone_name, i, raw))

    if not cubes:
        raise ValueError("这个模型一个 cube 都没有：%s" % path)

    return Model(path=path, identifier=identifier, tex_w=tex_w, tex_h=tex_h, cubes=cubes)


def _parse_cube(bone: str, index: int, raw: dict) -> Cube:
    origin = tuple(_num(v) for v in (raw.get("origin") or (0, 0, 0)))[:3]
    size = tuple(_num(v) for v in (raw.get("size") or (0, 0, 0)))[:3]
    inflate = _num(raw.get("inflate", 0))
    uv = raw.get("uv")

    cube = Cube(bone=bone, index=index, origin=origin, size=size)  # type: ignore[arg-type]
    if uv is None:
        return cube

    if isinstance(uv, dict):
        cube.faces = _faces_from_dict(uv)
    elif isinstance(uv, (list, tuple)) and len(uv) >= 2:
        cube.faces = _faces_from_box(_num(uv[0]), _num(uv[1]), size, inflate)
    return cube


def _faces_from_dict(uv: dict) -> list[Face]:
    """逐面 UV。uv_size 可能是负数，那表示这块被镜像采样。"""
    faces = []
    for name in FACES:
        if name not in uv:
            continue
        item = uv[name]
        if isinstance(item, dict):
            pos = item.get("uv", [0, 0])
            span = item.get("uv_size", [0, 0])
        else:
            pos, span = item, [0, 0]
        x, y = _num(pos[0]), _num(pos[1])
        w, h = _num(span[0]), _num(span[1])
        faces.append(Face(
            name=name,
            rect=Rect(min(x, x + w), min(y, y + h), abs(w), abs(h)),
            flip_x=w < 0,
            flip_y=h < 0,
        ))
    return faces


def _faces_from_box(u: float, v: float, size: tuple[float, float, float], inflate: float) -> list[Face]:
    """box UV 展开。一个 (u, v) 按标准布局铺出六个面。

    布局（w=宽 h=高 d=深）：
              ┌────┬────┐
              │ up │down│        w×d
          ┌───┼────┼────┼───┐
          │ E │ N  │ W  │ S │   高 h
          └───┴────┴────┴───┘
             d    w    d    w

    整块占 2(w+d) × (h+d)。
    """
    w, h, d = size
    if inflate:
        # inflate 把盒子向外撑，UV 原点跟着往回挪
        w += 2 * inflate
        h += 2 * inflate
        d += 2 * inflate
        u -= inflate
        v -= inflate

    return [
        Face("north", Rect(u + d, v + d, w, h)),
        Face("east", Rect(u, v + d, d, h)),
        Face("south", Rect(u + d + w + d, v + d, w, h)),
        Face("west", Rect(u + d + w, v + d, d, h)),
        Face("up", Rect(u + d, v, w, d)),
        Face("down", Rect(u + d + w, v, w, d)),
    ]


# ───────────────────────────── 取图 ─────────────────────────────

def crop_face(tex: Image.Image, face: Face) -> Image.Image:
    """按 UV 矩形从贴图里抠出一块，必要时翻转。"""
    piece = tex.crop(face.rect.as_tuple())
    if face.flip_x:
        piece = piece.transpose(Image.FLIP_LEFT_RIGHT)
    if face.flip_y:
        piece = piece.transpose(Image.FLIP_TOP_BOTTOM)
    return piece


_FONT_CACHE: dict[int, ImageFont.ImageFont] = {}
_CJK_FONT: str | None | bool = None   # None=还没找, False=找过了没有, str=找到了


def _find_cjk_font() -> str | None:
    """找一个带中文字形的系统字体。找不到就只用英文，别画成一排方块。"""
    global _CJK_FONT
    if _CJK_FONT is not None:
        return _CJK_FONT if isinstance(_CJK_FONT, str) else None
    cands = cjk_font_candidates()
    for p in cands:
        if os.path.isfile(p):
            _CJK_FONT = p
            return p
    _CJK_FONT = False
    return None


def _font(size: int) -> ImageFont.ImageFont:
    """优先用系统中文字体（字号可控），退到 Pillow 自带位图字体。"""
    if size in _FONT_CACHE:
        return _FONT_CACHE[size]
    font: ImageFont.ImageFont
    cjk = _find_cjk_font()
    if cjk:
        try:
            font = ImageFont.truetype(cjk, size)
        except OSError:
            font = _default_font(size)
    else:
        font = _default_font(size)
    _FONT_CACHE[size] = font
    return font


def _default_font(size: int) -> ImageFont.ImageFont:
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # 老 Pillow 不认 size
        return ImageFont.load_default()


def _text_w(draw: ImageDraw.ImageDraw, text: str, font) -> int:
    try:
        return int(draw.textlength(text, font=font))
    except Exception:
        return len(text) * 6


def _center_text(draw: ImageDraw.ImageDraw, cx: int, y: int, text: str, font, fill) -> None:
    """水平居中写字。位图字体不认 anchor，所以自己算宽度。"""
    draw.text((cx - _text_w(draw, text, font) // 2, y), text, fill=fill, font=font)


# ───────────────────────────── 三种输出 ─────────────────────────────

def render_unfold(model: Model, tex: Image.Image, scale: int = 4,
                  gap: int = 3, bg: tuple = (32, 32, 32, 255)) -> Image.Image:
    """每个 cube 一行，六个面并排。这是最像「整图」的视角。"""
    cells = [(c, {f.name: crop_face(tex, f) for f in c.faces}) for c in model.cubes]

    cell_w = max((im.width for _, faces in cells for im in faces.values()), default=1)
    cell_h = max((im.height for _, faces in cells for im in faces.values()), default=1)
    font = _font(12)
    small = _font(11)
    has_cjk = _find_cjk_font() is not None
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    label_w = 12 + max((_text_w(probe, c.label, font) for c, _ in cells), default=48)
    header_h = 26 if has_cjk else 16
    # 列宽要同时容得下画面和表头文字，否则表头会挤成一团
    head_w = max(_text_w(probe, n, small) for n in FACES)
    if has_cjk:
        head_w = max(head_w, max(_text_w(probe, FACE_CN[n], small) for n in FACES))
    col_w = max(cell_w, head_w) + gap * 2

    width = label_w + len(FACES) * col_w
    height = header_h + len(cells) * (cell_h + gap) + gap

    canvas = Image.new("RGBA", (width, height), bg)
    draw = ImageDraw.Draw(canvas)

    # 表头：英文缩写一行，有中文字体就再叠一行中文
    for i, name in enumerate(FACES):
        cx = label_w + i * col_w + col_w // 2
        _center_text(draw, cx, 1, name, small, (155, 155, 155, 255))
        if has_cjk:
            _center_text(draw, cx, 13, FACE_CN[name], small, (115, 115, 115, 255))
        # 列分隔线
        if i:
            draw.line([(label_w + i * col_w, header_h - 3),
                       (label_w + i * col_w, height - 1)], fill=(48, 48, 48, 255))

    for r, (cube, faces) in enumerate(cells):
        y0 = header_h + gap + r * (cell_h + gap)
        # 行底纹，长表格时不容易串行
        if r % 2 == 1:
            draw.rectangle([0, y0 - 1, width - 1, y0 + cell_h], fill=(40, 40, 40, 255))
        draw.text((4, y0 + cell_h // 2 - 7), cube.label, fill=(225, 225, 225, 255), font=font)
        for i, name in enumerate(FACES):
            x0 = label_w + i * col_w + gap
            piece = faces.get(name)
            if piece is None:
                draw.rectangle([x0, y0, x0 + cell_w - 1, y0 + cell_h - 1],
                               outline=(58, 58, 58, 255))
                continue
            # 居中摆放，小面不会缩在左上角
            canvas.alpha_composite(piece, (x0 + (cell_w - piece.width) // 2,
                                           y0 + (cell_h - piece.height) // 2))

    return canvas.resize((width * scale, height * scale), Image.NEAREST)


def render_box(model: Model, tex: Image.Image, scale: int = 4,
               gap: int = 4, bg: tuple = (32, 32, 32, 255)) -> Image.Image:
    """每个 cube 按它原本的展开矩形整块抠出来，保持贴图里的样子。"""
    pieces = []
    for cube in model.cubes:
        if not cube.faces:
            continue
        x0 = min(f.rect.x for f in cube.faces)
        y0 = min(f.rect.y for f in cube.faces)
        x1 = max(f.rect.x1 for f in cube.faces)
        y1 = max(f.rect.y1 for f in cube.faces)
        pieces.append((cube, tex.crop((int(x0), int(y0), int(x1), int(y1)))))

    if not pieces:
        raise ValueError("模型里没有任何 UV")

    cell_w = max(p.width for _, p in pieces)
    label_w = 8 + max(len(c.label) * 6 for c, _ in pieces)

    width = label_w + cell_w + gap * 2
    height = gap + sum(p.height + gap for _, p in pieces)
    canvas = Image.new("RGBA", (width, height), bg)
    draw = ImageDraw.Draw(canvas)
    font = _font(11)

    y = gap
    for cube, piece in pieces:
        draw.text((2, y + piece.height // 2 - 5), cube.label, fill=(220, 220, 220, 255), font=font)
        canvas.alpha_composite(piece, (label_w, y))
        y += piece.height + gap

    return canvas.resize((width * scale, height * scale), Image.NEAREST)


def render_map(model: Model, tex: Image.Image, scale: int = 8,
               dim_unused: bool = True) -> Image.Image:
    """在原贴图上描出每个面占的位置，能一眼看出哪块被谁用了。"""
    base = tex.convert("RGBA")
    if dim_unused:
        # 没被任何面盖住的像素压暗，用到的保持原样
        used = Image.new("L", base.size, 0)
        u = ImageDraw.Draw(used)
        for _, face in model.all_faces():
            u.rectangle(face.rect.as_tuple(), fill=255)
        dark = Image.new("RGBA", base.size, (0, 0, 0, 170))
        base = Image.composite(base, Image.alpha_composite(base, dark), used)

    out = base.resize((base.width * scale, base.height * scale), Image.NEAREST)
    draw = ImageDraw.Draw(out)

    palette = [(255, 90, 90), (90, 200, 255), (255, 210, 90), (150, 255, 130),
               (220, 140, 255), (255, 160, 80), (120, 220, 200), (200, 200, 120)]
    for ci, cube in enumerate(model.cubes):
        color = palette[ci % len(palette)]
        for face in cube.faces:
            x0, y0, x1, y1 = face.rect.as_tuple()
            draw.rectangle([x0 * scale, y0 * scale, x1 * scale - 1, y1 * scale - 1],
                           outline=color + (255,))

    # 网格线，方便对坐标
    step = 8 * scale
    for x in range(0, out.width, step):
        draw.line([(x, 0), (x, out.height)], fill=(255, 255, 255, 40))
    for y in range(0, out.height, step):
        draw.line([(0, y), (out.width, y)], fill=(255, 255, 255, 40))

    return out


# ───────────────────────────── 报告 ─────────────────────────────

def report(model: Model) -> dict:
    faces = model.all_faces()
    total_area = model.tex_w * model.tex_h

    used = Image.new("L", (model.tex_w, model.tex_h), 0)
    d = ImageDraw.Draw(used)
    oob = []
    for cube, face in faces:
        x0, y0, x1, y1 = face.rect.as_tuple()
        if x0 < 0 or y0 < 0 or x1 > model.tex_w or y1 > model.tex_h:
            oob.append("%s/%s -> %s" % (cube.label, face.name, (x0, y0, x1, y1)))
        d.rectangle([max(0, x0), max(0, y0), min(model.tex_w - 1, x1 - 1),
                     min(model.tex_h - 1, y1 - 1)], fill=255)
    covered = sum(1 for p in used.tobytes() if p)

    # 只报「部分交叠」：完全重合或一方包住另一方都是共用贴图，属正常做法
    overlaps = []
    for i in range(len(faces)):
        for j in range(i + 1, len(faces)):
            (ca, fa), (cb, fb) = faces[i], faces[j]
            ra, rb = fa.rect, fb.rect
            if not (ra.area() and rb.area()):
                continue
            if not ra.overlaps(rb) or ra.same_as(rb) or ra.contains(rb) or rb.contains(ra):
                continue
            overlaps.append("%s/%s × %s/%s" % (ca.label, fa.name, cb.label, fb.name))

    return {
        "identifier": model.identifier,
        "texture": (model.tex_w, model.tex_h),
        "cubes": len(model.cubes),
        "faces": len(faces),
        "no_uv": [c.label for c in model.cubes if not c.faces],
        "out_of_bounds": oob,
        "overlaps": overlaps[:20],
        "overlap_count": len(overlaps),
        "covered_pixels": covered,
        "coverage": (covered / float(total_area)) if total_area else 0.0,
    }


# ───────────────────────────── 命令行 ─────────────────────────────

def _find_texture(model_path: str, identifier: str) -> str | None:
    """没给贴图时，在模型旁边按名字猜一个。"""
    root = os.path.dirname(os.path.abspath(model_path))
    stem = os.path.splitext(os.path.basename(model_path))[0].replace(".geo", "")
    names = [stem, identifier.replace("geometry.", "")]
    for cand in names:
        base = root
        for _ in range(4):
            for sub in ("", "textures/entity", "textures/blocks", "../textures/entity",
                        "../../textures/entity"):
                p = os.path.normpath(os.path.join(base, sub, cand + ".png"))
                if os.path.isfile(p):
                    return p
            base = os.path.dirname(base)
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="从模型 UV 和贴图还原出整图",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    ap.add_argument("model", help="geo.json 路径")
    ap.add_argument("texture", nargs="?", help="贴图 png；不给就按模型名猜")
    ap.add_argument("--mode", choices=("unfold", "box", "map"), default="unfold",
                    help="unfold=每 cube 六个面并排（默认）；box=按原展开矩形；map=在原贴图上描框")
    ap.add_argument("-o", "--out", help="输出图片路径")
    ap.add_argument("--scale", type=int, default=4, help="放大倍数，默认 4")
    ap.add_argument("--report", action="store_true", help="打印报告")
    args = ap.parse_args(argv)

    model = load_geo(args.model)

    tex_path = args.texture or _find_texture(args.model, model.identifier)
    if not tex_path or not os.path.isfile(tex_path):
        print("找不到贴图，用 --texture 指定一个", file=sys.stderr)
        return 2

    tex = Image.open(tex_path).convert("RGBA")
    if tex.size != (model.tex_w, model.tex_h):
        print("注意：贴图是 %dx%d，模型写的是 %dx%d"
              % (tex.width, tex.height, model.tex_w, model.tex_h), file=sys.stderr)

    if args.report:
        r = report(model)
        print("模型      %s" % r["identifier"])
        print("贴图      %dx%d" % r["texture"])
        print("cube/面   %d / %d" % (r["cubes"], r["faces"]))
        print("覆盖率    %.1f%%（%d 像素）" % (r["coverage"] * 100, r["covered_pixels"]))
        if r["no_uv"]:
            print("没有 UV  %s" % ", ".join(r["no_uv"]))
        if r["out_of_bounds"]:
            print("越界      %s" % "; ".join(r["out_of_bounds"]))
        if r["overlap_count"]:
            print("重叠 %d 处  %s" % (r["overlap_count"], "; ".join(r["overlaps"])))

    render = {"unfold": render_unfold, "box": render_box, "map": render_map}[args.mode]
    img = render(model, tex, args.scale)

    out = args.out or os.path.splitext(args.model)[0] + ".%s.png" % args.mode
    parent = os.path.dirname(os.path.abspath(out))
    if parent:
        os.makedirs(parent, exist_ok=True)
    img.save(out)
    print("已写出 %s  %dx%d" % (out, img.width, img.height))
    return 0


if __name__ == "__main__":
    sys.exit(main())
