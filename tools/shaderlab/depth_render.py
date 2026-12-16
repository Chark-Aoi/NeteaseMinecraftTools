# -*- coding: utf-8 -*-
"""轴对齐世界 -> 深度视图的软件光栅器（纯 numpy，不需要 GPU、不需要游戏）。

给 solve_rotation.py 造测试数据用：从任意相机位姿算出一张深度图，同时给出
线性的 viewZ 和 OpenGL 那种非线性深度缓冲值（0..1，可直接喂给 shader）。

    from depth_render import Camera, Scene, render_depth, to_depth_buffer

    sc  = Scene()
    sc.add_terrain(seed=7, size=14, height=6)
    cam = Camera(eye=(22, 15, 22), yaw=135, pitch=30)
    viewz, hit = render_depth(cam, sc, 160, 90)
    dbuf = to_depth_buffer(viewz, cam.near, cam.far)

坐标约定与游戏一致：y 向上，pitch 低头为正，yaw 逆时针（俯视）。
"""
import argparse
import math
import os

import numpy as np


# ---------------------------------------------------------------- 相机

def basis(yaw, pitch):
    """(fwd, right, up)，角度制。与 solve_rotation.basis 完全一致。"""
    cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    cp, sp = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
    fwd = np.array([-sy * cp, -sp, cy * cp])
    right = np.array([-cy, 0.0, -sy])
    return fwd, right, np.cross(right, fwd)


class Camera:
    """针孔相机。eye 是眼睛位置，yaw/pitch 单位度。"""

    def __init__(self, eye=(0, 0, 0), yaw=0.0, pitch=0.0,
                 fov_deg=60.0, aspect=16 / 9.0, near=0.025, far=64.0):
        self.eye = np.asarray(eye, float)
        self.yaw = float(yaw)
        self.pitch = float(pitch)
        self.fov_deg = float(fov_deg)
        self.aspect = float(aspect)
        self.near = float(near)
        self.far = float(far)

    @property
    def tan_h(self):
        return math.tan(math.radians(self.fov_deg) * 0.5)

    @classmethod
    def look_at(cls, eye, target, **kw):
        """从 eye 看向 target，自动算 yaw/pitch。"""
        d = np.asarray(target, float) - np.asarray(eye, float)
        d = d / np.linalg.norm(d)
        pitch = math.degrees(math.asin(max(-1.0, min(1.0, -d[1]))))
        yaw = math.degrees(math.atan2(-d[0], d[2]))
        return cls(eye=eye, yaw=yaw, pitch=pitch, **kw)

    @classmethod
    def orbit(cls, target, radius, yaw, pitch, **kw):
        """绕 target 球面环绕：先按朝向反推眼睛位置。"""
        fwd, _, _ = basis(yaw, pitch)
        eye = np.asarray(target, float) - np.asarray(fwd, float) * radius
        return cls(eye=eye, yaw=yaw, pitch=pitch, **kw)

    def __repr__(self):
        return ('Camera(eye=(%.2f,%.2f,%.2f), yaw=%.1f, pitch=%.1f, fov=%.0f)'
                % (*self.eye, self.yaw, self.pitch, self.fov_deg))


# ---------------------------------------------------------------- 场景

class Scene:
    """只放两种图元：轴对齐盒子、任意朝向的矩形面片。"""

    def __init__(self):
        self.boxes = []    # (min3, max3)
        self.planes = []   # (center3, normal3, u_axis3, v_axis3, half_u, half_v)

    def add_box(self, lo, hi):
        self.boxes.append((np.asarray(lo, float), np.asarray(hi, float)))
        return self

    def add_plane(self, center, normal, size_u, size_v, up=(0, 0, 1)):
        """矩形面片：法向 + 两个半边长。up 只用来定面内的 u/v 轴。"""
        n = np.asarray(normal, float)
        n = n / np.linalg.norm(n)
        up = np.asarray(up, float)
        if abs(float(up @ n)) > 0.99:
            up = np.array([1.0, 0.0, 0.0])
        ua = np.cross(up, n)
        ua /= np.linalg.norm(ua)
        va = np.cross(n, ua)
        self.planes.append((np.asarray(center, float), n, ua, va,
                            float(size_u) * 0.5, float(size_v) * 0.5))
        return self

    def add_terrain(self, seed=7, size=14, height=6, base=0):
        """随机方块地形：每列实体柱合并成一个盒子（196 个盒子，不是 600 个）。"""
        rng = np.random.default_rng(seed)
        for x in range(size):
            for z in range(size):
                h = int(rng.integers(0, height)) + 1
                self.add_box((x, base, z), (x + 1, base + h, z + 1))
        return self

    def add_corner(self, size=10.0, height=8.0):
        """地板 + 两面墙的直角房间，法向覆盖 ±X/±Y/±Z，适合测旋转求解。"""
        self.add_plane((size / 2, 0, size / 2), (0, 1, 0), size, size)
        self.add_plane((0, height / 2, size / 2), (1, 0, 0), size, height)
        self.add_plane((size / 2, height / 2, 0), (0, 0, 1), size, height)
        return self

    def __repr__(self):
        return 'Scene(%d boxes, %d planes)' % (len(self.boxes), len(self.planes))


# ---------------------------------------------------------------- 光栅化

def _ray_dirs(cam, w, h):
    """像素中心 -> 相机空间方向（未归一化，z 分量为 1）。"""
    us = (np.arange(w) + 0.5) / w * 2 - 1
    vs = 1 - (np.arange(h) + 0.5) / h * 2
    U, V = np.meshgrid(us, vs)
    a = U * cam.tan_h * cam.aspect
    b = V * cam.tan_h
    fwd, right, up = basis(cam.yaw, cam.pitch)
    return (a[..., None] * right + b[..., None] * up + fwd).reshape(-1, 3)


def _hit_boxes(scene, F, o, best):
    for lo0, hi0 in scene.boxes:
        lo = lo0 - o
        hi = hi0 - o
        with np.errstate(divide='ignore', invalid='ignore'):
            t1 = lo / F
            t2 = hi / F
            tlo = np.minimum(t1, t2)
            thi = np.maximum(t1, t2)
        zero = np.abs(F) < 1e-12
        outside = (zero & ((o < lo0) | (o > hi0))).any(axis=1)
        tmin = np.where(np.isnan(tlo), -np.inf, tlo).max(axis=1)
        tmax = np.where(np.isnan(thi), np.inf, thi).min(axis=1)
        hit = (tmax >= np.maximum(tmin, 0.0)) & (tmin > 1e-4) & (~outside)
        best = np.where(hit & (tmin < best), tmin, best)
    return best


def _hit_planes(scene, F, o, best):
    for c, n, ua, va, hu, hv in scene.planes:
        denom = F @ n
        with np.errstate(divide='ignore', invalid='ignore'):
            t = ((c - o) @ n) / denom
        ok = (np.abs(denom) > 1e-9) & (t > 1e-4)
        if not ok.any():
            continue
        P = o + t[:, None] * F
        lu = (P - c) @ ua
        lv = (P - c) @ va
        ok &= (np.abs(lu) <= hu) & (np.abs(lv) <= hv)
        best = np.where(ok & (t < best), t, best)
    return best


def render_depth(cam, scene, w, h):
    """返回 (viewz, hit)。viewz 是沿视线方向的距离（就是相机空间 z），天空为 inf。"""
    F = _ray_dirs(cam, w, h)
    o = cam.eye[None, :]
    best = np.full(len(F), np.inf)
    best = _hit_boxes(scene, F, o, best)
    best = _hit_planes(scene, F, o, best)
    best = np.where(best <= cam.far, best, np.inf)
    return best.reshape(h, w), np.isfinite(best).reshape(h, w)


def to_depth_buffer(viewz, near, far):
    """viewZ -> OpenGL 非线性深度缓冲值（0..1）。天空记 1.0。"""
    with np.errstate(divide='ignore', invalid='ignore'):
        d = (far - far * near / viewz) / (far - near)
    return np.where(np.isfinite(viewz), d, 1.0)


def to_viewz(dbuf, near, far):
    """深度缓冲值 -> viewZ（to_depth_buffer 的逆）。"""
    with np.errstate(divide='ignore', invalid='ignore'):
        return (far * near) / (far - dbuf * (far - near))


def render_normals(cam, scene, w, h):
    """顺带算相机空间法向图，方便跟 solve_rotation.normals_cam 对照。"""
    viewz, hit = render_depth(cam, scene, w, h)
    F = _ray_dirs(cam, w, h).reshape(h, w, 3)
    P = F * viewz[..., None]
    with np.errstate(invalid='ignore'):
        dx = P[:, 1:] - P[:, :-1]
        dy = P[1:, :] - P[:-1, :]
        c = np.cross(dx[:-1, :], dy[:, :-1])
        n = np.linalg.norm(c, axis=2)
    ok = np.isfinite(n) & (n > 1e-9)
    out = np.zeros((h - 1, w - 1, 3))
    out[ok] = c[ok] / n[ok][:, None]
    return out, ok


# ---------------------------------------------------------------- 存图

def _gray(viewz, near=0.0, far=None):
    """近亮远暗的灰度，天空纯黑。按实际深度范围拉伸，否则远景全挤成一片白。"""
    hit = np.isfinite(viewz)
    if not hit.any():
        return np.zeros(viewz.shape, np.uint8)
    lo, hi = float(viewz[hit].min()), float(viewz[hit].max())
    span = max(hi - lo, 1e-6)
    d = np.where(hit, 1.0 - (viewz - lo) / span, 0.0)
    return (np.clip(d, 0.0, 1.0) * 255).astype(np.uint8)


def save_png(path, viewz, far=64.0):
    from PIL import Image
    Image.fromarray(_gray(viewz, 0.0, far)).save(path)


def save_png16(path, dbuf):
    """16 位深度缓冲原值，给精度测试用（8 位只有 256 级）。"""
    from PIL import Image
    Image.fromarray((np.clip(dbuf, 0.0, 1.0) * 65535).astype(np.uint16)).save(path)


def save_sheet(path, tiles, cols, gap=4):
    """把多张灰度图拼成一张 contact sheet。"""
    from PIL import Image
    h, w = tiles[0].shape
    rows = (len(tiles) + cols - 1) // cols
    W = cols * w + (cols + 1) * gap
    H = rows * h + (rows + 1) * gap
    canvas = np.full((H, W), 255, np.uint8)
    for i, t in enumerate(tiles):
        r, c = divmod(i, cols)
        y = gap + r * (h + gap)
        x = gap + c * (w + gap)
        canvas[y:y + h, x:x + w] = t
    Image.fromarray(canvas).save(path)
    return W, H


# ---------------------------------------------------------------- CLI

def _parse_list(s):
    return [float(v) for v in s.replace(' ', '').split(',') if v]


def main():
    import sys
    # argparse 会把 "-30,0,30" 当成选项名，这里先拼成 --pitch=-30,0,30
    argv = list(sys.argv[1:])
    for i in range(len(argv) - 1):
        if argv[i] in ('--yaw', '--pitch', '--eye', '--size') and argv[i + 1].startswith('-'):
            argv[i:i + 2] = ['%s=%s' % (argv[i], argv[i + 1])]

    ap = argparse.ArgumentParser(description='从任意角度渲染深度视图')
    ap.add_argument('--scene', default='terrain', choices=['terrain', 'corner', 'plane'])
    ap.add_argument('--yaw', default='0,45,90,135,180,225')
    ap.add_argument('--pitch', default='-30,0,30')
    ap.add_argument('--size', default='160x90', help='宽x高')
    ap.add_argument('--fov', type=float, default=60.0)
    ap.add_argument('--eye', default='', help='x,y,z，留空按场景自动取')
    ap.add_argument('--out', default='_depth')
    ap.add_argument('--png16', action='store_true', help='额外存 16 位深度缓冲')
    args = ap.parse_args(argv)

    w, h = (int(v) for v in args.size.lower().split('x'))
    sc = Scene()
    if args.scene == 'terrain':
        sc.add_terrain(seed=7, size=14, height=6)
        eye = (22.0, 15.0, 22.0)
    elif args.scene == 'corner':
        sc.add_corner(size=10.0, height=8.0)
        eye = (3.0, 3.0, 3.0)
    else:
        # 三张互相垂直的面片，绕原点，测退化与法向覆盖
        sc.add_plane((0, -4, 0), (0, 1, 0), 20, 20)
        sc.add_plane((-6, 0, 0), (1, 0, 0), 20, 20)
        sc.add_plane((0, 0, -6), (0, 0, 1), 20, 20)
        eye = (0.0, 2.0, 8.0)
    if args.eye:
        eye = tuple(_parse_list(args.eye))

    os.makedirs(args.out, exist_ok=True)
    cam0 = Camera(eye=eye, fov_deg=args.fov, aspect=w / h)
    ys = _parse_list(args.yaw)
    ps = _parse_list(args.pitch)

    print('%s  eye=%s  %dx%d  fov=%.0f  aspect=%.3f'
          % (sc, tuple(round(v, 2) for v in cam0.eye), w, h, args.fov, cam0.aspect))
    print()
    print('%8s %8s %10s %10s %8s' % ('yaw', 'pitch', '可见像素', '最近', '最远'))

    tiles = []
    for p in ps:
        for y in ys:
            cam = Camera(eye=eye, yaw=y, pitch=p, fov_deg=args.fov, aspect=w / h)
            viewz, hit = render_depth(cam, sc, w, h)
            dbuf = to_depth_buffer(viewz, cam.near, cam.far)
            n = int(hit.sum())
            near_v = float(viewz[hit].min()) if n else float('nan')
            far_v = float(viewz[hit].max()) if n else float('nan')
            print('%8.1f %8.1f %10d %10.2f %8.2f' % (y, p, n, near_v, far_v))
            save_png(os.path.join(args.out, 'y%03d_p%+03d.png' % (int(y) % 360, int(p))), viewz, cam.far)
            if args.png16:
                save_png16(os.path.join(args.out, 'y%03d_p%+03d_16.png' % (int(y) % 360, int(p))), dbuf)
            tiles.append(_gray(viewz, 0.0, cam.far))

    sheet = os.path.join(args.out, '_sheet.png')
    W, H = save_sheet(sheet, tiles, len(ys))
    print()
    print('拼图 %s  %dx%d  （%d 行 pitch x %d 列 yaw，近亮远暗，黑=天空）'
          % (sheet, W, H, len(ps), len(ys)))


if __name__ == '__main__':
    main()
