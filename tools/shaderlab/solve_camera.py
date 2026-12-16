# -*- coding: utf-8 -*-
"""从「已知世界点 + 它在屏幕上的位置」反解相机朝向（yaw/pitch）。

公开接口一律用**度**（与游戏 GetCameraRotation / FOV 一致），内部才转弧度。

用法（游戏内 execute_code）：
    import solve_camera as sc
    yaw, pitch = sc.solve([world_pos], [uv], eye, fov_deg, aspect)
    uv = sc.project(world_pos, eye, yaw, pitch, tan_h, aspect)

原理：无 roll 时相机到世界只有一个 2 自由度旋转 R，世界方向 w = normalize(P - eye)
与相机空间方向 c = uv_to_dir(uv) 必须满足 R @ c = w。一个点就唯一确定 yaw/pitch。
"""
import math
import numpy as np


def basis(yaw, pitch):
    """MC 相机基向量（度）。yaw 绕 Y 轴，pitch 低头为正。"""
    cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    cp, sp = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
    fwd = np.array([-sy * cp, -sp, cy * cp])
    right = np.array([-cy, 0.0, -sy])
    up = np.cross(right, fwd)
    return fwd, right, up


def fov_tan(fov_deg, aspect):
    """竖直 FOV（度）-> (tan_h, tan_w)。"""
    tan_h = math.tan(math.radians(fov_deg) * 0.5)
    return tan_h, tan_h * aspect


def project(P, eye, yaw, pitch, tan_h, aspect):
    """世界点 -> 归一化屏幕 uv（左上原点，y 向下）。相机背后返回 None。"""
    fwd, right, up = basis(yaw, pitch)
    v = np.asarray(P, float) - np.asarray(eye, float)
    z = float(v @ fwd)
    if z <= 1e-6:
        return None
    x = float(v @ right) / (z * tan_h * aspect)
    y = float(v @ up) / (z * tan_h)
    return np.array([(x + 1.0) * 0.5, (1.0 - y) * 0.5])


def uv_to_dir(uv, tan_h, aspect):
    """屏幕 uv -> 相机空间单位方向（未旋转）。"""
    ndc_x = uv[0] * 2.0 - 1.0
    ndc_y = 1.0 - uv[1] * 2.0
    c = np.array([ndc_x * tan_h * aspect, ndc_y * tan_h, 1.0])
    return c / np.linalg.norm(c)


def solve(points, uvs, eye, fov_deg, aspect, coarse=3.0, refine=45):
    """反解 (yaw, pitch)，单位度。

    points: 已知世界坐标 [(x,y,z), ...]，至少一个
    uvs:    对应屏幕 uv [(u,v), ...]，左上原点
    eye:    相机位置（VIEW_POS）
    fov_deg: 竖直 FOV（度）
    aspect: 宽/高

    一个点就够（无 roll 时唯一解），多点只是抗噪。粗搜 coarse 度一格再细化。
    """
    tan_h = math.tan(math.radians(fov_deg) * 0.5)
    cs = [uv_to_dir(u, tan_h, aspect) for u in uvs]
    ws = []
    for p in points:
        w = np.asarray(p, float) - np.asarray(eye, float)
        ws.append(w / np.linalg.norm(w))

    def cost(yd, pd):
        f, r, u = basis(yd, pd)
        s = 0.0
        for c, w in zip(cs, ws):
            v = c[0] * r + c[1] * u + c[2] * f
            v = v / np.linalg.norm(v)
            s += (1.0 - float(np.clip(v @ w, -1.0, 1.0))) ** 2
        return s

    best = (float('inf'), 0.0, 0.0)
    yd = -180.0
    while yd <= 180.0:
        pd = -89.0
        while pd <= 89.0:
            e = cost(yd, pd)
            if e < best[0]:
                best = (e, yd, pd)
            pd += coarse
        yd += coarse

    e0, y0, p0 = best
    step = coarse * 0.5
    for _ in range(refine):
        improved = False
        for dy in (-step, 0.0, step):
            for dp in (-step, 0.0, step):
                e = cost(y0 + dy, p0 + dp)
                if e < e0 - 1e-15:
                    e0, y0, p0 = e, y0 + dy, p0 + dp
                    improved = True
        if not improved:
            step *= 0.5
            if step < 1e-8:
                break
    return y0, p0
