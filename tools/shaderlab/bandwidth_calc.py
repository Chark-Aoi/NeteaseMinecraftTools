"""静态数纹理采样，算出每帧要读多少字节、占手机带宽的几成。

不跑 GPU，只读源码。数每个片元里调了几次纹理采样（texture / textureLod /
texelFetch ...），乘上分辨率、overdraw、滤波方式、texel 大小，得出带宽。

它是静态计数：循环里的采样只算一次，分支只算长得像的那些。
拿它当上限估计用，别当实测。
"""
import argparse
import glob
import os
import re
import sys

# 每采样读几个 texel
TEXELS = {"nearest": 1.0, "bilinear": 4.0, "trilinear": 8.0}

# 采样指令。texelFetch 只读一个 texel，单独算。
SAMPLE_OPS = [
    ("texelFetch", re.compile(r"\btexelFetch\s*\("), 1.0),
    ("textureGrad", re.compile(r"\btextureGrad\s*\("), None),
    ("textureLod", re.compile(r"\btextureLod\s*\("), 4.0),
    ("textureProj", re.compile(r"\btextureProj\s*\("), None),
    ("texture", re.compile(r"\btexture\s*\("), None),
    ("texture2D", re.compile(r"\btexture2D(?:Lod)?\s*\("), None),
    ("textureCube", re.compile(r"\btextureCube(?:Lod)?\s*\("), None),
]

# 拿去注释再数，免得被注释里的示例干扰
LINE_COMMENT = re.compile(r"//[^\n]*")
BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.S)


def count_samples(src):
    """返回 (总采样次数, {指令名: 次数})。"""
    body = BLOCK_COMMENT.sub(" ", LINE_COMMENT.sub(" ", src))
    hits = {}
    for name, pat, _ in SAMPLE_OPS:
        n = len(pat.findall(body))
        if n:
            hits[name] = n
    # 长名字优先匹配过的不重复算：textureLod 会同时被 texture( 的正则命中吗？
    # 正则带了 \btexture\s*\(，textureLod( 中间没有左括号，不会误命中。
    return sum(hits.values()), hits


def analyze(path, filt, texel_bytes, cache, overdraw, pixels, fps, bw):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            src = f.read()
    except OSError as e:
        return {"error": str(e)[:60]}
    n, hits = count_samples(src)
    if n == 0:
        return {"samples": 0, "hits": {}, "bytes_px": 0.0, "gbps": 0.0,
                "pct": 0.0, "note": "no texture"}
    texels = TEXELS[filt]
    # 每个片元平均读的字节（已扣 cache 命中）
    bytes_px = n * texels * texel_bytes * (1.0 - cache)
    # 每帧：像素 × overdraw × 每片元字节 + tile 写回（颜色 RGBA8 + 深度 4B）
    frame = pixels * overdraw * bytes_px + pixels * 8.0
    gbps = frame * fps / 1e9
    return {"samples": n, "hits": hits, "bytes_px": bytes_px,
            "gbps": gbps, "pct": gbps / bw * 100.0}


def main():
    ap = argparse.ArgumentParser(description="估纹理采样带宽")
    ap.add_argument("shader", nargs="*")
    ap.add_argument("--dir", help="整个目录")
    ap.add_argument("--size", default="1920x1080", help="渲染分辨率")
    ap.add_argument("--overdraw", type=float, default=2.0, help="平均 overdraw，默认 2")
    ap.add_argument("--fps", type=float, default=60.0)
    ap.add_argument("--filter", default="bilinear",
                    choices=tuple(TEXELS), help="默认 bilinear")
    ap.add_argument("--texel", type=int, default=4,
                    help="每 texel 字节数，RGBA8=4 RGBA16F=8，默认 4")
    ap.add_argument("--cache", type=float, default=0.5,
                    help="纹理 cache 命中率，默认 0.5（相邻像素读同一块）")
    ap.add_argument("--bw", type=float, default=51.2,
                    help="可用带宽 GB/s。旗舰 LPDDR5 51.2 / 中端 LPDDR4x 34.1 / 低端 14.9")
    ap.add_argument("--top", type=int, default=0, help="只显示最贵的 N 个")
    a = ap.parse_args()

    files = list(a.shader)
    if a.dir:
        files += sorted(glob.glob(os.path.join(a.dir, "*.fragment"))
                        + glob.glob(os.path.join(a.dir, "*.frag"))
                        + glob.glob(os.path.join(a.dir, "*.vertex"))
                        + glob.glob(os.path.join(a.dir, "*.vert")))
    if not files:
        ap.error("给 shader 或 --dir")

    w, h = (int(x) for x in a.size.lower().split("x"))
    pixels = w * h
    print("分辨率 %dx%d = %.2f Mpx   overdraw %.1f   %g fps   %s   %d B/texel   cache %.0f%%"
          % (w, h, pixels / 1e6, a.overdraw, a.fps, a.filter, a.texel, a.cache * 100))
    print("带宽预算 %.1f GB/s" % a.bw)
    print()

    rows = []
    for f in files:
        d = analyze(f, a.filter, a.texel, a.cache, a.overdraw, pixels, a.fps, a.bw)
        rows.append((f, d))
    rows.sort(key=lambda r: r[1].get("gbps", -1), reverse=True)
    if a.top:
        rows = rows[:a.top]

    print("%-38s %4s %8s %8s %6s" % ("shader", "次", "B/px", "GB/s", "占带宽"))
    print("-" * 70)
    for f, d in rows:
        name = os.path.basename(f)[:38]
        if "error" in d:
            print("%-38s !! %s" % (name, d["error"]))
            continue
        pct = d["pct"]
        mark = ""
        if pct >= 100:
            mark = "  << 爆"
        elif pct >= 60:
            mark = "  < 吃紧"
        print("%-38s %4d %8.1f %8.2f %5.1f%%%s"
              % (name, d["samples"], d["bytes_px"], d["gbps"], pct, mark))
    print("-" * 70)

    live = [r for r in rows if "error" not in r[1] and r[1]["samples"]]
    if live:
        worst = live[0]
        avg = sum(r[1]["gbps"] for r in live) / len(live)
        print("最贵 %s：%.2f GB/s（%.1f%% 预算）"
              % (os.path.basename(worst[0]), worst[1]["gbps"], worst[1]["pct"]))
        print("平均 %.2f GB/s，%d 份里 %d 份过 100%% 预算"
              % (avg, len(live), sum(1 for r in live if r[1]["pct"] >= 100)))
    print()
    print("注意：静态计数。循环只算一次，分支只算写得出来的那个。")


if __name__ == "__main__":
    main()