#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mcdk-assistant 中文路径桥接层 (stdio MCP proxy).

mcdk-assistant.exe 把 JSON 里收到的 UTF-8 路径字节按 GBK 解码，
所以路径里只要有一个非 ASCII 字符，读会读不到、写会写出乱码文件名。

这层代理做的事：
  1. 拦下 tools/call 里 command 参数中的绝对路径
  2. 含非 ASCII 的路径换成 cache/ 下的纯 ASCII 替身
  3. 读：先把原文件拷进 cache
  4. 写：调用结束后把 cache 里变动的文件拷回原位置
  5. 返回文本里的 cache 路径再换回原路径

用法:
  python bridge.py
  (由 MCP 客户端以 stdio 方式 spawn)

环境变量:
  MCDK_ASSISTANT_EXE   真正的 mcdk-assistant.exe 路径
  MCDK_BRIDGE_CACHE    缓存目录（默认与本文件同级的 cache/）
  MCDK_BRIDGE_LOG      调试日志路径（不设则不写）
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get("MCDK_BRIDGE_CACHE") or os.path.join(HERE, "cache")
EXE = os.environ.get("MCDK_ASSISTANT_EXE") or os.path.join(os.path.dirname(HERE), "mcdk-assistant", "mcdk-assistant.exe")
LOG_PATH = os.environ.get("MCDK_BRIDGE_LOG") or ""

# 绝对 Windows 路径：盘符 + 冒号 + 分隔符，直到空白/引号/常见分隔符
PATH_RE = re.compile(r'[A-Za-z]:[/\\][^\s"\'<>|*?\n\r,;]*')

_log_lock = threading.Lock()


def log(msg: str) -> None:
    if not LOG_PATH:
        return
    try:
        with _log_lock, open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    except Exception:
        pass


def is_ascii(s: str) -> bool:
    return all(ord(ch) < 128 for ch in s)


def cache_path_for(orig: str) -> str:
    """给原路径生成一个稳定的纯 ASCII 替身路径。"""
    norm = orig.replace("\\", "/")
    digest = hashlib.sha1(norm.encode("utf-8")).hexdigest()[:12]
    base = norm.rsplit("/", 1)[-1] or "file"
    # 保留 ASCII 部分与扩展名，其余字符换成下划线
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    if not safe.strip("._-"):
        safe = "file"
    return os.path.join(CACHE, digest + "_" + safe)


class Rewrite:
    """一次 tools/call 的路径重写上下文。"""

    def __init__(self) -> None:
        self.entries = []  # {orig, cache, existed, mtime}

    def __bool__(self) -> bool:
        return bool(self.entries)

    def sub(self, match: re.Match) -> str:
        orig = match.group(0).rstrip(".")
        if is_ascii(orig):
            return match.group(0)
        cached = cache_path_for(orig)
        try:
            os.makedirs(os.path.dirname(cached), exist_ok=True)
        except Exception:
            return match.group(0)
        existed = os.path.exists(orig)
        if existed:
            try:
                shutil.copy2(orig, cached)
            except Exception:
                return match.group(0)
        self.entries.append({
            "orig": orig,
            "cache": cached,
            "existed": existed,
            "mtime": os.path.getmtime(cached) if existed else 0.0,
        })
        # 命令解析器把反斜杠当转义符，必须回正斜杠
        return cached.replace("\\", "/")

    def copy_back(self) -> list:
        """把缓存里被改动的文件拷回原位置，返回改动过的原路径。"""
        changed = []
        for e in self.entries:
            cached = e["cache"]
            if not os.path.exists(cached):
                continue
            try:
                if e["existed"] and abs(os.path.getmtime(cached) - e["mtime"]) < 1e-6:
                    continue  # 只读，没被改
                parent = os.path.dirname(e["orig"])
                if parent:
                    os.makedirs(parent, exist_ok=True)
                shutil.copy2(cached, e["orig"])
                changed.append(e["orig"])
            except Exception as exc:
                log("copy_back failed %s: %s" % (e["orig"], exc))
        return changed

    def restore_text(self, text: str) -> str:
        for e in self.entries:
            for form in (e["cache"], e["cache"].replace("\\", "/"), e["cache"].replace("/", "\\")):
                if form in text:
                    text = text.replace(form, e["orig"])
        return text


def rewrite_payload(msg: dict) -> Rewrite:
    """就地改写 tools/call 的 command 参数，返回重写上下文。"""
    rw = Rewrite()
    params = msg.get("params")
    if not isinstance(params, dict):
        return rw
    args = params.get("arguments")
    if not isinstance(args, dict):
        return rw
    cmd = args.get("command")
    if not isinstance(cmd, str):
        return rw
    args["command"] = PATH_RE.sub(rw.sub, cmd)
    return rw


def rewrite_result(msg: dict, rw: Rewrite) -> None:
    """把返回内容里的缓存路径换回原路径。"""
    result = msg.get("result")
    if not isinstance(result, dict):
        return
    content = result.get("content")
    if not isinstance(content, list):
        return
    for item in content:
        if isinstance(item, dict) and isinstance(item.get("text"), str):
            item["text"] = rw.restore_text(item["text"])


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    if not os.path.exists(EXE):
        sys.stderr.write("bridge: cannot find mcdk-assistant.exe at %s\n" % EXE)
        return 2

    os.makedirs(CACHE, exist_ok=True)
    log("bridge start, exe=%s cache=%s" % (EXE, CACHE))

    proc = subprocess.Popen(
        [EXE, "--stdio"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=sys.stderr,
        bufsize=0,
    )

    write_lock = threading.Lock()
    pending: dict = {}
    pending_lock = threading.Lock()

    def send_to_child(obj: dict) -> None:
        line = json.dumps(obj, ensure_ascii=False).encode("utf-8") + b"\n"
        with write_lock:
            proc.stdin.write(line)
            proc.stdin.flush()

    def emit(obj: dict) -> None:
        line = json.dumps(obj, ensure_ascii=False).encode("utf-8") + b"\n"
        sys.stdout.buffer.write(line)
        sys.stdout.buffer.flush()

    def pump_child() -> None:
        while True:
            raw = proc.stdout.readline()
            if not raw:
                break
            raw = raw.strip()
            if not raw:
                continue
            try:
                msg = json.loads(raw.decode("utf-8", "replace"))
            except Exception:
                sys.stdout.buffer.write(raw + b"\n")
                sys.stdout.buffer.flush()
                continue
            key = msg.get("id")
            if key is not None:
                with pending_lock:
                    rw = pending.pop(key, None)
                if rw:
                    rw.copy_back()
                    rewrite_result(msg, rw)
            emit(msg)
        log("child stdout closed")

    reader = threading.Thread(target=pump_child, daemon=True)
    reader.start()

    try:
        while True:
            raw = sys.stdin.buffer.readline()
            if not raw:
                break
            raw = raw.strip()
            if not raw:
                continue
            try:
                msg = json.loads(raw.decode("utf-8", "replace"))
            except Exception:
                # 无法解析的行原样转发，别吞掉
                with write_lock:
                    proc.stdin.write(raw + b"\n")
                    proc.stdin.flush()
                continue

            if msg.get("method") == "tools/call" and "id" in msg:
                rw = rewrite_payload(msg)
                if rw:
                    with pending_lock:
                        pending[msg["id"]] = rw
                    log("rewrote %d path(s) for %s" % (len(rw.entries), msg["id"]))
            send_to_child(msg)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
    return 0


if __name__ == "__main__":
    sys.exit(main())
