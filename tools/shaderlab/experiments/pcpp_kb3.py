# -*- coding: utf-8 -*-
"""第三版：额外去掉 ES 的 precision 语句（桌面 GL 330 不认）"""
import sys, re
import pcpp, io, os, glob, moderngl

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(os.path.dirname(HERE))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
from _repo_paths import resolve_engine_version  # noqa: E402

_v = resolve_engine_version()
if _v is None:
    sys.exit("找不到网易引擎目录，设置 NETEASE_ENGINE 或 NETEASE_VERSION")

# 头文件用开发包里的原件（51 个，比知识库那份新）
KB   = str(_v / "data" / "shaders" / "glsl")
# 待编译的 shader 在网易资源包
GAME = str(_v / "data" / "resource_packs" / "vanilla_netease" / "shaders" / "glsl")
ctx = moderngl.create_standalone_context(require=330)

SHIM = """#version 330 core
#define lowp
#define mediump
#define highp
#define _centroid centroid
#define MCPE_PLATFORM_WINDOWS
#define MAT4 mat4
#define POS4 vec4
#define POS3 vec3
#define POS2 vec2
#define GLINT int
#define LAYOUT_BINDING(x)
out vec4 _fragColor;
#define gl_FragColor _fragColor
"""

PRE  = re.compile(r'#\s*include\s+"(?:shaders/)?([^"]+)"')
PREC = re.compile(r'^\s*precision\s+(lowp|mediump|highp)\s+\w+\s*;\s*$', re.M)

def pp(path):
    src = PRE.sub(lambda m: '#include "%s"' % m.group(1),
                  io.open(path, encoding="utf-8", errors="replace").read())
    p = pcpp.Preprocessor()
    p.add_path(KB); p.add_path(GAME)
    p.define("__VERSION__ 300")
    p.parse(src, path)
    o = io.StringIO(); p.write(o)
    body = "\n".join(l for l in o.getvalue().splitlines() if not l.startswith("#line"))
    return PREC.sub("", body)

files = sorted(glob.glob(GAME + "/*.vertex") + glob.glob(GAME + "/*.fragment"))
ok = 0; fails = []; passed = []
for f in files:
    try:
        body = pp(f)
    except Exception as e:
        fails.append((os.path.basename(f), "PP: " + str(e)[:60])); continue
    is_v = f.endswith(".vertex")
    vs = SHIM + body if is_v else SHIM + "in vec4 color; void main(){ _fragColor = color; }"
    fs = SHIM + body if not is_v else SHIM + "void main(){ _fragColor = vec4(1.0); }"
    try:
        ctx.program(vertex_shader=vs, fragment_shader=fs)
        ok += 1; passed.append(os.path.basename(f))
    except Exception as e:
        m = [l.strip() for l in str(e).splitlines() if "error" in l.lower()][:1]
        fails.append((os.path.basename(f), m[0][:65] if m else "?"))

print("第三版: %d / %d 编过  (%.0f%%)" % (ok, len(files), 100.0*ok/len(files)))
print()
seen = {}
for n, m in fails: seen.setdefault(m, []).append(n)
for m, ns in sorted(seen.items(), key=lambda x: -len(x[1]))[:5]:
    print("%3d  %s" % (len(ns), m))
    print("     ", ", ".join(ns[:3]))
print()
print("编过的:", ", ".join(passed[:14]), "...")
