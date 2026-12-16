#!/usr/bin/env python3
"""扫一遍着色器目录，把「占显存」相关的量统计出来。

着色器本身不占多少显存（编译出来几十 KB），真正吃显存的是它读写的贴图与
渲染目标。所以这个脚本只数能数出来的东西：

  采样器    uniform sampler* 的个数 —— 每个背后是一张贴图
  采样次数  源码里 texture()/texelFetch() 的调用点数 —— 决定带宽
  输出数    out / gl_FragData 的个数 —— 每个背后是一张渲染目标

再按分辨率把「每个全屏 pass 独占一张 RT」的显存算给你看，当作上界。

用法：
  python vram_scan.py <shader 目录>
  python vram_scan.py <shader 目录> --res 1920x1080 --format rgba16f
  python vram_scan.py <shader 目录> --json out.json
"""
import argparse
import json
import os
import re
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

SAMPLER = re.compile(
    r"^\s*uniform\s+(?:(?:lowp|mediump|highp)\s+)?(sampler\w+)\s+(\w+)", re.M)
FETCH = re.compile(r"\b(texture2D|texture2DLod|texture|textureLod|textureGrad|texelFetch)\s*\(")
OUT_DECL = re.compile(r"^\s*(?:layout\s*\([^)]*\)\s*)?out\s+(?:lowp |mediump |highp )?vec4\s+(\w+)", re.M)
FRAGDATA = re.compile(r"gl_FragData\s*\[\s*(\d+)\s*\]")
FRAGCOLOR = re.compile(r"\bgl_FragColor\b")

FORMATS = {           # 每像素字节数
    "rgba8": 4,
    "rgba16f": 8,
    "r8": 1,
    "r16f": 2,
    "rg16f": 4,
}


def analyze(path):
    root = os.path.dirname(path)
    dirs = sc.header_dirs(root)
    try:
        src = sc.preprocess(path, ["__VERSION__=300"], dirs, None)
    except Exception as exc:                     # 预处理失败就退回原文
        with open(path, encoding="utf-8", errors="replace") as f:
            src = f.read()
        src = "# " + str(exc) + "\n" + src

    samplers = [m.group(2) for m in SAMPLER.finditer(src)]
    fetches = len(FETCH.findall(src))
    outs = OUT_DECL.findall(src)
    fragdata = [int(x) for x in FRAGDATA.findall(src)]
    n_out = len(outs)
    if fragdata:
        n_out = max(n_out, max(fragdata) + 1)
    if not n_out and FRAGCOLOR.search(src):
        n_out = 1

    return {
        "file": os.path.basename(path),
        "samplers": len(set(samplers)),
        "sampler_names": sorted(set(samplers)),
        "fetches": fetches,
        "outputs": n_out,
        "discard": bool(re.search(r"\bdiscard\b", src)),
        "bytes": len(src),
    }


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--res", default="1920x1080", help="分辨率，如 1920x1080")
    ap.add_argument("--format", default="rgba8", choices=sorted(FORMATS))
    ap.add_argument("--json", help="把明细写成 JSON")
    ap.add_argument("--top", type=int, default=0, help="只看采样器最多的前 N 个")
    args = ap.parse_args(argv)

    w, h = (int(x) for x in args.res.lower().split("x"))
    per_px = FORMATS[args.format]

    files = []
    for name in sorted(os.listdir(args.dir)):
        if name.endswith((".fragment", ".vertex", ".frag", ".vert")):
            files.append(os.path.join(args.dir, name))
    if not files:
        print("目录里没有 shader")
        return 2

    rows = [analyze(p) for p in files]

    print("%-40s %5s %6s %4s %4s %8s" % ("shader", "采样器", "采样次", "输出", "丢弃", "字节"))
    print("-" * 74)
    shown = sorted(rows, key=lambda r: (-r["samplers"], -r["fetches"]))
    if args.top:
        shown = shown[:args.top]
    for r in shown:
        print("%-40s %5d %6d %4d %4s %8d" % (
            r["file"][:40], r["samplers"], r["fetches"], r["outputs"],
            "Y" if r["discard"] else "", r["bytes"]))

    frags = [r for r in rows if r["file"].endswith((".fragment", ".frag"))]
    total_samplers = sum(r["samplers"] for r in rows)
    total_fetches = sum(r["fetches"] for r in rows)
    rt_passes = sum(1 for r in frags if r["outputs"] > 0)
    one_rt = w * h * per_px

    print()
    print("-- %d 个 shader（片元 %d）" % (len(rows), len(frags)))
    print("-- 采样器声明合计 %d 个，采样调用 %d 处" % (total_samplers, total_fetches))
    print("-- 片元里带输出的 %d 个" % rt_passes)
    print("-- 单张全屏 RT @ %dx%d %s = %.1f MB" % (w, h, args.format.upper(), one_rt / 1048576.0))
    print("-- 若每个全屏 pass 独占一张 = %.1f MB（上界，不是实测）"
          % (rt_passes * one_rt / 1048576.0))
    print("-- 实测请用 vram_live.ps1，读 GPU 进程计数器")

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({"dir": args.dir, "res": args.res, "format": args.format,
                       "rows": rows,
                       "totals": {"shaders": len(rows), "samplers": total_samplers,
                                  "fetches": total_fetches, "rt_passes": rt_passes,
                                  "one_rt_bytes": one_rt}}, f, ensure_ascii=False, indent=1)
        print("-- 明细写入 " + args.json)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
