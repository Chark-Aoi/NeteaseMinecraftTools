# -*- coding: utf-8 -*-
"""shader_lab —— 网易 GLSL 的引擎契约表 + 离屏渲染。

两个子命令：
  contract   从引擎头文件抽 uniform / attribute / 宏，做成人能看、Agent 能查的表
  render     把一对 shader 在 moderngl 里真渲染出来，看它到底画出什么

用法：
  python shader_lab.py contract                 # 全表
  python shader_lab.py contract TIME LIGHT_     # 按关键词过滤
  python shader_lab.py render a.vertex --version 300 -o out.png
  python shader_lab.py render a.vertex a.fragment -o out.png
"""
import argparse, glob, io, os, re, sys
import numpy as np

# ---------- 引擎定位 ----------
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
from _repo_paths import engine_glsl_dirs  # noqa: E402

def verkey(s):
    parts = re.split(r"[.\-]", s)
    return tuple(int(p) if p.isdigit() else 0 for p in parts)

def engine_glsl():
    cands = engine_glsl_dirs()
    if not cands:
        sys.exit("找不到引擎 shader 目录，用 NETEASE_ENGINE 指定")
    return str(cands[0])

# ---------- 契约抽取 ----------
DECL = re.compile(r"^[ \t]*(?:UNIFORM|uniform)[ \t]+([A-Za-z_][A-Za-z0-9_ \t]*?)[ \t]*;"
                  r"[ \t]*(?://[ \t]*(.*))?$", re.M)
ATTR = re.compile(r"^[ \t]*attribute[ \t]+([A-Za-z_][A-Za-z0-9_ \t]*?)[ \t]*;"
                  r"[ \t]*(?://[ \t]*(.*))?$", re.M)

def contract(root):
    rows = []
    for f in sorted(glob.glob(os.path.join(root, "*.h"))):
        src = io.open(f, encoding="utf-8", errors="replace").read()
        for kind, rx in (("uniform", DECL), ("attribute", ATTR)):
            for m in rx.finditer(src):
                toks = m.group(1).split()
                if len(toks) < 2:
                    continue
                rows.append({"kind": kind, "name": toks[-1], "type": " ".join(toks[:-1]),
                             "comment": (m.group(2) or "").strip(),
                             "file": os.path.basename(f)})
    seen, out = set(), []
    for r in rows:
        if r["name"] in seen:
            continue
        seen.add(r["name"])
        out.append(r)
    out.sort(key=lambda r: r["name"])
    return out

def cmd_contract(args):
    root = engine_glsl()
    rows = contract(root)
    if args.words:
        rows = [r for r in rows if any(w.lower() in r["name"].lower() or w.lower() in r["comment"].lower()
                                       for w in args.words)]
    print("引擎: %s" % root)
    print("共 %d 条\n" % len(rows))
    w = max([len(r["name"]) for r in rows] + [4])
    for r in rows:
        print("%-*s  %-14s  %-22s %s" % (w, r["name"], r["type"], r["file"], r["comment"][:60]))

# ---------- 预处理 ----------
PRE  = re.compile(r"#[ \t]*include[ \t]+\"(?:shaders/)?([^\"]+)\"")
PREC = re.compile(r"^[ \t]*precision[ \t]+(?:lowp|mediump|highp)[ \t]+[A-Za-z0-9_]+[ \t]*;[ \t]*$", re.M)

def preprocess(path, version, root):
    src = io.open(path, encoding="utf-8", errors="replace").read()
    src = PRE.sub(lambda m: '#include "%s"' % m.group(1), src)
    import pcpp
    p = pcpp.Preprocessor()
    p.add_path(root)
    p.add_path(os.path.dirname(path))
    p.define("__VERSION__ %d" % version)
    p.parse(src, path)
    o = io.StringIO()
    p.write(o)
    body = "\n".join(l for l in o.getvalue().splitlines() if not l.lstrip().startswith("#line"))
    return PREC.sub("", body)

SHIM = """#version 330 core
#define lowp
#define mediump
#define highp
#define MCPE_PLATFORM_WINDOWS
#define MAT4 mat4
#define POS4 vec4
#define POS3 vec3
#define POS2 vec2
#define GLINT int
#define LAYOUT_BINDING(x)
#define attribute in
out vec4 _fragColor;
#define gl_FragColor _fragColor
"""

# 用 fp16 模拟 mediump：fp16 尾数 10 位，正好是 GLSL ES 对 mediump float 的下限。
# 只在显式写了 MED(x) 的地方截断，不模拟「每一笔运算都截断」。
# 不用 packHalf2x16 —— 实测 NVIDIA 的优化器会把 unpack(pack(x)) 直接消成 x（常数能折出
# 正确结果，运行时的值却纹丝不动）。改成纯算术的尾数截断，编译器绕不过去。
MED_FUNCS = """float medq(float x) {
    if (x == 0.0) return x;
    float ax = abs(x);
    float lsb = exp2(floor(log2(ax)) - 10.0);   // mediump 尾数 10 位
    return sign(x) * floor(ax / lsb + 0.5) * lsb;
}
vec2 medq(vec2 x) { return vec2(medq(x.x), medq(x.y)); }
vec3 medq(vec3 x) { return vec3(medq(x.x), medq(x.y), medq(x.z)); }
vec4 medq(vec4 x) { return vec4(medq(x.x), medq(x.y), medq(x.z), medq(x.w)); }
#define MED(x) medq(x)
"""

def shim(stage, version, mediump=False):
    s = SHIM

    if version < 300:
        s += "#define varying %s\n" % ("out" if stage == "vert" else "in")
        s += "#define texture2D texture\n#define textureCube texture\n"
    s += MED_FUNCS if mediump else "#define MED(x) (x)\n"
    return s

DEFAULT_FRAG = """uniform vec2 VIEWPORT_SIZE;
void main() {
    vec2 uv = gl_FragCoord.xy / VIEWPORT_SIZE.xy;
    _fragColor = vec4(uv, 0.4, 1.0);
}
"""

# ---------- 几何 ----------
def cube():
    """36 个顶点，带 POSITION / NORMAL / UV0 / COLOR。"""
    faces = [
        ((0, 0, 1),  [(-1,-1,1), (1,-1,1), (1,1,1), (-1,1,1)]),
        ((0, 0,-1),  [(1,-1,-1), (-1,-1,-1), (-1,1,-1), (1,1,-1)]),
        ((1, 0, 0),  [(1,-1,1), (1,-1,-1), (1,1,-1), (1,1,1)]),
        ((-1,0, 0),  [(-1,-1,-1), (-1,-1,1), (-1,1,1), (-1,1,-1)]),
        ((0, 1, 0),  [(-1,1,1), (1,1,1), (1,1,-1), (-1,1,-1)]),
        ((0,-1, 0),  [(-1,-1,-1), (1,-1,-1), (1,-1,1), (-1,-1,1)]),
    ]
    P, N, U = [], [], []
    for n, quad in faces:
        p = [np.array(v, "f4") * 0.6 for v in quad]
        for tri in ((0, 1, 2), (0, 2, 3)):
            for i in tri:
                P.append(p[i][:3]); N.append(n); U.append(uv_of(quad[i]))
    P = np.array(P, "f4"); N = np.array(N, "f4"); U = np.array(U, "f4")
    C = np.ones((len(P), 4), "f4")
    return P, N, U, C

def uv_of(v):
    return [(v[0] + 1) * 0.5, (v[1] + 1) * 0.5]

def checker(n=64):
    """彩色棋盘格，一眼能看出贴图有没有被采到。"""
    a = (np.indices((n, n)).sum(0) // 8) % 2
    red = np.array([0.85, 0.25, 0.25, 1.0], "f4")
    blue = np.array([0.20, 0.35, 0.85, 1.0], "f4")
    img = np.where(a[..., None] == 0, red, blue)
    return (img * 255).astype("u1")

# ---------- 渲染 ----------
def cmd_render(args):
    root = engine_glsl()
    import moderngl, glm
    from PIL import Image

    mp = getattr(args, "mediump", False)
    vert_src = shim("vert", args.version, mp) + preprocess(args.vert, args.version, root)
    if args.frag:
        frag_src = shim("frag", args.version, mp) + preprocess(args.frag, args.version, root)
    else:
        frag_src = shim("frag", 330, mp) + DEFAULT_FRAG

    ctx = moderngl.create_standalone_context(require=330)
    try:
        prog = ctx.program(vertex_shader=vert_src, fragment_shader=frag_src)
    except Exception as e:
        print("编译失败:\n%s" % e)
        return 1

    P, N, U, C = cube()
    vbo = {"POSITION": P, "POS3": P, "NORMAL": N, "UV0": U, "TEXCOORD_0": U, "COLOR": C}
    bound, unbound = [], []
    bufs, content = [], []
    aerr = []
    for name in prog:
        m = prog[name]
        if not isinstance(m, moderngl.Attribute):
            continue
        try:
            dim = getattr(m, "dimension", None) or 4
            data = vbo.get(name)
            if data is None:
                unbound.append(name)
                data = np.zeros((len(P), dim), "f4")
            else:
                data = np.asarray(data, "f4")
                if data.shape[1] < dim:
                    pad = np.zeros((len(data), dim - data.shape[1]), "f4")
                    if name.upper().startswith(("POSITION", "POS")):
                        pad[:, 0] = 1.0
                    data = np.hstack([data, pad])
                elif data.shape[1] > dim:
                    data = data[:, :dim]
            b = ctx.buffer(np.ascontiguousarray(data, "f4").tobytes())
            bufs.append(b)
            content.append((b, "%df" % data.shape[1], name))
            bound.append("%s(%d)" % (name, dim))
        except Exception as e:
            aerr.append("%s: %s" % (name, e))

    proj = glm.perspective(glm.radians(45.0), 1.0, 0.1, 100.0)
    view = glm.lookAt(glm.vec3(2.2, 1.7, 2.4), glm.vec3(0.0), glm.vec3(0, 1, 0))
    mvp = proj * view
    ident = glm.mat4(1.0)

    tex = ctx.texture((64, 64), 4, checker().tobytes())
    tex.build_mipmaps()
    tex.use(0)

    applied, skipped = [], []
    for name in prog:
        m = prog[name]
        if not isinstance(m, moderngl.Uniform):
            continue
        try:
            cur = m.value          # mat4 给 16 元组、mat3 给 9 元组、vecN 给 N 元组
        except Exception:
            skipped.append("%s (读初值失败)" % name)
            continue
        try:
            if isinstance(cur, bool) or isinstance(cur, int):
                m.value = int(cur)
                applied.append(name)
            elif isinstance(cur, float):
                m.value = 1.0
                applied.append(name)
            elif isinstance(cur, tuple):
                n = len(cur)
                if n in (9, 16):
                    side = int(round(n ** 0.5))
                    if n == 16 and "WORLDVIEWPROJ" in name.upper():
                        m.write(mvp.to_bytes())
                    else:
                        m.write(np.eye(side, dtype="f4").tobytes())
                else:
                    m.value = tuple([1.0] * n)
                applied.append(name)
            else:
                skipped.append("%s (%s)" % (name, type(cur).__name__))
        except Exception as e:
            skipped.append("%s (%s)" % (name, e))

    if "VIEWPORT_SIZE" in prog:
        try: prog["VIEWPORT_SIZE"].value = (float(args.size), float(args.size))
        except Exception: pass

    fbo = ctx.simple_framebuffer((args.size, args.size))
    fbo.use()
    ctx.clear(0.08, 0.08, 0.10, 1.0)
    ctx.enable(moderngl.DEPTH_TEST)
    if getattr(args, "quad", False):
        # 全屏三角形：顶点由 gl_VertexID 现算，不需要任何属性缓冲
        vao = ctx.vertex_array(prog, [])
        vao.render(moderngl.TRIANGLES, vertices=3)
    else:
        vao = ctx.vertex_array(prog, content)
        vao.render(moderngl.TRIANGLES, vertices=len(P))
    data = fbo.read(components=3)
    d = os.path.dirname(os.path.abspath(args.out))
    if d and not os.path.isdir(d):
        os.makedirs(d)
    Image.frombytes("RGB", fbo.size, data).transpose(Image.FLIP_TOP_BOTTOM).save(args.out)

    print("编译通过  ->  %s" % args.out)
    print("attribute  %s" % (", ".join(bound) or "(无)"))
    if unbound:
        print("  未匹配的 attribute（喂了 0）: %s" % ", ".join(unbound))
    if aerr:
        print("  绑定失败: %s" % "; ".join(aerr))
    print("uniform    %d 个已赋值" % len(applied))
    if args.verbose and applied:
        print("  " + ", ".join(applied))
    if skipped:
        print("  赋值失败: %s" % ", ".join(skipped))
    return 0

# ---------- CLI ----------
def main(argv):
    ap = argparse.ArgumentParser(prog="shader_lab")
    sub = ap.add_subparsers(dest="cmd")

    c = sub.add_parser("contract", help="引擎 uniform / attribute 契约表")
    c.add_argument("words", nargs="*", help="按关键词过滤")

    r = sub.add_parser("render", help="离屏渲染看效果")
    r.add_argument("vert")
    r.add_argument("frag", nargs="?")
    r.add_argument("-o", "--out", default="render.png")
    r.add_argument("--version", type=int, default=300, choices=[100, 300])
    r.add_argument("--size", type=int, default=512)
    r.add_argument("-v", "--verbose", action="store_true", help="列出被赋值的 uniform 名")
    r.add_argument("--quad", action="store_true", help="画全屏三角形，不画立方体（适合片元着色器单独测试）")
    r.add_argument("--mediump", action="store_true",
                   help="用 fp16 模拟 mediump：开了之后 MED(x) 才会真的截断精度")

    a = ap.parse_args(argv)
    if a.cmd == "contract":
        return cmd_contract(a)
    if a.cmd == "render":
        return cmd_render(a)
    ap.print_help()
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
