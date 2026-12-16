# -*- coding: utf-8 -*-
"""从深度图 + 一个粗朝向，迭代求出精确相机旋转。

思路：深度图抬成点云后，每个像素的局部法向是确定的（只跟深度值和像素坐标有关，
与朝向无关）。世界里的方块全是轴对齐的，所以正确旋转下，所有法向都应该落在
±X/±Y/±Z 六个方向上。把「法向最接近哪根轴」当标签，用 Procrustes 闭式解求旋转，
迭代几轮即可收敛。

输入只要深度图 + 一个粗到 45 度以内的朝向（脚本 30Hz 给得出），不需要 VIEWPROJ。
"""
import math
import numpy as np


def basis(yaw, pitch):
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    fwd = np.array([-sy * cp, -sp, cy * cp])
    right = np.array([-cy, 0.0, -sy])
    return fwd, right, np.cross(right, fwd)


def rot(yaw, pitch):
    """相机 -> 世界。列向量 (right, down, forward)，右手系。"""
    f, r, u = basis(yaw, pitch)
    return np.stack([r, -u, f], axis=1)


def normals_cam(depth, tan_h, aspect):
    """深度图 -> 相机空间单位法向 (N,3)。只依赖深度值本身。"""
    sh, sw = depth.shape
    valid = np.isfinite(depth) & (depth > 0)
    us = (np.arange(sw) + 0.5) / sw * 2 - 1
    vs = 1 - (np.arange(sh) + 0.5) / sh * 2
    U, V = np.meshgrid(us, vs)
    # y 轴取负，让基是 (right, down, forward) 右手系
    Pc = np.stack([U * tan_h * aspect * depth, -V * tan_h * depth, depth], axis=2)
    with np.errstate(invalid='ignore'):
        dx = Pc[:, 1:] - Pc[:, :-1]
        dy = Pc[1:, :] - Pc[:-1, :]
        c = np.cross(dx[:-1, :], dy[:, :-1])
        n = np.linalg.norm(c, axis=2)
    ok = (valid[:, 1:] & valid[:, :-1])[:-1, :] & (valid[1:, :] & valid[:-1, :])[:, :-1]
    ok = ok & (n > 1e-9)
    return c[ok] / n[ok][:, None]


def procrustes(Nc, T):
    """求正交 R 使 R @ n_c ≈ t 最小（Wahba 闭式解）。"""
    U, S, Vt = np.linalg.svd(Nc.T @ T)
    D = np.eye(3)
    D[2, 2] = np.sign(np.linalg.det(Vt.T @ U.T))
    return Vt.T @ D @ U.T


def yawpitch(R):
    f = R[:, 2]
    yaw = math.degrees(math.atan2(-f[0], f[2]))
    pitch = math.degrees(math.asin(max(-1.0, min(1.0, -f[1]))))
    return yaw, pitch


def solve(depth, tan_h, aspect, yaw0, pitch0, iters=14, thr0=0.85, thr1=0.995):
    """返回 (yaw, pitch) 度，以及诊断字典。

    yaw0 / pitch0 是粗朝向（度），误差 45 度以内都能收敛。
    阈值从 thr0 退火到 thr1：先宽（多收法向），后严（只留贴着轴的）。
    """
    Nc = normals_cam(depth, tan_h, aspect)
    if len(Nc) < 12:
        return yaw0, pitch0, {"ok": False, "reason": "法向不足", "normals": len(Nc)}
    R = rot(math.radians(yaw0), math.radians(pitch0))
    hist = []
    yaw, pitch = yaw0, pitch0
    for i in range(iters):
        thr = thr0 + (thr1 - thr0) * min(1.0, i / 8.0)
        Wn = Nc @ R.T
        idx = np.argmax(np.abs(Wn), axis=1)
        al = np.abs(Wn[np.arange(len(Wn)), idx])
        keep = al > thr
        if keep.sum() < 12:
            break
        sgn = np.sign(Wn[np.arange(len(Wn)), idx])
        T = np.zeros_like(Wn)
        T[np.arange(len(Wn)), idx] = sgn
        R = procrustes(Nc[keep], T[keep])
        yaw, pitch = yawpitch(R)
        hist.append((i, thr, int(keep.sum()), yaw, pitch))
    return yaw, pitch, {"ok": True, "normals": len(Nc), "hist": hist, "R": R}

def axis_spread(Nc, R):
    """法向在世界里覆盖了几根不同的轴。1 根 = 绕该轴转多少度都一样，朝向无解。"""
    if len(Nc) < 8:
        return 0
    Wn = Nc @ R.T
    idx = np.argmax(np.abs(Wn), axis=1)
    al = np.abs(Wn[np.arange(len(Wn)), idx])
    return len(set(idx[al > 0.95].tolist()))


def refine(depth, tan_h, aspect, yaw_script, pitch_script,
           tol_deg=3.0, iters=14, thr0=0.85, thr1=0.995):
    """深度图精校，脚本参数兜底。

    脚本每帧（30Hz）给精确 yaw/pitch；深度图算的是同一帧的精确值。
    两者差太多、或者法向不够判方向，就退回脚本参数。

    返回 (yaw, pitch, info)。info['source'] 是 'depth' 或 'script'。
    """
    yaw, pitch, info = solve(depth, tan_h, aspect, yaw_script, pitch_script,
                             iters=iters, thr0=thr0, thr1=thr1)
    if not info.get('ok'):
        return yaw_script, pitch_script, {
            'source': 'script', 'reason': info.get('reason', '解不出')}

    axes = axis_spread(normals_cam(depth, tan_h, aspect), info['R'])
    if axes < 2:
        return yaw_script, pitch_script, {
            'source': 'script',
            'reason': '法向只覆盖 %d 根轴，朝向不确定' % axes,
            'normals': info['normals']}

    dy = abs((yaw - yaw_script + 180.0) % 360.0 - 180.0)
    dp = abs(pitch - pitch_script)
    if dy > tol_deg or dp > tol_deg:
        return yaw_script, pitch_script, {
            'source': 'script',
            'reason': '深度解与脚本差 %.2f/%.2f 度，超容差 %.1f' % (dy, dp, tol_deg),
            'depth_yaw': yaw, 'depth_pitch': pitch}

    return yaw, pitch, {'source': 'depth', 'diff': (dy, dp),
                        'normals': info['normals'], 'axes': axes}
