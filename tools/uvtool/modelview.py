# -*- coding: utf-8 -*-
"""
modelview —— 把模型按六个方向各拍一张正交视图

uvtool 是「把贴图拆开看」，这个反过来：「把模型拼起来看」。
读 geo.json 的骨骼层级与 cube，套上骨骼旋转、按 UV 采样贴图，
用 z-buffer 出六张正交投影：北 南 东 西 上 下。

用法
----
    python modelview.py cow.geo.json cow.png -o out/cow
    python modelview.py model.geo.json tex.png --views north,east --scale 8
    python modelview.py model.geo.json tex.png --sheet      # 六张拼一张
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from dataclasses import dataclass
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
from _repo_paths import cjk_font_candidates  # noqa: E402

# 六个视图：名字 → (看向的方向, 屏幕右, 屏幕上)
# 方向用「相机在哪一侧」表示，内部再取反
VIEWS: dict[str, tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]] = {
    "north": ((0, 0, -1), (1, 0, 0), (0, 1, 0)),
    "south": ((0, 0, 1), (-1, 0, 0), (0, 1, 0)),
    "east":  ((1, 0, 0), (0, 0, 1), (0, 1, 0)),
    "west":  ((-1, 0, 0), (0, 0, -1), (0, 1, 0)),
    "up":    ((0, 1, 0), (1, 0, 0), (0, 0, -1)),
    "down":  ((0, -1, 0), (1, 0, 0), (0, 0, 1)),
}
VIEW_CN = {"north": "北", "south": "南", "east": "东",
           "west": "西", "up": "上", "down": "下"}

# 每个面的法线，以及「纹理 u 轴、v 轴」在 3D 里的方向
# 约定来自 Bedrock：u 向右，v 向下（贴图坐标 y 向下）
FACE_AXES = {
    #        法线        u 方向          v 方向
    "north": ((0, 0, -1), (1, 0, 0), (0, -1, 0)),
    "east":  ((1, 0, 0), (0, 0, -1), (0, -1, 0)),
    "south": ((0, 0, 1), (-1, 0, 0), (0, -1, 0)),
    "west":  ((-1, 0, 0), (0, 0, 1), (0, -1, 0)),
    "up":    ((0, 1, 0), (1, 0, 0), (0, 0, 1)),
    "down":  ((0, -1, 0), (1, 0, 0), (0, 0, -1)),
}
FACES = ("north", "east", "south", "west", "up", "down")


# ───────────────────────────── 矩阵 ─────────────────────────────

def _rot_xyz(rx: float, ry: float, rz: float) -> np.ndarray:
    """按 Blockbench 的 ZYX 顺序：R = Rz · Ry · Rx。角度是度。"""
    a, b, c = math.radians(rx), math.radians(ry), math.radians(rz)
    ca, sa = math.cos(a), math.sin(a)
    cb, sb = math.cos(b), math.sin(b)
    cc, sc = math.cos(c), math.sin(c)
    Rx = np.array([[1, 0, 0], [0, ca, -sa], [0, sa, ca]], dtype=np.float64)
    Ry = np.array([[cb, 0, sb], [0, 1, 0], [-sb, 0, cb]], dtype=np.float64)
    Rz = np.array([[cc, -sc, 0], [sc, cc, 0], [0, 0, 1]], dtype=np.float64)
    return Rz @ Ry @ Rx


def _trans(v: Any) -> np.ndarray:
    m = np.eye(4, dtype=np.float64)
    m[:3, 3] = np.asarray(v, dtype=np.float64)[:3]
    return m


def _around(pivot: Any, rot: Any) -> np.ndarray:
    """绕 pivot 旋转的 4×4：T(pivot) · R · T(-pivot)。"""
    # 注意不能写 pivot or (...)：pivot 可能是 numpy 数组，真值判断会抛异常
    p = np.zeros(3) if pivot is None else np.asarray(pivot, dtype=np.float64)[:3]
    r = (0.0, 0.0, 0.0) if rot is None else rot
    m = np.eye(4, dtype=np.float64)
    m[:3, :3] = _rot_xyz(*[float(x) for x in list(r)[:3]])
    return _trans(p) @ m @ _trans(-p)


# ───────────────────────────── 解析 ─────────────────────────────

@dataclass
class Quad:
    """一个面：4 个世界坐标顶点（按逆时针）+ 贴图矩形 + 所属 cube。"""
    pts: np.ndarray          # 4×3
    normal: np.ndarray       # 3
    u0: float
    v0: float
    uw: float
    vh: float
    flip_x: bool
    flip_y: bool
    owner: str
    face: str = ""


def _num(v: Any, d: float = 0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return d


def load_model(path: str) -> tuple[list[Quad], int, int, str]:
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
            raise ValueError("找不到 geometry 段：%s" % path)
        entry = data[key]
        tex_w = int(_num(entry.get("texturewidth", 64), 64))
        tex_h = int(_num(entry.get("textureheight", 64), 64))
        identifier = key
        bones = entry.get("bones", [])

    by_name = {str(b.get("name", "?")): b for b in bones}
    world_cache: dict[str, np.ndarray] = {}

    def world_of(name: str, depth: int = 0) -> np.ndarray:
        """骨骼的世界变换。父链递归，结果缓存。"""
        if name in world_cache:
            return world_cache[name]
        bone = by_name.get(name)
        if bone is None or depth > 32:
            return np.eye(4)
        parent = bone.get("parent")
        base = world_of(str(parent), depth + 1) if parent else np.eye(4)
        # 世界矩阵只串 rotation，不含 bind_pose_rotation。
        # 原版 cow/pig 的 body 用 bind_pose_rotation=[90,0,0] 把竖直长方体掰成横躯干，
        # 而 head/leg 的 cube 坐标本来就是世界对齐的（头在 z=-14 正前方、y=16 高度）。
        # 若让 bind 进入继承链，头会被再转 90° 飞到 y=35，从上方看就看见一张脸。
        rot = bone.get("rotation") or (0, 0, 0)
        pivot = bone.get("pivot") or (0, 0, 0)
        m = base @ _around(pivot, rot)
        world_cache[name] = m
        return m

    quads: list[Quad] = []
    for bone in bones:
        bname = str(bone.get("name", "?"))
        bw = world_of(bname)
        # mirror 的骨骼要把 UV 水平翻过来，否则左右两条腿贴图朝向一样，接缝对不上
        if bone.get("mirror"):
            bw2_flip = True
        else:
            bw2_flip = False
        # bind_pose_rotation 只作用在这一根骨骼自己的 cube 上，而且方向要取反：
        # Blockbench 记的是「摆姿势时施加的旋转」，cube 坐标本身是反着来的。
        # 牛 body 写 [90,0,0]，直接套会把躯干转到头上方、腿和身体之间空 4 格；
        # 取反后躯干 y 12~22、腿 y 0~12 正好接上，头也刚好贴在前端 z=-8。
        bind = bone.get("bind_pose_rotation")
        if bind:
            inv = [-_num(v) for v in list(bind)[:3]]
            bw2 = bw @ _around(bone.get("pivot") or (0, 0, 0), inv)
        else:
            bw2 = bw
        for ci, cube in enumerate(bone.get("cubes", []) or []):
            owner = "%s#%d" % (bname, ci)
            quads.extend(_cube_quads(cube, bw2, owner, bw2_flip))

    return quads, tex_w, tex_h, identifier


def _cube_quads(cube: dict, bone_world: np.ndarray, owner: str,
                mirror: bool = False) -> list[Quad]:
    origin = np.asarray([_num(v) for v in (cube.get("origin") or (0, 0, 0))[:3]], dtype=np.float64)
    size = np.asarray([_num(v) for v in (cube.get("size") or (0, 0, 0))[:3]], dtype=np.float64)
    inflate = _num(cube.get("inflate", 0))
    if inflate:
        origin = origin - inflate
        size = size + 2 * inflate
    # 零厚度的 cube 是合法的平面（锅的把手、边框都是这么做的）：
    # 只要不是三个轴全零就照常出，退化的那四个面自然算不出面积会被跳过
    if np.any(size < 0) or float(np.prod(size)) <= 0 and int((size > 0).sum()) < 2:
        return []

    # cube 自己的旋转，绕 pivot（没给就用几何中心）
    local = np.eye(4)
    if cube.get("rotation"):
        pivot = cube.get("pivot")
        if pivot is None:
            pivot = origin + size / 2.0
        local = _around(pivot, cube["rotation"])
    M = bone_world @ local

    lo = origin
    hi = origin + size

    # 每个面的贴图矩形
    uv = cube.get("uv")
    rects: dict[str, tuple[float, float, float, float, bool, bool]] = {}
    if isinstance(uv, dict):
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
            rects[name] = (min(x, x + w), min(y, y + h), abs(w), abs(h), w < 0, h < 0)
    elif isinstance(uv, (list, tuple)) and len(uv) >= 2:
        w, h, d = float(size[0]), float(size[1]), float(size[2])
        u, v = _num(uv[0]), _num(uv[1])
        rects = {
            "north": (u + d, v + d, w, h, False, False),
            "east":  (u, v + d, d, h, False, False),
            "south": (u + 2 * d + w, v + d, w, h, False, False),
            "west":  (u + d + w, v + d, d, h, False, False),
            "up":    (u + d, v, w, d, False, False),
            "down":  (u + d + w, v, w, d, False, False),
        }
    else:
        return []

    out: list[Quad] = []
    for name in FACES:
        if name not in rects:
            continue
        u0, v0, uw, vh, fx, fy = rects[name]
        if uw <= 0 or vh <= 0:
            continue
        normal, ax_u, ax_v = FACE_AXES[name]
        n = np.asarray(normal, dtype=np.float64)

        # 面所在的那个平面上的一个角：法线方向取 lo 或 hi
        # 再用 u/v 轴的正负确定四个角的排列
        corner = np.where(n > 0, hi, lo).astype(np.float64)
        # 把不在法线上的坐标归到面中心，避免浮点误差
        for axis in range(3):
            if n[axis] == 0:
                corner[axis] = (lo[axis] + hi[axis]) / 2.0

        au = np.asarray(ax_u, dtype=np.float64)
        av = np.asarray(ax_v, dtype=np.float64)
        # 面的尺寸 = u 轴方向长度 × v 轴方向长度
        span_u = float(np.dot(hi - lo, np.abs(au)))
        span_v = float(np.dot(hi - lo, np.abs(av)))

        # 从 corner 出发沿 -u、-v 走（corner 是 u/v 的正向端）
        start = corner - au * (span_u if np.dot(au, corner - lo) > 0 else 0) \
                       - av * (span_v if np.dot(av, corner - lo) > 0 else 0)
        # 上面这行容易绕，直接用定义重算：取 u/v 都为最小值的那个角
        start = corner.copy()
        for axis in range(3):
            if au[axis] > 0:
                start[axis] = lo[axis]
            elif au[axis] < 0:
                start[axis] = hi[axis]
            if av[axis] > 0:
                start[axis] = lo[axis]
            elif av[axis] < 0:
                start[axis] = hi[axis]

        p00 = start
        p10 = start + au * span_u
        p11 = start + au * span_u + av * span_v
        p01 = start + av * span_v

        pts = np.stack([p00, p10, p11, p01])
        pts_h = np.hstack([pts, np.ones((4, 1))])
        world_pts = (M @ pts_h.T).T[:, :3]
        world_n = M[:3, :3] @ n
        norm = np.linalg.norm(world_n)
        if norm > 1e-9:
            world_n = world_n / norm

        out.append(Quad(
            pts=world_pts, normal=world_n,
            u0=u0, v0=v0, uw=uw, vh=vh,
            flip_x=(fx != mirror), flip_y=fy, owner=owner, face=name,
        ))
    return out


# ───────────────────────────── 光栅化 ─────────────────────────────

def _sample(tex: np.ndarray, tu: np.ndarray, tv: np.ndarray) -> np.ndarray:
    """最近邻采样。tu/tv 是浮点贴图坐标，返回 HxWx4。"""
    th, tw = tex.shape[0], tex.shape[1]
    ix = np.clip(np.floor(tu).astype(np.int32), 0, tw - 1)
    iy = np.clip(np.floor(tv).astype(np.int32), 0, th - 1)
    return tex[iy, ix]


def render_view(quads: list[Quad], tex: np.ndarray, view: str,
                px_per_unit: float = 8.0, margin: int = 4,
                return_ids: bool = False):
    """按某个视图方向做正交投影，z-buffer 出图。

    return_ids=True 时多返回一张 int32 的归属图：每个像素记着是第几个 quad 画的，
    -1 表示背景。存转换数据时靠它把渲染结果反推回模型的面。
    """
    cam_dir, right, up = VIEWS[view]
    cam = np.asarray(cam_dir, dtype=np.float64)
    r = np.asarray(right, dtype=np.float64)
    u = np.asarray(up, dtype=np.float64)

    # cam 是「相机在哪一侧」，法线朝相机才看得见
    # 保留原始下标，归属图里记的就是这个号
    visible = [(i, q) for i, q in enumerate(quads) if float(np.dot(q.normal, cam)) > 1e-6]
    if not visible:
        blank = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
        if return_ids:
            empty = np.full((8, 8), -1, dtype=np.int32)
            return blank, empty, empty.copy()
        return blank
    visible.sort(key=lambda iq: iq[0])
    vquads = [q for _, q in visible]

    allpts = np.vstack([q.pts for q in vquads])
    sx = allpts @ r
    sy = allpts @ u
    # 深度取负：离相机越近数值越小，配合 z < sub 做「近的赢」
    sz = -(allpts @ cam)

    x0, x1 = float(sx.min()), float(sx.max())
    y0, y1 = float(sy.min()), float(sy.max())
    W = max(1, int(math.ceil((x1 - x0) * px_per_unit)) + margin * 2)
    H = max(1, int(math.ceil((y1 - y0) * px_per_unit)) + margin * 2)

    color = np.zeros((H, W, 4), dtype=np.uint8)
    depth = np.full((H, W), np.inf, dtype=np.float64)
    ids = np.full((H, W), -1, dtype=np.int32)
    # 每个像素采的是哪个 texel（iy * tex_w + ix）。正向记下来，
    # 逆向就不用再反推一遍坐标，误差为零。
    tex_idx = np.full((H, W), -1, dtype=np.int32)
    th_, tw_ = tex.shape[0], tex.shape[1]

    for qid, q in visible:
        p = q.pts
        pxs = (p @ r - x0) * px_per_unit + margin
        pys = (y1 - (p @ u)) * px_per_unit + margin   # 屏幕 y 向下
        pzs = -(p @ cam)

        # 贴图四角：左上(0,0) 右上(uw,0) 右下(uw,vh) 左下(0,vh)
        tu0, tv0 = q.u0, q.v0
        tu1, tv1 = q.u0 + q.uw, q.v0 + q.vh
        if q.flip_x:
            tu0, tu1 = tu1, tu0
        if q.flip_y:
            tv0, tv1 = tv1, tv0
        uvs = np.array([[tu0, tv0], [tu1, tv0], [tu1, tv1], [tu0, tv1]])

        # 四边形拆两个三角形：012 和 023
        for tri in ((0, 1, 2), (0, 2, 3)):
            i0, i1, i2 = tri
            ax, ay, az = pxs[i0], pys[i0], pzs[i0]
            bx, by, bz = pxs[i1], pys[i1], pzs[i1]
            cx, cy, cz = pxs[i2], pys[i2], pzs[i2]

            minx = max(0, int(math.floor(min(ax, bx, cx))))
            maxx = min(W - 1, int(math.ceil(max(ax, bx, cx))))
            miny = max(0, int(math.floor(min(ay, by, cy))))
            maxy = min(H - 1, int(math.ceil(max(ay, by, cy))))
            if minx > maxx or miny > maxy:
                continue

            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(den) < 1e-12:
                continue

            ys, xs = np.mgrid[miny:maxy + 1, minx:maxx + 1]
            gx = xs + 0.5
            gy = ys + 0.5
            w0 = ((by - cy) * (gx - cx) + (cx - bx) * (gy - cy)) / den
            w1 = ((cy - ay) * (gx - cx) + (ax - cx) * (gy - cy)) / den
            w2 = 1.0 - w0 - w1
            inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
            if not inside.any():
                continue

            z = w0 * az + w1 * bz + w2 * cz
            sub = depth[miny:maxy + 1, minx:maxx + 1]
            better = inside & (z < sub - 1e-9)
            if not better.any():
                continue

            tu = w0 * uvs[i0, 0] + w1 * uvs[i1, 0] + w2 * uvs[i2, 0]
            tv = w0 * uvs[i0, 1] + w1 * uvs[i1, 1] + w2 * uvs[i2, 1]
            rgba = _sample(tex, tu[better], tv[better])

            sub[better] = z[better]
            csub = color[miny:maxy + 1, minx:maxx + 1]
            csub[better] = rgba
            ids[miny:maxy + 1, minx:maxx + 1][better] = qid
            # 和 _sample 用同一套取整，保证记下的就是真正被采到的那个 texel
            bix = np.clip(np.floor(tu[better]).astype(np.int32), 0, tw_ - 1)
            biy = np.clip(np.floor(tv[better]).astype(np.int32), 0, th_ - 1)
            tex_idx[miny:maxy + 1, minx:maxx + 1][better] = biy * tw_ + bix

    img = Image.fromarray(color, mode="RGBA")
    return (img, ids, tex_idx) if return_ids else img


# ───────────────────────────── 存转换数据 ─────────────────────────────

SCHEMA = "uvtool/reverse/1"


def _rle(ids: np.ndarray) -> list[list[int]]:
    """把一行 int32 压成 [起点, 长度, 值] 的列表。"""
    runs: list[list[int]] = []
    if ids.size == 0:
        return runs
    start = 0
    cur = int(ids[0])
    for i in range(1, ids.size):
        v = int(ids[i])
        if v != cur:
            runs.append([start, i - start, cur])
            start, cur = i, v
    runs.append([start, int(ids.size) - start, cur])
    return runs


def _unrle(runs: list[list[int]], width: int) -> np.ndarray:
    out = np.full(width, -1, dtype=np.int32)
    for start, length, val in runs:
        out[int(start):int(start) + int(length)] = int(val)
    return out


def texture_owners(quads: list[Quad], tex_w: int, tex_h: int) -> dict[int, list[int]]:
    """贴图每个像素被哪些 quad 用到。

    一个像素被多个面共用是常态（牛的四条腿共用同一块 UV），
    所以这里记的是列表，不挑一个。逆向时想还原哪一个由使用者决定。
    """
    owners: dict[int, list[int]] = {}
    for qi, q in enumerate(quads):
        x0 = max(0, int(math.floor(q.u0)))
        y0 = max(0, int(math.floor(q.v0)))
        x1 = min(tex_w, int(math.ceil(q.u0 + q.uw)))
        y1 = min(tex_h, int(math.ceil(q.v0 + q.vh)))
        for y in range(y0, y1):
            for x in range(x0, x1):
                key = y * tex_w + x
                lst = owners.get(key)
                if lst is None:
                    owners[key] = [qi]
                elif lst[-1] != qi:
                    lst.append(qi)
    return owners


def dump_data(model_path: str, tex_path: str, quads: list[Quad],
              tex_w: int, tex_h: int, identifier: str,
              views: dict[str, dict], px_per_unit: float, margin: int) -> dict:
    """把这次转换用到的全部信息写成可逆的 JSON。

    逆向需要的三样都在里面：
      1. quads —— 每个面的 3D 四角、法线、贴图矩形、所属 cube 与面名
      2. texture_pixels —— 贴图像素 → quad 列表（共用的情况保留全部）
      3. views —— 每张渲染图的尺寸、投影参数，以及像素 → quad 的 RLE
    """
    owners = texture_owners(quads, tex_w, tex_h)

    # 像素表按「同一组使用者」合并成块，64×32 的贴图通常只剩几十条
    px_rows: list[list] = []
    for y in range(tex_h):
        row = []
        for x in range(tex_w):
            row.append(tuple(owners.get(y * tex_w + x, ())))
        # 行内按相同 tuple 压成段
        start = 0
        cur = row[0] if row else ()
        for i in range(1, len(row)):
            if row[i] != cur:
                if cur:
                    px_rows.append([y, start, i - start, list(cur)])
                start, cur = i, row[i]
        if cur:
            px_rows.append([y, start, len(row) - start, list(cur)])

    quad_list = []
    for qi, q in enumerate(quads):
        quad_list.append({
            "id": qi,
            "owner": q.owner,
            "face": q.face,
            "uv": {
                "u0": round(q.u0, 6), "v0": round(q.v0, 6),
                "w": round(q.uw, 6), "h": round(q.vh, 6),
                "flip_x": bool(q.flip_x), "flip_y": bool(q.flip_y),
            },
            "corners": [[round(float(c), 6) for c in p] for p in q.pts],
            "normal": [round(float(c), 6) for c in q.normal],
        })

    view_data = {}
    for name, info in views.items():
        ids = info["ids"]
        tex_idx = info["tex_idx"]
        view_data[name] = {
            "width": int(info["img"].width),
            "height": int(info["img"].height),
            "origin": [round(float(v), 6) for v in info["origin"]],
            # 按行分组，行号就是数组下标，段里只存 [起点, 长度, 值]
            "runs": [_rle(ids[row]) for row in range(ids.shape[0])],
            # 每个像素采到的 texel 下标（iy * tex_w + ix），逆向直接查这张表
            "tex": [_rle(tex_idx[row]) for row in range(tex_idx.shape[0])],
        }

    return {
        "schema": SCHEMA,
        "source": {
            "model": os.path.abspath(model_path),
            "texture": os.path.abspath(tex_path),
            "identifier": identifier,
            "model_sha1": _sha1_file(model_path),
            "texture_sha1": _sha1_file(tex_path),
        },
        "texture": {"width": tex_w, "height": tex_h},
        "projection": {"px_per_unit": px_per_unit, "margin": margin},
        "quads": quad_list,
        "texture_pixels": px_rows,
        "views": view_data,
    }


def _sha1_file(path: str) -> str:
    import hashlib
    h = hashlib.sha1()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_ids(dump: dict, view: str) -> np.ndarray:
    """从 dump 里还原某张视图的归属图（每个像素是第几个 quad 画的）。"""
    return _load_map(dump, view, "runs")


def load_tex_index(dump: dict, view: str) -> np.ndarray:
    """从 dump 里还原某张视图的 texel 索引图（每个像素采的是哪个 texel）。"""
    return _load_map(dump, view, "tex")


def _load_map(dump: dict, view: str, key: str) -> np.ndarray:
    info = dump["views"][view]
    w, h = int(info["width"]), int(info["height"])
    out = np.full((h, w), -1, dtype=np.int32)
    rows = info.get(key) or ()
    for row, runs in enumerate(rows):
        if row >= h:
            break
        for start, length, val in runs:
            out[row, int(start):int(start) + int(length)] = int(val)
    return out


def rebuild_view(dump: dict, tex: np.ndarray, view: str) -> Image.Image:
    """只用 dump 里的数据把图重新画出来，用来验证可逆。"""
    quads = [Quad(
        pts=np.asarray(q["corners"], dtype=np.float64),
        normal=np.asarray(q["normal"], dtype=np.float64),
        u0=q["uv"]["u0"], v0=q["uv"]["v0"], uw=q["uv"]["w"], vh=q["uv"]["h"],
        flip_x=q["uv"]["flip_x"], flip_y=q["uv"]["flip_y"],
        owner=q["owner"], face=q["face"],
    ) for q in dump["quads"]]

    info = dump["views"][view]
    W, H = int(info["width"]), int(info["height"])
    ids = load_ids(dump, view)

    color = np.zeros((H, W, 4), dtype=np.uint8)
    for qid in np.unique(ids):
        if qid < 0:
            continue
        q = quads[int(qid)]
        ys, xs = np.nonzero(ids == qid)
        if not len(ys):
            continue
        tu, tv = pixel_to_uv(dump, view, q, xs, ys)
        color[ys, xs] = _sample(tex, tu, tv)
    return Image.fromarray(color, mode="RGBA")


def pixel_to_uv(dump: dict, view: str, q: "Quad",
                xs: np.ndarray, ys: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """把视图上的像素坐标反推成贴图坐标。

    正交投影可以精确求逆：屏幕坐标 → 射线 → 与该面所在平面求交 → 用面的 u/v 轴换算。
    正向渲染和逆向还原共用这一段，保证两边是同一套换算。
    """
    info = dump["views"][view]
    cam = np.asarray(VIEWS[view][0], dtype=np.float64)
    r = np.asarray(VIEWS[view][1], dtype=np.float64)
    u = np.asarray(VIEWS[view][2], dtype=np.float64)
    ppu = float(dump["projection"]["px_per_unit"])
    margin = int(dump["projection"]["margin"])
    ox, oy = float(info["origin"][0]), float(info["origin"][1])

    sx = (xs + 0.5 - margin) / ppu + ox
    sy = oy - (ys + 0.5 - margin) / ppu

    n = q.normal
    dn = float(np.dot(cam, n))
    if abs(dn) < 1e-9:
        return np.zeros(len(xs)), np.zeros(len(ys))

    # 世界点 = r*sx + u*sy + cam*t，代进平面方程解 t
    base = np.outer(sx, r) + np.outer(sy, u)
    t = (float(np.dot(q.pts[0], n)) - base @ n) / dn
    P = base + np.outer(t, cam)

    _, ax_u, ax_v = FACE_AXES[q.face]
    au = np.asarray(ax_u, dtype=np.float64)
    av = np.asarray(ax_v, dtype=np.float64)
    origin_pt = uv_origin(q, au, av)

    fu = ((P - origin_pt) @ au) / max(q.uw, 1e-9)
    fv = ((P - origin_pt) @ av) / max(q.vh, 1e-9)
    if q.flip_x:
        fu = 1.0 - fu
    if q.flip_y:
        fv = 1.0 - fv
    # 不夹取：夹了会把矩形外的采样偷偷算成边上的 texel，
    # 逆向时就会把邻居的颜色写进自己的格子。越界由调用方按矩形过滤。
    tu = q.u0 + fu * q.uw
    tv = q.v0 + fv * q.vh
    return tu, tv


def uv_origin(q: "Quad", au: np.ndarray, av: np.ndarray) -> np.ndarray:
    """面的贴图原点：沿 u、v 轴都取最小端的那个角。"""
    origin = q.pts[0].astype(np.float64).copy()
    for c in q.pts:
        for axis in range(3):
            if au[axis] > 0:
                origin[axis] = min(origin[axis], c[axis])
            elif au[axis] < 0:
                origin[axis] = max(origin[axis], c[axis])
            if av[axis] > 0:
                origin[axis] = min(origin[axis], c[axis])
            elif av[axis] < 0:
                origin[axis] = max(origin[axis], c[axis])
    return origin


CONFLICT_POLICIES = ("diff", "vote", "first", "last")


def rebuild_texture(dump: dict, images: dict, base: np.ndarray | None = None,
                    policy: str = "diff") -> tuple[np.ndarray, np.ndarray, dict]:
    """逆向：从展开的几张视图还原出原贴图。

    对每张视图里属于某个面的像素，反推它在贴图上的位置，把颜色写回去。
    正向渲染时同一个 texel 的整个覆盖范围内采样到的是同一个颜色，
    所以正常情况下同一个 texel 收到的所有投票都一致，没有插值误差。

    冲突只发生在「多个面共用同一块 UV」时（牛的四条腿就是），
    同一 texel 被不同面看到且颜色不同，按 policy 决定留谁：

      diff  —— 与底图差得最远的赢。你只改了其中一处时，改动会自动胜出，
               没动过的那些票与底图一致，不会覆盖你的修改。
      vote  —— 众数，少数噪声被投掉。
      first —— 先到的赢，按 images 遍历顺序。
      last  —— 后到的覆盖先到的。

    base 给底图，没被任何视图看到的 texel 保留底图内容。
    返回 (贴图, 看到次数, 冲突报告)。
    """
    if policy not in CONFLICT_POLICIES:
        raise ValueError("不认识的冲突策略 %r（可选 %s）" %
                         (policy, ", ".join(CONFLICT_POLICIES)))
    tw, th = int(dump["texture"]["width"]), int(dump["texture"]["height"])
    if base is None:
        tex = np.zeros((th, tw, 4), dtype=np.uint8)
        ref = np.zeros((th, tw, 4), dtype=np.int32)
    else:
        if base.shape[0] != th or base.shape[1] != tw:
            raise ValueError("底图尺寸对不上：数据 %dx%d，底图 %dx%d" %
                             (tw, th, base.shape[1], base.shape[0]))
        tex = base.copy()
        ref = base.astype(np.int32)
    hits = np.zeros((th, tw), dtype=np.int32)

    quads = [Quad(
        pts=np.asarray(q["corners"], dtype=np.float64),
        normal=np.asarray(q["normal"], dtype=np.float64),
        u0=q["uv"]["u0"], v0=q["uv"]["v0"], uw=q["uv"]["w"], vh=q["uv"]["h"],
        flip_x=q["uv"]["flip_x"], flip_y=q["uv"]["flip_y"],
        owner=q["owner"], face=q["face"],
    ) for q in dump["quads"]]

    votes: dict[tuple[int, int], list[tuple[int, int, int, int]]] = {}

    for view, img in images.items():
        if view not in dump["views"]:
            continue
        if "tex" not in dump["views"][view]:
            raise ValueError("这份 dump 没有 texel 索引表，请用新版 modelview.py 重新生成")
        ids = load_ids(dump, view)
        tid = load_tex_index(dump, view)
        h, w = ids.shape
        if img.shape[0] != h or img.shape[1] != w:
            raise ValueError("视图 %s 尺寸对不上：数据 %dx%d，实际 %dx%d" %
                             (view, w, h, img.shape[1], img.shape[0]))
        # 只处理被某个面画到的像素。同一个 texel 会被面内多个像素采到
        # （放大后 100 个像素对应 1 个 texel），这些票全部保留，
        # 由策略裁决——diff 就能挑出「你改过的那一个像素」。
        ys, xs = np.nonzero(ids >= 0)
        ti = tid[ys, xs]
        ok = ti >= 0
        ys, xs, ti = ys[ok], xs[ok], ti[ok]
        for k in range(len(ti)):
            key = (int(ti[k] // tw), int(ti[k] % tw))
            votes.setdefault(key, []).append(tuple(int(v) for v in img[ys[k], xs[k]]))

    conflicted = 0
    for (iy, ix), cols in votes.items():
        hits[iy, ix] = len(cols)
        uniq = list(dict.fromkeys(cols))
        if len(uniq) == 1:
            tex[iy, ix] = np.array(uniq[0], dtype=np.uint8)
            continue
        conflicted += 1
        if policy == "first":
            tex[iy, ix] = np.array(cols[0], dtype=np.uint8)
        elif policy == "last":
            tex[iy, ix] = np.array(cols[-1], dtype=np.uint8)
        elif policy == "vote":
            counts: dict[tuple[int, int, int, int], int] = {}
            for c in cols:
                counts[c] = counts.get(c, 0) + 1
            win = max(counts.items(), key=lambda kv: (kv[1], kv[0]))[0]
            tex[iy, ix] = np.array(win, dtype=np.uint8)
        else:  # diff：与底图差得最远的赢
            old = ref[iy, ix]
            best = max(uniq, key=lambda c: int(np.abs(np.asarray(c, np.int32) - old).sum()))
            tex[iy, ix] = np.array(best, dtype=np.uint8)

    report = {
        "policy": policy,
        "texels": int(len(votes)),
        "conflicted": conflicted,
        "multi": int(sum(1 for v in votes.values() if len(set(v)) > 1)),
        "votes": int(sum(len(v) for v in votes.values())),
    }
    return tex, hits, report


# ───────────────────────────── 输出 ─────────────────────────────

_FONT_CACHE: dict[int, Any] = {}
_CJK_FONT: Any = None


def _find_cjk_font() -> str | None:
    """找一个能写中文的字体。None=还没找，False 记在调用方，str=找到了。"""
    global _CJK_FONT
    if _CJK_FONT is not None:
        return _CJK_FONT or None
    for p in cjk_font_candidates():
        if os.path.exists(p):
            _CJK_FONT = p
            return p
    _CJK_FONT = False
    return None


def _font(size: int):
    if size in _FONT_CACHE:
        return _FONT_CACHE[size]
    path = _find_cjk_font()
    font = None
    if path:
        try:
            font = ImageFont.truetype(path, size)
        except Exception:
            font = None
    if font is None:
        font = ImageFont.load_default()
    _FONT_CACHE[size] = font
    return font


def make_sheet(images: dict[str, Image.Image], cols: int = 3, gap: int = 8,
               bg=(30, 30, 30, 255)) -> Image.Image:
    """六张视图拼成一张，标上方向名。"""
    names = [n for n in FACES if n in images]
    if not names:
        raise ValueError("没有可拼的视图")
    cols = max(1, min(cols, len(names)))
    cw = max(images[n].width for n in names)
    ch = max(images[n].height for n in names)
    rows = (len(names) + cols - 1) // cols
    head = 16

    W = cols * (cw + gap) + gap
    H = rows * (ch + head + gap) + gap
    out = Image.new("RGBA", (W, H), bg)
    draw = ImageDraw.Draw(out)
    font = _font(12)

    for i, n in enumerate(names):
        cx = gap + (i % cols) * (cw + gap)
        cy = gap + (i // cols) * (ch + head + gap)
        label = "%s %s" % (n, VIEW_CN[n])
        try:
            lw = int(draw.textlength(label, font=font))
        except Exception:
            lw = len(label) * 6
        draw.text((cx + (cw - lw) // 2, cy + 2), label,
                  fill=(170, 170, 170, 255), font=font)
        im = images[n]
        out.alpha_composite(im, (cx + (cw - im.width) // 2, cy + head))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="把模型按六个方向各拍一张正交视图",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    ap.add_argument("model", help="geo.json 路径")
    ap.add_argument("texture", help="贴图 png")
    ap.add_argument("-o", "--out", default="out", help="输出前缀或目录，默认 out")
    ap.add_argument("--views", default="north,east,south,west,up,down",
                    help="要出哪几个视图，逗号分隔")
    ap.add_argument("--scale", type=float, default=8.0, help="每单位多少像素，默认 8")
    ap.add_argument("--sheet", action="store_true", help="额外拼一张总览")
    ap.add_argument("--dump", metavar="JSON", help="把转换数据存成可逆的 json")
    ap.add_argument("--cols", type=int, default=3, help="总览列数，默认 3")
    args = ap.parse_args(argv)

    quads, tex_w, tex_h, ident = load_model(args.model)
    if not quads:
        print("这个模型没有可渲染的面", file=sys.stderr)
        return 2

    tex_img = Image.open(args.texture).convert("RGBA")
    tex = np.asarray(tex_img, dtype=np.uint8)

    wanted = [v.strip() for v in args.views.split(",") if v.strip()]
    bad = [v for v in wanted if v not in VIEWS]
    if bad:
        print("不认识的视图：%s（可选 %s）" % (", ".join(bad), ", ".join(VIEWS)),
              file=sys.stderr)
        return 2

    out = args.out
    if os.path.splitext(out)[1].lower() in (".png", ".jpg"):
        base = os.path.splitext(out)[0]
    else:
        base = out
    parent = os.path.dirname(os.path.abspath(base))
    if parent:
        os.makedirs(parent, exist_ok=True)

    images: dict[str, Image.Image] = {}
    view_info: dict[str, dict] = {}
    for v in wanted:
        img, ids, tidx = render_view(quads, tex, v, args.scale, return_ids=True)
        images[v] = img
        path = "%s_%s.png" % (base, v)
        img.save(path)
        # 记下这张图的投影原点，逆向时靠它把屏幕坐标还原成世界坐标
        vis = [q for q in quads if float(np.dot(q.normal, np.asarray(VIEWS[v][0]))) > 1e-6]
        allpts = np.vstack([q.pts for q in vis])
        rv = np.asarray(VIEWS[v][1], dtype=np.float64)
        uv_ = np.asarray(VIEWS[v][2], dtype=np.float64)
        view_info[v] = {
            "img": img, "ids": ids, "tex_idx": tidx,
            "origin": (float((allpts @ rv).min()), float((allpts @ uv_).max())),
        }
        print("%-6s %s  %dx%d" % (v, path, img.width, img.height))

    if args.sheet and len(images) > 1:
        sheet = make_sheet(images, cols=args.cols)
        sheet.save(base + "_sheet.png")
        print("总览   %s_sheet.png  %dx%d" % (base, sheet.width, sheet.height))

    if args.dump:
        data = dump_data(args.model, args.texture, quads, tex_w, tex_h, ident,
                         view_info, args.scale, 4)
        with open(args.dump, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))
        print("转换数据 %s  %d 字节 / %d 个面" %
              (args.dump, os.path.getsize(args.dump), len(quads)))

    return 0


if __name__ == "__main__":
    sys.exit(main())
