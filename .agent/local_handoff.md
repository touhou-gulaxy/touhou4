# 本地开发交接

最后更新：2026-12-25 Asia/Shanghai

本文只记录当前设备和当前工作树附近的状态。开始前执行：

```bash
git status --short --branch
git log -5 --oneline --decorate
```

## 1. Git 与版本

- 工作目录：`/home/koishi/IdeaProjects/touhou4`
- 分支：`dev/4.6`
- 当前发布目标：Stellaris `4.6.2` 正式版
- 当前 Git 基线：`74e9d643`，实际状态以 `git log -1` 为准
- 游戏加载时的工作树状态以 `git status --short` 为准
- 上游：`origin/dev/4.6`
- 当前 MOD 版本：`2.6.1`
- `descriptor.mod`、`spth_version`、`spth_version_date`、当前更新日志、
  `2.6.0` 历史日志和概念条目已同步

`2.6.1` 已由 `0c6f1718` 提交；当前工作树在其后仍有未提交改动，实际状态以
`git status` 为准。

2026-12-25 15:07 左右工作树出现 `common/script_values/spth_script_values.txt` 的
新增（`touhou_sum_variable`、`touhou_num_military_fleets` 等），与本次音效/文档
任务无关，本次未改动该文件；提交前请确认来源。

`2.6.1` 发布时记录的功能主要包括：

- 八种 `touhou_*` 意识形态、新 tenets、意识形态强度和月度动量调整
- 27 组复刻的意识形态月度事件、原版文本分支和定制大窗口
- 11 张新意识形态事件 room DDS
- 意识形态派系随机命名、领袖复活和静态修正调整
- Paratranz 中译英工作流、翻译预检记录和待确认术语 prompt

## 2. 当前设备路径

主要路径记录在 [local_config.json](local_config.json)：

| 用途 | 当前路径 |
|---|---|
| 游戏安装 | `/home/koishi/SteamLibrary/steamapps/common/Stellaris/` |
| 4.6 反编译源码 | `/home/koishi/ghidra_decompiled/stellaris4.6.2.cpp`（历史：`stellaris4.6.1.cpp`、`Stellaris4.6_preview/`） |
| 游戏日志 | `/home/koishi/.local/share/Paradox Interactive/Stellaris/logs/` |
| 注入式性能报告 | `/home/koishi/ghidra_decompiled/stellaris4.5/perf/pdxperf-report.txt` |
| 配套资源 | `/home/koishi/IdeaProjects/touhou_resources/` |
| Paratranz 翻译导出 | `/home/koishi/IdeaProjects/touhou_resources/utf8/` |
| Workshop 内容根目录 | `/home/koishi/SteamLibrary/steamapps/workshop/content/281990/` |

注入式性能报告可能较旧；使用前检查文件时间和对应游戏版本。

## 3. 最近一次游戏加载

### 2026-12-24 加载（Stellaris 4.6.2，未启用本 mod）

- 游戏版本：Corona Borealis `v4.6.2`（`game.log` 首行
  `[23:01:04] Game Version: Corona Borealis v4.6.2`）
- `game.log`：2026-12-24 23:01:04 开始，最后写入 23:04:25，共 17 行
- `error.log` 最后写入：2026-12-24 23:06:53，共 12,807 行
- `crashes/` 最新目录仍为 `stellaris_20261223_190437`；本次启动未生成新的
  crash 目录
- `dlc_load.json` 仅启用 `ugc_1623423360.mod`（UI Overhaul Dynamic）和
  `dev_KZ_VOY.mod`（Voyage to Eternity）；`dev_touhou.mod` 与
  `ugc_1834433554.mod` 均未启用
- `game.log` 记录的事件均为 `KZ_VOY_*`，未记录本 mod 事件
- `error.log` 中涉及本项目标识的条目与“本 mod 未加载”一致：例如
  `user_empire_designs_v3.4.txt` 中旧设计的 `origin_spth_story_gensokyo`、
  `origin_touhou_cosmogenesis_arkship`、`trait_touhou` 等无法解析，
  `flags/ideologies/touhou_ideology/lunar_capital.dds` 未找到，KZ_VOY 的
  `common/scripted_triggers/ZZZZZZZZ_KZ_VOY_vanilla_triggers.txt` 无法解析
  `councilor_spth_eirin`。这些不能作为本 mod 在 4.6.2 下的加载或兼容性结论。

结论：本次启动只验证了 4.6.2 游戏本体与 KZ_VOY 组合；本 mod 尚未在 4.6.2 下
完成加载验证。后续默认支持最新稳定版；Stellaris 更新后应先用当前安装版加载
本 mod，再据实更新本节。

### 2026-11-28 加载（Stellaris 4.6.0，历史记录）

以下为上一次本 mod 参与加载时的交接记录（对应 4.6.0；原日志已被 2026-12-24
启动覆盖）：

- 游戏版本：Corona Borealis `v4.6.0`
- `game.log` 启动时间：2026-11-28 00:17:32
- `error.log` 最后写入：2026-11-28 00:34:34
- 本次启动未生成新的 crash 目录
- 日志覆盖当时意识形态事件、tenet、随机命名和简中本地化修改
- 玩家已进入实际游戏；`touhou.1550` 和 `touhou.1570` 已触发并完成选项
- 日志仍存在阻断级意识形态和本地化错误，详见第 4 节

启动无解析错误不等于功能已实测。当时仍需游戏内验证：

- 修复后重新验证八种东方意识形态能否正确生成、命名、被 AI 选择和晋升
- 其余月度事件的两种授权分支、共享冷却和动态 room
- 意识形态大窗口是否正常接受 `picture_event_data` 与选项布局
- 新 tenets 修复图标后的应用范围、tooltip 和三阶数值
- 方舟、无灵力挂载、领袖复活、Hellsing 和灵潜 UI 的既有运行验证
- 以上项目在 4.6.2 下均需重新验证

## 4. 4.6.0 日志中的项目相关问题（2026-11-28 历史记录）

以下条目来自 2026-11-28 的 4.6.0 加载日志；2026-12-24 的 4.6.2 启动未启用
本 mod，因此这些问题的 4.6.2 状态尚未验证。很多错误来自并存的大型 MOD，不能
全部归因于本仓库。以下是当时最值得继续处理的项目路径。

### 4.0 意识形态与本地化

2026-11-28 00:17-00:34 的历史加载日志可以确认：

- 交接文档先前记录的 `$faction$_non_gensokyo` 拼写错误已在工作树中改为
  `$faction$_non_genso`；日志未再报告该旧名称。
- `touhou_get_ideological_strength_bonus_mult` 的重复定义警告已消失。
- 旧的 `@touhou_resolution_ideology_act_strength*` 非法 event target 错误
  已消失。
- `common/random_names/touhou_random_names.txt` 仍报告 near line 69/71/77
  的解析错误，新增派系命名格式实际未可靠加载。

仍未通过验证：

- 本地化解析器报告
  `localisation/simp_chinese/new_spth_l_simp_chinese.yml` 第 813 行缺少结束
  引号。扫描全文发现第 498 行只有 3 个 ASCII 双引号，是更直接的待查点。
- `tenet_scarlet`、`tenet_gensokyo_planet_1`、`tenet_gensokyo_planet_2`
  缺少对应 `GFX_tenet_*` 图标。
- `touhou_materialist` 初始化时报告
  `No ideology type rolled for the ethic 唯物主义`，随后
  `create_ideology` 因 invalid type 失败。
- `touhou_check_diffiulty` 引用未定义的
  `event_target:global_event_country`；本轮日志出现 3 条 undefined target
  和 63 条对应的 invalid context switch。
- `touhou_base_ideology_define` 第 312 行在八种意识形态中产生重复赋值语义
  警告；Gain/Loss 两侧的修正写法需要重新核对。
- `touhou_faction_non_genso` 的 Demand #0 缺少标题本地化。
- 隐藏资源相关 modifier 图标 `mod_colony_ideological_reach_mult.dds` 缺失。
- `touhou.1001` 仍缺 title、desc、picture 和 option，是既有占位事件。
- `toho.8301` 仍产生 7 个重复 triggered localization 描述键。
- `tenet_gensokyo_planet_1` 的重复 modifier key、`tenet_gensokyo_planet_2`
  的 `fix_key` 一致性，以及 `tenet_scarlet` 第二阶疑似十倍笔误仍需通过
  静态审查确认；这些没有对应的明确加载日志。
- `touhou.1660.c` 文本为“直接不管”但消耗 100 意识形态强度；
  `touhou.1690.b` 文本为“解雇重新培训”但实际杀死领袖。

本轮 `git diff --check` 仍因新增行 trailing whitespace 失败。日志中还有大量
其他 MOD、可选兼容内容和既有占位内容造成的噪声，不能全部归因于本次修改。

### 4.1 `touhou_ship_combat_power` 图标

当前隐藏资源的占位实现会产生：

```text
Did not find an icon for resource: touhou_ship_combat_power
Did not find a greyscale icon for resource: touhou_ship_combat_power
Missing modifier icon "gfx/interface/icons/modifiers/mod_resource_touhou_ship_combat_power_mult.dds"
Missing modifier icon "gfx/interface/icons/modifiers/mod_touhou_ship_combat_power_*_*.dds"
```

资源项位于：

- `common/strategic_resources/touhou_advanced_strategic_resources.txt`
- `common/inline_scripts/ship_sizes/touhou_optimize_evaluation_resource.txt`
- `common/inline_scripts/ship_sizes/touhou_optimize_evaluation_resource_upkeeps.txt`

需要判断这些图标是否只影响日志。隐藏资源如果仍参与资源表工具提示，可能应提供
占位图标，而不是长期保留 missing texture 警告。

### 4.2 `toho.8301` 重复 triggered localization

当前仍报告：

```text
toho.8301.desc.14
toho.8301.desc.16
toho.8301.desc.17
toho.8301.desc.18
toho.8301.desc.20
toho.8301.desc.21
toho.8301.desc.22
```

第一个 desc 已经正确排除“月都灵能危机结束或 AG Zeta 危机结束”。
剩余问题位于第二个和第三个 desc：当两个结束旗标同时存在时，两者会同时命中。
应把这两个 desc 改为互斥，或在同一个 desc 内根据两个旗标选择文本。

### 4.3 `th_spawn_explosion_particle` scope 警告

当前仍有：

```text
Wrong scope for trigger 'has_ship_flag'
Wrong scope for effect 'set_timed_ship_flag'
Wrong scope for trigger 'is_ship_size'
Current Scope: ...
Supported Scopes: ship
```

调用点包括特殊项目、按钮 effect、事件和危机 effect。脚本已经在最外层增加
`is_scope_type = ship`，但引擎静态检查仍会报告内层 ship-only 字段。不要简单
把警告当作已修复；需要确认调用点实际 scope，并把 ship-only 部分放进明确的
ship scope。

### 4.4 `th_ship.txt` 的 ship growth stage

`touhou_optimize_evaluation_resource_upkeeps.txt` 在部分 ship size 中被
`ship_growth_stage` scope 解析，日志出现：

```text
Invalid scope for event target 'owner'
Got ship_growth_stage
```

需要确认这些 ship size 是否真的会进入 growth stage，以及 `exists = owner`
在该静态资源表求值阶段是否可靠。不要仅因为舰队 UI 已加速就忽略。

### 4.5 AG 隐藏修正重名

`ship_is_constructor`、`ship_is_science_ship`、`ship_is_colonizer`、
`ship_is_transport` 与 AG Mod 同名并报告重复定义。当前定义内容相同，但存在
后续漂移风险。若修改其定义，必须同时检查 AG 版本和加载顺序。

### 4.6 Paragon 事件 ID 冲突

当前日志仍报告：

```text
paragon_2.1005 already exists
paragon_2.1020 already exists
paragon_2.1021 already exists
paragon_2.2000 already exists
paragon.403/404/405/549 already exists
```

其中本项目覆盖位于
`events/!!!!_touhou_vanilla_overwrite_events.txt`。这些 ID 与当前加载的原版或
其他 MOD 事件冲突，不能仅依赖 `!!!!` 文件名排序。发布前应确认覆盖是否仍符合
当前游戏版本，优先改为 MOD 命名空间并通过 on_action 或 trigger 转发。

## 5. 4.6 正式版状态

当前支持 Stellaris `4.6.2` 正式版（Corona Borealis），安装版为
`v4.6.2 (9281)`。后续默认支持最新稳定版：Stellaris 升级后，先核对安装版、
`game.log` 与实际测试版本，再同步本节、`.agent/` 技能文档和
`local_config.json` 的 `supported_game_version`；`descriptor.mod` 当前保持
`supported_version="v4.6.*"`。4.5 相关文件仅作为历史迁移参考；当前反编译源码
为 `/home/koishi/ghidra_decompiled/stellaris4.6.2.cpp`，4.6 preview 和 4.6.1
反编译文件仅作为历史参考。

4.6 的静态对比、伦理变化、on_action 改名和巨构模块资料见：

- [STELLARIS_4.6_PREVIEW_COMPARISON.md](STELLARIS_4.6_PREVIEW_COMPARISON.md)
- [STELLARIS_4.6_VANILLA_AUDIT.md](STELLARIS_4.6_VANILLA_AUDIT.md)

以上两份均为 4.6 preview / 4.6.0 时期的历史记录，4.6.2 下尚未重新审计。
发布前应确认 `supported_version`、创意工坊版本描述和实际测试版本与当前目标
一致（当前为 Stellaris `4.6.2`）。

## 6. 本地化同步

工具：

```text
utils/loc/sync_english_localisation.sh
```

用法：

```bash
utils/loc/sync_english_localisation.sh --dry-run
utils/loc/sync_english_localisation.sh
```

规则：

- 源目录：`localisation/english/`
- 目标：除 `simp_chinese` 外的八种语言
- 排除：
  `localisation/russian/replace/spth_vanilla_repair_l_russian.yml`
- 正文同步英文，仅把首行语言头改成目标语言
- 工具是幂等的，重复执行不会重写相同文件

该工具会覆盖目标语言现有正文，这是当前发布策略；运行前先做 `--dry-run`，并确认
没有需要保留的独立翻译。

## 7. 常用检查命令

```bash
git diff --check
rg -n "Unknown inline_script|Wrong scope|Invalid scope|Cannot divide by zero" \
  "/home/koishi/.local/share/Paradox Interactive/Stellaris/logs/error.log"
rg -n "common/special_projects|common/inline_scripts/special_projects|events/th_hellsing|common/inline_scripts/ship_sizes/touhou" \
  "/home/koishi/.local/share/Paradox Interactive/Stellaris/logs/error.log"
```

检查性能日志前先复制，因为游戏重启可能截断文件：

```bash
cp script_profiling_summary.log /tmp/script_profiling_summary.before.log
```

## 8. 当前未提交/未验证事项

- 本次 `.agent/` 的 4.6.2 同步改动尚未提交；`.agent/skills/` 已在历史提交中
- 当前工作树的大批新功能、GFX、DDS 和本地化均尚未提交
- 上述 `4.0` 中的意识形态、本地化和解析错误来自 2026-11-28 的 4.6.0 日志，
  4.6.2 下需重新验证
- 8 种意识形态、tenet 三阶数值和 AI 选择行为尚未通过运行验证
- 27 组意识形态月度事件尚未逐组触发验证
- 简中新增 tenet/事件文本尚未同步到英文基准和其他语言
- Paratranz 导出仍有约 6,188 个含中文条目和 709 个空值
- 2026-11-28 核对时 33 个 Paratranz 导出文件的键集合与当前简中文件一致
- 四阶段幻想星环方舟及其完工世界舰尚未完成完整运行测试
- 标准 47 个、无灵力 23 个方舟挂载尚未在游戏内逐槽验证
- 无灵力武器弱化 `on_hit` 与无灵力太阳反应堆尚未完成实战验证
- 方舟/月都/恒星基地的新容量和生存数值尚未完成平衡验证
- `toho.8301` 第二、第三个 desc 的重叠尚未修复
- 隐藏资源 `touhou_ship_combat_power` 的资源和 modifier 图标缺失
- `th_spawn_explosion_particle` 的静态 scope 警告仍在
- ship growth stage 下的 owner scope 警告仍在
- Paragon 覆写事件 ID 与其他内容冲突
- Hellsing 设计目标曾讨论 90 天，但当前代码仍为 120 天
- 2.6.1 发布内容尚未全部完成游戏内实测
- 本 mod 尚未在 Stellaris 4.6.2 下完成加载与运行验证（2026-12-24 启动未启用
  本 mod）
- 2026-12-25 的武器音效工作已落入工作树但尚未提交：
  `sound/weapons/spth_pw_rgs_nova_fire_{01,heavy_01,distance_01}.wav`、
  `sound/spth_pw_rgs_nova.asset`、`gfx/models/combat_items/spth_pw_rgs_nova.asset`、
  `gfx/projectiles/thxl_weapons.txt` 3 行、`utils/audio/` 5 个脚本，以及
  `.agent/{WEAPON_AUDIO_SYSTEM,HD2_AUDIO_EXTRACTION,PW_RGS_NOVA_AUDIO,PW_RGS_NOVA_SOURCE_RESEARCH}.md`
- 上述音效接入只做了静态验证（47 passed / 0 failed / 1 warned；warn 为既有
  cyberstan 缺文件），**未在 4.6.2 游戏内加载/试听**；需要启用 `dev_touhou.mod`
  进战斗确认 3D 衰减、`max_audible`/`priority` 抢占、与粒子/弹体同步及相对响度
- Gungnir 的 `windup`/充能音未接入，仍是共享 `spth_gungnir_windup_entity` 的
  titan 音；`charge` 音频已备在 `.local/pw_rgs_nova/converted/integration/`，
  接入步骤与风险见 `.agent/PW_RGS_NOVA_AUDIO.md` §8.1
- 既有 `sound/spth_sound.asset:98-105` 的 `hd2/` 路径 bug 与缺失
  `cyberstan_idle_combat_bgm.wav` 仍未修复（见 WEAPON_AUDIO_SYSTEM.md §4.4/§8.3）
- `thxl_weapons.txt` 是 CRLF；raw `git diff --check` 会对此 3 行报 CR-at-EOL
  假阳性，使用 `git -c core.whitespace=cr-at-eol diff --check` 复核
