"""把网易 shader 预处理成标准 GLSL ES，给 malioc / glslang 这类离线工具吃。

复用 shader_check 的预处理（pcpp 展开 + 引擎头 + 类型宏），这边只负责
拼出带 #version 的完整源码。单独一个脚本是因为它是通用中间产物：malioc 要、
glslang 要、以后别的工具也要。
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
from _repo_paths import shader_check_dir  # noqa: E402

CHECK_DIR = str(shader_check_dir())
if CHECK_DIR not in sys.path:
    sys.path.insert(0, CHECK_DIR)
try:
    import shader_check as sc  # noqa: E402
except ImportError as exc:
    raise SystemExit("找不到 shader_check.py：%s（确认文件存在，或用 SHADER_CHECK_DIR 覆盖其所在目录）" % CHECK_DIR) from exc


def prep(path, version="300es", defines=()):
    """返回完整可编译源码。version: 300es / 100。"""
    path = os.path.abspath(path)
    ver_num = "300" if version == "300es" else "100"
    d = list(defines) + ["__VERSION__=%s" % ver_num]
    dirs = sc.header_dirs(os.path.dirname(path))
    body = sc.preprocess(path, d, dirs, None)
    body = "\n".join(l for l in body.splitlines() if not l.lstrip().startswith("#line"))
    head, shim = sc.MODES[version]
    if body.lstrip().startswith("#version"):
        return body
    return head + shim + "\n" + body


def main():
    ap = argparse.ArgumentParser(description="预处理网易 shader 成标准 GLSL ES")
    ap.add_argument("shader")
    ap.add_argument("-o", "--out", help="输出文件，不给就打到 stdout")
    ap.add_argument("--version", default="300es", choices=("300es", "100"))
    ap.add_argument("-D", "--define", action="append", default=[],
                    help="额外宏，可重复，如 -D AS_ENTITY_RENDERER")
    a = ap.parse_args()
    src = prep(a.shader, a.version, a.define)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(src)
        print("written %s (%d bytes)" % (a.out, len(src)))
    else:
        sys.stdout.write(src)


if __name__ == "__main__":
    main()