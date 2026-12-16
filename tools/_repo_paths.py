# -*- coding: utf-8 -*-
"""仓库内公共路径解析。

默认位置只依赖仓库自身和系统环境变量，不写死本机用户目录或盘符。
"""
from __future__ import annotations

import glob
import os
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _env_path(name):
    value = os.environ.get(name, "").strip()
    if not value:
        return None
    return Path(value).expanduser()


def dsh_home() -> Path:
    return _env_path("DSH_HOME") or (Path.home() / ".dsh")


def shader_check_dir() -> Path:
    """仓库内 shader_check.py 所在目录，可用 SHADER_CHECK_DIR 覆盖。"""
    env = _env_path("SHADER_CHECK_DIR")
    if env:
        return env
    return Path(__file__).resolve().parent / "shaderlab"


def _local_drives() -> list[str]:
    drives = []
    for value in (os.environ.get("SystemDrive", ""), os.path.splitdrive(str(REPO_ROOT))[0]):
        value = value.rstrip(":\\/")
        if value and value not in drives:
            drives.append(value)
    return drives


def _program_files_dirs() -> list[Path]:
    dirs: list[Path] = []
    for key in ("ProgramFiles", "ProgramFiles(x86)"):
        value = os.environ.get(key)
        if value:
            dirs.append(Path(value))
    for drive in _local_drives():
        root = Path(drive + os.sep)
        dirs.extend([root / "Program Files", root / "Program Files (x86)"])
    out = []
    seen = set()
    for path in dirs:
        key = os.path.normcase(str(path))
        if key not in seen and path.is_dir():
            seen.add(key)
            out.append(path)
    return out


def _verkey(name: str):
    out = []
    for part in name.split("."):
        out.append(int(part) if part.isdigit() else 0)
    return tuple(out)


def engine_bases() -> list[Path]:
    """MC 引擎安装根（存放各版本目录的那一层）候选。"""
    bases = []
    env = _env_path("NETEASE_ENGINE")
    if env:
        bases.append(env)
    bases.append(REPO_ROOT.parent / "MCStudioDownload" / "game" / "MinecraftPE_Netease")
    for drive in _local_drives():
        bases.append(Path(drive + os.sep) / "MCStudioDownload" / "game" / "MinecraftPE_Netease")
    out = []
    seen = set()
    for path in bases:
        key = os.path.normcase(str(path))
        if key not in seen:
            seen.add(key)
            out.append(path)
    return out


def engine_version_dirs() -> list[Path]:
    """找到的引擎版本目录，按版本号从新到旧。"""
    found = []
    seen = set()
    for base in engine_bases():
        if not base.is_dir():
            continue
        if (base / "data").is_dir():
            candidates = [base]
        elif base.name == "glsl" and base.parent.name == "shaders" and base.parent.parent.name == "data":
            version = base.parent.parent.parent
            candidates = [version] if (version / "data").is_dir() else []
        else:
            candidates = [child for child in base.iterdir() if child.is_dir() and (child / "data").is_dir()]
        for child in candidates:
            key = os.path.normcase(str(child.resolve()))
            if key not in seen:
                seen.add(key)
                found.append(child)
    found.sort(key=lambda path: _verkey(path.name), reverse=True)
    return found


def resolve_engine_version(version: str | None = None) -> Path | None:
    """选一个引擎版本目录：参数 → NETEASE_VERSION → 最新已安装版本。"""
    versions = engine_version_dirs()
    if not versions:
        return None
    version = version or os.environ.get("NETEASE_VERSION")
    if not version:
        return versions[0]
    for item in versions:
        if item.name == version:
            return item
    return None


def engine_glsl_dirs() -> list[Path]:
    """各引擎版本里的 data/shaders/glsl；若 NETEASE_ENGINE 直接指向 glsl 目录，则排在最前。"""
    out = []
    env = _env_path("NETEASE_ENGINE")
    if env and env.is_dir() and env.name == "glsl":
        out.append(env)
    for version in engine_version_dirs():
        glsl = version / "data" / "shaders" / "glsl"
        if glsl.is_dir() and glsl not in out:
            out.append(glsl)
    return out


def find_glslang() -> str | None:
    """找 glslangValidator：环境变量 → PATH → VulkanSDK 常见安装位置。"""
    env = os.environ.get("GLSLANG_VALIDATOR")
    if env and os.path.isfile(env):
        return env
    on_path = shutil.which("glslangValidator") or shutil.which("glslangValidator.exe")
    if on_path:
        return on_path
    roots = []
    vk = _env_path("VULKAN_SDK")
    if vk:
        roots.append(vk)
    for drive in _local_drives():
        roots.append(Path(drive + os.sep) / "VulkanSDK")
    for program_files in _program_files_dirs():
        roots.append(program_files / "VulkanSDK")
    pats = []
    for root in roots:
        for rel in ("Bin/glslangValidator.exe", "Bin32/glslangValidator.exe", "glslangValidator.exe"):
            path = root / rel
            if path.is_file():
                pats.append(str(path))
        pats.extend(glob.glob(str(root / "*" / "Bin" / "glslangValidator.exe")))
        pats.extend(glob.glob(str(root / "*" / "Bin32" / "glslangValidator.exe")))
    for path in sorted(set(pats), reverse=True):
        if os.path.isfile(path):
            return path
    return None


def find_malioc() -> str | None:
    """找 malioc：MALIOC → PATH → Program Files 下的 Arm Performance Studio。"""
    env = os.environ.get("MALIOC")
    if env and os.path.isfile(env):
        return env
    on_path = shutil.which("malioc") or shutil.which("malioc.exe")
    if on_path:
        return on_path
    pats = []
    for program_files in _program_files_dirs():
        pats.extend(glob.glob(str(program_files / "Arm" / "Arm Performance Studio*" / "mali_offline_compiler" / "malioc.exe")))
    for path in sorted(set(pats), reverse=True):
        if os.path.isfile(path):
            return path
    return None


def cjk_font_candidates() -> list[str]:
    """中文字体候选路径；UVTOOL_FONT 可覆盖，Windows 路径从 WINDIR/SystemRoot 推导。"""
    out = []
    env = os.environ.get("UVTOOL_FONT")
    if env:
        out.append(env)
    for key in ("WINDIR", "SystemRoot"):
        value = os.environ.get(key)
        if not value:
            continue
        fonts = Path(value) / "Fonts"
        for name in ("msyh.ttc", "msyhl.ttc", "simhei.ttf", "simsun.ttc", "Deng.ttf"):
            path = str(fonts / name)
            if path not in out:
                out.append(path)
    for path in ("/System/Library/Fonts/PingFang.ttc", "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"):
        if path not in out:
            out.append(path)
    return out
