"""跑 malioc，把 Mali 的 cycle 估算挤成一张表。

一个 shader 一行：算术/读写/纹理三档 cycle、卡在哪个单元、寄存器占用、有没有
spill、16 位算术占比。用来横向比两份写法谁贵、或者看有没有爆寄存器。

离线估算，不是真机。绝对值当参考，看相对差距。
"""
import argparse
import glob
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
from _repo_paths import find_malioc  # noqa: E402

from prep_shader import prep

DEFAULT_CORE = "Mali-G78"

ROW = re.compile(r"Total instruction cycles:\s*([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+(\S+)")
REGS = re.compile(r"Work registers:\s*(\d+)\s*\((\d+)%")
STACK = re.compile(r"Stack use:\s*(\w+)")
HALF = re.compile(r"16-bit arithmetic:\s*(\d+)%")
ERRLINE = re.compile(r"^ERROR:.*", re.M)


def compile_one(shader, core, version, defines, keep=False):
    """返回 dict：cycles/ls/tex/bound/regs/regpct/stack/half 或 error。"""
    ext = ".frag" if "fragment" in os.path.basename(shader) else ".vert"
    tmpdir = tempfile.mkdtemp(prefix="malioc_")
    src_path = os.path.join(tmpdir, "s" + ext)
    try:
        src = prep(shader, version, defines)
    except Exception as e:
        return {"error": "prep: %s" % e}
    with open(src_path, "w", encoding="utf-8") as f:
        f.write(src)
    malioc = find_malioc()
    if not malioc:
        return {"error": "找不到 malioc（设置 MALIOC 或加入 PATH）"}
    r = subprocess.run([malioc, "-c", core, src_path],
                       capture_output=True, text=True, errors="replace")
    out = (r.stdout or "") + (r.stderr or "")
    if r.returncode != 0:
        m = ERRLINE.search(out)
        return {"error": (m.group(0) if m else "rc=%d" % r.returncode)[:70]}
    m = ROW.search(out)
    if not m:
        return {"error": "no cycle row"}
    d = {"a": float(m.group(1)), "ls": float(m.group(2)), "t": float(m.group(3)),
         "bound": m.group(4)}
    mr = REGS.search(out)
    if mr:
        d["regs"], d["regpct"] = int(mr.group(1)), int(mr.group(2))
    ms = STACK.search(out)
    if ms:
        d["stack"] = ms.group(1)
    mh = HALF.search(out)
    if mh:
        d["half"] = int(mh.group(1))
    if keep:
        d["src"] = src_path
    return d


def main():
    ap = argparse.ArgumentParser(description="malioc 批量出表")
    ap.add_argument("shader", nargs="*", help="shader 文件")
    ap.add_argument("--dir", help="整个目录")
    ap.add_argument("-c", "--core", action="append", default=[],
                    help="Mali 核心，可重复，默认 %s" % DEFAULT_CORE)
    ap.add_argument("--version", default="300es", choices=("300es", "100"))
    ap.add_argument("-D", "--define", action="append", default=[])
    ap.add_argument("--keep", action="store_true", help="保留临时源码，打印路径")
    a = ap.parse_args()

    files = list(a.shader)
    if a.dir:
        files += sorted(glob.glob(os.path.join(a.dir, "*.vertex"))
                        + glob.glob(os.path.join(a.dir, "*.fragment"))
                        + glob.glob(os.path.join(a.dir, "*.vert"))
                        + glob.glob(os.path.join(a.dir, "*.frag")))
    if not files:
        ap.error("给 shader 或 --dir")

    cores = a.core or [DEFAULT_CORE]
    for core in cores:
        if len(cores) > 1:
            print("\n=== %s ===" % core)
        print("%-40s %6s %6s %6s  %-4s %5s %6s %4s" %
              ("shader", "A", "LS", "T", "bound", "regs", "spill", "16b"))
        print("-" * 92)
        bad = 0
        for f in files:
            d = compile_one(f, core, a.version, a.define, a.keep)
            name = os.path.basename(f)[:40]
            if "error" in d:
                bad += 1
                print("%-40s !! %s" % (name, d["error"]))
                continue
            print("%-40s %6.2f %6.2f %6.2f  %-4s %4d%% %6s %3d%%" %
                  (name, d["a"], d["ls"], d["t"], d["bound"],
                   d.get("regpct", 0), d.get("stack", "?"), d.get("half", 0)))
            if a.keep and d.get("src"):
                print("    src: %s" % d["src"])
        print("-" * 92)
        print("%d 个，%d 失败" % (len(files), bad))


if __name__ == "__main__":
    main()