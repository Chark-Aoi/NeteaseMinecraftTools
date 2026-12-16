# shaderlab

不开游戏验 GLSL。三件事：能不能编、长什么样、要多少 GPU。

## shader_lab.py —— 编 + 渲染

```bash
python shader_lab.py contract WORLDVIEWPROJ   # 从引擎头文件抽 uniform/attribute
python shader_lab.py render entity.vertex entity.fragment -o out.png --version 300
python shader_lab.py render x.fragment --quad  # 全屏片元
```

`--mediump` 把运算按 10 位尾数截断，用来模拟移动 GPU 的 mediump。**模拟的是存储精度不是运算精度**，只代表最坏情况。

## solve_rotation.py —— 从深度图反解相机朝向

深度图抬成点云，每个像素的局部法向是确定的（只跟深度值有关，与朝向无关）。世界里的方块都是轴对齐的，所以正确旋转下所有法向都该落在 ±X/±Y/±Z 六个方向上。把「最接近哪根轴」当标签，Procrustes 闭式解求旋转，迭代几轮收敛。

```python
import solve_rotation as sr
yaw, pitch, info = sr.solve(depth, tan_h, aspect, yaw0, pitch0)
```

`yaw0/pitch0` 是脚本按 30Hz 给的粗朝向，**误差 45 度以内都能收敛**。不需要 `VIEWPROJ`（后处理 pass 里它恒 0）。

实测（Mali 无关，纯数值）：

| 条件 | yaw 误差 | pitch 误差 |
|---|---|---|
| 地形，粗朝向偏 22.5° | +0.043° | +0.111° |
| 深度量化到 12 位 | +0.047° | +0.135° |
| 深度量化到 10 位 | +0.005° | +0.102° |
| 深度量化到 8 位 | +0.455° | +0.703° |
| 160×90 分辨率 | +0.043° | +0.111° |
| 80×45 分辨率 | +0.058° | +0.037° |

**退化情况**：只有一片平地时 yaw 解不出（法向全朝上，绕 Y 轴自由），只能定 pitch；只有一面墙时同理。要有两个以上朝向的平面才够。

带兜底的版本：脚本每帧仍传 30Hz 的精确参数，与深度解比对，差超 `tol_deg` 就退回脚本值（相机刚被 `SetCameraRotation` 改过时可能滞后一帧，这时深度解不可信）。

```python
yaw, pitch, info = sr.refine(depth, tan_h, aspect, yaw_script, pitch_script, tol_deg=3.0)
info['source']   # 'depth' 或 'script'
```

`python demo_solve_rotation.py` 自带造深度图，不需要游戏也不用 numpy 以外的东西，跑一遍能看见四个粗朝向收敛到同一解、以及平地退化。

## solve_camera.py —— 一个已知点反解相机朝向

比深度图法更简单的一条路：只要一个**已知世界坐标**的点，加上它在屏幕上的 uv，就能反解 yaw/pitch。无 roll 时相机到世界只有一个 2 自由度旋转，一个方程就够。

```python
import solve_camera as sc
yaw, pitch = sc.solve([world_pos], [uv], eye, fov_deg, aspect)   # 返回度
uv = sc.project(world_pos, eye, yaw, pitch, tan_h, aspect)
```

**RGB 编码在这里的作用是传身份，不是传坐标。** 8 bit 每轴只能覆盖 256 格，精度不够；但坐标本来就是脚本已知的精确值，颜色只用来在屏幕上找到那个像素。24 bit 区分 1600 万方块绰绰有余。

实测（480×270 屏、FOV 60 竖直，1 度 = 4.08 像素）：

| uv 噪声 | yaw 误差 | pitch 误差 |
|---|---|---|
| 0 px | +0.008° | +0.008° |
| 0.5 px | -0.133° | -0.062° |
| 1.0 px | -0.273° | -0.133° |
| 2.0 px | -0.531° | -0.273° |

**多点几乎不改善**（一个点已唯一确定），所以别浪费传输带宽。

`python demo_solve_camera.py` 自带四个屏内点，不需要游戏。

## depth_render.py —— 造深度视图（纯 numpy 软件光栅器）

不开游戏、不碰 GPU，从任意相机位姿算一张深度图。给 `solve_rotation` 喂测试数据用。

```python
from depth_render import Camera, Scene, render_depth, to_depth_buffer

sc  = Scene().add_terrain(seed=7, size=14, height=6)   # 或 .add_corner() / .add_plane()
cam = Camera(eye=(7, 11, 7), yaw=135, pitch=40, aspect=160/90)
viewz, hit = render_depth(cam, sc, 160, 90)            # 线性 viewZ，天空 inf
dbuf = to_depth_buffer(viewz, cam.near, cam.far)       # 0..1 非线性，可直接喂 shader
```

命令行批量出图（拼成 contact sheet）：

```bash
python depth_render.py --scene terrain --eye 7,11,7 \
    --yaw 0,45,90,135,180,225 --pitch 25,40,55 --size 160x90 --out _depth
```

三种场景：`terrain`（随机方块地形，196 个盒子）、`corner`（地板 + 两面墙的直角房间）、`plane`（三张互相垂直的面片）。

支持 `Camera.look_at(eye, target)` 和 `Camera.orbit(target, radius, yaw, pitch)`。`--png16` 额外存 16 位深度缓冲原值，测量化精度用。

**24 个角度（8 个 yaw × 3 个 pitch）端到端验证**：全部粗朝向故意偏 22 度，反解最大误差 0.095 度。跑 `python demo_depth_render.py` 能看见。

## prep_shader.py + mali_cost.py —— GPU 成本

```bash
python prep_shader.py x.fragment -o /tmp/x.fragment   # 展开 include、补 #version
python mali_cost.py --dir <glsl目录> -c Mali-G78
```

`prep_shader` 复用 `shader_check` 的 `preprocess`/`header_dirs`，`mali_cost` 调 malioc 出 `A/LS/T/bound/regs/spill/16b` 表。

资源包 99 个：93 出数 / 6 失败（失败的是 shader 自身问题，与 glslang 报的一致）。

关键观察：顶点着色器几乎全 `bound=LS`（mat4 uniform 要 4 次 load）；16 位算术几乎全 0%，只有 PBR 系列 5~11% —— Mali 上 fp16 吞吐是 fp32 两倍，等于没走。

## vram_scan.py + vram_live.ps1 —— 显存

```bash
python vram_scan.py <glsl目录> --res 3840x2160 --format rgba8
pwsh -File vram_live.ps1 -TargetPid <pid>
```

`vram_scan` 数采样器声明、采样调用、颜色输出，按全屏 RT 估上界；`vram_live` 读 Windows GPU 性能计数器出实际专用/共享显存。

**注意**：`vram_scan` 算的是上界，不是实测。material 里没有 renderTargets 声明，RT 尺寸格式由引擎决定，静态算不出真实分配。

## 它验不了什么

- **mediump 精度**。桌面 GL 上 mediump 是空操作，永远按 highp 跑。`--mediump` 是模拟存储精度，不是真跑。
- **不是网易引擎**。宏展开后的语义、attribute 布局、uniform 绑定顺序都可能不一样。编过只说明语法和算术对。
- **真机帧时间**。malioc 给的是指令周期估算，不是实测。

三段定位：glslangValidator 查语法 · moderngl 验算术和颜色 · 真机验精度和平台差异。

## shader_check.py —— 语法检查

`shader_check.py` 就在本目录，直接运行：

```bash
python shader_check.py x.fragment
python shader_check.py --dir <glsl目录> --version 300es
```

完整参数见文件头注释；它用 `pcpp` 预处理、`glslangValidator` 检查（见下一节）。`prep_shader.py`、`vram_scan.py` 只导入它做预处理。

## 非 Python 依赖

`requirements.txt` 里是 Python 包；下面两个二进制不在其中，`pip install` 装不到，需要单独安装。

### glslangValidator（Vulkan SDK）

`shader_check.py` 需要 `glslangValidator`，它随 [Vulkan SDK](https://vulkan.lunarg.com/sdk/home)（LunarG）安装。Windows 典型位置：

`C:\VulkanSDK\<版本>\Bin\glslangValidator.exe`

查找顺序：`GLSLANG_VALIDATOR`（exe 路径）→ `PATH` → `VULKAN_SDK`（SDK 根目录）→ 各磁盘 `VulkanSDK\<版本>\Bin\`、`Program Files\VulkanSDK\<版本>\Bin\`。装在别处时设置 `GLSLANG_VALIDATOR` 最直接。缺少时 `shader_check.py` 会提示找不到 `glslangValidator`。

### malioc（Arm Performance Studio）

只有 `mali_cost.py` 需要 `malioc`，用于 Mali GPU 离线 shader 编译和周期估算。它随 Arm Performance Studio（Windows）安装，典型位置：

`C:\Program Files\Arm\Arm Performance Studio <版本>\mali_offline_compiler\malioc.exe`

查找顺序：`MALIOC`（exe 路径）→ `PATH` → `Program Files\Arm\Arm Performance Studio*\mali_offline_compiler\malioc.exe`。默认核心 `Mali-G78`，可用 `-c` 改。

### shader_check.py

已随仓库放在本目录 `tools/shaderlab/shader_check.py`，默认无需额外拷贝；`SHADER_CHECK_DIR` 可覆盖其所在目录（仅在需要换成另一份时用）。

## 路径与环境变量

脚本默认从仓库位置和系统环境推导路径，不依赖本机绝对路径。需要覆盖时用环境变量：

| 变量 | 用途 | 默认 |
|---|---|---|
| `NETEASE_ENGINE` | 网易引擎根目录，可指到版本目录或 `data/shaders/glsl` | 仓库同级的 `MCStudioDownload/game/MinecraftPE_Netease`，或各磁盘同路径 |
| `NETEASE_VERSION` | 指定引擎版本目录名，如 `3.10.0.467018` | 取版本号最新的目录 |
| `SHADER_CHECK_DIR` | `shader_check.py` 所在目录 | 仓库内 `tools/shaderlab/`（已随仓库提供） |
| `MALIOC` | `malioc.exe` 路径 | `PATH`，再找 `Program Files` 下的 Arm Performance Studio |
| `GLSLANG_VALIDATOR` | `glslangValidator` 路径 | `PATH`，再找 `VULKAN_SDK` 与 VulkanSDK 安装目录 |
| `VULKAN_SDK` | Vulkan SDK 根目录 | 自动探测 |