# 项目交接：东方繁星录

最后更新：2026-12-25

记录基线：`dev/4.6`，MOD 版本 `2.6.1`。提交与工作树状态每次以 Git 为准。
当前工作树已有大批未提交功能修改，状态必须每次以 Git 为准。

开始修改前必须执行：

```bash
git status --short --branch
git log -5 --oneline --decorate
```

当前工作树和历史状态以 Git 输出为准，本文只记录需要避免重复发现的稳定知识和
交接时状态。

## 1. 项目概况

- 项目：东方繁星录 ~ Symphony of Phantasm
- 游戏：Stellaris `4.6.2` 正式版
- 当前支持客户端：Corona Borealis `4.6.2`
- 版本策略：默认支持最新稳定版。Stellaris 发布新版本后，先核对安装版、
  `launcher-settings.json` 和 `game.log`，再把 `.agent/` 中的当前目标同步到
  该版本。`descriptor.mod` 当前保持 `supported_version="v4.6.*"`。
- MOD 版本：`2.6.1`
- Workshop ID：`1834433554`
- 主分支：`dev/4.6`
- MOD 是脚本与资源项目，不需要编译；游戏直接读取 `common/`、`events/`、
  `interface/`、`gfx/`、`localisation/` 等目录

设备相关的外部路径、日志位置和授权外部资源记录在
[local_config.json](local_config.json)。当前设备的详细日志和未验证项见
[local_handoff.md](local_handoff.md)。

## 2. 当前版本状态

`89f6e8fe` 发布了 `2.6.0`，`0c6f1718` 发布了 `2.6.1`。以下保留当时 2.6.1 的
发布内容记录；当前 `HEAD` 为 `74e9d643`，其后另有未提交工作树改动，实际状态
以 `git log -1` 和 `git status` 为准。

- `descriptor.mod` 更新为 `2.6.1`，支持版本保持 `v4.6.*`
- `spth_version` 更新为 `2.6.1`
- `spth_version_date` 更新为 `2026.11.28`
- `spth_latest_update_info` 更新为 2.6.1 内容
- 历史日志补入 `spth_history_update_info_2_6_0`
- 当前和历史概念条目同时包含 `2_6_0`、`2_6_1`

版本号、日期、最新日志、历史日志和
`common/game_concepts/spth_word_concepts.txt` 中的历史概念条目必须同步修改。

本次版本范围：

- 2.5.2：`a2360778..6dd75387`
- 2.5.3：`9526e0bd..f5e08448`
- 2.6.0：`f5e08448..89f6e8fe`
- 2.6.1：`89f6e8fe..0c6f1718`

`a2360778` 是最后一次把 `spth_version` 从 2.5.0 改为 2.5.1 的提交。
计算后续发布范围时不要简单使用 `HEAD~N`，应先用 `git log -S spth_version`
定位版本边界。

### 2.6.1 发布内容（`0c6f1718`，历史记录）

以下内容存在于 `89f6e8fe` 之后、`0c6f1718` 之前：

- 4.6 意识形态系统扩展到八种 `touhou_*` 意识形态，新增
  `tenet_gensokyo`、`tenet_scarlet` 和幻想星倾向 tenets，并扩展每月
  意识形态动量事件。
- 完成 33 条 T1-T3 信条、意识形态旗帜、信条图标和意识形态事件房间。
- 加入基于社会科技、二级飞升和东方领袖数量的年度革命意识形态事件。
- 27 组原版 `forceofwill.*` 月度意识形态事件已复刻为 `touhou.*`，每组包含
  东方改写版和原版英文键版本；事件使用大事件窗口、动态 room 和共享冷却旗标。
- 新增 11 张意识形态事件 room DDS，并新增项目内超分辨率工具
  `utils/SCRNN_upscale`。
- 建立 Paratranz 中译英工作流，并加入翻译预检记录。待翻译导出位于
  `/home/koishi/IdeaProjects/touhou_resources/utf8/`，执行 prompt 和术语确认
  规则记录在 [LLM_TRANSLATION_PROMPT.md](LLM_TRANSLATION_PROMPT.md)。

4.5 时期的加载记录仅保留为历史资料。当前发布与验证目标统一为 Stellaris
`4.6.2`；最新功能是否完成运行验证仍以 `local_handoff.md` 和实际日志为准。

### 验证状态

版本展示面、历史条目和概念条目已同步；新增意识形态与革命事件在 4.6.0 期间
曾记录加载结果，但截至 2026-12-25 尚未在 4.6.2 下完成本 mod 的加载与运行时
验证（2026-12-24 的 4.6.2 启动未启用本 mod，详见 `local_handoff.md`）。不要把
本版本描述为已完成全流程实测。

### 建议 Git commit message（2.6.1 历史记录）

```text
feat: expand Touhou ideology and momentum events

- Add all eight Touhou ethic ideology types and new tenets.
- Add Touhou and vanilla-text variants for ideology momentum events.
- Add dynamic event rooms and large-window presentation.
- Fix faction naming, leader respawn and ideology localisation.
```

## 3. 本轮已经落地的关键改动

### 特殊项目民用舰船兼容

- 新增 `common/inline_scripts/special_projects/touhou_special_project_requirements_*.txt`
- 使用 `triggered_requirement` 兼容科研船、工程船、殖民船、运输船及方舟舰
- 已迁移多项科研特殊项目、先驱者项目和 `spth_disable_habitat_shield_2`
- `TOUHOU_MAKAI_SKY_CONTROLL_REPAIR` 的原 `requirements` 已注释，并通过科研船
  和四艘工程船的 triggered requirement 表达

修改旧式 `requirements` 时，不要同时保留旧块。旧 `requirements` 和
`triggered_requirement` 会同时参与判定，通常表现为更严格而不是替代。

### 舰船性能优化

- 东方主力舰船和月都主力舰船通过
  `common/inline_scripts/ship_sizes/touhou_optimize_evaluation_resource.txt`
  将 `evaluation_resource` 切换为隐藏资源 `touhou_ship_combat_power`
- 在资源表末尾使用
  `touhou_optimize_evaluation_resource_upkeeps.txt`
  添加 `+1` 和带 `exists = owner` 的 `-1` upkeep 抵消
- 目标是降低选中大规模舰队时资源表重算造成的 UI 卡顿

不要把这个 helper 放到 `resources` 块中的错误位置。`evaluation_resource` 是
ship size 顶层字段；upkeep 抵消必须位于 `resources = { ... }` 块末尾。

### Hellsing 法令

- `hmx_hellsing` 当前 `length = 120`，冷却 `360` 天
- 达到全部可用舰坞上限时设置冷却旗标，使 `allow` 失效并终止法令
- `on_disabled` 清除运行变量、关闭所有活动 Hellsing 舰坞并重新开始完整冷却

`allow` 会在法令活动期间重新判定。把冷却旗标放进 `allow` 会让活动法令自动
停用，这是当前实现有意使用的终止机制，不是普通“只禁用按钮”。

未来若希望“冷却只阻止再次启用、不打断当前运行”，必须用
`has_edict = hmx_hellsing` 与独立 stop 旗标区分两种状态。当前需求仍是
“到期或达到上限就终止并冷却”。

持续时间的最终设计存在未决偏差：项目讨论中曾提出 90 天，当前代码和已在
2.5.3 日志中发布的值都是 120 天。修改前先得到明确设计决定。

### 领袖复活

- 手动复活入口通过
  `common/inline_scripts/effect/touhou_leader_function_respawn_$ID$`
  选择统治者专用逻辑
- `spth_effect_respawn_ruler_leader` 只在领袖于开局时被选为统治者时使用
- 空 inline script 是有语义的；文件存在但内容为空时不会报 missing，也不会
  注入额外 effect

修改动态 inline script 文件名时必须使用小写 ID，并确认对应文件存在。不要依赖
CWTools 推断 inline script 内部 scope，CWTools 可能返回 `unknown`。

### 灵潜重写与 UI

- `events/touhou_shroud_events.txt` 中可见事件统一接入
  `spth_special_diplomacy_window` 和 `spth_special_diplomacy_option`
- `toho.8300` 中多个 `shroud.*` 入口已转发到 `touhou_shroud.*`
- `toho.8301` 第一个 desc 已排除以下两种危机结束状态：
  `spth_lunar_capital_psi_crisis_ended`、`ag_zeta_crisis_ended`

当前日志仍报告 `toho.8301` 重复 triggered localization。两个危机同时结束时，
第二个和第三个 desc 仍会同时命中并重复输出 `.14/.16/.17/.18/.20/.21/.22`。
后续应让这两个 desc 互斥，或用 `if / else_if` 在同一个 desc 中选择文本。

### 意识形态月度事件

- `events/touhou_misc_events.txt` 中 `1550` 到 `1800` 的原版复刻事件采用
  “原 ID + 1”的双版本结构，例如 `touhou.1550` / `touhou.1551`。
- `touhou.<原ID>` 使用东方文本和 `spth_check_gensokyo_auth = yes`；
  `touhou.<原ID+1>` 使用原版 `forceofwill.<原ID>.*` 文本和
  `spth_check_gensokyo_auth = no`。
- 两个版本共享同一个 `touhou.<原ID>_fired` 旗标。不要为其中一版设置独立冷却。
- `custom_gui = spth_event_large_window` 的事件必须同时设置
  `diplomatic = yes`，并放在 `custom_gui` 上方。
- `picture_event_data.room` 直接对应
  `gfx/portraits/city_sets/<room>.dds`；不要把 room 名写成 GFX key。
- `2060` / `2061` 由意识形态月度脚本同时调用，并共享
  `ideological_leverage_unlocked`，不能改成各自独立的解锁条件。

### 4.6 Tenets 与意识形态定义

- `touhou_base_ideology_define` 使用 `$faction$_non_genso` 选择非东方
  派系；新增派系键必须与该模板拼出的完整名称一致。
- Tenet 的 `mult_value` 会原样进入
  `TOUHOU_COLONY_MODIFIER_<mult_type>_<mult_value>_FIX_KEY`。修改
  inline script 参数时，必须同步本地化 `fix_key`。
- 新增 tenet 默认需要 `GFX_tenet_<id>`，除非明确配置其他图标。
- 同一个 `triggered_*_modifier` 中用同一 modifier key 写多个值会产生不明确的
  覆盖/累加语义；三阶成长应使用每阶单一值或互斥条件块。

### 武器开火音效与 PW RGS Nova 接入（2026-12-25）

- 音效三层结构：`sound`（文件/音量/priority）→ `soundeffect`（3D、falloff、
  随机化、循环、淡入淡出）→ `category`（可选，压缩器）。实体与脚本只引用
  `soundeffect` 名；武器每发开火/充能只能通过 `projectile_gfx` 的
  `muzzle_flash_entity` / `windup_entity` 的 entity `event` 触发。
- 音效文件必须用 WAV；原版 `sound/` 全部是 `.wav`，OGG 只用于 `music/`。
  新音频用 16-bit PCM / 44.1 kHz / stereo，峰值 ≤ -1 dBFS。
- `spth_gungnir_muzzle_flash_entity` / `spth_gungnir_windup_entity` 是共享实体：
  直接改会连带 41 个 weapon 模板、13 个 `projectile_gfx` 和巨构
  `forerunner_key_ship` 的 attach；只改 `spth_gungnir_ballistic` 也会连带 8 个
  模板。改音效前先读 [WEAPON_AUDIO_SYSTEM.md](WEAPON_AUDIO_SYSTEM.md) §3.3/§5.7。
- 本次实际接入（详见 [PW_RGS_NOVA_AUDIO.md](PW_RGS_NOVA_AUDIO.md)）：新增
  `sound/weapons/spth_pw_rgs_nova_fire_{01,heavy_01,distance_01}.wav`、
  `sound/spth_pw_rgs_nova.asset`、`gfx/models/combat_items/spth_pw_rgs_nova.asset`；
  只改 `gfx/projectiles/thxl_weapons.txt` 的 3 行 `muzzle_flash_entity`：`th_gungnir1`/
  `th_gungnir2`（重炮 9.927s + 远层）与 `spth_gungnir_ballistic`（轻量 2.898s + 远层）。
  共影响 12 个 Gungnir 系动能 weapon 模板；Spark、Makai/Lunar 光束、forerunner
  巨构、数值、本地化均未改。`windup`/charge 未接入，仍用共享
  `spth_gungnir_windup_entity` 的 titan 充能音。
- 音频来源：`PW_RGS_Nova/archive.7z` 的 4 个 HD2 `patch_0`（Wwise Vorbis WEM，
  仅 #188–191 被替换）；源音频为 Project Wingman `WorldSound/Explosion/WingmanExplosion-06`
  （30.208s）的截取/微编辑。解包、解码、四版对比、剪辑与响度校准见
  [HD2_AUDIO_EXTRACTION.md](HD2_AUDIO_EXTRACTION.md)，出处/视频/HD2 bank 调查见
  [PW_RGS_NOVA_SOURCE_RESEARCH.md](PW_RGS_NOVA_SOURCE_RESEARCH.md)（本地证据在
  `.local/pw_rgs_nova/`，不入库；外部音频版权归原游戏所有）。
- 静态验证：`python3 utils/audio/verify_pw_rgs_nova_integration.py`
  → 47 passed / 0 failed / 1 warned（warn 为既有 cyberstan 缺文件）/ PASS；
  本环境无显示，**未做游戏内加载/听感实测**。`thxl_weapons.txt` 为 CRLF，
  raw `git diff --check` 的 3 条 CR-at-EOL 提示为假阳性，用
  `git -c core.whitespace=cr-at-eol diff --check` 复核。
- 既有 bug（本次未改，勿与本次改动混淆）：`sound/spth_sound.asset:98-105` 的
  8 条 cyberstan sound 写成 `file = "hd2/..."`，实际目录是 `sound/helldiver/`；
  且 `cyberstan_idle_combat_bgm.wav` 从未提交但被 automaton 舰船引用。
  修复建议见 WEAPON_AUDIO_SYSTEM.md §4.4/§8.3。
- 2026-10-25 的 HD2 `archive.7z` 是旧 build 的快照；当前 HD2 build 27243501 中
  `wep_laser_rifle_ion` bank 已移到 `patch_11`，`patch_0` 是另一个 bank。要装回
  HD2 需按当前 bank 重建，不能直接覆盖 `patch_0`。

## 4. Stellaris 脚本语义

### `triggered_requirement`

- `trigger` 的作用域是 Fleet，不是 country，也不是固定为当前项目舰船
- `count` 代表满足条件的相邻 Fleet 数量，不是舰船数量
- Fleet scope 中的 `any_owned_ship` 会遍历当前舰队中的舰船
- 科研船通常独立编队，因此 `count = 2` 通常等价于两艘科研船；但两艘科研船
  编入同一舰队时不满足两个 Fleet 的计数
- 领主要求与舰船要求都在同一个 Fleet 上判定

不要根据字段名把 `any_owned_ship` 误判为全国任意舰船。相关语义已由 Stellaris
触发器文档确认。

### Inline script

- `script` 路径相对 `common/inline_scripts/`，不带 `.txt`
- 动态路径中的 ID、leader class 和开关值必须与实际文件名大小写一致
- 文件存在但为空是合法用法，可用于 `leader_no`、`leader_class_any` 等分支
- 游戏未找到脚本时可能把展开结果视为空；不要把这种现象当作类型安全或语义
  校验，仍应保证文件和分支明确存在

### 事件、scope 和 on_action

- 事件 scope 错误通常只写日志，不会中止游戏
- 脚本条件不应依赖短路求值来保护错误 scope
- `on_megastructure_built` 和 `on_megastructure_upgraded` 的参数 scope 不同，
  接入前检查原版 `on_actions` 注释
- 覆盖原版事件 ID 会依赖加载顺序并可能产生重复 ID；优先使用 MOD 命名空间和
  转发

## 5. 本地化

- 各语言文件必须保留 UTF-8 BOM 和语言头，例如 `l_english:`、`l_french:`
- 更新英文基准后运行：

```bash
utils/loc/sync_english_localisation.sh --dry-run
utils/loc/sync_english_localisation.sh
```

- 同步目标是除 `simp_chinese` 外的所有已支持语言
- 唯一排除项是
  `localisation/russian/replace/spth_vanilla_repair_l_russian.yml`
- 同步工具只替换首行语言头，正文使用英文基准，并保持幂等
- 不要在同步后意外覆盖中文独立翻译或该俄语文件

### Paratranz 中译英

- Paratranz 项目：<https://paratranz.cn/projects/11523>
- 术语表：<https://paratranz.cn/projects/11523/terms>
- 术语 API：
  `https://paratranz.cn/api/projects/11523/terms?page=1&pageSize=1000`
- 导出目录：`/home/koishi/IdeaProjects/touhou_resources/utf8/`
- 当前术语表约 146 条；以在线数据为准，不在 prompt 中硬编码过期快照。
- 2026-11-27 导出包含 33 个文件、31,141 个条目，其中约 6,188 个值仍含中文，
  709 个值为空。空值可能是合法 effect 描述或未实装文本，不得自行补写。
- 2026-11-28 核对时，33 个导出文件的键集合与当前简中对应文件一致。每次新批次
  仍应重新比对，不能把该结果当作永久保证。
- 英文文件壳中同时存在已完成英文和中文残片。默认只处理包含中文的条目，不因
  文风统一而批量重写已审核英文。
- 正式翻译前必须先读取术语表，整理“待确认术语”并等待用户确认；流程见
  [LLM_TRANSLATION_PROMPT.md](LLM_TRANSLATION_PROMPT.md)。
- 必须保留键名、BOM、版本号后缀、`$变量$`、`£图标£`、`§格式§!`、scope 表达式、
  随机名称部件和 `\n`。
- 翻译后的英文先作为本地化基准，再运行
  `utils/loc/sync_english_localisation.sh --dry-run` 和正式同步。

## 6. 验证流程

最低要求：

```bash
git diff --check
```

功能修改后：

1. 用 CWTools Stellaris Language Server 检查语法和未知键。
2. 启动当前兼容版本，确认新增文件实际加载。
3. 检查 `error.log` 中本项目路径、scope、除零、未知 effect 和本地化错误。
4. 对特殊项目、法令和 UI 做游戏内触发测试，不以“启动无解析错误”代替运行验证。
5. 性能修改使用同一存档、同一镜头和同一舰队组合做 A/B，不要混入模型渲染变量。

当前已知日志噪声和待办记录在 [local_handoff.md](local_handoff.md)。

## 7. 常用工具

- `utils/loc/sync_english_localisation.sh`：英文基准同步，支持 `--dry-run`
- `utils/gen_component_vars.sh`：组件变量同步
- `utils/ships/gen_ags_psionic_variants.sh`：AGS 灵能舰船颜色差分
- `utils/touhou_gen_ship_modifier.sh`：舰船修正生成
- `utils/touhou_gen_ship_modifier_loc.sh`：舰船修正本地化生成
- `utils/izakaya/process_recipe.sh`：夜雀食堂配方处理
- `utils/tech/tech_dependency_analyzer.cpp`：科技依赖分析
- `utils/SCRNN_upscale/run.sh`：项目内 PNG/DDS 超分辨率
- `utils/SCRNN_upscale/build.sh`：构建到 `utils/SCRNN_upscale/build`
- `utils/SCRNN_upscale/clean.sh`：清理 SCRNN 构建产物
- `utils/audio/carve_hd2_patch.py`：按 BKHD/DIDX/DATA/HIRC 解析 HD2 音频
  `patch_0` 并拆出 WEM
- `utils/audio/decode_pw_rgs_nova.py`：用 vgmstream 把 WEM 解码为 WAV/OGG 并校验
- `utils/audio/analyze_pw_rgs_nova.py`：四版能量/响度/fade/时间线与图表分析
- `utils/audio/build_integration_audio.py`：生成 Stellaris 可用的近/重炮/远层/
  充能音频（裁剪、限幅、响度校准），支持 `--verify-only`
- `utils/audio/verify_pw_rgs_nova_integration.py`：PW RGS Nova 接入的静态闭包/
  格式/影响面/diff 验证（输出 `.local/pw_rgs_nova/integration_verify.txt`）

生成器输出必须人工检查，避免覆盖手工修正。

## 8. 项目技能

- [GDB_debug](skills/GDB_debug/SKILL.md)
  - 4.6.2 CTD、core、提交二分和脚本树损坏定位
- [stellaris-script-verification](skills/stellaris-script-verification/SKILL.md)
  - 脚本、scope、inline script、特殊项目、法令和日志验证
- [stellaris-localisation](skills/stellaris-localisation/SKILL.md)
  - BOM、语言回退、文件合并和动态本地化键
- [stellaris-dds-icons](skills/stellaris-dds-icons/SKILL.md)
  - DDS 图标生成、合成、格式和 GFX/localisation 注册
- [touhou-git-workflow](skills/touhou-git-workflow/SKILL.md)
  - 提交、版本规则、临时提交比较和冲突报告
- [touhou-fleet-performance](skills/touhou-fleet-performance/SKILL.md)
  - 舰队 UI 卡顿、`evaluation_resource`、资源表和 A/B 分析
- [touhou-release](skills/touhou-release/SKILL.md)
  - 版本边界、更新日志、本地化同步和发布检查
- [triggered-modifier](skills/triggered-modifier/SKILL.md)
  - `triggered_*_modifier` 的 scope、tooltip、`fix_key` 和 dummy grey
    迁移
- [stellaris-custom-gui](skills/stellaris-custom-gui/SKILL.md)
  - 事件 `custom_gui`、`custom_gui_option`、保留节点和按钮效果
- [scrnn-texture-upscale](skills/scrnn-texture-upscale/SKILL.md)
  - PNG/DDS 超分辨率、事件 room 裁切和构建/清理流程

## 9. 交接原则

- 先读目标文件附近注释和原版同类实现
- 不覆盖来源不明的未提交修改
- 不把 CWTools 能解析等同于游戏内语义正确
- 不因性能优化静默改变 scope、触发概率、资源成本或事件时序
- 每次修复记录实际验证条件、日志位置和仍未覆盖的运行场景
- 4.6 历史迁移资料见
  [STELLARIS_4.6_PREVIEW_COMPARISON.md](STELLARIS_4.6_PREVIEW_COMPARISON.md)
  与 [STELLARIS_4.6_VANILLA_AUDIT.md](STELLARIS_4.6_VANILLA_AUDIT.md)（均为
  4.6.0 时期记录）
