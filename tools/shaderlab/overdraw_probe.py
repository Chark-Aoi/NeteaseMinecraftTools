"""摆几层全屏半透明，量 overdraw 每加一层要多少毫秒。

用 GPU 的时间查询和样本计数查询测，不是 CPU 计时。两种模式：
  纯色    —— 只有混合和写回，量纯填充率
  带纹理  —— 每层每片元再读 N 次纹理；跟纯色对照，斜率差就是这 N 次采样的开销

拿来干的事：把 bandwidth_calc.py 里 --overdraw 的猜测值换成真数，
顺便量出「一次纹理采样在这个分辨率下值多少毫秒」。
"""
import argparse

import moderngl
import numpy as np

VERT = """#version 330
in vec2 in_pos;
out vec2 v_uv;
void main() {
    v_uv = in_pos * 0.5 + 0.5;
    gl_Position = vec4(in_pos, 0.0, 1.0);
}
"""

FRAG_PLAIN = """#version 330
in vec2 v_uv;
out vec4 f_color;
void main() {
    f_color = vec4(0.35, 0.55, 0.75, 0.35);
}
"""

FRAG_TEX = """#version 330
uniform sampler2D tex;
in vec2 v_uv;
out vec4 f_color;
void main() {
    vec4 acc = vec4(0.0);
    for (int i = 0; i < %d; ++i) {
        acc += texture(tex, v_uv + vec2(float(i) * 0.0137, float(i) * 0.0071));
    }
    f_color = vec4(acc.rgb / float(%d), 0.35);
}
"""

TRIS = np.array([-1, -1, 3, -1, -1, 3], dtype="f4")


def make_tex(ctx, size=512):
    """彩色棋盘格加一点渐变，让 mip 选择和 cache 都有活干。"""
    y, x = np.mgrid[0:size, 0:size]
    c = (((x // 8) + (y // 8)) % 2).astype("f4")
    img = np.dstack([c, 1.0 - c, (x / size).astype("f4")]).astype("f4")
    tex = ctx.texture((size, size), 3, img.tobytes(), dtype="f4")
    tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
    tex.build_mipmaps()
    return tex


def bench(ctx, vao, layers, rounds):
    """跑 rounds 轮取最小，返回 (samples, 最小耗时 ms)。"""
    best = None
    n = 0
    for _ in range(rounds):
        ctx.clear(0.0, 0.0, 0.0, 1.0)
        with ctx.query(time=True) as tq, ctx.query(samples=True) as sq:
            for _ in range(layers):
                vao.render(moderngl.TRIANGLES, vertices=3)
        ctx.finish()
        n = sq.samples
        ms = tq.elapsed / 1e6
        best = ms if best is None else min(best, ms)
    return n, best


def run_series(ctx, vao, layers, rounds):
    rows = []
    for L in layers:
        n, ms = bench(ctx, vao, L, rounds)
        rows.append((L, n, ms))
    return rows


def slope(rows):
    """(最后一档 - 第一档) / 层数差。"""
    (l0, _, m0), (l1, _, m1) = rows[0], rows[-1]
    return (m1 - m0) / (l1 - l0) if l1 != l0 else 0.0


def show(rows, title, pixels):
    print("  %s" % title)
    print("  %6s %12s %10s %10s %12s" % ("层数", "samples", "ms", "ms/层", "Gpx/s"))
    for L, n, ms in rows:
        gpx = (pixels * L) / ms / 1e6 if ms else 0
        print("  %6d %12d %10.3f %10.4f %12.1f" % (L, n, ms, ms / L, gpx))
    print("  斜率 %.4f ms/层" % slope(rows))
    print()


def main():
    ap = argparse.ArgumentParser(description="量 overdraw 的边际成本")
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--layers", default="1,2,4,8,16", help="层数序列")
    ap.add_argument("--tex-samples", type=int, default=4,
                    help="带纹理组每片元采样几次，0 = 跳过这组")
    ap.add_argument("--rounds", type=int, default=5, help="每档跑几轮取最小")
    ap.add_argument("--tex-size", type=int, default=512,
                    help="贴图边长。512 能整个塞进 L2，量到的是缓存带宽；"
                         "要量显存就拉到 8192")
    a = ap.parse_args()

    w, h = (int(x) for x in a.size.lower().split("x"))
    pixels = w * h
    layers = [int(x) for x in a.layers.split(",") if x.strip()]

    ctx = moderngl.create_standalone_context(require=330)
    fbo = ctx.framebuffer(
        color_attachments=[ctx.renderbuffer((w, h), 4)],
        depth_attachment=ctx.depth_renderbuffer((w, h)),
    )
    fbo.use()
    ctx.disable(moderngl.DEPTH_TEST)
    ctx.enable(moderngl.BLEND)
    ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
    vbo = ctx.buffer(TRIS.tobytes())
    tex = make_tex(ctx, a.tex_size)

    print("分辨率 %dx%d = %.2f Mpx   每档 %d 轮取最小" % (w, h, pixels / 1e6, a.rounds))
    print()

    prog = ctx.program(vertex_shader=VERT, fragment_shader=FRAG_PLAIN)
    vao = ctx.vertex_array(prog, [(vbo, "2f", "in_pos")])
    plain = run_series(ctx, vao, layers, a.rounds)
    show(plain, "纯色（只有混合与写回）", pixels)
    base = slope(plain)

    if a.tex_samples:
        n_tex = a.tex_samples
        prog2 = ctx.program(vertex_shader=VERT,
                            fragment_shader=FRAG_TEX % (n_tex, n_tex))
        vao2 = ctx.vertex_array(prog2, [(vbo, "2f", "in_pos")])
        tex.use(0)
        prog2["tex"].value = 0
        texed = run_series(ctx, vao2, layers, a.rounds)
        show(texed, "带纹理 %d 次/片元" % n_tex, pixels)
        d = slope(texed) - base
        per = d / n_tex if n_tex else 0
        print("  每加一层多花 %.4f ms，其中纹理占 %.4f ms" % (slope(texed), d))
        print("  单次采样 %.5f ms/层 → 每层每片元 %d 次采样" % (per, n_tex))
        if d > 0:
            print("  采样率 %.1f Gsamples/s，等效 %.2f GB/s（4 B/texel）"
                  % (pixels * n_tex / d / 1e6, pixels * n_tex * 4 / d / 1e6))
        if a.tex_size <= 1024:
            print("  贴图 %d² 能整个放进 L2，量到的是缓存带宽。要量显存用 --tex-size 8192。"
                  % a.tex_size)
        print()

    print("桌面 GPU 没有 TBDR 的片上 tile 内存，所以绝对值和手机不可比。")
    print("手机的 overdraw 比这便宜，但每笔擦写过 tile 都要多走一次带宽。")
    print("看斜率，别背绝对值。")


if __name__ == "__main__":
    main()
