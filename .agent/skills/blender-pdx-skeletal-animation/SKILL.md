---
name: blender-pdx-skeletal-animation
description: Use Blender and io_pdx_mesh to rig existing Stellaris/Clausewitz mesh assets, add or preserve locators, and export simple skinned mesh plus animation files. Use when creating an idle or continuous-rotation .anim, converting OBJ or mesh models, attaching locators to bones, or diagnosing skeleton/locator/animation export problems.
---

# Blender PDX 骨骼绑定与简单动画

用于给现有舰船、建筑或特效模型增加骨骼、蒙皮和简单动画，并通过
`io_pdx_mesh` 导出引擎可用的 `.mesh` 与 `.anim`。

## 适用范围

- 已有 `.mesh` 需要增加 skeleton、skin 或 locator parenting；
- `.obj` 等外部模型需要转换成 PDX `.mesh` 并绑定；
- 制作 idle、缓慢自转、周期摆动等简单动画；
- 排查模型导出后骨骼、locator、材质或动画不对的问题。

不用于复杂角色动画、走路循环、布料/物理模拟或骨骼 IK 系统。

## 输入与输出

输入：

- 源 `.mesh`，或 `.obj` / `.fbx` 等外部模型；
- 目标 pdxmesh、entity、section entity 的上下文；
- 现有 locator 列表和坐标；
- 参考 `.anim`（尤其是引擎内已有的旋转或 idle 动画）。

输出：

- 带 skeleton/skin 的 `.mesh`；
- 可选的 `.anim`；
- 必要时提供工作用 `.blend`；
- 游戏内接入所需的 `.gfx`、`.asset`、entity state 修改说明。

## 前置检查

1. 启用 Blender 的 `io_pdx_mesh` addon。
2. 确认 Blender 版本和 `io_pdx_mesh` 版本兼容；Blender 4.x 使用对应的 4.x 插件包。
3. 确认 `bpy.ops.io_pdx_mesh.import_mesh`、`export_mesh`、`export_anim` 可用。
4. 确认目标游戏版本和现有资源的坐标系、节点名、材质类型。
5. 所有脚本和文档使用**相对工作区路径**；不要把本机绝对路径写进脚本、配置或说明。

## 工作流

### 1. 找到真实资源

先沿引用链检查，不要凭文件名猜测：

1. 在 `.gfx` 中找 `pdxmesh`；
2. 查看其 `file` 字段实际指向的 `.mesh`；
3. 查看 `.asset` 中的 animation 定义；
4. 查看 entity、`ship_size`、`ship_section_template` 的 `entity` 引用；
5. 读取源 `.mesh` 的节点、材质、locator 和 skeleton。

重点：

- pdxmesh 名称和实际 `.mesh` 文件名可以不同；
- `meshsettings.name` 必须和模型节点 data 名一致；
- 如果多个文件同名，先确认当前 pdxmesh 实际使用哪一个；
- 保留节点名、材质名、贴图名和 locator 名，除非确认所有引用都同步修改。

### 2. 导入模型

```python
bpy.ops.preferences.addon_enable(module="io_pdx_mesh")

bpy.ops.io_pdx_mesh.import_mesh(
    filepath=src_mesh,
    chk_mesh=True,
    chk_skel=True,
    chk_locs=True,
    chk_joinmats=True,
)
```

导入后检查：

- 对象名和 mesh data 名称；
- 材质、UV、法线、贴图；
- 所有 locator 是否存在；
- 源文件是否已带 skeleton；
- 模型原点、朝向和尺寸；
- 是否存在重复或命名冲突的节点。

外部 `.obj` 通常没有 locator 和 PDX 材质。导入后要手动补齐 locator，并检查：

- 单位、比例和朝向；
- 节点/data 名；
- UV、法线和材质槽；
- 贴图是否能被 PDX shader 正确引用；
- 是否需要在 Blender 中重新建立 PDX material 节点。

### 3. 设计骨架

刚体舰船建议最小骨架：

```text
ship_root
└─ ship_body
   └─ optional_mount
```

- `ship_root`：根骨，通常不直接控制网格；
- `ship_body`：主形变骨，网格顶点权重全给它；
- `optional_mount`：导弹、炮塔、挂点等需要独立动画的控制骨。

原则：

- 先建 root，再建子骨；
- 第一根骨头作为 root；
- 骨名不要和 locator 名冲突；
- 明确 rest 姿态、骨头轴向和 roll；
- 子骨需要同位置时关闭自动连接；
- 不要让骨架依赖未使用的孤立骨头；
- 需要多部件变形时，每根 deform bone 都应有明确权重。

### 4. 蒙皮

刚体模型：

```text
所有顶点 → 1.0 → ship_body 顶点组
```

然后添加：

```text
Armature Modifier
  object = rig
  use_vertex_groups = True
  use_bone_envelopes = False
```

多部件模型：

- 按几何范围或组件分配顶点组；
- 权重归一化；
- 每个顶点最多 4 个骨骼影响；
- 无漏权重顶点；
- 导出后统计每个顶点组实际覆盖的顶点数；
- 不要只依赖自动权重而不检查结果。

### 5. 处理 locator

locator 属于定义它的 entity 或 mesh，不会从 attach 的子 entity 自动继承到父 entity。

常用做法：

- 保留 locator 名称、世界位置和世界旋转；
- `root` locator 通常保持静态；
- 需要跟随动画的 locator 挂到 bone；
- 导弹挂点集中挂到 `missile_mount`；
- 炮座、目标点、尾焰点可挂到 `body`；
- 挂骨时保持世界矩阵，不要手动平移 locator；
- 导出时 `pa` 字段会记录父骨骼。

需要明确区分：

- `get_state_from_parent` 只继承状态，不继承 locator；
- `clone` 会复制整份 entity，不是动态 locator 继承；
- 父 entity 不会继承子 entity 的 locator；
- 部分效果查询会递归搜索子 entity，但不是所有系统都递归；
- `component_slot` 的 locator 实际在 `ship_section_template.entity` 上解析，不在 ship root 上；
- 如果 locator 用于武器槽，优先放到 section entity 或其 mesh 上。

### 6. 制作动画

#### 周期性 idle

适合轻微呼吸、摆动或上下浮动：

- 用周期函数生成小角度和小位移；
- 首帧和末帧相位一致；
- 循环播放；
- 位移、旋转和缩放不要超出原模型比例。

#### 连续自转

如果参考是类似 `touhou_ring_world_ration_idle.anim` 的连续缓慢旋转：

- 用连续角度，不用正弦来回摆动；
- 常见参考参数：`15 fps`、`1800` 采样帧、`120` 秒、两整圈；
- 首末帧都回到单位旋转；
- 角速度由 `总角度 / 采样间隔` 控制；
- 不要在长周期动画中只放首尾两个关键点，除非确认引擎插值符合预期。

示例：

```python
for frame in range(1, frame_count + 1):
    angle = 2 * math.pi * turns * (frame - 1) / (frame_count - 1)
    bone.rotation_mode = "XYZ"
    bone.rotation_euler = (0.0, 0.0, angle)
    bone.keyframe_insert(data_path="rotation_euler", frame=frame)
```

注意：

- Blender 的局部轴和导出后的 q 轴不一定按表面名字对应；
- 插件会在 PDX 与 Blender 之间交换 Y/Z；
- 不要只凭 Blender 中哪个轴在动来判断；必须重新导入并检查 q 采样、帧范围、实际 locator 运动；
- 对舰船而言，“自转”可能指绕长轴滚转，也可能是绕竖直轴旋转，必须先明确；
- 参考文件的 q 轴和角速度可作为测试基准，但不能不看骨骼 rest 方向直接照搬轴名。

### 7. 导出

```python
bpy.context.view_layer.objects.active = rig
bpy.ops.io_pdx_mesh.export_mesh(
    filepath=out_mesh,
    chk_mesh=True,
    chk_skel=True,
    chk_locs=True,
    chk_selected=False,
)

bpy.ops.io_pdx_mesh.export_anim(
    filepath=out_anim,
    int_start=1,
    int_end=frame_count,
    chk_uniform_scale=True,
)
```

导出前确认：

- 活动对象是 armature；
- scene fps 与 goal fps 一致；
- frame_start / frame_end 与动画一致；
- 当前 action 已绑定到 rig；
- 旧 action、旧关键帧和临时对象已清理；
- 导出前不要停留在会把模型移位的中间 pose，除非明确要导出该 pose；
- 模型节点 data 名和 `meshsettings.name` 一致。

### 8. 验证

Blender 重新导入：

1. 新建干净场景；
2. 重新导入 `.mesh`；
3. 检查 bones、vertex groups、armature modifier；
4. 检查 locator 数量、名称和 `parent_bone`；
5. 对比源文件与导出文件的 locator 世界坐标；
6. 重新导入 `.anim`；
7. 检查 `info` 的 fps、sample count 和 bone list；
8. 检查动作帧范围；
9. 检查首帧、中间帧、末帧的 pose；
10. 检查 locators 是否随动画移动；
11. 检查网格是否有预期变形。

建议的可接受误差：

- locator 世界位置误差小于 `1e-4`；
- 骨骼数量、locator 数量、材质槽数量一致；
- 顶点数可能因切线/法线拆分略有变化，但拓扑和材质必须一致；
- 动画帧数、fps、循环首尾一致。

### 9. 游戏内接入

不要直接替换已有 pdxmesh 引用，除非已确认所有状态和动画完整。

通常需要：

1. 在 `.asset` 中定义动画：

```pdx
animation = {
    name = new_animation_name
    file = new_anim_file
}
```

2. 在 `.gfx` 的 pdxmesh 中声明 animation id：

```pdx
animation = { id = "idle" type = new_animation_name }
```

3. 在 entity state 中引用该 id：

```pdx
state = {
    name = "idle"
    animation = "idle"
}
```

检查：

- 原 entity 可能同时需要 `idle`、`moving`、`death` 等多个 animation；只补一个可能让其他状态失效；
- meshsettings 名称必须匹配新 mesh 的节点名；
- 新模型如果不用于 section entity，组件槽位可能找不到 locator；
- 检查 `error.log` 中的 missing animation、missing locator、missing bone、shader 和 material 错误；
- 检查模型是否重复渲染；
- 检查模型比例、朝向、动画速度和 locator 位置；
- Blender 重新导入不能替代游戏内加载测试。

## 常见坑

| 问题 | 原因与处理 |
|---|---|
| pdxmesh 名称和 mesh 文件不一致 | 以 `.gfx` 的 `file` 字段为准 |
| 导出后模型名不对 | 保持 node/data 名与 `meshsettings.name` 一致 |
| 父 entity 找不到子 entity 的 locator | locator 不会向上继承，放到实际查询的 entity |
| 武器槽 locator 无效 | 检查 `ship_section_template.entity` |
| locator 世界位置漂移 | 挂骨时没有保持世界矩阵，或父骨变换错误 |
| 骨名和 locator 名冲突 | 用不同前缀，避免歧义 |
| 自转轴不对 | 检查骨骼 rest 方向、插件轴映射、重新导入 q 采样 |
| 动画不循环 | 检查首末帧、entity state 循环和 fps |
| 多骨骼动画错位 | 检查每帧 sample 顺序和骨骼数量 |
| 旧 `idle`/`moving`/`death` 丢失 | 新 pdxmesh/asset 要带齐原 entity 使用的动画 |
| `.obj` 没材质/贴图 | 手动建立 PDX material/shader 节点 |
| 使用绝对路径 | 脚本、配置、文档统一相对路径 |

## 最小检查清单

- [ ] 找到 `.gfx` 实际引用的 `.mesh`
- [ ] 保留节点名、material、UV、normal、locator
- [ ] 建立 root → body 骨架
- [ ] 所有顶点完成加权
- [ ] locator 挂骨后保持世界变换
- [ ] root locator 是否应保持静态
- [ ] 动画 fps、帧数、循环方式正确
- [ ] 自转使用连续角度而非往复摆动
- [ ] 重新导入 mesh 和 anim
- [ ] 检查 `.asset` 的 animation 定义
- [ ] 检查 `.gfx` 的 animation 映射
- [ ] 检查 entity state 的 animation 名
- [ ] 游戏内检查 `error.log` 和实际渲染

## 最小脚本骨架

```python
from pathlib import Path
import bpy
import math

# 所有路径都使用相对工作区路径，不要写本机绝对路径。
src_mesh = Path("gfx/models/ships/example/source.mesh")
out_mesh = Path("gfx/models/ships/example/new.mesh")
out_anim = Path("gfx/models/ships/example/new_idle.anim")

bpy.ops.preferences.addon_enable(module="io_pdx_mesh")
bpy.ops.io_pdx_mesh.import_mesh(
    filepath=str(src_mesh),
    chk_mesh=True,
    chk_skel=True,
    chk_locs=True,
    chk_joinmats=True,
)

# 创建 armature、骨层级、vertex groups、Armature Modifier
# 对 locator 做 bone parenting 并保持 matrix_world
# 创建 animation action，设置 scene fps 和 frame range

bpy.context.view_layer.objects.active = rig
bpy.ops.io_pdx_mesh.export_mesh(
    filepath=str(out_mesh),
    chk_mesh=True,
    chk_skel=True,
    chk_locs=True,
    chk_selected=False,
)
bpy.ops.io_pdx_mesh.export_anim(
    filepath=str(out_anim),
    int_start=1,
    int_end=1800,
    chk_uniform_scale=True,
)
```
