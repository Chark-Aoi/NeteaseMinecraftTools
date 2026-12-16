# -*- coding: utf-8 -*-
"""qumod —— QuMod 拉取工具

    qumod fetch          更新本地仓库，把 QuModLibs 拷进脚本目录
    qumod fetch --force  覆盖已装好的
    qumod update         只更新本地仓库

本地仓库默认为仓库根下的 qu_mod_libs，长期在这里维护。
第一次跑若不存在会自动 clone 一份，之后每次 git pull 更新。
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2] / "qu_mod_libs"
URL = "https://gitee.com/bili_zero123/qu_mod_libs.git"
LIB_NAME = "QuModLibs"
LIB_SUBPATH = Path("Scripts") / LIB_NAME
SKIP_DIRS = {
    ".git", ".hg", ".svn", "__pycache__", "node_modules",
    ".venv", "venv", "env", ".idea", ".vscode", "dist", "build",
}


def die(msg, code=1):
    print("[ERROR] " + msg, file=sys.stderr)
    return code


def first_line(s):
    for line in (s or "").strip().splitlines():
        line = line.strip()
        if line:
            return line
    return ""


def find_script_dir(start):
    """找最近的含 __init__.py 的目录。"""
    start = Path(start).resolve()
    if (start / "__init__.py").is_file():
        return start, "当前目录自带 __init__.py"

    found = []
    for root, dirs, files in os.walk(start):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
        if "__init__.py" in files:
            p = Path(root)
            try:
                depth = len(p.relative_to(start).parts)
            except ValueError:
                depth = 99
            found.append((depth, str(p), p))
        if found and any(f[0] == 1 for f in found):
            break
    if not found:
        return None, "没找到 __init__.py"
    found.sort(key=lambda x: (x[0], x[1]))
    depth, _, p = found[0]
    return p, "自动定位（深度 %d）" % depth


def git(*args, **kwargs):
    return subprocess.run(["git"] + list(args), capture_output=True, text=True, **kwargs)


def rev():
    head = git("-C", str(REPO), "rev-parse", "--short", "HEAD").stdout.strip() or "?"
    branch = git("-C", str(REPO), "rev-parse", "--abbrev-ref", "HEAD").stdout.strip() or "?"
    return head, branch


def ensure_repo():
    """仓库不在就 clone。返回 True 表示是新建的。"""
    if (REPO / ".git").is_dir():
        return False
    if REPO.exists() and any(REPO.iterdir()):
        raise RuntimeError("%s 存在但不是 git 仓库" % REPO)
    REPO.parent.mkdir(parents=True, exist_ok=True)
    print("克隆  ...", end="", flush=True)
    r = git("clone", "--depth", "1", URL, str(REPO))
    if r.returncode != 0:
        raise RuntimeError("git clone 失败：%s" % first_line(r.stderr))
    print(" ok")
    return True


def update():
    """git pull --ff-only。返回一行说明。"""
    head, branch = rev()
    if branch == "HEAD":
        return "detached HEAD，跳过更新，%s" % head
    dirty = git("-C", str(REPO), "status", "--porcelain").stdout.strip()
    r = git("-C", str(REPO), "pull", "--ff-only")
    if r.returncode != 0:
        if dirty:
            return "有未提交改动，未更新，%s@%s" % (branch, head)
        return "更新失败，沿用 %s@%s：%s" % (branch, head, first_line(r.stderr))
    new_head, _ = rev()
    if new_head == head:
        return "已是最新，%s@%s" % (branch, new_head)
    return "更新 %s → %s，%s" % (head, new_head, branch)


def install(src, dest, force):
    target = Path(dest) / LIB_NAME
    if target.exists():
        if not force:
            raise RuntimeError("%s 已存在。确认要覆盖就加 --force" % target)
        shutil.rmtree(target)
    shutil.copytree(
        str(src),
        str(target),
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".git"),
    )
    return target


def count_py(p):
    return sum(1 for _ in Path(p).rglob("*.py"))


def cmd_fetch(args):
    if shutil.which("git") is None:
        return die("找不到 git，先装 git 并加进 PATH")

    if args.dest:
        dest = Path(args.dest).resolve()
        how = "命令行指定"
        if not dest.is_dir():
            return die("目标目录不存在：%s" % dest)
    else:
        dest, how = find_script_dir(args.path or os.getcwd())
        if dest is None:
            return die(
                "在 %s 下没找到含 __init__.py 的目录。\n"
                "      换个位置跑，或用 --dest 指定。" % Path(args.path or os.getcwd()).resolve()
            )

    existing = Path(dest) / LIB_NAME
    if existing.exists() and not args.force:
        return die("%s 已存在。确认要覆盖就加 --force" % existing)

    try:
        fresh = ensure_repo()
    except RuntimeError as e:
        return die(str(e))

    note = "新克隆" if fresh else update()

    src = REPO / LIB_SUBPATH
    if not src.is_dir():
        return die("%s 里没有 %s，仓库结构跟预期不一样" % (REPO, LIB_SUBPATH))

    print("仓库  %s" % REPO)
    print("更新  %s" % note)
    print("目标  %s  (%s)" % (dest, how))

    try:
        target = install(src, dest, args.force)
    except (RuntimeError, OSError) as e:
        return die(str(e))

    head, branch = rev()
    print("完成  %s" % target)
    print("版本  %s@%s" % (branch, head))
    print("      %d 个 .py" % count_py(target))
    print()
    print("在 modMain.py 里接上：")
    print("    from .QuModLibs.QuMod import *")
    print("    myMod = EasyMod()")
    print('    myMod.Server("Server")')
    print('    myMod.Client("Client")')
    return 0


def cmd_update(args):
    if shutil.which("git") is None:
        return die("找不到 git，先装 git 并加进 PATH")
    try:
        fresh = ensure_repo()
    except RuntimeError as e:
        return die(str(e))
    note = "新克隆" if fresh else update()
    head, branch = rev()
    print("仓库  %s" % REPO)
    print("更新  %s" % note)
    print("状态  %s@%s" % (branch, head))
    return 0


def cmd_list(args):
    print("仓库  %s" % REPO)
    print("源    %s" % URL)
    if (REPO / ".git").is_dir():
        head, branch = rev()
        print("状态  %s@%s" % (branch, head))
    else:
        print("状态  还没克隆，首次 fetch 会自动拉一份")
    if shutil.which("git") is None:
        print("\n[WARN] 没找到 git")
        return 1
    return 0


def build_parser():
    p = argparse.ArgumentParser(
        prog="qumod",
        description="QuMod 拉取工具：更新本地仓库，把 QuModLibs 拷进行为包脚本目录",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "例子：\n"
            "  qumod fetch             在当前位置找脚本目录并安装\n"
            "  qumod fetch --dest ./Scripts\n"
            "  qumod fetch --force     覆盖已有的 QuModLibs\n"
            "  qumod update            只更新本地仓库\n"
        ),
    )
    sub = p.add_subparsers(dest="cmd")

    f = sub.add_parser("fetch", help="更新本地仓库并把 QuModLibs 装进脚本目录")
    f.add_argument("--dest", help="目标目录（默认在当前目录下找含 __init__.py 的目录）")
    f.add_argument("--path", help="从哪里开始找（默认当前目录）")
    f.add_argument("--force", action="store_true", help="目标已存在时覆盖")
    f.set_defaults(func=cmd_fetch)

    u = sub.add_parser("update", help="只更新本地仓库，不安装")
    u.set_defaults(func=cmd_update)

    l = sub.add_parser("list", help="看仓库位置与版本")
    l.set_defaults(func=cmd_list)

    return p


def _setup_stdout():
    """管道输出时强制 UTF-8，否则 Windows 用 cp936 写进 bash 管道会花屏。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            if not stream.isatty():
                stream.reconfigure(encoding="utf-8")
        except Exception:
            pass


def main(argv=None):
    _setup_stdout()
    p = build_parser()
    args = p.parse_args(argv)
    if not getattr(args, "cmd", None):
        p.print_help()
        return 2
    return args.func(args) or 0


if __name__ == "__main__":
    sys.exit(main())
