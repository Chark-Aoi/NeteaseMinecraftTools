# -*- coding: utf-8 -*-
"""离线验证：一条线段 = 一个 float（24 位 = 两端各 12 位，16^3 格每轴 4 位）"""
import moderngl, numpy as np, struct

ctx = moderngl.create_standalone_context(require=330)
prog = ctx.program(
    vertex_shader="#version 330\nin vec2 pos; out vec2 vpos;\nvoid main(){ vpos=pos; gl_Position=vec4(pos,0.0,1.0); }",
    fragment_shader="""
#version 330
in vec2 vpos; out vec4 fcol;
uniform float SEG;
void main(){
    uint v = uint(SEG);
    uint a = (v >> 12u) & 0xFFFu;      // 端点 A：12 位 = 3 轴 x 4 位
    uint b =  v        & 0xFFFu;       // 端点 B
    float xa = float((a >> 8u) & 0xFu) / 15.0;
    float xb = float((b >> 8u) & 0xFu) / 15.0;
    float t  = vpos.x * 0.5 + 0.5;
    float ra = step(abs(t - xa), 0.012);
    float rb = step(abs(t - xb), 0.012);
    fcol = vec4(ra, rb, 0.0, 1.0);
}
""",
)
# 关键：必须给索引，否则只有 4 个顶点 = 1 个三角形，右半屏才被画到
verts = np.array([-1,-1, 1,-1, 1,1, -1,1], dtype="f4")
vbo = ctx.buffer(verts.tobytes())
idx = ctx.buffer(np.array([0,1,2, 0,2,3], dtype="i4").tobytes())
vao = ctx.vertex_array(prog, [(vbo, "2f", "pos")], idx)
fbo = ctx.simple_framebuffer((1024, 8)); fbo.use()

print("=== 一条线段 = 一个 float ===")
allok = True
for seg in [(3,0,0,12,0,0), (0,0,0,15,0,0), (5,7,9,1,2,3), (15,15,15,0,0,0), (1,2,3,14,13,12), (8,8,8,8,8,8)]:
    ax,ay,az,bx,by,bz = seg
    a = (ax<<8)|(ay<<4)|az; b = (bx<<8)|(by<<4)|bz
    bits = (a<<12)|b
    prog["SEG"].value = float(bits)
    ctx.clear(0,0,0,1); vao.render()
    img = np.frombuffer(fbo.read(components=3), dtype="u1").reshape(8,1024,3)[::-1]
    def band(ch):
        xs = np.where(img[4,:,ch] > 100)[0]
        if not len(xs): return None
        return (xs.min()/1023.0*15, xs.max()/1023.0*15)
    ba, bb = band(0), band(1)
    ok = ba and bb and ba[0]-0.6 <= ax <= ba[1]+0.6 and bb[0]-0.6 <= bx <= bb[1]+0.6
    allok = allok and ok
    fa = "%.2f~%.2f" % ba if ba else "无"
    fb = "%.2f~%.2f" % bb if bb else "无"
    print("  %-24s bits=%07X  A=%s(期望%d)  B=%s(期望%d)  %s"
          % (str(seg), bits, fa, ax, fb, bx, "OK" if ok else "BAD"))

print()
print("结论：" + ("一条线段确实只占一个 float，两端各 12 位全对" if allok else "仍有失败"))
print()
print("=== float32 精确整数上限 ===")
for v in (16777215, 16777216, 16777217):
    f = struct.unpack("f", struct.pack("f", float(v)))[0]
    print("  %d -> float32 -> %d  %s" % (v, int(f), "OK" if int(f) == v else "LOSS"))
