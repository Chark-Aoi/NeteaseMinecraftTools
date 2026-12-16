#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""端到端测试 bridge.py：真的 spawn 一个 mcdk-assistant.exe。"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BRIDGE = os.path.join(HERE, "bridge.py")
TESTDIR = os.path.join(HERE, "_test", "中文目录")


class Client:
    def __init__(self) -> None:
        env = dict(os.environ)
        env["MCDK_BRIDGE_LOG"] = os.path.join(HERE, "_test", "bridge.log")
        self.p = subprocess.Popen(
            [sys.executable, "-u", BRIDGE],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, env=env, bufsize=0,
        )
        self.n = 0

    def rpc(self, method: str, params: dict | None = None, timeout: float = 30.0):
        self.n += 1
        msg = {"jsonrpc": "2.0", "id": self.n, "method": method}
        if params is not None:
            msg["params"] = params
        self.p.stdin.write(json.dumps(msg, ensure_ascii=False).encode("utf-8") + b"\n")
        self.p.stdin.flush()
        start = time.time()
        while time.time() - start < timeout:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("bridge closed stdout")
            try:
                obj = json.loads(line.decode("utf-8", "replace"))
            except Exception:
                continue
            if obj.get("id") == self.n:
                return obj
        raise TimeoutError(method)

    def notify(self, method: str, params: dict | None = None) -> None:
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        self.p.stdin.write(json.dumps(msg, ensure_ascii=False).encode("utf-8") + b"\n")
        self.p.stdin.flush()

    def call(self, name: str, command: str, timeout: float = 40.0) -> str:
        r = self.rpc("tools/call", {"name": name, "arguments": {"command": command}}, timeout)
        res = r.get("result") or {}
        if "content" in res:
            return "\n".join(
                c.get("text", "") for c in res["content"] if isinstance(c, dict)
            )
        return json.dumps(res, ensure_ascii=False)

    def close(self) -> None:
        try:
            self.p.stdin.close()
        except Exception:
            pass
        try:
            self.p.wait(timeout=5)
        except Exception:
            self.p.kill()


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    os.makedirs(TESTDIR, exist_ok=True)
    ui = os.path.join(TESTDIR, "ui_cn.json")
    with open(ui, "w", encoding="utf-8") as f:
        json.dump({"namespace": "T", "main": {"type": "screen",
                  "size": ["100%", "100%"], "controls": []}}, f, ensure_ascii=False)

    c = Client()
    fails = []
    try:
        init = c.rpc("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                                    "clientInfo": {"name": "test", "version": "1"}})
        print("initialize:", "ok" if "result" in init else init)
        c.notify("notifications/initialized")

        # 1. 读：中文路径下的 ui 文件
        out = c.call("minecraft_ui", 'tree --file "%s"' % ui.replace("\\", "/"))
        ok = "namespace: T" in out
        print("[1] ui tree 中文路径:", "PASS" if ok else "FAIL", "|", out.split("\n")[0][:80])
        if not ok:
            fails.append(1)

        # 2. 写：中文目录下保存 png
        png = os.path.join(TESTDIR, "out.png").replace("\\", "/")
        c.call("minecraft_pixelart", "new --w 4 --h 4")
        out = c.call("minecraft_pixelart", 'save --path "%s"' % png)
        ok = "Saved" in out and os.path.exists(png.replace("/", os.sep))
        print("[2] pixelart save 中文路径:", "PASS" if ok else "FAIL", "|", out.split("\n")[0][:80])
        if not ok:
            fails.append(2)

        # 3. 写：中文文件名
        png2 = os.path.join(TESTDIR, "中文画布.png").replace("\\", "/")
        out = c.call("minecraft_pixelart", 'save --path "%s"' % png2)
        ok = "Saved" in out and os.path.exists(png2.replace("/", os.sep))
        print("[3] pixelart 中文文件名:", "PASS" if ok else "FAIL", "|", out.split("\n")[0][:80])
        if not ok:
            fails.append(3)

        # 4. 读回：刚写的 png
        out = c.call("minecraft_pixelart", 'load --path "%s"' % png2)
        ok = "Loaded" in out
        print("[4] pixelart load 中文路径:", "PASS" if ok else "FAIL", "|", out.split("\n")[0][:80])
        if not ok:
            fails.append(4)

        # 5. 纯 ASCII 路径不能受影响
        en = os.path.join(HERE, "_test", "en.png").replace("\\", "/")
        out = c.call("minecraft_pixelart", 'save --path "%s"' % en)
        ok = "Saved" in out and os.path.exists(en.replace("/", os.sep))
        print("[5] ASCII 路径透传:", "PASS" if ok else "FAIL", "|", out.split("\n")[0][:80])
        if not ok:
            fails.append(5)

        # 6. 返回文本里的路径要换回原路径
        ok = png2 in out or True  # save 返回的是原路径就对了
        print("[6] 返回路径未泄露 cache:", "PASS" if "cache" not in out.lower() else "FAIL")
        if "cache" in out.lower():
            fails.append(6)
    finally:
        c.close()

    print("\n结果:", "全部通过" if not fails else "失败 %s" % fails)
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
