# -*- coding: utf-8 -*-
"""网易 MC GLSL 校验器

用 pcpp 做真正的 C 预处理（#ifdef / include guard / #if 全部按 -D 求值），
再把 #line 还原成 glslang 能吃的形式，让报错指回真实源文件与行号。

用法:
    python shader_check.py <文件> [<文件> ...]        # 检查单个/多个
    python shader_check.py --dir <目录>              # 检查目录下全部 .vertex/.fragment
    python shader_check.py <文件> --version 300es    # 强制指定版本（默认 auto：两个都试）
    python shader_check.py <文件> -D USE_SKINNING    # 补宏
    python shader_check.py <文件> --nx               # 补 MCPE_PLATFORM_NX
    python shader_check.py <文件> --raw              # 不预处理，直通 glslang
    python shader_check.py <文件> --keep             # 保留临时文件

为什么要 pcpp:
  引擎在源文件里写 "#include \"shaders/util.h\""，并且大量用
  "#if __VERSION__ >= 300" 分支切换 in/out 与 attribute/varying。
  逐行拼接 include 的做法忽略条件编译，展开出来的不是引擎实际编译的那份代码。
  交给 pcpp，分支按 -D 真实求值。

三个必须踩过的坑（写在这里省得再踩）:
  1. pcpp 不认识 GLSL 内建的 __VERSION__，要手动 -D __VERSION__=300，
     否则 "#if __VERSION__ >= 300" 走错分支。
  2. 引擎写 "#include \"shaders/xxx.h\""，但头文件平铺在 glsl/ 下。
     不剥前缀，pcpp 搜不到就把 #include 原样留下，glslang 报
     "required extension not requested: GL_GOOGLE_include_directive"。
  3. UV / NORMAL / COLOR 不能进 SHIM —— 它们在 shader 里是真实 attribute 名
     （attribute vec4 COLOR;），定义成宏会把声明改写成 attribute vec4 vec4;。

注意: 这是语法/类型检查，不是引擎编译。通过 ≠ 引擎里能跑；失败也不一定真错
（引擎有多套平台宏，隐式转换规则也比 glslang 宽），但报出的具体标识符/类型错误通常是真的。
"""
import os, re, sys, glob, shutil, subprocess, tempfile, io

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
from _repo_paths import engine_glsl_dirs, find_glslang  # noqa: E402

INC_PREFIX = re.compile(r'(#\s*include\s+")(?:shaders/)+')

# 只补头文件里缺的类型宏。
# UV / NORMAL / COLOR 不在这里 —— 它们在 shader 里是真实 attribute 名，
# 定义成宏会把 "attribute vec4 COLOR;" 改写成 "attribute vec4 vec4;"。
SHIM = """#define MAT4 highp mat4
#define POS4 highp vec4
#define POS3 highp vec3
#define POS2 highp vec2
#define MAT3 highp mat3
#define GLINT int
#define MCPE_PLATFORM_WINDOWS
"""
PRECISION = """precision highp float;
precision highp int;
precision highp sampler2D;
"""
# es100 下 layout(...) 不合法，吞掉绑定号
SHIM_ES100 = SHIM + "#define LAYOUT_BINDING(x)\n"

# glslang 要显式请求才接受带文件名的 #line
CPP_LINE_EXT = "#extension GL_GOOGLE_cpp_style_line_directive : require"


def _verkey(name):
    """把 "3.10.0.467018" 变成 (3, 10, 0, 467018)，用来按版本号排序。

    不能直接对目录名 sorted()：字符串序里 "3.9" > "3.10"，
    倒序排会把最老的 3.9.0.401155 排到第一个。
    """
    out = []
    for part in name.split("."):
        out.append(int(part) if part.isdigit() else 0)
    return tuple(out)


def engine_header_dirs():
    """引擎自带的 data/shaders/glsl，作为 include 的最后兜底。

    资源包里的 shader 只 include 引擎头（uniformMacro.h / fragmentVersionCentroidUV.h 等），
    这些头不在资源包里，而 shader 目录与引擎目录又没有祖先关系 ——
    只靠「逐级向上找 glsl/」永远找不到，pcpp 会把 #include 原样留下，
    glslang 随即报 "required extension not requested: GL_GOOGLE_include_directive"。

    NETEASE_ENGINE 可指到自定义引擎根目录；否则扫 MCStudioDownload 下各版本，
    取版本号最大的那个（新头文件与新版 shader 配套）。
    """
    return [str(p) for p in engine_glsl_dirs()]


def header_dirs(root, extra=()):
    """include 搜索目录，按优先级。

    shader 和头文件常常不在同一层：资源包里的 shader 在
    resource_packs/xxx/shaders/glsl，头文件在 data/shaders/glsl。
    依次试：shader 同目录 → -I 给的目录 → 环境变量 NETEASE_SHADER_HEADERS
    → 逐级向上找 glsl/、shaders/glsl、data/shaders/glsl。
    """
    dirs = [root]
    for d in extra:
        if d not in dirs:
            dirs.append(d)
    env = os.environ.get("NETEASE_SHADER_HEADERS")
    if env:
        for p in env.split(os.pathsep):
            if p and p not in dirs:
                dirs.append(p)
    for p in engine_header_dirs():
        if p not in dirs:
            dirs.append(p)
    d = root
    for _ in range(8):
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
        for cand in (os.path.join(d, "glsl"),
                     os.path.join(d, "shaders", "glsl"),
                     os.path.join(d, "data", "shaders", "glsl")):
            if os.path.isdir(cand) and cand not in dirs:
                dirs.append(cand)
    return dirs


def preprocess(src_path, defines, dirs, line_directive):
    import pcpp

    def utf8_open(is_system_include, filename):
        return open(filename, "r", encoding="utf-8", errors="replace")

    p = pcpp.Preprocessor()
    p.on_file_open = utf8_open
    for d in dirs:
        p.add_path(d)
    for d in defines:
        # pcpp 的 define() 只吃 "NAME" 或 "NAME VALUE"，
        # 写成 "NAME=VALUE" 会被判 Bad macro definition。
        p.define(d.replace("=", " ", 1))
    p.line_directive = line_directive
    p.ignore = set()

    with open(src_path, encoding="utf-8", errors="replace") as f:
        src = f.read()
    # 引擎写 #include "shaders/util.h"，头文件却平铺在 glsl/ 下。
    # 只在源文件这一层剥 —— 实测 51 个 .h 内部带前缀的 include 是 0 处。
    src = INC_PREFIX.sub(r"\1", src)

    p.parser = p.parsegen(src, src_path, os.path.abspath(src_path))
    buf = io.StringIO()
    p.write(buf)
    return buf.getvalue()


MODES = {
    # 现代写法（flat / layout / texture()）走这条
    "300es": ("#version 300 es\n", PRECISION + SHIM),
    # 只写 // __multiversion__ 不写版本号的走这条，varying 在这里才合法
    "100":   ("#version 100\n", PRECISION + SHIM_ES100),
}
ORDER = ("300es", "100")


def run_glslang(gl, text, stage):
    suffix = ".vert" if stage == "vert" else ".frag"
    tmp = tempfile.NamedTemporaryFile("w", suffix=suffix, delete=False,
                                      encoding="utf-8", errors="replace")
    tmp.write(text)
    tmp.close()
    r = subprocess.run([gl, "-S", stage, tmp.name],
                       capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    log = (r.stdout or "") + (r.stderr or "")
    errs = [l for l in log.splitlines()
            if l.strip() and "ERROR" in l and not l.startswith(tmp.name)]
    ok = r.returncode == 0 and not errs
    return ok, errs, tmp.name


def check(gl, path, version="auto", stage=None, defines=None, extra=(), raw=False,
          use_line=True, keep=False):
    path = os.path.abspath(path)
    root = os.path.dirname(path)
    stage = stage or ("vert" if path.lower().endswith((".vertex", ".vert")) else "frag")
    defines = list(defines or [])

    with open(path, "rb") as f:
        raw_text = f.read().decode("utf-8", "replace")

    if raw:
        ok, errs, tmpname = run_glslang(gl, raw_text, stage)
        return ok, ("raw" if ok else None), errs, (tmpname if keep else None)

    dirs = header_dirs(root, extra)
    # 少数 shader 自己写了 #version（如 entity_multitexture.fragment 的 "#version 100"），
    # 再前置一条会报 "must occur first in shader"。这种情况按它自己的版本走，只补 SHIM。
    own = re.match(r"[ \t]*#[ \t]*version[ \t]+(\d+)(?:[ \t]+(\w+))?", raw_text)
    if own:
        own_ver = own.group(1) + (own.group(2) or "")
        modes = ["native"]
    else:
        modes = [version] if version != "auto" else list(ORDER)

    first_errs, last_errs, kept = [], [], None
    for mode in modes:
        if mode == "native":
            # 源文件自带 #version，它必须是整个 shader 的第一条 ——
            # pcpp 输出前面带着 #line，会把它挤到第二行，所以要把版本行提出来。
            prologue = "#version %s\n" % own_ver + PRECISION
            shim = SHIM_ES100 if own_ver.startswith("100") else SHIM
        else:
            prologue, shim = MODES[mode]
        ver_num = {"100": 100, "300es": 300}.get(mode)
        dl = list(defines)
        if ver_num is not None:
            dl.append("__VERSION__=%d" % ver_num)
        # 带文件名的 #line 是 GL_GOOGLE_cpp_style_line_directive，只有 300es 认；
        # es100 下给了会报 "required extension not requested"。
        # es100 只是兜底轮，行号不影响判定，直接关掉。
        line_dir = ("#line" if (use_line and mode == "300es") else None)
        try:
            body = preprocess(path, dl, dirs, line_dir)
        except Exception as e:
            last_errs = ["[preprocess] " + repr(e)]
            continue

        head = prologue
        if use_line and mode == "300es":
            head += CPP_LINE_EXT + "\n"
        if mode == "native":
            # 把 body 里那条 #version 删掉，版本已经由 prologue 提供
            body = re.sub(r"^\s*#\s*version[^\n]*\n", "", body, count=1)
        text = head + shim + body + "\n"
        ok, errs, tmpname = run_glslang(gl, text, stage)
        if keep:
            kept = tmpname
        else:
            try:
                os.unlink(tmpname)
            except OSError:
                pass
        if ok:
            return True, mode, [], kept
        if not first_errs:
            first_errs = errs
        last_errs = errs

    # 两个都不过：报 300es 那轮。es100 会把 flat、layout 全报成保留字，
    # 盖掉真正有用的那几条。
    return False, None, (first_errs or last_errs), kept


def main(argv):
    args = argv[1:]
    version, stage, raw, use_line, keep, nx = "auto", None, False, True, False, False
    defines, extra, files = [], [], []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--version" and i + 1 < len(args):
            version = args[i + 1]; i += 2
        elif a == "--stage" and i + 1 < len(args):
            stage = args[i + 1]; i += 2
        elif a == "-D" and i + 1 < len(args):
            defines.append(args[i + 1]); i += 2
        elif a == "-I" and i + 1 < len(args):
            extra.append(args[i + 1]); i += 2
        elif a == "--dir" and i + 1 < len(args):
            d = args[i + 1]
            files += sorted(glob.glob(os.path.join(d, "*.vertex")) +
                            glob.glob(os.path.join(d, "*.fragment")))
            i += 2
        elif a == "--raw":
            raw = True; i += 1
        elif a == "--no-line":
            use_line = False; i += 1
        elif a == "--nx":
            nx = True; i += 1
        elif a == "--keep":
            keep = True; i += 1
        elif a in ("-h", "--help"):
            print(__doc__); return 0
        else:
            files.append(a); i += 1

    if not files:
        print(__doc__)
        return 2
    if nx:
        defines.append("MCPE_PLATFORM_NX")

    gl = find_glslang()
    if not gl:
        print("找不到 glslangValidator：设 GLSLANG_VALIDATOR 环境变量，"
              "或把 VulkanSDK/Bin 加入 PATH")
        return 3

    failed = 0
    for f in files:
        try:
            ok, mode, errs, kept = check(gl, f, version, stage, defines, extra,
                                         raw, use_line, keep)
        except FileNotFoundError as e:
            failed += 1
            print("[FAIL] %s  文件不存在" % f)
            continue
        name = os.path.basename(f)
        if ok:
            print("[ ok ] %s  (%s)" % (name, mode))
        else:
            failed += 1
            print("[FAIL] %s" % name)
            for e in errs[:6]:
                print("       " + e.strip()[:180])
        if kept:
            print("       tmp: " + kept)
    print("\n-- %d files, %d ok, %d failed" % (len(files), len(files) - failed, failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
