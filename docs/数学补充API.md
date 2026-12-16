# 数学补充 API（Quaternion / Matrix）

> 来源与口径
>
> - 官方指南只公开了 `Vector3`、`Quaternion`、`Matrix` 的常用接口；本文 8 条方法在运行期都可调用，但官方指南与官方补全库 `.venv27` 没有说明。其中 `Matrix.SetListData`、`Matrix.QuaternionToMatrix`、`Matrix.DecomposeByQuaternion` 在官方补全库只有没有说明的占位定义，另外 5 条只出现在社区补全库 `.venv`。
> - 接口签名与定义位置来自 `docs/completion-diff/whitelisted-apis.md`，并经运行期反射和两个补全库核对；语义由 2026-12-16 的游戏内实测整理。除注明「官方」外，下文均为实测或运行期实现推断，不是官方文档原文。
> - 这些方法属于 `mod.common.utils.mcmath` 里的补充接口，不是另一套数学库；但它们和官方文档中名称相近的方法**并不总是同一套参数口径**，且多处缺少参数校验。下文逐条列出实测坑点。

## 与官方数学工具的关系

这 8 条和官方文档里的数学工具处在同一个模块中，但大多不是官方方法的等价替代，而是另一套口径的底层/辅助接口：

| 接口 | 官方同类接口 | 关系与建议 |
| --- | --- | --- |
| RotationTo | 无直接对应（官方有 `AngleAxis`，需要先算出轴角） | 补「两个方向之间」的构造，较省事，可用。 |
| LookDirection | 无直接对应 | 补朝向构造，但以 `Backward`（-Z）为朝向；按 +Z 为前向会反 180°，慎用。 |
| HasRotation | 无 | 实测只看 `w`，不能用来判断是否旋转；不建议用。 |
| wxyz | `ToTuple` | 只是把 `(x, y, z, w)` 换成 `[w, x, y, z]` 的 list；顺序相反，只在需要这个顺序时用。 |
| EulerAnglesZYX | `Euler` / `EulerAngles`（Z→X→Y） | 另一套 Z→Y→X 分解，结果与官方不同，不能互换。 |
| SetListData | `SetData` | 接收行优先扁平序列且不做校验，是更底层的 setter；一般优先用 `SetData`。 |
| QuaternionToMatrix | `FromEulerXYZ` / `ToQuaternion` | 补从四元数直接建 4×4 矩阵；参数是 `wxyz`，不是官方旋转元组的 `xyzw`。 |
| DecomposeByQuaternion | `Decompose` | 官方 `Decompose` 返回 `(位移, 旋转(x,y,z,w), 缩放)`；本方法接收已知旋转（`wxyz`），只返回 `(位移, 缩放)`，传错顺序不会报错，慎用。 |

## 调用约定

- 客户端和服务端的运行期模块上都存在这 8 个名字；客户端已逐条实测，服务端抽测了 `Quaternion.RotationTo` 与 `Matrix.QuaternionToMatrix`，其余方法未在服务端逐项复测。
- 官方指南使用 `from common.utils.mcmath import ...`；运行期 `mod.common.utils.mcmath` 导入路径也可用（实测）。下文的示例沿用官方指南的导入写法。
- 这些方法在补全库里都没有 docstring（运行期 `__doc__` 为 `None`），参数与行为以下文实测为准。

## 接口一览

| 接口 | | 描述 |
| --- | --- | --- |
| RotationTo | 通用 | 创建把起始方向转到目标方向的四元数 |
| LookDirection | 通用 | 按朝向和上方向创建四元数（对齐 -Z 轴） |
| HasRotation | 通用 | 返回由 `w` 分量和 1 的差值决定的布尔值 |
| wxyz | 通用 | 以 `[w, x, y, z]` 顺序返回分量列表 |
| EulerAnglesZYX | 通用 | 按 Z→Y→X 顺序分解欧拉角 |
| SetListData | 通用 | 用行优先扁平序列设置矩阵数据 |
| QuaternionToMatrix | 通用 | 从四元数分量（wxyz）创建 4×4 旋转矩阵 |
| DecomposeByQuaternion | 通用 | 已知旋转四元数时分解矩阵的位移和缩放 |

## RotationTo

通用

method in mod.common.utils.mcmath.Quaternion

- 描述

  创建一个把方向 `start` 旋转到方向 `end` 的四元数。实测 `q * start` 与 `end` 同方向，并保留 `start` 的长度。

- 参数

| 参数名 | 数据类型 | 说明 |
| --- | --- | --- |
| start | Vector3 | 起始方向，默认 `Vector3.Up()`。按方向处理，长度会被忽略（实测 `(0, 2, 0)` 与 `Vector3.Up()` 结果一致）。 |
| end | Vector3 | 目标方向，默认 `Vector3.Up()`。也按方向处理。 |

- 返回值

| 数据类型 | 说明 |
| --- | --- |
| Quaternion | 把 `start` 转到 `end` 方向的单位四元数 |

- 备注

  - 默认参数以及 `start == end` 时返回恒等四元数 `(0, 0, 0, 1)`。
  - 实测 `Up → Forward` 得 `(0.7071067811865475, 0.0, 0.0, 0.7071067811865476)`；`Forward → Right` 得 `(0.0, 0.707107, 0.0, 0.707107)`；`Right → Up` 得 `(0.0, 0.0, 0.707107, 0.707107)`。
  - 正好相反的方向也能处理，但 `w` 为浮点误差量级：`Up → Down` 得 `(0, 0, 1, -1e-7)`，`Forward → Backward` 得 `(0, -1, 0, -1e-7)`，长度约为 1。
  - 零向量等退化输入未实测。

- 示例

```python
from common.utils.mcmath import Quaternion, Vector3

q = Quaternion.RotationTo(Vector3.Up(), Vector3.Forward())
print(q.ToTuple())          # (0.707107..., 0.0, 0.0, 0.707107...)
print(q * Vector3.Up())     # 方向与 Vector3.Forward() 相同
```

## LookDirection

通用

method in mod.common.utils.mcmath.Quaternion

- 描述

  创建一个朝向 `direction`、上方向对齐 `up` 的四元数。实测对齐的是 **Backward 轴（-Z）**：`q * Vector3.Backward()` 与 `direction` 同方向，`q * Vector3.Up()` 与 `up` 同方向。它并不是按 `Forward`（+Z）对齐的，按 +Z 为前向使用会反 180°。

- 参数

| 参数名 | 数据类型 | 说明 |
| --- | --- | --- |
| direction | Vector3 | 目标朝向，默认 `Vector3.Backward()`。按方向处理，长度会被忽略。 |
| up | Vector3 | 目标的「上」方向，默认 `Vector3.Up()`。 |

- 返回值

| 数据类型 | 说明 |
| --- | --- |
| Quaternion | 使 `Backward` 对齐 `direction`、`Up` 对齐 `up` 的四元数 |

- 备注

  - 默认参数 `LookDirection()` 返回恒等四元数 `(0, 0, 0, 1)`。
  - 实测 `LookDirection(Forward, Up)` 得约 `(0, 1, 0, 0)`（绕 Y 轴 180°），此时 `q * Backward()` 为 `(0, 0, 1)`、`q * Forward()` 为 `(0, 0, -1)`。
  - 实测 `LookDirection(Right, Up)` 得 `(0, -0.707107, 0, 0.707107)`；`LookDirection(Up, Forward)` 得 `(0.707107, 0, 0, 0.707107)`，后者满足 `q * Backward() == Up`、`q * Up() == Forward`。
  - 实测 `direction = (0, 0, 2)` 与 `direction = Vector3.Forward()` 结果相同。
  - 不要把它当「Forward 对齐」的朝向接口；需要 Forward 对齐时，应使用能表达该约定的其它构造方式或再补一个 180° 旋转。

- 示例

```python
from common.utils.mcmath import Quaternion, Vector3

q = Quaternion.LookDirection(Vector3.Forward(), Vector3.Up())
print(q.ToTuple())                    # 约 (0.0, 1.0, 0.0, 0.0)
print(q * Vector3.Backward())         # (0.0, 0.0, 1.0)，与 direction 同向
print(q * Vector3.Forward())          # (0.0, 0.0, -1.0)
```

## HasRotation

通用

method in mod.common.utils.mcmath.Quaternion

- 描述

  返回一个只由 `w` 分量决定的布尔值。按实测，判据为 `abs(w - 1) > 0.001`，`x/y/z` 分量完全不参与；它不是「四元数是否包含旋转」的可靠判断。

- 参数

  无

- 返回值

| 数据类型 | 说明 |
| --- | --- |
| bool | `abs(w - 1) > 0.001` 时为 True，否则为 False（阈值由浮点边界样本推断） |

- 备注

  - `Quaternion(0, 0, 0, 1)`（恒等）、`Quaternion(0, 0, 0, 0.9995)` 返回 False；`Quaternion(0, 0, 0, -1)`（与恒等旋转等价）、`Quaternion(0, 0, 0, 0)`、`Quaternion(0, 0, 0, 0.999)` 返回 True。
  - `x/y/z` 全部被忽略：`(0.5, 0, 0, 1)`、`(0.999, 0, 0, 1)`、`(0, 0.999, 0, 1)`、`(0.999, 0.999, 0.999, 1)` 均返回 False。
  - 绕单轴旋转 5° 返回 False，10° 返回 True；但 `w = 0.999` 这样对应很小旋转的值也会返回 True。它既不等于「长度是否为单位长度」，也不等于「旋转角是否非零」。
  - 不建议用它判断旋转是否存在；需要判断单位四元数或旋转角时，按 `x/y/z` 分量或四元数夹角另算。

- 示例

```python
from common.utils.mcmath import Quaternion

print(Quaternion(0, 0, 0, 1).HasRotation())    # False
print(Quaternion(0, 0, 0, -1).HasRotation())   # True
print(Quaternion(0.5, 0, 0, 1).HasRotation())  # False：x 分量不参与
```

## wxyz

通用

method in mod.common.utils.mcmath.Quaternion

- 描述

  以 list 返回四元数的 `(w, x, y, z)` 分量。

- 参数

  无

- 返回值

| 数据类型 | 说明 |
| --- | --- |
| List[float] | 顺序为 `[w, x, y, z]` 的列表，不是 tuple |

- 备注

  - 与官方 `ToTuple()` 返回的 `(x, y, z, w)` 顺序相反（实测 `Quaternion(1, 2, 3, 4).wxyz()` 为 `[4, 1, 2, 3]`，而 `ToTuple()` 为 `(1, 2, 3, 4)`）。
  - 返回值可以直接作为 `Matrix.QuaternionToMatrix`、`Matrix.DecomposeByQuaternion` 的参数（实测）。

- 示例

```python
from common.utils.mcmath import Quaternion

q = Quaternion(1, 2, 3, 4)
print(q.wxyz())     # [4, 1, 2, 3]
print(q.ToTuple())  # (1, 2, 3, 4)
```

## EulerAnglesZYX

通用

method in mod.common.utils.mcmath.Quaternion

- 描述

  把四元数分解成三个角度并以 `Vector3(x, y, z)` 返回。实测按 Z→Y→X（先绕 Z、再绕 Y、最后绕 X）组合，重建式为 `AngleAxis(x, X) * AngleAxis(y, Y) * AngleAxis(z, Z)`，与原因旋转等价。

- 参数

  无

- 返回值

| 数据类型 | 说明 |
| --- | --- |
| Vector3 | `x`、`y`、`z` 三个欧拉角，单位为度 |

- 备注

  - 官方 `Euler` / `EulerAngles` 的顺序是先 Z、再 X、最后 Y（官方文档原文）。两者不是同一套：`Quaternion.Euler(10, 20, 30)` 的 `EulerAngles()` 约为 `(10, 20, 30)`，而 `EulerAnglesZYX()` 返回 `(10.6275835, 19.6834984, 26.3835564)`。
  - 纯 X、Y、Z 单轴旋转时，结果与 `EulerAngles()` 基本一致。
  - 180° 等位置有 ±180 分支和数值抖动：`Quaternion.AngleAxis(180, Vector3.Right())` 的 `EulerAngles()` 为 `(-1e-5, 180, 180)`，而 `EulerAnglesZYX()` 为 `(-179.999985, 0, 0)`。万向锁附近不要依赖其稳定性。

- 示例

```python
from common.utils.mcmath import Quaternion, Vector3

q = Quaternion.Euler(10, 20, 30)
e = q.EulerAnglesZYX()
again = (
    Quaternion.AngleAxis(e.x, Vector3.Right())
    * Quaternion.AngleAxis(e.y, Vector3.Up())
    * Quaternion.AngleAxis(e.z, Vector3.Forward())
)
print(e.ToTuple())       # (10.6275835, 19.6834984, 26.3835564)
print(again.ToTuple())   # 与 q 是同一旋转（可能差浮点误差）
```

## SetListData

通用

method in mod.common.utils.mcmath.Matrix

- 描述

  用行优先的扁平序列替换矩阵的内部数据，原地修改，不改变矩阵的行数和列数。

- 参数

| 参数名 | 数据类型 | 说明 |
| --- | --- | --- |
| data | List[float] / Tuple[float, ...] | 行优先排列的元素序列，长度应等于 `row * col`。实测不复制数据，也不校验长度、类型或维度。 |

- 返回值

  无

- 备注

  - 数据会直接保存在矩阵内部并共享引用：修改传入的列表会同步改变矩阵，反向给矩阵赋值（如 `m[0, 1] = 77`）也会改回原列表（实测）。
  - 长度不对时调用本身不报错：2×2 矩阵传入 8 个元素，内部仍保存 8 个，但读取时只用前 4 个；只传 2 个或传二维嵌套 `[[10, 20], [30, 40]]`，在读取或 `str` 时会 `IndexError`；字符串 `'1234'` 会被直接接收；`None` 或 `[]` 不报错，读取时按 0 处理。
  - 与官方 `SetData` 的差别：`SetData` 接收二维列表并检查数据源行列；`SetListData` 是更底层的无校验 setter。普通二维数据用 `SetData`。

- 示例

```python
from common.utils.mcmath import Matrix

m = Matrix.Create([[0, 0, 0], [0, 0, 0]])
m.SetListData([10, 20, 30, 40, 50, 60])
print(m)  # [ 10,20,30; 40,50,60 ]
```

## QuaternionToMatrix

通用

method in mod.common.utils.mcmath.Matrix

- 描述

  从四元数分量创建 4×4 旋转矩阵。实测参数顺序是 **`(w, x, y, z)`**，不是官方旋转元组的 `(x, y, z, w)`。

- 参数

| 参数名 | 数据类型 | 说明 |
| --- | --- | --- |
| wxyz | Tuple[float, float, float, float] / List[float] | 顺序为 `(w, x, y, z)` 的四元数分量。只接受序列；传入 `Quaternion` 对象会报 `TypeError`，需要先调用 `q.wxyz()`。 |

- 返回值

| 数据类型 | 说明 |
| --- | --- |
| Matrix | 4×4 的旋转矩阵；左上 3×3 为旋转，第 4 行和第 4 列与单位矩阵一致（实测） |

- 备注

  - 补全库在此方法上方的注释写的是 `(x, y, z, w)`（`Create Matix with Quaternion Tuple (x,y,z,w)`），与运行期实测相反。按 `ToTuple()` 的顺序传参会静默得到错误旋转。
  - 实测 `[1, 0, 0, 0]` 返回 4×4 单位矩阵；`[0, 0, 0, 1]` 返回绕 Z 轴 180° 的矩阵。
  - 实测绕 X 轴 90° 的四元数 `q.wxyz() = [0.707107, 0.707107, 0, 0]` 得到的左上 3×3 为 `[[1, 0, 0], [0, 0, -1], [0, 1, 0]]`，与 `Matrix.FromEulerXYZ((90, 0, 0))` 的旋转部分一致；绕 Y、Z 轴 90° 也一致。
  - 传 3 元组、`None` 或字符串会分别报 `IndexError`、`AttributeError`、`TypeError`；传 `Quaternion` 对象报 `'Quaternion' object does not support indexing`。

- 示例

```python
from common.utils.mcmath import Quaternion, Vector3, Matrix

q = Quaternion.AngleAxis(90, Vector3.Right())
m = Matrix.QuaternionToMatrix(q.wxyz())
print(m.row, m.col)  # 4 4
print(m)             # 左上 3×3 为绕 X 轴 90° 的旋转矩阵
```

## DecomposeByQuaternion

通用

method in mod.common.utils.mcmath.Matrix

- 描述

  用于形如 `T * R * S` 的矩阵：在调用方已经知道旋转四元数 `R` 的情况下，返回其中的位移和缩放，不返回旋转。

- 参数

| 参数名 | 数据类型 | 说明 |
| --- | --- | --- |
| wxyz | Tuple[float, float, float, float] / List[float] | 旋转四元数，顺序为 **`(w, x, y, z)`**（运行期形参名也是 `wxyz`）。 |

- 返回值

| 数据类型 | 说明 |
| --- | --- |
| tuple | `((tx, ty, tz), (sx, sy, sz))`，位移和缩放各为三个 float 的元组 |

- 备注

  - 与官方 `Decompose` 不同：`Decompose` 从矩阵自行求旋转，返回 `(位移, 四元数(x,y,z,w), 缩放)`；本方法要求调用方传入旋转，只返回 `(位移, 缩放)`。
  - 实测参数顺序是 `(w, x, y, z)`，而补全库注释建议传 `R.ToQuaternion().ToTuple()`，该 `ToTuple()` 的返回值是 `(x, y, z, w)`，与运行期相反。传错顺序不报错，但缩放会算错。
  - 实测 `T(5, 6, 7) * Rx(90) * S(2, 3, 4)`：传 `q90x.wxyz()` 得 `((5.0, 6.0, 7.0), (2.0, 2.9999998, 3.9999998))`；传 `q90x.ToTuple()` 得 `((5.0, 6.0, 7.0), (0.486486, 1.297297, -1.297297))`。
  - 位移取矩阵最后一列（`T[0,3]`、`T[1,3]`、`T[2,3]`）；把平移放在最后一行的矩阵实测分解出的位移为 0。
  - 传 `None`、`Quaternion` 对象或 3 元组都不会报错，只会返回错误的缩放；不要依赖它做参数校验。

- 示例

```python
from common.utils.mcmath import Quaternion, Vector3, Matrix

T = Matrix.Create([[1, 0, 0, 5], [0, 1, 0, 6], [0, 0, 1, 7], [0, 0, 0, 1]])
q = Quaternion.AngleAxis(90, Vector3.Right())
R = Matrix.QuaternionToMatrix(q.wxyz())
S = Matrix.Create([[2, 0, 0, 0], [0, 3, 0, 0], [0, 0, 4, 0], [0, 0, 0, 1]])

trans, scale = (T * R * S).DecomposeByQuaternion(q.wxyz())
print(trans)  # (5.0, 6.0, 7.0)
print(scale)  # 约 (2.0, 3.0, 4.0)
```

## 已知边界

- 本文只覆盖 `docs/completion-diff/whitelisted-apis.md` 中「通用」的 8 条数学补充接口；客户端 6 条原生界面扩展接口见 [原生界面扩展API](原生界面扩展API.md)，`CustomGoal.OnArgsChanged` 不在此文。
- 实测环境为游戏内 Python 运行时；客户端已逐条验证，服务端只确认了 8 个名字都存在并抽测了部分调用。
- 以下没有系统测试：`RotationTo` / `LookDirection` 的零向量等退化输入，`EulerAnglesZYX` 在万向锁附近的全部分支，`SetListData` 的所有行列组合，以及 `DecomposeByQuaternion` 对非 `T*R*S` 矩阵的行为。
- 行为以运行期实测为准，没有官方文档背书；游戏版本升级后建议重新验证。
