# -*- coding: utf-8 -*-
"""闭环：拿一个真的网易 shader 在 moderngl 里渲染出图。"""
import sys, re
import pcpp, io, os, moderngl, numpy as np
from PIL import Image
import glm

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(os.path.dirname(HERE))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
from _repo_paths import REPO_ROOT, resolve_engine_version  # noqa: E402

_v = resolve_engine_version()
if _v is None:
    sys.exit("找不到网易引擎目录，设置 NETEASE_ENGINE 或 NETEASE_VERSION")

KB   = str(REPO_ROOT / "mcdk-assistant" / "knowledge" / "GameAssets" / "resource_packs" / "vanilla" / "shaders" / "glsl")
GAME = str(_v / "data" / "resource_packs" / "vanilla_netease" / "shaders" / "glsl")
OUT  = os.path.join(HERE, "netease_render.png")
ctx = moderngl.create_standalone_context(require=330)

PRE  = re.compile(r'#\s*include\s+"(?:shaders/)?([^"]+)"')
PREC = re.compile(r'^\s*precision\s+(lowp|mediump|highp)\s+\w+\s*;\s*$', re.M)

def pp(path, defines):
    src = PRE.sub(lambda m: '#include "%s"' % m.group(1),
                  io.open(path, encoding="utf-8", errors="replace").read())
    p = pcpp.Preprocessor(); p.add_path(KB); p.add_path(GAME)
    for k, v in defines.items(): p.define("%s %s" % (k, v))
    p.parse(src, path)
    o = io.StringIO(); p.write(o)
    body = "\n".join(l for l in o.getvalue().splitlines() if not l.startswith("#line"))
    return PREC.sub("", body)

HEAD = """#version 330 core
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
out vec4 _fragColor;
#define gl_FragColor _fragColor
"""

# netease_color.vertex：最干净的一个，只做 WORLDVIEWPROJ * POSITION
vs_body = pp(GAME + "/netease_color.vertex", {"__VERSION__": "300"})
vs = HEAD + vs_body
fs = HEAD + "void main(){ _fragColor = vec4(1.0, 0.6, 0.15, 1.0); }"

prog = ctx.program(vertex_shader=vs, fragment_shader=fs)
print("编译成功，attribute:", [n for n in prog if prog[n].__class__.__name__ == "Attribute"])
print("uniform:", [n for n in prog])

# 用 PyGLM 生成投影矩阵，喂给 shader 的 WORLDVIEWPROJ
proj = glm.perspective(glm.radians(45.0), 1.0, 0.1, 100.0)
view = glm.lookAt(glm.vec3(2.5, 2.0, 2.5), glm.vec3(0.0), glm.vec3(0, 1, 0))
mvp = proj * view
if "WORLDVIEWPROJ" in prog:
    prog["WORLDVIEWPROJ"].write(mvp.to_bytes() if hasattr(mvp, "to_bytes") else bytes(np.array(mvp, dtype="f4").tobytes()))

# 一个立方体
V = np.array([
    -0.5,-0.5,-0.5,  0.5,-0.5,-0.5,  0.5,0.5,-0.5, -0.5,0.5,-0.5,
    -0.5,-0.5, 0.5,  0.5,-0.5, 0.5,  0.5,0.5, 0.5, -0.5,0.5, 0.5,
], dtype="f4")
IDX = np.array([
    0,2,1, 0,3,2,  4,5,6, 4,6,7,
    0,1,5, 0,5,4,  2,3,7, 2,7,6,
    1,2,6, 1,6,5,  3,0,4, 3,4,7,
], dtype="i4")
vbo = ctx.buffer(V.tobytes())
ibo = ctx.buffer(IDX.tobytes())
# 只要 POSITION，其它 attribute 给默认值
vao = ctx.vertex_array(prog, [(vbo, "3f", "POSITION")], ibo)

fbo = ctx.simple_framebuffer((512, 512))
fbo.use()
ctx.enable(moderngl.DEPTH_TEST)
ctx.clear(0.05, 0.05, 0.08, 1.0)
vao.render()
img = Image.frombytes("RGB", (512, 512), fbo.read(components=3)).transpose(Image.FLIP_TOP_BOTTOM)
img.save(OUT)
a = np.array(img)
print("出图 %s  %dx%d  非背景像素 %d  平均色 %s" % (OUT, img.width, img.height, int((a.sum(2) > 40).sum()), a.reshape(-1,3).mean(0).round(1)))
print("PyGLM 版本:", glm.__version__ if hasattr(glm, "__version__") else "?")
