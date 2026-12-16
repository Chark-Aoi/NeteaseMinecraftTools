# -*- coding: utf-8 -*-
"""solve_rotation.py 的可运行样例：造一张方块地形深度图，从粗朝向迭代解出精确朝向。

不需要游戏、不需要 GLSL、不需要 VIEWPROJ。只要 numpy。

    python demo_solve_rotation.py
"""
import math
import numpy as np

import solve_rotation as sr


def make_depth(yaw, pitch, eye, cubes, sw, sh, tan_h, aspect, far=64.0):
    """把轴对齐立方体集合光栅化成 viewZ 深度图（无命中 = inf）。"""
    f, r, u = sr.basis(yaw, pitch)
    us = (np.arange(sw) + 0.5) / sw * 2 - 1
    vs = 1 - (np.arange(sh) + 0.5) / sh * 2
    U, V = np.meshgrid(us, vs)
    F = (U[..., None] * tan_h * aspect * r + V[..., None] * tan_h * u + f).reshape(-1, 3)
    o = eye[None, :]
    best = np.full(len(F), np.inf)
    for cb in cubes:
        lo, hi = cb - o, cb + 1.0 - o
        with np.errstate(divide='ignore', invalid='ignore'):
            t1, t2 = lo / F, hi / F
        tlo, thi = np.minimum(t1, t2), np.maximum(t1, t2)
        zero = np.abs(F) < 1e-12
        outside = (zero & ((o < cb) | (o > cb + 1.0))).any(axis=1)
        tmin = np.where(np.isnan(tlo), -np.inf, tlo).max(axis=1)
        tmax = np.where(np.isnan(thi), np.inf, thi).min(axis=1)
        hit = (tmax >= np.maximum(tmin, 0.0)) & (tmin > 1e-4) & (~outside)
        best = np.where(hit & (tmin < best), tmin, best)
    return np.where(best < far, best, np.inf).reshape(sh, sw)


def main():
    aspect = 480 / 270.0
    tan_h = math.tan(math.radians(30.0))     # 竖直 FOV 60 度
    eye = np.array([22.0, 15.0, 22.0])
    true_yaw, true_pitch = 135.0, 30.0       # 真值

    rng = np.random.default_rng(7)
    cubes = []
    for x in range(14):
        for z in range(14):
            for y in range(int(rng.integers(0, 6)) + 1):
                cubes.append((x, y, z))
    cubes = np.array(cubes, float)

    depth = make_depth(math.radians(true_yaw), math.radians(true_pitch),
                       eye, cubes, 160, 90, tan_h, aspect)

    print("真值   yaw %.4f  pitch %.4f" % (true_yaw, true_pitch))
    print("深度图 %d x %d，有效像素 %d" % (depth.shape[1], depth.shape[0],
                                          int(np.isfinite(depth).sum())))
    print()

    # 粗朝向偏 22.5 度，一样能收敛
    for dy, dp in ((0.0, 0.0), (22.5, 22.5), (-20.0, 22.5), (22.5, -20.0)):
        yaw, pitch, info = sr.solve(depth, tan_h, aspect,
                                    true_yaw + dy, true_pitch + dp)
        if not info.get('ok'):
            print("粗 (%+5.1f,%+5.1f) -> 失败: %s" % (dy, dp, info.get('reason')))
            continue
        print("粗 (%+5.1f,%+5.1f) -> yaw %.4f  pitch %.4f   误差 (%+.3f, %+.3f)  法向 %d"
              % (dy, dp, yaw, pitch, yaw - true_yaw, pitch - true_pitch,
                 info['normals']))

    # 带兜底的版本：深度解与脚本参数差超过 3 度就退回脚本值
    yaw, pitch, info = sr.refine(depth, tan_h, aspect, 157.5, 52.5, tol_deg=3.0)
    print()
    print("refine(脚本给 157.5/52.5) -> %.4f / %.4f  source=%s"
          % (yaw, pitch, info['source']))
    print("  %s" % info.get('reason', ''))

    # 退化场景：只有一片平地
    flat = make_depth(math.radians(true_yaw), math.radians(true_pitch),
                      eye, np.array([[0, 0, 0], [1, 0, 0], [0, 0, 1], [1, 0, 1]], float) * 1.0
                      if False else np.array([(x, 0, z) for x in range(20) for z in range(20)], float),
                      160, 90, tan_h, aspect)
    yaw, pitch, info = sr.solve(flat, tan_h, aspect, true_yaw, true_pitch)
    print()
    print("只有平地 -> yaw %.3f  pitch %.3f  axes=%s"
          % (yaw, pitch, sr.axis_spread(sr.normals_cam(flat, tan_h, aspect),
                                        sr.rot(math.radians(yaw), math.radians(pitch)))))


if __name__ == '__main__':
    main()
