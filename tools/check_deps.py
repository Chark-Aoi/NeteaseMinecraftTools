"""仓库自检：依赖解析、README 内链、占位符残留、submodule 初始化状态。

用法（任意目录均可）：

    python tools/check_deps.py

Windows 上 pip 的 parse_requirements 会按系统 locale（GBK）打开文件，
带中文注释的 UTF-8 requirements.txt 会直接抛 UnicodeDecodeError。
这里先把文件按 UTF-8 读出来、去掉注释，写成临时 ASCII 文件再交给 pip 解析。
"""

from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REQUIREMENTS = ROOT / "requirements.txt"

README_LINK_FILES = [
    ROOT / "README.md",
    ROOT / "modsdk-facade" / "README.md",
    ROOT / "mcwiki-mcp" / "README.md",
]

PLACEHOLDER_FILES = [
    ROOT / "README.md",
    ROOT / "modsdk-facade" / "README.md",
    ROOT / "mcwiki-mcp" / "README.md",
]

errors = []


def strip_comments(text):
    """去掉整行注释与空行，保留 -e / --index-url 等指令行。"""
    kept = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        kept.append(stripped)
    return "\n".join(kept) + "\n"


def check_requirements():
    if not REQUIREMENTS.is_file():
        errors.append(f"missing {REQUIREMENTS}")
        return
    text = REQUIREMENTS.read_text(encoding="utf-8")
    payload = strip_comments(text)
    try:
        from pip._internal.network.session import PipSession
        from pip._internal.req.req_file import parse_requirements
    except Exception as exc:
        errors.append(f"pip unavailable: {type(exc).__name__}: {exc}")
        return
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="ascii") as fh:
        fh.write(payload)
        tmp = fh.name
    try:
        reqs = list(parse_requirements(tmp, session=PipSession()))
    except Exception as exc:
        errors.append(f"requirements parse failed: {type(exc).__name__}: {exc}")
        return
    finally:
        Path(tmp).unlink(missing_ok=True)
    print(f"requirements parsed: {len(reqs)} entries")
    for req in reqs:
        name = getattr(req, "requirement", req)
        print("  -", name, "(editable)" if getattr(req, "editable", False) else "")


def check_readme_links():
    total = 0
    missing = []
    for path in README_LINK_FILES:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        for link in re.findall(r"\[[^\]]+\]\(([^)]+)\)", text):
            if link.startswith(("http://", "https://", "#", "mailto:")):
                continue
            total += 1
            target = link.split("#", 1)[0]
            if not target:
                continue
            if not (path.parent / target).exists():
                missing.append(f"{path.relative_to(ROOT).as_posix()} -> {link}")
    print(f"README links checked: {total}, missing: {len(missing)}")
    for item in missing:
        print("  !", item)
    if missing:
        errors.append("missing README targets")


def check_placeholders():
    for path in PLACEHOLDER_FILES:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        if "\u27ea" in text or "\u27eb" in text:
            errors.append(f"placeholder remains in {path.relative_to(ROOT).as_posix()}")


def check_submodules():
    """submodule 未初始化时目录是空的，clone 后忘了 update 会静默失效。"""
    if not (ROOT / ".gitmodules").is_file():
        print("submodules: none declared")
        return
    out = subprocess.run(
        ["git", "submodule", "status"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if out.returncode != 0:
        errors.append(f"git submodule status failed: {out.stderr.strip()}")
        return
    rows = [line for line in out.stdout.splitlines() if line.strip()]
    uninit = [line for line in rows if line.startswith("-")]
    print(f"submodules: {len(rows)} declared, {len(uninit)} not initialized")
    for line in uninit:
        print("  !", line.strip())
    if uninit:
        errors.append("submodule not initialized (run git submodule update --init --recursive)")


def main():
    check_requirements()
    check_readme_links()
    check_placeholders()
    check_submodules()
    if errors:
        print("ERRORS:")
        for err in errors:
            print("  -", err)
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
