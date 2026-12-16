# pxkit

用 Pillow 写的极简像素画工具。给 Agent 用，不是为了替代画图软件。

## 为什么要有它

mcdk 的贴图工具是「一条命令改一个像素」。同一张画，每次都得把那一长串命令重敲一遍，
改错了也回不去，所以既不能当源码存，也不能复现。

pxkit 把一块像素画压成两样东西：**调色板 + 字符网格**。这段网格就是源码。

```
"....dddddd....",
"..ddlllllldd..",
".dllwwwwwwlld.",
```

存下来、diff、重跑，出来的一定是同一张图。`digest()` 给 PNG 字节算 sha1，可以直接拿它当断言。

## 装

不用装。把 `pxkit.py` 丢进工程，`import pxkit` 就行。只依赖 Pillow（≥9）。

## 最小例子

```python
from pxkit import Canvas

SPRITE = [
    "..kkkk..",
    ".kwwwwk.",
    "kwkwwkwk",
]
Canvas.from_grid(SPRITE, {"k": "#1a1a1a", "w": "#f2f2f2"}) \
      .outline("#000") \
      .scale(8) \
      .save("sprite.png")
```

`from_grid` 只认两样：字符网格和调色板。`.` 和空格恒为透明。调色板里漏定义的字符会当场报错，不会悄悄画空一片。

## 画布怎么用

所有绘制方法都**原地修改并返回 self**，所以能一路链下去。

| 想干什么 | 方法 |
|---|---|
| 从字符网格造 | `from_grid(rows, palette, scale=1)` |
| 从 dict 还原 / 导出 | `from_spec(spec)` / `to_spec()` |
| 读一张现成的图 | `open(path)` |
| 点 / 取色 | `px(x, y, c)` / `get(x, y)` |
| 叠一块网格 | `paint(rows, palette, x=0, y=0)` |
| 线 / 框 / 矩形 | `line` `frame` `rect(fill=False)` |
| 圆 | `circle(cx, cy, r, c)` / `ellipse(cx, cy, rx, ry, c)` |
| 油漆桶 | `flood(x, y, c)` |
| 换色 | `replace(old, new)` |
| 描边 | `outline(c, diagonal=False)` |
| 体积感 | `bevel(light, dark, amount)` / `shade(factor)` |
| 调色板吸附 | `quantize(palette)` |
| 有序抖动 | `dither(palette, matrix=4)` |
| 左右镜像 | `mirror_x("left")` / `sym(x, y, c)` |
| 翻转 / 旋转 | `flip_x` `flip_y` `rotate(quarter_turns)` |
| 放大 | `scale(n)`（最近邻，不插值） |
| 裁 / 补 | `crop(x0, y0, x1, y1)` / `pad(l, t, r, b, c)` |
| 存 / 算指纹 | `save(path)` / `digest()` |
| 体检 | `audit()` |
| 拼联络表 | `sheet([...], cols=4, gap=2, bg=None)` |

坐标含两端：`rect(0, 0, 15, 15)` 就是整张 16×16。

## 颜色怎么写都行

`#rgb` `#rgba` `#rrggbb` `#rrggbbaa` `0xRRGGBB` `(r,g,b)` `(r,g,b,a)`，
PIL 认得的颜色名（`steelblue`），以及 `None` / `"."` 表示透明。
`hexof()` 反向转回去，全不透明时省掉 alpha。

## 复现性靠什么保证

三条：

1. **没有未播种的随机。** 要噪点就自己写线性同余，种子写死（见 `demo_pxkit.py`）。
2. **抖动走 Bayer 矩阵**，不用噪声。`dither(palette, 4)` 每次结果一样。
3. **量化走固定调色板最近色**，欧氏距离，没有抖动步长漂移。

## 存成 spec

```python
spec = canvas.to_spec()      # {"size": [16,16], "palette": {".": None, "a": "#1a1a1a"}, "grid": [...]}
canvas2 = Canvas.from_spec(spec)
assert canvas2.digest() == canvas.digest()
```

往返是**无损**的：`from_spec(to_spec(c))` 逐像素相同。适合把画当配置文件存进工程。

## 体检

`audit()` 按网易贴图的常见要求查三样：尺寸是不是 2 的幂、颜色数是否超上限、有没有半透明像素（贴图一般只接受 alpha 0 或 255）。

```python
{'ok': False, 'size': (14, 13), 'unique': 4, 'issues': ['尺寸 14x13 不是 2 的幂']}
```

## 自测

```
python test_pxkit.py     # 全部 PASS 才说明没坏
python demo_pxkit.py     # 出 demo/ 下的样图与 spec
```

## 和 mcdk 贴图工具的分工

mcdk 的 `minecraft_pixelart` 适合**改**一个已经存在的贴图：挪几个像素、换个颜色、做次量化。它的输入是一张图和一串命令，用完就散了。

pxkit 适合**从零造**：整张画以字符网格的形式存在源码里，改哪一格直接改字符，diff 看得见，重跑得到同一张图。造完再用 mcdk 或 pngquant 做后续处理。
