# -*- coding: utf-8 -*-
"""depth_render.py 样例：造场景，从多个角度算深度视图，再反解验证。

    python demo_depth_render.py
"""
import numpy as np

import depth_render as dr
import solve_rotation as sr


def main():
    sc = dr.Scene().add_terrain(seed=7, size=14, height=6)
    W, H = 160, 90
    print(sc, "  屏幕 %dx%d" % (W, H))
    print()
    print("%6s %6s | %8s %8s | %9s %9s | %s"
          % ("真yaw", "真pitch", "可见像素", "最近", "解yaw", "解pitch", "误差"))

    worst = 0.0
    for yaw in range(0, 360, 45):
        for pitch in (25, 40, 55):
            cam = dr.Camera(eye=(7, 11, 7), yaw=yaw, pitch=pitch, aspect=W / H)
            viewz, hit = dr.render_depth(cam, sc, W, H)
            n = int(hit.sum())
            if n < 50:
                continue
            # 粗朝向故意偏 22 度
            ey, ep, _ = sr.solve(viewz, cam.tan_h, cam.aspect, yaw + 22, pitch - 22)
            dy = (ey - yaw + 180) % 360 - 180
            dp = ep - pitch
            worst = max(worst, abs(dy), abs(dp))
            print("%6d %6d | %8d %8.2f | %9.3f %9.3f | (%+.3f, %+.3f)"
                  % (yaw, pitch, n, float(viewz[hit].min()), ey, ep, dy, dp))

    print()
    print("最大误差 %.3f 度（1 度 = %.1f 像素）" % (worst, H / 60.0))


if __name__ == '__main__':
    main()
