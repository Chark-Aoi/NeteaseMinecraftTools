# -*- coding: utf-8 -*-
"""solve_camera.py 样例：已知世界点 + 屏幕 uv 反解相机朝向。不需要游戏。"""
import numpy as np
import solve_camera as sc

EYE = (100.0, 66.0, 200.0)
YAW, PITCH = 37.0, -22.0
FOV, ASPECT = 60.0, 480 / 270.0
tan_h, tan_w = sc.fov_tan(FOV, ASPECT)

print("真值 yaw %.1f pitch %.1f  eye %s" % (YAW, PITCH, EYE))
print()
print("%-24s %-18s %-20s %s" % ("世界点", "屏幕uv", "反解(yaw,pitch)", "误差"))

for P in [(95.5, 69.0, 205.9), (94.0, 70.5, 204.0), (98.6, 71.2, 207.1), (97.0, 68.0, 206.0), (99.0, 67.5, 206.5)]:
    uv = sc.project(P, EYE, YAW, PITCH, tan_h, ASPECT)
    if uv is None:
        print("%-24s 在相机背后，跳过" % (P,))
        continue
    y, p = sc.solve([P], [uv], EYE, FOV, ASPECT)
    print("%-24s (%.3f,%.3f)   (%7.3f,%7.3f)   (%+.3f, %+.3f)"
          % (P, uv[0], uv[1], y, p, y - YAW, p - PITCH))

print()
# uv 噪声下的精度：1 像素 = 1/480 的 u
uv0 = sc.project((95.5, 69.0, 205.9), EYE, YAW, PITCH, tan_h, ASPECT)
for px in (0.0, 0.5, 1.0, 2.0):
    y, p = sc.solve([(95.5, 69.0, 205.9)], [uv0 + px / 480.0], EYE, FOV, ASPECT)
    print("uv 噪声 %.1f px -> 误差 (%+.3f, %+.3f) 度" % (px, y - YAW, p - PITCH))
