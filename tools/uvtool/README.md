# uvtool

两个方向：把模型拍成视图（看长什么样），从视图还原回贴图（改图）。

## 一、正向：模型 → 六视图

```bash
python modelview.py cow.geo.json cow.png -o out/cow --scale 10 --sheet --dump out/cow.dump.json
```

自己写的 z-buffer 光栅化，遮挡是真算的。`--sheet` 拼总览，`--dump` 存转换数据。

## 二、逆向：视图 → 贴图

```bash
python redraw.py out/cow.dump.json out/cow_north.png out/cow_south.png \
       out/cow_east.png out/cow_west.png out/cow_up.png out/cow_down.png \
       -o out/cow_back.png --base cow.png --policy diff
```

`--base` 给底图，没被任何视图看到的 texel 保留原样。不给就是全透明。

### 为什么不重新算一遍坐标

正向渲染时每个像素采了哪个 texel，直接记进 dump（`views[].tex`）。
逆向查这张表就行，误差为零。早期版本用「像素 → 3D → UV」反推，
面边缘的半个像素会落到邻居格子里，牛身上有 184 个 texel 对不上。

### 冲突：多面共用一块 UV

牛的四条腿指向同一块贴图，这是模型省 UV 的常规做法。你在南视图里把一条腿涂蓝，
涂的其实是四条腿共用的那块。真正的冲突是「同一 texel 收到不同颜色」，四种策略：

| 策略 | 留谁 | 什么时候用 |
|---|---|---|
| `diff`（默认） | 与底图差最远的 | 你只改了其中一处，改动自动胜出，没动的落选 |
| `vote` | 众数 | 好几张图都画过同一处，投掉少数噪声 |
| `first` | 先到的 | 按传入顺序，先传的优先 |
| `last` | 后到的 | 后传的覆盖先传的 |

`diff` 之所以是默认：它的判据是「你动过没有」。没改的票与原图一致，
改了的那票差异大，自然赢。改多处也不冲突，各 texel 各判各的。

报告会告诉你有多少 texel 被多个面看到、多少颜色不一致：

```
冲突   策略 diff，被多个面看到的 texel 27 个，颜色不一致的 27 个
```

## 三、转换数据里有什么

```json
{
  "schema": "uvtool/reverse/1",
  "source":   {model, texture, identifier, 两个文件的 sha1},
  "texture":  {width, height},
  "projection": {px_per_unit, margin},
  "quads":    [每个面的 3D 四角、法线、UV 矩形、所属 cube 与面名],
  "texture_pixels": [贴图 texel → 用到它的 quad 列表],
  "views":    {每张图的尺寸、投影原点、像素→quad 的 RLE、像素→texel 的 RLE}
}
```

`texture_pixels` 记的是列表不是单值，因为共用是常态，不挑。
`views[].tex` 是逆向的关键，没有它就得重新算坐标，会有误差。

## 四、三个坑

**`bind_pose_rotation` 要取反。** 原版牛的 body 写 `[90,0,0]`，直接套会把躯干
转到头上方、腿和身体之间空 4 格。取反后正好接上。而且它只作用于本骨骼自己的 cube，
不进继承链 —— 进了的话头会跟着转 90°，从上方看就看见一张脸。

**零厚度 cube 是合法平面。** 锅的把手写成 `size: [14,8,0]`，按体积过滤会全丢掉只剩空壳。
判定改成「不是三个轴全零就照常出」。

**`mirror` 骨骼要翻 UV。** 左右腿 cube 坐标不同但 UV 相同，不翻两条腿贴图朝向一样。

## 五、自测

```bash
python test_views.py     # 六视图方向对不对
python test_depth.py     # z-buffer 近者赢对不对
python test_redraw.py    # 逆向往返是否无损、改图能否落到贴图
```

`test_redraw.py` 四项：正向出图 → 原样还原应 0 差异 → 改一个像素应落到唯一 texel →
四种策略都跑得通。

## 六、已知简化

不做光照（采到的就是贴图原色）；不应用动画关键帧（出 bind pose）。
被其他面完全挡住的 texel 还原不出来，用 `--base` 保留原图内容。

## 七、路径与环境变量

示例和自测用到的原版牛模型/贴图默认从仓库相对位置读取，可用环境变量覆盖：

| 变量 | 用途 | 默认 |
|---|---|---|
| `COW_GEO` | `cow.geo.json` 路径 | `<仓库>/mcdk-assistant/knowledge/GameAssets/resource_packs/vanilla/models/entity/cow.geo.json` |
| `COW_TEX` | `cow.png` 路径 | 引擎版本目录下的 `data/resource_packs/vanilla/textures/entity/cow/cow.png`，版本由 `NETEASE_ENGINE` / `NETEASE_VERSION` 决定 |
| `UVTOOL_FONT` | 中文字体路径 | 系统字体目录（Windows Fonts、macOS/Linux 常见路径） |

引擎目录和版本变量的规则见仓库里的 `tools/shaderlab/README.md`。
