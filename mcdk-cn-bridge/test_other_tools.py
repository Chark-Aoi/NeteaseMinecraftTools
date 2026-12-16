#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""覆盖 model / animation / nbt 三个工具的中文路径。"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_bridge import Client, TESTDIR, HERE


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    base = TESTDIR.replace("\\", "/")
    c = Client()
    fails = []
    try:
        c.rpc("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                             "clientInfo": {"name": "t2", "version": "1"}})
        c.notify("notifications/initialized")

        cases = [
            ("model", "minecraft_model", 'parse --file "%s/model_cn.json"' % base, "geometry.test"),
            ("animation", "minecraft_animation", 'parse --file "%s/anim_cn.json"' % base, "wave"),
            ("nbt", "minecraft_nbt", 'view --file "%s/ui_cn.json"' % base, None),
        ]
        for i, (label, tool, cmd, expect) in enumerate(cases, 1):
            try:
                out = c.call(tool, cmd, timeout=60)
            except Exception as exc:
                print("[%d] %s: THROW %s" % (i, label, exc))
                fails.append(label)
                continue
            ok = "无法打开文件" not in out and "Failed" not in out and "失败" not in out
            if expect:
                ok = ok and expect in out
            print("[%d] %s: %s | %s" % (i, label, "PASS" if ok else "FAIL", out.split("\n")[0][:80]))
            if not ok:
                fails.append(label)
    finally:
        c.close()
    print("\n结果:", "全部通过" if not fails else "失败 %s" % fails)
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
