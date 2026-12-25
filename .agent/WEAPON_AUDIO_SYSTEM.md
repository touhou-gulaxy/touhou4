# 武器充能/开火音效组织与 PW RGS Nova 接入方案

> 状态：分析完成，**未修改任何现有 sound/、gfx/、common/ 文件**；本文所有改动均以“建议”形式列出。
> 基线：Stellaris **Corona Borealis v4.6.2 (9281)**，mod 分支 `dev/4.6`，分析日期 2026-12-25。
> 分析对象：东方繁星录 `sound/`、`gfx/models/combat_items/spth_danmuku.asset`、`gfx/projectiles/thxl_weapons.txt`、`common/component_templates/` 中的相关武器模板。
> 只读参考：游戏目录 `/home/koishi/SteamLibrary/steamapps/common/Stellaris/`、反编译源码 `/home/koishi/ghidra_decompiled/stellaris4.6.2.cpp`。
> 相关任务：task-3（HD2 patch 解包/解码/四版本剪辑，产物在 `.local/pw_rgs_nova/converted/` 与 `.agent/HD2_AUDIO_EXTRACTION.md`）、task-4（出处调查）。

> **实施回填（2026-12-25，根代理）**：本文是分析与方案；实际接入已按 §5.7 的 **M2 变体** 落地，以
> [PW_RGS_NOVA_AUDIO.md](PW_RGS_NOVA_AUDIO.md) 为准。实际没有新增 `spth_pw_rgs_nova_ballistic`，而是复用
> 现有 3 个 `projectile_gfx` 并只改其 `muzzle_flash_entity` 行：`th_gungnir1`/`th_gungnir2` → 重炮 muzzle
> （`state_time = 12.0`，pristine 9.927s 全长 + 远层），`spth_gungnir_ballistic` → 轻量 muzzle
> （`state_time = 7.0`，3s1 2.898s + 远层）。新增 `sound/spth_pw_rgs_nova.asset`、
> `gfx/models/combat_items/spth_pw_rgs_nova.asset`、3 个 `sound/weapons/spth_pw_rgs_nova_*.wav`，共影响
> 12 个 weapon 模板；`windup`/`charge` 未接入（仍为共享 `spth_gungnir_windup_entity` 的 titan 充能音）。
> task-3 实测四版均为“单次开火”（0.031s 起音、无充能段），`pristine` 3.9s 后 tail 仍是 PW
> `WingmanExplosion-06` 的后段（偏移 0.03973s→0.06295s，跳过约 23ms），并非另一层素材；详见
> [HD2_AUDIO_EXTRACTION.md](HD2_AUDIO_EXTRACTION.md) 与 [PW_RGS_NOVA_SOURCE_RESEARCH.md](PW_RGS_NOVA_SOURCE_RESEARCH.md)。
> 因此本文 §5.3 中“pristine 可能含蓄力前段”的早期推测不成立；`charge` 需另取 PW `RAILGUNCHARGE`（见
> `PW_RGS_NOVA_AUDIO.md` §8.1）。文内 M1 的“新增专用 projectile_gfx / 只改 Gungnir1”仍是可选的更小影响面做法，
> 只是本次按 M2 落地。

---

## 0. 结论速览（TL;DR）

1. **音效是三层结构**：`sound`（文件+音量/优先级）→ `soundeffect`（可播放实体，含 3D/衰减/随机化/循环/淡入淡出）→ `category`（可选，做分组与压缩器）。实体和脚本只引用 **`soundeffect` 名**，不直接引用 `sound` 或音频文件（`gfx/models/combat_items/spth_danmuku.asset`、`events/`、`interface/` 均为 `soundeffect =` / `play_sound =` / `clicksound =`）。
2. **音效必须用 WAV，不要用 OGG**。原版 `sound/` 下 7025 个音频文件全部为 `.wav`（另有 117 个 `.asset`、1 个 `.txt`；5438 个 44.1 kHz/16-bit/立体声，1543 个 44.1 kHz/16-bit/单声道，44 个 44.1 kHz/24-bit），0 个 `.ogg`；运行时音效走 `SDL_LoadWAV`（`stellaris4.6.2.cpp:8155894`）并统一转换到 S16/2ch/44.1 kHz，非 44.1 kHz 会写性能警告（`cpp:8155927`）。OGG 只用于 `music/` 的 Vorbis 路径（`cpp:8712070` 的 `ov_clear/vorbis_*`）。
3. **Gungnir/Spark 共享实体影响面很大**：`spth_gungnir_muzzle_flash_entity`（`gfx/models/combat_items/spth_danmuku.asset:119-138`）被 8 处 `projectile_gfx` 和 1 处巨构 `attach` 引用；`spth_gungnir_windup_entity`（同文件 `139-160`）被 11 处 `projectile_gfx` 引用；`spth_spark_windup_entity`（同文件 `244-265`）被 2 处光束引用。直接改共享 Gungnir 实体（muzzle+windup）会连带 **37 个 weapon 模板**、11 个 `projectile_gfx` 和 1 个巨构 attach；若连 `spth_spark_windup_entity` 一起改，并集为 41 个模板、13 个 `projectile_gfx`（8 个同时用 Gungnir muzzle+windup，5 个 Makai/Lunar 光束仅用 windup）。只改 `spth_gungnir_ballistic` 也会连带 8 个模板。
4. **推荐新建专用 entity + 新 `projectile_gfx`，只改目标武器的 `projectile_gfx`**（本文 M1 方案）。不要原地改 `spth_gungnir_*`；不要改 `spth_gungnir_ballistic`。这样只影响被点名的武器，视觉/数值/其它 Gungnir 武器完全不变。
5. **`category` 不是必须注册**。不注册也能播放（现有 `spth_kappa_missile_fire` 等自定义武器音效就没有进 category）。但注意 `sound/spth_category.asset:24-42` **重定义了与原版同名的 `Weapon` category** 并带压缩器；同名 category 会被复用并覆盖压缩参数（`cpp:8146576` `AudioCategoryCreate`），所以不要重复定义 `Weapon`；是否把新 `soundeffect` 追加到 `26-32` 行的列表，只影响是否吃这个压缩器，按 A/B 决定。
6. **开火/充能的原版约定**：近层 `falloff_weapons_xl`（50–4000）+ 远层 `falloff_weapons_distance`（800–20000，线性）；`is3d = yes`；`max_audible = 1..4` + `max_audible_behaviour = fail`；随机化用 `volume_random_offset`、`playbackrate_random_offset`（远层常用 `{ 0.0 -2.05 }`）、`delay_random_offset`；充能用 `loop = yes` + `fade_in/fade_out`。Gungnir 的 windup 是 0.8s → 0.6s → 0.4s 三段（共 1.8s），muzzle 是 7.0s 一次性状态（`spth_danmuku.asset:119-160`）。
7. **音效会被实体状态生命周期截断**：muzzle flash entity 在生成时挂了 `DestroyInstanceOnStateDone`（`cpp:5025540-5025590`，底层 `cpp:4170384-4170432`），即 `state_time` 结束就回收。当前 Gungnir muzzle `state_time = 7.0`；若直接挂 pristine 版约 10.47s 的剪辑，尾部会被切掉。专用 muzzle entity 建议 `state_time = 12.0`（或用 3s1/Ultrashort 等短版）。
8. **`sound/spth_sound.asset` 的 `hd2/...` 是明确的 bug，不是未完成迁移**：commit `0517b432`（2026-03-11 “new ship”）首次加入 8 条 `cyberstan_*` 时，文件全部放在 `sound/helldiver/`，但 `98-105` 行写成 `file = "hd2/..."`；同一提交里其它 HD2 条目都正确写 `helldiver/...`。git 全历史从未存在 `sound/hd2/` 目录；workshop 已发布版 `spth_sound.asset` 与 dev 完全相同（md5 一致）。另外 `cyberstan_idle_combat_bgm.wav` 从未被任何提交添加，但 soundeffect 已定义（`192-201` 行）并被 `gfx/models/ships/touhou_automaton_ship/touhou_automaton_ship.asset:197,215` 使用；`cyberstan_combat_bgm`（`103`、`212-221` 行）文件存在却无引用。静态检查显示当前 8 条 `cyberstan_*` 路径全部缺失。
9. **现有日志不能证明音效正常**：2026-12-24 的 4.6.2 启动只启用了 `ugc_1623423360.mod` 和 `dev_KZ_VOY.mod`，未启用本 mod（`dlc_load.json`，与 `.agent/local_handoff.md:51-74` 一致）。因此当前 `error.log` 里没有任何本 mod 音效加载/报错记录；要验证音效必须用启用 `dev_touhou.mod` 的新一次启动。
10. **PW RGS Nova 推荐落点**：音频放 `sound/weapons/`，新建 `sound/spth_pw_rgs_nova.asset`、`gfx/models/combat_items/spth_pw_rgs_nova.asset`，在 `gfx/projectiles/thxl_weapons.txt` 末尾（`2922` 行后）追加 `spth_pw_rgs_nova_ballistic`，再把目标武器（如 `common/component_templates/th_weapon.txt:119` 的 `TH_weapon_gungnir1`）的 `projectile_gfx` 从 `spth_gungnir_ballistic` 改为 `spth_pw_rgs_nova_ballistic`。充能接专用 windup entity 的 `attack`（或按“充能时长对齐到开火时刻”的 `time` 偏移），开火接专用 muzzle entity 的 `attack` 状态，近/远两层一起触发。

---

## 1. 分析范围与基线

- 游戏版本：`/home/koishi/SteamLibrary/steamapps/common/Stellaris/launcher-settings.json:3` → `Corona Borealis v4.6.2 (9281)`；`~/.local/share/Paradox Interactive/Stellaris/logs/game.log` 首行同版本。
- mod 支持版本：`descriptor.mod` → `supported_version="v4.6.*"`。
- 工作树：`dev/4.6`，HEAD `74e9d643`；本次分析不修改任何现有文件。
- 最近一次游戏加载（2026-12-24 23:01）**未启用本 mod**，只启用了 `ugc_1623423360.mod` 和 `dev_KZ_VOY.mod`（`~/.local/share/Paradox Interactive/Stellaris/dlc_load.json`）。所以：
  - 不能用它证明 cyberstan 路径正常，也不能用它验证任何新音效；
  - 启用 mod 后的 4.6.2 加载验证本身仍是待办（`.agent/HANDOFF.md:83-90`、`.agent/local_handoff.md:51-74`）。
- 反编译源码是单文件 `/home/koishi/ghidra_decompiled/stellaris4.6.2.cpp`（约 893 万行），下文的 `cpp:行号` 均指该文件。
- 下文“实测”仅指静态检查、文件/格式检查与反编译阅读；**游戏内听感与实体实际时序未实测**，相关处均标注为风险/待验证。

---

## 2. 音效资源链路：soundeffect → sound → 文件

### 2.1 三层结构与命名空间

```
entity event / 脚本 / GUI
   └─ soundeffect = "X"            （实体事件） / play_sound = { sound = X } / clicksound = "X" / show_sound = X / on_click_sound = X
        └─ soundeffect = { name = X  sounds = { sound = a  sound = b ... }  falloff/is3d/loop/... }
             └─ sound = { name = a  file = "相对 sound/ 的路径.wav"  volume/priority/always_load }
                  └─ sound/<file>
```

- **实体层只认 `soundeffect`**：本仓库与游戏 `gfx/**/*.asset` 中，实体事件的声音块全部写作 `sound = { soundeffect = 名字 [stop_on_state_change = yes/no] }`；没有直接写 `sound = { sound = 名字 }` 的用法。mod 统计 1822 处普通 `soundeffect` 引用、64 处带 `stop_on_state_change = yes`。
- **`play_sound` 脚本效果也接受 `soundeffect` 名**：反编译内建文档写作 `play_sound = myfirstsoundeffect`（`cpp:83837`）；mod 实例 `common/component_templates/th_weapon.txt:1254`（`on_hit` 中 `play_sound = { sound = touhou_time_stop_effect location = prev }`）、`events/spth_fleet_events.txt:6093-6096` 与 `6528-6531`（`touhou_hd2_orbital_barrage_incoming_effect`）。
- **GUI 也引用 `soundeffect` 名**：`interface/touhou_ext_helldiver_ui.gui:201`、`interface/touhou_toyohime_spell_word_ui.gui:631` 的 `clicksound = "hd2_stratagem_code_input_effect"`；`events/touhou_specimens_events.txt:60` 的 `show_sound = event_th_zhys`；`common/ship_sizes/th_ship.txt:184` 的 `on_click_sound = spth_select_gensokyo_fleet`。
- **`sound` 与 `soundeffect` 是两个命名空间**，允许同名，mod 里大量同名（如 `spth_stg_enemy_shot`、`cyberstan_idle_bgm`）。本文为便于 grep，推荐 sound 名带版本后缀、soundeffect 名不带版本后缀（见 §5.2）。

### 2.2 资产文件位置与自动加载

- `sound/*.asset`（如 `sound/spth_sound.asset`、`sound/spth_weapon_sounds.asset`、`sound/spth_category.asset`）与子目录 `sound/gui/*.asset` 都会被加载；mod 的 `sound/gui/spth_gui_sound_effects.asset` 就是子目录里定义 soundeffect 的实例。新增 `sound/spth_pw_rgs_nova.asset` 放在 `sound/` 下即可，**没有中央注册表**。
- `sound` 的 `file` 是相对 `sound/` 的路径：
  - 原版：`sound/sound.asset:959,973` → `file = "weapons/titan_laser_windup_01.wav"`，实际文件 `sound/weapons/titan_laser_windup_01.wav`；
  - mod：`sound/spth_weapon_sounds.asset:62-99` → `file = "weapons/spth_kappa_missile_fire_01.wav"`，实际 `sound/weapons/...`；
  - mod：`sound/spth_sound.asset:115-120` → `file = "helldiver/hd2_stratagem_code_input.wav"`，实际 `sound/helldiver/...`。
- 路径引号可写可不写（`sound/spth_sound.asset:23` 与 `:69` 各有写法），但建议统一加引号。
- 本 mod 的 `sound/` 实际目录：`ambient/`、`event/`、`gui/`、`helldiver/`、`weapons/`（`sound/spth_*` 三个 asset 在根）；**没有 `hd2/`**。

### 2.3 文件格式：WAV vs OGG（硬结论：音效用 WAV）

| 证据 | 结论 |
|---|---|
| 原版 `sound/**/*.wav`：7025 个，全部 `.wav`；格式分布：44.1k/16-bit/2ch 5438、44.1k/16-bit/1ch 1543、44.1k/24-bit/2ch 44；`ogg` 为 0 | 原版音效只用 WAV，且以 44.1 kHz、16-bit 为主 |
| mod `sound/**/*.wav`：47 个，全部 `.wav`，0 个 `.ogg`；格式更杂（24 个 44.1k/16/2ch，12 个 48k/16/2ch，3 个 22.05k/8/2ch，2 个 22.05k/16/1ch，2 个 22.05k/8/1ch，1 个 44102Hz/16/2ch，1 个 48k/16/1ch，1 个 44.1k/16/1ch，1 个 22.05k/16/2ch） | mod 历史文件格式不统一；新音频应回归原版标准 |
| 运行时音效加载调用 `SDL_LoadWAV_RW_DEFAULT`（`cpp:8155894`）；`SDL_LoadWAV_RW_REAL` 按 RIFF/WAVE 读取（`cpp:7787270-7787770`，RIFF 校验见 `7787459`、`7787487`）；失败日志 `Failed to load audio "%s". SDL Error: "%s"`（`cpp:8155909`） | 音效走 WAV（RIFF/WAVE）解码；OGG 交给 `SDL_LoadWAV` 会报 “not a Waveform file”/无法识别 |
| 加载后统一 `SDL_BuildAudioCVT_DEFAULT(..., S16, 2, 44100)`（`cpp:8155894` 后文）；非 44.1 kHz 会提示 `For best performance and quality sound files should be in %.1fkHz (%s)`（`cpp:8155927`） | 推荐 16-bit PCM、44.1 kHz、立体声；其它采样率/位深可播放但会被转换并可能产生警告 |
| OGG/Vorbis 相关符号是 `ov_clear`/`vorbis_*`（`cpp:8712070` 起），原版 `music/` 目录才是 `.ogg`；`music/` 与 `sound/` 是两套系统 | **OGG 只用于音乐（`music/`），不要用于武器音效** |
| mod 打包代码把 `.mp3/.dds/.ogg` 归一类、`.wav` 归一类（`cpp:7306143`、`7306145`、`7306158`） | 这只是 mod 打包分类，不代表运行时音效支持 OGG |

**新音频要求（建议写入制作流程）**：
- 容器：RIFF/WAVE，Codec = PCM（`pcm_s16le`），**16-bit**，**44100 Hz**，**2 声道**（单声道可播放，但立体声与原版武器音效一致）。
- 峰值 ≤ -1 dBFS，避免削波（原版 titan 音效峰值 0 dBFS，已接近上限，不要把新素材也推到 0 dBFS）。
- 首尾去静音；开火音的主瞬态对齐文件开头（t≈0）；充能音末尾在开火前收尾（可做短淡出）。
- 转换示例（以 task-3 产物为输入；具体源格式以 `.agent/HD2_AUDIO_EXTRACTION.md` 为准）：
  ```bash
  ffmpeg -i input.wav -ac 2 -ar 44100 -c:a pcm_s16le -sample_fmt s16 output.wav
  # 查看响度/峰值/削波
  ffmpeg -hide_banner -nostats -i output.wav -filter_complex ebur128=peak=true -f null -
  # 裁切充能段（示例：从 0 秒起取 1.6 秒，末尾 40ms 淡出）
  ffmpeg -i input.wav -ss 0 -t 1.6 -af "afade=t=in:st=0:d=0.05,afade=t=out:st=1.55:d=0.05" -ac 2 -ar 44100 -c:a pcm_s16le charge.wav
  ```
- 体积参考：44.1k/16-bit/立体声约 176.4 KB/s；1.5s ≈ 265 KB，3.2s ≈ 565 KB，4.4s ≈ 776 KB，10.47s ≈ 1.85 MB。不要把四个版本+分段全部塞进仓库，只放最终采用文件即可（未采用的放 `.local/`，已被 `.gitignore` 忽略）。

### 2.4 `soundeffect` / `sound` 常用字段

**`sound` 块（文件级）**

| 字段 | 示例/取值 | 说明与证据 |
|---|---|---|
| `name` | `"titan_laser_fire_01"` | sound 命名空间名 |
| `file` | `"weapons/xxx.wav"` | 相对 `sound/` 的 WAV 路径；缺失会报 `Could not find sound file '%s' for '%s' in %s`（`cpp:7263389`）等 |
| `volume` | `0.9`（原版 `sound.asset:973-984`） | 文件级增益；与 soundeffect 的 `volume` 叠加（最终增益为乘法/叠加后的结果，具体以引擎混音为准） |
| `priority` | `3000`（原版 titan 开火 `sound.asset:973-992`） | 语音抢占优先级；原版 titan 开火 3000、windup 300；mod 现有自定义音效未写。可选 |
| `always_load` | `no`（mod `spth_weapon_sounds.asset:77-99` 的命中音） | 是否常驻内存；武器开火音建议默认（不写），长素材可考虑 `no` |

**`soundeffect` 块（播放级）**

| 字段 | 原版/典型值 | 说明与证据 |
|---|---|---|
| `name` | `titan_laser_fire_01` | soundeffect 命名空间名；重复定义报 `Sound effect with name '%s' already added`（`cpp:8138202`） |
| `sounds = { sound = ... }` | 1 个或多个 | 多个 sound 每次随机选一个播放（原版 `laser_fire` 6 个，`soundeffects.asset:2306-2320`；mod `spth_kappa_missile_fire` 2 个，`spth_weapon_sounds.asset:114-126`）。**不同长度的剪辑不要放进同一个列表**，否则会随机播到不同长度 |
| `falloff` | `"falloff_weapons_xl"` / `"falloff_weapons_distance"` / `"falloff_weapons_close"` / `falloff_fleet` | 衰减曲线名，定义在游戏 `sound/falloff.asset`（mod 未覆盖）。武器斜线：`falloff_weapons_xl` 50–4000（`falloff.asset:98-103`）、`falloff_weapons_close` 50–2500（`91-97`）、`falloff_weapons_distance` 800–20000 线性（`84-90`）、`falloff_fleet` 200–700 线性（`52-59`）。缺失报 `Missing sound effect falloff: %s`（`cpp:8138259`） |
| `is3d` | `yes` / `no` | 是否 3D 定位。武器音效 `yes`；UI/全局音乐 `no` |
| `max_audible` | `1`–`4`（原版大量 1–4：`laser_fire` 4、`railgun_fire` 3，`soundeffects.asset:2306-2320`、`2807-2825`；mod 自定义武器 3–4） | 同名 soundeffect 同时可闻实例上限；超过时按 `max_audible_behaviour` 处理 |
| `max_audible_behaviour` | `fail`（原版 1533 处全为 `fail`；`silent` 也支持，解析见 `cpp:7266875-7266890`） | 超过 `max_audible` 时放弃新实例（`fail`）或静默；武器建议 `fail` 防爆音 |
| `loop` | `yes` / `no` | 循环；舰船 BGM、windup 尾段、missile idle 等用 `yes`；单次开火/命中用 `no` |
| `fade_in` / `fade_out` | 秒；原版 titan windup `0.15/0.15`（`soundeffects.asset:2916-2928`），titan 开火 `fade_out = 0.2`（`2943-2952`） | 淡入/淡出。**不要照抄现有 HD2 效果里的 `fade_in = 4` / `fade_out = 2`**（`spth_sound.asset:438-452`），那是 4 秒级环境/战略音，套到 1.5–3 秒武器开火上会明显发虚 |
| `volume` | `0.3`–`0.9` | soundeffect 级增益；见 §2.5、§5.6 |
| `volume_random_offset` | `{ -0.05 0.05 }` / `{ 0.0 0.15 }` | 播放时音量随机偏移；原版武器常用 `{0.0 0.15}`（`soundeffects.asset:2306+`）或 `{-0.05 0.05}`（`1446` 等） |
| `looping_volume_random_offset` | `yes`（配合 `volume_random_offset`） | 循环时每轮重新取随机音量；循环 BGM 常用（mod `spth_sound.asset:129-130`） |
| `delay_random_offset` | `{ 0.0 0.5 }`（原版开火/命中）或 `{ 0.0 0.15 }`（mod 自定义武器） | 播放延迟随机；**开火主音不要设大延迟**，否则与枪口粒子错位；远层/充能可小范围 |
| `looping_delay_random_offset` | `yes` | 循环时每轮随机延迟 |
| `playbackrate_random_offset` | `{ -5.0 5.0 }` / `{ -1.0 1.0 }` / `{ 0.0 -2.05 }`（原版远层，`soundeffects.asset:1628-1660` 等） | 播放速率/音高随机偏移；原版远层广泛用 `{ 0.0 -2.05 }`，mod HD2 效果也沿用了它（`spth_sound.asset:448` 等）。近层开火建议小幅（如 `{-1.0 1.0}`）或 0 |
| `looping_playbackrate_random_offset` | `yes` | 循环时每轮随机音高（原版环境循环用，如 `soundeffects.asset:1027-1028`） |
| `random_sound_when_looping` | `no`（原版 `amb_battleship_hum`） | 循环时是否随机切 `sounds` 列表条目；mod 未使用 |
| `prevent_random_repetition` | 原版 910 处 | 随机列表避免连续重复；mod 未使用，可选 |
| `stop_on_state_change` | 写在实体事件的声音块内，不是 soundeffect 字段 | 见 §3.1；用于 BGM/长束流等 |

> 统计：原版 `soundeffects.asset` 共 2969 个 soundeffect、`sound.asset` 6033 个 sound；mod 共 50 个 soundeffect、47 个 sound（静态解析结果）。mod 已使用字段几乎覆盖原版核心字段，未使用 `prevent_random_repetition`、`weighted_sound`、`random_sound_when_looping` 等高级项。

### 2.5 原版与 mod 的武器音效约定（重点）

1. **“近层 + 远层”双层**：Gungnir 当前使用的原版 titan laser 模板就是典型：
   - 近层：`titan_laser_fire_01/02/03`，`falloff = "falloff_weapons_xl"`，`is3d = yes`，`max_audible_behaviour = fail`，音量 0.7/0.6/0.5，`fade_out = 0.2`（原版 `soundeffects.asset:2943-2974`）；对应文件 `sound/weapons/titan_laser_fire_0*.wav`，sound 层再乘 0.9/0.75/0.75（`sound.asset:973-992`）。
   - 远层：`distance_titan_laser_fire_01/02/03`，`falloff = "falloff_weapons_distance"`，`max_audible_behaviour = fail`，音量 0.35，`fade_out = 0.2`（原版 `soundeffects.asset:2272-2303`）。
   - Gungnir 在实体事件里把近层和远层成对播放（`spth_danmuku.asset:128-135`）。
   - mod 自定义武器同样遵循：`spth_kappa_missile_hit`（`falloff_weapons_close`，音量 0.5）与 `spth_kappa_missile_hit_distance`（`falloff_weapons_distance`，音量 0.25）（`sound/spth_weapon_sounds.asset:127-152`）；开火用 `spth_kappa_missile_fire`（`falloff_weapons_close`）+ 原版 `distance_missile_fire`（`gfx/models/ships/AGS_Ships/_AGS_Weapons.asset:96-103`）。
2. **windup 三段**：原版 `titan_laser_windup_entity`（游戏 `gfx/models/combat_items/_xl_weapon_entities.asset:851-924`）：
   - `attack` 0.8s（`looping = no`）→ `attack_2` 0.6s → `attack_3` 0.4s（**`looping = yes`**）；`attack` 触发 `titan_laser_windup_02`，`attack_3` 触发循环音 `titan_laser_windup_01`。
   - mod Gungnir 完全继承这个三段时长，但把 `attack_3` 改成 `looping = no`，且 sound 分别用 `titan_laser_windup_02`（`attack`）与 `titan_laser_windup_01`（`attack_3`）（`spth_danmuku.asset:139-160`）。
   - mod 另有更简单的 windup 模板：`th_gravity_cannon_*_windup_entity` 用单状态 `looping = yes state_time = 0.8` + 循环音 `dragon_breath_windup`（`spth_danmuku.asset:1656-1679`）；这正是“循环充能直到开火”的做法，适合更长的 windup。
3. **音量与层叠**：Gungnir 的 3 个近层 + 3 个远层是**同时触发**的（`trigger_once = yes`），整体响度明显高于单个层；如果新素材本身是成品混音，**不要复制成 3 层**。新方案只播 1 个近层 + 1 个远层（或 1 个近层），音量需按 A/B 重新校准（§5.6）。
4. **随机化**：原版开火普遍带 `delay_random_offset = {0.0 0.5}`、`volume_random_offset = {0.0 0.15}`（如 `laser_fire`、`railgun_fire`、`mass_driver_fire`，`soundeffects.asset:2306-2330`、`2807-2825`）；`playbackrate_random_offset` 可选。mod 自定义武器使用更小的延迟 `{0.0 0.15}` 和 `{0.0 -1.0}`（`spth_weapon_sounds.asset:10-14`）。新方案建议开火不加延迟（或 ≤0.05s），以防与枪口粒子/命中错位；充能可加极短随机延迟或不加。
5. **`max_audible`**：原版 titan 开火未写 `max_audible`、只写 `max_audible_behaviour = fail`；`laser_fire` 是 4，`railgun_fire` 是 3；mod 自定义武器是 3–4。新方案建议近层 2、远层 1、充能 2（Gungnir 多槽位/多舰同时开火时避免堆叠）。
6. **循环音**：`loop = yes` 用于 BGM（cyberstan）、环境（`spth_missile_idle`，`falloff_fleet`，volume 0.2，`spth_weapon_sounds.asset:101-113`）、windup 尾段（`titan_laser_windup_01`，fade_in/out 0.15）。若充能素材短于 windup，应做可循环版本或按 §5.5 对齐触发时刻。
7. **`is3d = no`**：只用于 UI/全局提示（如 `spth_select_gensokyo_fleet`，`spth_sound.asset:343-357`）；武器音效全部 `is3d = yes`。

### 2.6 category 与压缩器

- `category` 仅用于分组与压缩器/混音总线；**不是播放的必要条件**。证据：
  - 现有自定义武器音效 `spth_kappa_missile_fire/hit/hit_distance`（`sound/spth_weapon_sounds.asset:114-152`）、`spth_missile_idle`、HD2 效果等均不在 `sound/spth_category.asset` 的列表里，但被实体/脚本引用、静态链路完整（本次未启用 mod 实测，不能据此断言“已听感验证”，但现有工程就是这样组织的）。
  - `AudioCategoryCreate` 按名字查找已有 category，找不到才新建（`cpp:8146576-8146681`）；之后 `AudioSoundEffectSetCategory` 绑定（`cpp:7264116-7264135`）。未绑定的 soundeffect 只是没有 category 处理。
- `sound/spth_category.asset` 的现状：
  - `Effects` category：`4-23` 行，含 4 个 event 音效 + 压缩器；
  - `Weapon` category：`24-42` 行，`soundeffects` 列表 `27-32` 行仅 4 个 `spth_stg_enemy_shot` / `spth_th15_*`；压缩器 `33-41` 行：`pregain = 8.0`、`postgain = -10.5`、`ratio = 10.0`、`threshold = -20.0`、`attacktime = 0.500`、`releasetime = 0.02`。
- **重要副作用（依赖加载顺序）**：因为 `Weapon` 与原版 `sound/category.asset` 的 `Weapon` 同名，`AudioCategoryCreate` 会复用原版 category（`cpp:8146594` 查已有 category）并只要 `compressor.enabled` 就应用 mod 的压缩器参数（`cpp:8146642-8146658` 对复用/新建的 category 都会执行）。若 mod 的 `sound/spth_category.asset` 在本体 `sound/category.asset` 之后加载（通常如此），mod 的压缩器会作用到**所有**原版 `Weapon` category 声音（包括 Gungnir 正在用的 titan laser）；若加载顺序相反，则可能被本体参数覆盖。实际以游戏内听感和加载顺序为准；这是既有行为，不是本次引入的。
- 因此对新 PW 声音的建议：
  - **不新建同名 category，也不要复制粘贴一份 `Weapon` category 定义**。
  - 想让新开火音与现有 Gungnir 声音走同一压缩/混音：把 `spth_pw_rgs_nova_charge`、`spth_pw_rgs_nova_fire`、`spth_pw_rgs_nova_fire_distance` 追加到 `sound/spth_category.asset:27-32` 的 `Weapon` 列表（例如在 `31` 行后、`32` 行 `}` 前加三行）。这不会改变压缩器本身，只把新 soundeffect 加入该 category。
  - 想先避免全局压缩的影响：保持不注册（和 `spth_kappa_missile_*` 一样），用 `volume` 手动校准，并 A/B 对比旧 Gungnir。
  - 若之后要独立压缩，可新建一个**不重名**的 category（如 `SPTH_PW_RGS_NOVA`），但会与 Gungnir 旧音效压缩不一致，不优先。

---

## 3. 实体/投射物/武器链路

### 3.1 `entity` 状态机与事件字段语义

以 `gfx/models/combat_items/spth_danmuku.asset` 内的 Gungnir 实体和原版 `_xl_weapon_entities.asset` 为样本，语义如下：

| 字段 | 语义 | 证据/例子 |
|---|---|---|
| `entity = { name = ... }` | 实体定义；被 `projectile_gfx` 的 `entity` / `muzzle_flash_entity` / `windup_entity` / `hit_entity` 或 `attach` 引用 | `spth_danmuku.asset:119-160`；`thxl_weapons.txt:1019-1023` |
| `default_state` | 创建时进入的状态名 | `spth_danmuku.asset:122,142` |
| `get_state_from_parent = no` | 不继承父舰船的战斗/动画状态，使用自身状态机 | Gungnir 全部写 `no`（`122,142`）；原版 titan 同样（`_xl_weapon_entities.asset:853-854`） |
| `state = { name = X ... }` | 一个状态；按 `state_time` 计时；可按 `next_state` 转移；`looping = yes` 时循环/保持 | `spth_danmuku.asset:124-136,144-158` |
| `state_time` | 状态持续时间（秒）；`looping = no` 时结束后回收/结束 | 原版/长状态示例：`_xl_weapon_entities.asset:856`（0.8）、`1237`（7.0）；muzzle 的 7.0 是历史值 |
| `next_state` | 当前状态时间到后进入的下一个状态；不写则结束 | Gungnir `attack → attack_2 → attack_3`（`145,150`） |
| `looping` | 状态是否循环；`yes` 时实体保持存活并循环，直到外部销毁 | 原版 `attack_3 looping = yes`（`_xl_weapon_entities.asset:902`）；mod Gungnir `looping = no`（`155`） |
| `start_event = { ... }` | 状态切换时立即执行，不需要 `time`；用于状态起始效果 | 日志提示：“start_events are executed on state change, you don't need to have "time = x"”（`cpp:7349217`）；实例：automaton 舰船 BGM（`touhou_automaton_ship.asset:47`）、原版 `gfx/models/effects/psionic_auras/_psionic_auras_entities.asset:8` |
| `event = { time = T ... }` | 状态内相对时间 T 秒触发；T=0 即状态开始 | Gungnir 粒子事件 `time = 0`（`spth_danmuku.asset:126`）；延迟音效示例 `th_combat_effects.asset:505`（`time = 2.5`） |
| `trigger_once = yes` | 该事件只触发一次（否则可能在状态持续期间反复触发/每帧触发）；**声音事件必须加** | Gungnir 所有声音事件（`128-135,146,156`）；粒子事件常不加（`126`） |
| `sound = { soundeffect = X [stop_on_state_change = yes/no] }` | 声音事件；`soundeffect` 可以是带引号或不带引号的 soundeffect 名；`stop_on_state_change = yes` 表示状态切换时停止该声音（循环 BGM/巨像光束常用） | 原版 `_apocalypse_weapon_entities.asset:1158`；mod `touhou_automaton_ship.asset:47`、`th_combat_effects.asset:505-510,636` |
| `particle = ...` / `keep_particle = yes` | 粒子名 / 事件后保留粒子；与声音无关，可原样保留以维持视觉一致 | `spth_danmuku.asset:126-127,147` |
| `node = ...` / `use_parent_nodes = yes` | 指定挂点；用父舰船挂点还是实体自身挂点 | 原版 titan windup 用 `use_parent_nodes = yes`（`_xl_weapon_entities.asset:859+`）；Gungnir 无 locator，声音跟随实体位置 |
| `chance` / `time_offset` / `if_current_state` | 状态随机选择/偏移；用于舰船/雷区等，不用于本方案 | `touhou_automaton_ship.asset:40-46`、`spth_danmuku.asset:1684+` |
| `scale` | 视觉缩放；不影响声音 | Gungnir `scale = 0.5`（`137,159`） |

**事件里声音写法**：统一 `event = { trigger_once = yes sound = { soundeffect = "..." } }`。若在同状态安排多个声音层（近/远），写多个 `event` 即可（Gungnir 就是 6 个 event 同时触发，`128-135`）。`trigger_once` 与 `time` 可同时写（如 `th_combat_effects.asset:505`：`trigger_once = yes time = 2.5`），表示在状态开始后 2.5s 触发一次。

### 3.2 Gungnir / Spark 相关实体时间线

| 实体 | 状态与时长 | 声音事件（当前） | 定义 |
|---|---|---|---|
| `spth_gungnir_windup_entity` | `attack` 0.8s → `attack_2` 0.6s → `attack_3` 0.4s（均 `looping = no`，共 1.8s） | `attack`：`titan_laser_windup_02`；`attack_2`：无（原注释掉了 `titan_laser_windup_02`）；`attack_3`：`titan_laser_windup_01`（loop 音，fade 0.15/0.15） | `spth_danmuku.asset:139-160` |
| `spth_gungnir_muzzle_flash_entity` | `attack` 7.0s（`looping = no`） | 同时触发 6 个声音：近 `titan_laser_fire_01/02/03` + 远 `distance_titan_laser_fire_01/02/03` | `spth_danmuku.asset:119-138` |
| `spth_spark_muzzle_flash_entity` / `spth_spark_windup_entity` | 同上（7.0s / 0.8+0.6+0.4） | 同上（titan laser 家族） | `spth_danmuku.asset:224-265` |
| `spth_yuzhu_muzzle_flash_entity` / `spth_yuzhu_windup_entity` | 同上 | 同上（titan laser 家族） | `spth_danmuku.asset:266-305` |
| `spth_gungnir_bullet` | `idle` 循环（无 `state_time`） | 弹体 `plasma_fire` + `distance_plasma_fire` | `spth_danmuku.asset:161-181` |
| `spth_gungnir_bullet_extra_large` / `_titanic` | `idle` 循环 | 同上 | `spth_danmuku.asset:182-223` |
| 原版 `titan_laser_windup_entity` | `attack` 0.8 → `attack_2` 0.6 → `attack_3` 0.4（**looping = yes**） | `attack`：`titan_laser_windup_02`；`attack_3`：`titan_laser_windup_01` | 游戏 `_xl_weapon_entities.asset:851-924` |
| 原版 `titan_laser_muzzle_entity` | `idle` 7.0s（`looping = no`） | 6 个 titan laser 近/远声音 | 游戏 `_xl_weapon_entities.asset:1233-1249` |

**观察**：mod 的 Gungnir 声音方案是“完全复用原版 titan laser 音效，只是换成 Gungnir 实体”；所以“换成 PW RGS Nova 声音”本质上就是把实体事件里的 `soundeffect` 名称换掉，其余结构照搬即可。

### 3.3 `projectile_gfx` 绑定与完整影响面

**绑定方式**：`gfx/projectiles/thxl_weapons.txt` 中每个 `projectile_gfx_* = { name = ...; muzzle_flash_entity = ...; windup_entity = ...; entity = ...; hit_entity = ... }`。武器模板通过 `projectile_gfx = "名字"` 引用，引擎据此在开火时生成 `muzzle_flash_entity`（生成/回收见 `cpp:5025540-5025590`）；`windup_entity` 由同一 projectile_gfx 声明并在开火前驱动蓄力（原版 titan laser 示例：游戏 `gfx/projectiles/xl_weapons.txt:269-270`；本次未在反编译中直接定位到 windup 实体的生成函数，按原版与 mod 现有行为描述）。

**当前引用 `spth_gungnir_*` / `spth_spark_*` 的 13 个 `projectile_gfx`**（`gfx/projectiles/thxl_weapons.txt`）：

| 行（块） | projectile_gfx 名 | muzzle_flash_entity | windup_entity | 备注 |
|---|---|---|---|---|
| 1–44 | `th_gungnir1` | `spth_gungnir_muzzle_flash_entity`（6 行） | `spth_gungnir_windup_entity`（7 行） | 动能；crisis 武器用 |
| 45–88 | `th_gungnir2` | 同（50 行） | 同（51 行） | titanic 动能 |
| 89–135 | `th_spark` | 同（95 行） | 同（96 行） | 15 个 weapon 模板共用 |
| 136–179 | `th_spark_extra` | 同（142 行） | 同（143 行） | |
| 180–224 | `th_spark_titanic` | 同（186 行） | 同（187 行） | |
| 1013–1031 | `spth_gungnir_ballistic` | 同（1019 行） | 同（1020 行） | 弹体 `spth_gungnir_bullet`（1023 行）；8 个模板 |
| 1032–1050 | `spth_gungnir_extra_ballistic` | 同（1038 行） | 同（1039 行） | 弹体 extra_large；当前 0 个模板引用 |
| 1051–1069 | `spth_gungnir_titanic_ballistic` | 同（1057 行） | 同（1058 行） | 弹体 extra_large；当前 0 个模板引用 |
| 1288–1330 | `makai_butterfly_titanic_laser` | `spth_reimu_fantasia_muzzle_flash_entity`（1294） | `spth_gungnir_windup_entity`（1295） | 仅共享 windup |
| 1332–1375 | `makai_butterfly_extra_large_laser` | 同上（1338） | 同上（1339） | 仅共享 windup |
| 1377–1420 | `lunar_capital_weapon_titanic_laser` | 同上（1384） | 同上（1385） | 仅共享 windup |
| 1422–1464 | `lunar_capital_weapon_extra_laser` | 同上（1428） | `spth_spark_windup_entity`（1429） | 仅共享 windup |
| 1466–1508 | `lunar_capital_weapon_extra_laser_alt` | 同上（1472） | `spth_spark_windup_entity`（1473） | 仅共享 windup |

**额外直接引用**：
- `spth_gungnir_muzzle_flash_entity` 被 `gfx/models/ships/megastructures/spth_precursor_mega/forerunner_key_ship.asset:100` 直接 `attach = { muzzle_root = spth_gungnir_muzzle_flash_entity }`（另 `77` 行是注释）。**改这个实体会连带巨构视觉/声音。**
- `spth_gungnir_bullet` 被 `spth_gungnir_ballistic` 引用（`thxl_weapons.txt:1023`）；`_extra_large` 被 1042、1061 行引用。

**使用这些 `projectile_gfx` 的 weapon 模板（静态映射，共 41 个唯一 key；下列行号为对应 `weapon_component_template` 块起始行，`projectile_gfx` 行另注）**：

- `th_gungnir1`：`spth_crisis_extra_kinetic_weapon`（`spth_crisis_weapons.txt:165`，pg 在 193 行）、`touhou_missing_texture_comp_t`（`spth_event_components.txt:1939`，pg 1946）
- `th_gungnir2`：`spth_story_crisis_titan_kinetic_weapon`（`spth_crisis_weapons.txt:30`，pg 61）、`th_alice_phantom_weapon`（`spth_event_components.txt:1049`，pg 1081）
- `th_spark`（15 个）：`SMALL/MEDIUM/LARGE_th_weapon_spark`（`th_weapon.txt:288/343/398`）、`spth_story_crisis_titan_energy_weapon`（`spth_crisis_weapons.txt:75`）、`spth_story_crisis_titan_generic_weapon`（120）、`spth_story_crisis_extra_energy_weapon`（207）、`spth_story_crisis_extra_generic_weapon`（249）、`ag_psionic_mutation_weapon_spark`（`spth_ag_weapons.txt:147`）、`SMALL/MEDIUM/LARGE_th_weapon_spark_non_genso`（`touhou_non_genso_parts.txt:274/329/384`）、`th_mutation_weapon_spark_EX_LARGE/LARGE/MEDIUM/SMALL`（`spth_mutation_weapon_components.txt:570/584/598/612`）
- `th_spark_extra`（2 个）：`TH_weapon_spark`（`th_weapon.txt:453`）、`TH_weapon_spark_non_genso`（`touhou_non_genso_parts.txt:29`）
- `th_spark_titanic`（2 个）：`TH_weapon_spark1`（`th_weapon.txt:521`）、`TH_weapon_spark1_non_genso`（`touhou_non_genso_parts.txt:91`）
- `spth_gungnir_ballistic`（8 个）：`th_test_wpn_flag_only`（`th_weapon.txt:1`）、`th_test_wpn_modifier_only`（56）、`TH_weapon_gungnir1`（112，pg 119）、`TH_weapon_gungnir2`（204，pg 211）、`TH_weapon_gungnir_large`（259，pg 266）、`touhou_animal_realm_titanic_1`（3660，pg 3669）、`TH_weapon_gungnir1_non_genso`（`touhou_non_genso_parts.txt:134`，pg 141）、`TH_weapon_gungnir2_non_genso`（223，pg 230）
- `makai_butterfly_titanic_laser`（2）：`th_yuyuko_butterfly_titanic_makai`（`th_weapon.txt:3693`）、`..._alt`（4058）；`makai_butterfly_extra_large_laser`（2）：`th_yuyuko_butterfly_extra_makai`（3722）、`..._alt`（4093）
- `lunar_capital_weapon_titanic_laser`（2）：`th_toyohime_weapon_instant_kill`（`th_weapon.txt:2423`）、`..._alt`（2456）；`lunar_capital_weapon_extra_laser`（2）：`th_toyohime_weapon_titanic`（2488）、`..._alt`（2578）；`lunar_capital_weapon_extra_laser_alt`（2）：`th_toyohime_weapon_extra_large`（2534）、`..._alt`（2628）
- `spth_gungnir_extra_ballistic` / `_titanic_ballistic`：当前 0 个模板引用（预留）。

**结论**：如果直接修改 `spth_gungnir_muzzle_flash_entity`，影响 31 个武器模板；只改 `spth_gungnir_windup_entity` 影响 37 个模板（含 3 个 Makai/Lunar 光束）；两者都改仍为 37 个模板。若再改 `spth_spark_windup_entity`（2 个 Lunar 光束），并集为 41 个模板 / 13 个 `projectile_gfx` / 1 个巨构 attach。如果只改 `spth_gungnir_ballistic`，影响 8 个模板（含 2 个测试武器、2 个 non-genso、crisis 之外的主线 Gungnir 等）；如果只改 `TH_weapon_gungnir1` 的 `projectile_gfx`，影响 1 个模板。**推荐后者 + 新 projectile_gfx + 新实体。**

### 3.4 生命周期、截断与时序风险

1. **muzzle 实体会被 `state_time` 回收**：开火代码在生成 muzzle 实体后调用 `CEntityGarbageCollector::DestroyInstanceOnStateDone`（`cpp:5025540-5025590`，`GetMuzzleFlashEntity` 见 `5026739-5026772`；`DestroyInstanceOnStateDone` 定义见 `4170384-4170432`）。因此 `state_time` 必须大于挂在它上面的声音时长，否则尾音会被切。
   - 现有 Gungnir muzzle `state_time = 7.0`（`spth_danmuku.asset:125`），原版 titan 也是 7.0。
   - 原版 `titan_laser_fire_01.wav` 时长 3.82s、`fire_02` 2.05s、`fire_03` 2.79s、`distance_titan_laser_fire_01` 5.25s（静态测量），都在 7s 内。
   - task-3 初步估算 pristine 版约 10.47s；若用作开火音且实体会被 7s 回收，尾音会被切。**建议专用 muzzle entity 的 `state_time = 12.0`**（或用 3s1/Ultrashort 等短版，7.0 足够）。
2. **windup 实体时序**：
   - Gungnir windup 的 0.8+0.6+0.4=1.8s 是“实体自身状态时长”；vanilla 的 `attack_3` 是 `looping = yes`，可一直保持到开火；mod Gungnir 是 `looping = no`。
   - 另一方面，`TH_weapon_gungnir1` 的 `windup` 由 inline script 计算：`spth_component_attributes`（`common/inline_scripts/ship_components/spth_component_attributes.txt:5-8`）乘 `touhou_generic_scale_windup_extra_large_factor`；对应变量 `spth_common_kinetic_extra_large_windup_min = 13.0`、`_max = 39.0`（`common/scripted_variables/spth_component_variables.txt:219-220`）、`touhou_generic_scale_windup_extra_large_factor = 1.2`（同文件 `2379`）→ 面板 `windup` ≈ 15.6–46.8。原版 TITAN_LASER 模板没有写 `windup`（游戏 `00_weapons_extra_large.txt:599+`），因此**不能仅凭字面把 `windup` 数值等价为秒**。
   - 由此得到两个重要结论：
     - 不要依赖“改 windup entity 的 `state_time`”来延迟实际开火；开火时机由武器/引擎决定。若要让充能声音正好在开火瞬间结束，必须实测“windup 实体开始 → 实际开火”的时间 T，再按 §5.5 的 `time` 偏移对齐；或把 `attack_3` 设为 `looping = yes` + 循环充能，让实体保持到开火。
     - 现有 0.8/0.6/0.4 是可靠的**视觉/音效骨架**（与 vanilla 一致），新方案优先沿用；把 `attack_3` 从 `looping = no` 改为 `looping = yes` 是对齐 vanilla 的低风险修正（如果实测 windup 明显长于 1.8s）。
3. **`trigger_once` 与 `time`**：声音必须 `trigger_once = yes`，避免状态内重复触发；延迟要用 `time = T`，不是 `delay_random_offset`（后者是声音系统随机延迟）。
4. **`stop_on_state_change`**：只有显式写 `yes` 才会在状态切换时停止（原版巨像光束 `_apocalypse_weapon_entities.asset:1158`、mod HD2 轨道轰炸 `th_combat_effects.asset:636` 与 Star Eater `:505-510`）；Gungnir 现有 windup/muzzle 都没写。若在 windup 上放循环充能，且状态会在开火前切换，考虑加 `stop_on_state_change = yes`（或确保实体在开火时销毁）。
5. **声音位置**：muzzle/windup 实体挂载在武器节点上，声音由实体位置做 3D 定位（`falloff` 生效）。不要用 `is3d = no` 的全局音做武器开火，否则无论镜头多远都一样响。

### 3.5 其他把音频变成“武器特效”的机制（选型）

| 场景 | 机制 | 现成例子 | 是否适合本任务 |
|---|---|---|---|
| **普通武器每次开火/充能** | `projectile_gfx.muzzle_flash_entity` / `windup_entity` → entity event → soundeffect | Gungnir（`spth_danmuku.asset:119-160`）、Kappa 导弹（`_AGS_Weapons.asset:96-103`） | **推荐（M1）** |
| 单次脚本化大特效/超武/战略技能 | `ambient_object` + 多状态 entity（`state_time` + `time` 多段）或 `play_sound = { sound = X location = ... }` | `touhou_leader_master_spark_effect`（`th_combat_effects.asset:493-527`，状态 `default` 0–10s + `explosion` 15s，多个 `time` 事件）；`touhou_makai_magic_laser_effect`（529+）；HD2 轨道轰炸（`touhou_amibent_objects.txt:1-6`、`th_combat_effects.asset:630-640`、`events/spth_fleet_events.txt:6528-6531`） | 若 PW 音频用于“长蓄力+单次超武”而非每发普通武器，可考虑；需要脚本挂钩，非自动每发 |
| 舰船状态/BGM | 舰船 entity 的 `start_event` + `stop_on_state_change = yes` + 循环 soundeffect | cyberstan/automaton（`touhou_automaton_ship.asset:47,73,99,125,152,179,197,215`） | 本任务不是 BGM；但遗留 bug 涉及此机制 |
| UI 音效 | GUI `soundeffect` + `clicksound` / `show_sound` / `on_click_sound` | `interface/touhou_ext_helldiver_ui.gui:201`、`events/touhou_specimens_events.txt:60`、`common/ship_sizes/th_ship.txt:184` | 不适合武器开火 |
| 命中音/弹体循环音 | `projectile_gfx.hit_entity` / 弹体 entity 的 `idle` 事件 | Gungnir 子弹 `plasma_fire`（`spth_danmuku.asset:161-181`）、命中 `adv_kinectic_hit`（`37-47`） | 若只换开火/充能，保留不动；要换命中/弹体音再单独改 |

> 注意：武器模板**没有 `on_fire` 钩子**（全仓库与游戏模板中未发现 `on_fire =`，只有 397 处 `on_hit`）；`on_hit` 可 `play_sound`（`th_weapon.txt:1254`），但那是命中/脚本触发，不适合做每发开火音。**每发开火/充能只能走实体事件。**

---

## 4. 现有 HD2 音频接入遗留问题（重要）

### 4.1 `cyberstan_*` 的 `hd2/` 路径

`sound/spth_sound.asset:98-105`：

```text
98:  sound = { name = "cyberstan_idle_bgm"        file = "hd2/cyberstan_idle_bgm.wav" volume = 1.0 }
99:  sound = { name = "cyberstan_idle2_bgm"       file = "hd2/cyberstan_idle2_bgm.wav" volume = 1.0 }
100: sound = { name = "cyberstan_idle_city_bgm"   file = "hd2/cyberstan_idle_city_bgm.wav" volume = 1.0 }
101: sound = { name = "cyberstan_idle_combat_bgm" file = "hd2/cyberstan_idle_combat_bgm.wav" volume = 1.0 }
102: sound = { name = "cyberstan_idle_moving_bgm" file = "hd2/cyberstan_idle_moving_bgm.wav" volume = 1.0 }
103: sound = { name = "cyberstan_combat_bgm"      file = "hd2/cyberstan_combat_bgm.wav" volume = 1.0 }
104: sound = { name = "cyberstan_heavy_engage_bgm" file = "hd2/cyberstan_heavy_engage_bgm.wav" volume = 1.0 }
105: sound = { name = "cyberstan_vox_engage_bgm"  file = "hd2/cyberstan_vox_engage_bgm.wav" volume = 1.0 }
```

- 实际文件在 `sound/helldiver/`：`cyberstan_combat_bgm.wav`、`cyberstan_heavy_engage_bgm.wav`、`cyberstan_idle2_bgm.wav`、`cyberstan_idle_bgm.wav`、`cyberstan_idle_city_bgm.wav`、`cyberstan_idle_moving_bgm.wav`、`cyberstan_vox_engage_bgm.wav`（7 个）。
- `file` 相对 `sound/`，所以这 8 条会被解析为 `sound/hd2/...`，全部不存在。
- 静态检查（解析 mod sound 定义并检查 `sound/<file>`）结果：**mod 全部 47 个 sound 中，只有这 8 个路径缺失**；其它 HD2 条目（`spth_sound.asset:115-120`）都正确写 `helldiver/...`。

### 4.2 缺失文件与引用关系

- `cyberstan_idle_combat_bgm.wav`：在 `sound/helldiver/`、仓库 git 历史、workshop 目录、`~/IdeaProjects/touhou_resources` 中均不存在。
- 但它被定义为 sound（`spth_sound.asset:101`）和 soundeffect（`192-201`），并被 `gfx/models/ships/touhou_automaton_ship/touhou_automaton_ship.asset` 的 `combat_moving`（`:197`）和 `death`（`:215`）状态使用。`death` 用 idle_combat BGM 是否是有意（死亡时延续战斗中 BGM）可复核；至少当前文件缺失。
- `cyberstan_combat_bgm` 有文件（`sound/helldiver/cyberstan_combat_bgm.wav`）、有 sound（`:103`）、有 soundeffect（`:212-221`），但**没有被任何 gfx/events/common/interface 引用**（仅定义本身）。
- 其它 7 个 `cyberstan_*` 的 soundeffect 都被 automaton ship 正常引用：
  - `idle_bgm`（`:47`）、`idle2_bgm`（`:73`）、`idle_moving_bgm`（`:99`）、`idle_city_bgm`（`:125`）、`heavy_engage_bgm`（`:152`）、`vox_engage_bgm`（`:179`）、`idle_combat_bgm`（`:197,215`）。
- 这些 soundeffect 的播放方式是舰船状态的 `start_event` + `stop_on_state_change = yes`，属于 3D/BGM 机制。当前它们没有 `is3d` / `falloff` / `fade_in` / `fade_out`，对比原版舰船 ambience（如 `amb_battleship_hum`：`loop=yes`、`falloff_fleet`、`is3d=yes`、`max_audible=2`、`playbackrate_random_offset={-10 10}`、`volume=0.25`、`volume_random_offset={-0.05 0.05}`、`delay_random_offset={0.4 0.8}`）。修复时可选：加 `is3d = yes`、`falloff = "falloff_fleet"`、`fade_in/fade_out`，并确认是不是有意让 BGM 全局播放（不加 falloff 时是全局 2D 音量，可能盖过战斗音效）。

### 4.3 git 历史判断：bug，而非未完成迁移

- `git log --all --name-only -- sound/` 中曾出现过的目录只有 `ambient/`、`event/`、`gui/`、`helldiver/`、`weapons/`；**没有 `hd2/`**。
- `1955cb64`（2026-03-06 “update ambient effect and helldiver ui”）：先建立 `sound/helldiver/` 并正确写 `file = "helldiver/..."`。
- `0517b432`（2026-03-11 “new ship”）：同一提交里加入 automaton ship、7 个 cyberstan 文件 + 缺失的 idle_combat 引用、8 条 cyberstan sound/soundeffect；该提交已把 `hd2_vox_engine_*` / `hd2_automate_*` 正确写成 `helldiver/...`，唯独 cyberstan 块写成 `hd2/...`。说明这是**路径写错（复制/改名遗留）+ 漏文件**，不是有计划的“hd2 → helldiver”迁移。
- `2086cb50`（2026-12-21，最近一次改 `spth_sound.asset`）只新增了 `makai_remaining_stage_0`，没有碰 cyberstan。
- 已发布 workshop 副本 `/home/koishi/SteamLibrary/steamapps/workshop/content/281990/1834433554/sound/spth_sound.asset` 与 dev 的 md5 完全相同（`71ce1e841014f46c0a3ea012d1500c52`），`sound/helldiver/` 同样缺 `cyberstan_idle_combat_bgm.wav`，也没有 `sound/hd2/`。**该 bug 在已发布版本中同样存在。**
- `cyberstan_*` 的 sound 文件存在性检查在音频资源加载阶段就会发生（缺失会写 `Could not find sound file ...` 等日志），但其**播放**只在 automaton ship 的状态触发时发生；若未测试该舰船的 `combat_moving`/`death` 状态，即使文件能加载也容易漏掉听感问题。加上最近 4.6.2 启动未启用本 mod（§4.5），该问题未被日志暴露。

### 4.4 修复建议（本任务不修改）

**最小修复（推荐）**：
1. `sound/spth_sound.asset:98-105`：`file = "hd2/..."` → `file = "helldiver/..."`（8 行）。
2. 补齐 `sound/helldiver/cyberstan_idle_combat_bgm.wav`。若从 HD2 原声/OST 可得，放入即可；若拿不到，三选一：
   - **A（保留命名，临时别名）**：把 `:101` 的 file 改为 `helldiver/cyberstan_combat_bgm.wav`（已有文件，语义接近战斗 BGM），其它不动；
   - **B（改引用，最干净）**：把 `touhou_automaton_ship.asset:197,215` 的 `cyberstan_idle_combat_bgm` 改为 `cyberstan_combat_bgm`，并删除/注释 `:101` 与 `:192-201`；
   - **C（复用 idle 曲）**：`:101` 指向 `helldiver/cyberstan_idle_bgm.wav` 或 `cyberstan_idle2_bgm.wav`，只作为兜底。
3. 决定 `cyberstan_combat_bgm`（`:103`、`:212-221`）的去留：若采用 2-B，它变成被引用；若采用 2-A/C，它仍是未使用定义，可保留以备未来状态，或删除。
4. 可选（需 A/B）：给 cyberstan soundeffect 加 `is3d = yes`、`falloff = "falloff_fleet"`、`fade_in/fade_out`（参考 `amb_battleship_hum`），否则是全局 BGM 音量；如果设计意图就是“全图都能听到的 Boss BGM”，则保持现状并在文档注明。

**验证**：静态路径检查应显示 0 个 missing；启用 mod 后进入 automaton ship 的 `combat_moving`/`death` 状态，`error.log` 中不应出现 `Could not find sound file ... cyberstan...` / `No valid sound files for sound 'cyberstan_idle_combat_bgm'`。本任务**不修改**这些文件，留待单独修复任务。

### 4.5 现有日志为何不能作为证据

- 最近一次 4.6.2 启动（2026-12-24 23:01–23:06）的 `dlc_load.json` 仅启用 `ugc_1623423360.mod`（UI Overhaul Dynamic）与 `dev_KZ_VOY.mod`（Voyage to Eternity）；`dev_touhou.mod` / `ugc_1834433554.mod` 均未启用。与 `.agent/local_handoff.md:51-74` 的结论一致。
- 因此 `error.log` 中没有 `Could not find sound file`、`No valid sound files for sound`、`Missing sound effect` 等记录，**不能说明 cyberstan 路径正确**；同样，它也不能验证任何 PW 新音效。要验证必须重新以本 mod 启动，并确认 `dlc_load.json` / 日志中确实加载了本 mod。

---

## 5. PW RGS Nova 接入设计

### 5.1 目标与约束

- 目标：把 task-3 解出的《僚机计划》碳铀轨道炮音频（HD2 patch 的 4 个剪辑版本：`pristine` / `1s` / `3s1` / `Ultrashort`，以及后续可能的充能/开火分段）接入为东方 mod 内**武器充能/开火音效**。
- 约束：
  1. **不改平衡**：不修改武器 damage/windup/total_fire_time/速度/范围；只改音效与承载音效的 gfx。
  2. **不破坏共享武器**：不修改 `spth_gungnir_muzzle_flash_entity` / `spth_gungnir_windup_entity` / `spth_gungnir_ballistic` 等共享定义（除非用户明确要求全局替换，见 §5.7 方案 C）。
  3. **可容纳两阶段**：充能（windup/charge）与开火（fire/muzzle）分开；四个剪辑版本可替换；后续音频分段可直接映射。
  4. **视觉不变**：复用 Gungnir 现有粒子（`sato2_Gungnir_chargewave_effect_small` / `sato2_Gungnir_shockwave_effect_small`）与弹体 `spth_gungnir_bullet`，只换声音。
  5. **格式/响度符合原版约定**：WAV、44.1k/16-bit/stereo、近/远双层、随机化与音量可调。
- 命名约定：沿用 mod 的 `spth_` 前缀 + 小写下划线；武器音效以 `spth_pw_rgs_nova_` 开头（PW = Project Wingman；RGS Nova 为源音频/HD2 武器 LAS-44 Nova 侧标识），避免与现有 Gungnir/Spark 命名混淆。

### 5.2 命名、目录与职责表

| 角色 | 建议 sound 名 | 建议 soundeffect 名 | 建议文件（相对 `sound/`） | 建议实体/投射物 |
|---|---|---|---|---|
| 充能（windup） | `spth_pw_rgs_nova_charge_<ver>` | `spth_pw_rgs_nova_charge` | `weapons/spth_pw_rgs_nova_charge_<ver>.wav` | `spth_pw_rgs_nova_windup_entity` |
| 开火近层（muzzle） | `spth_pw_rgs_nova_fire_<ver>` | `spth_pw_rgs_nova_fire` | `weapons/spth_pw_rgs_nova_fire_<ver>.wav` | `spth_pw_rgs_nova_muzzle_flash_entity` |
| 开火远层（distance） | `spth_pw_rgs_nova_fire_distance_<ver>` | `spth_pw_rgs_nova_fire_distance` | `weapons/spth_pw_rgs_nova_fire_distance_<ver>.wav`（可复用同一 WAV） | 同上（同一 muzzle entity 的第二个 event） |
| 专用投射物 | — | — | — | `spth_pw_rgs_nova_ballistic`（`gfx/projectiles/thxl_weapons.txt` 末尾追加） |
| 专用音效资产 | — | — | `sound/spth_pw_rgs_nova.asset`（新文件） | — |
| 专用实体资产 | — | — | `gfx/models/combat_items/spth_pw_rgs_nova.asset`（新文件） | — |

- `<ver>` ∈ `{pristine, 1s, 3s1, ultrashort}`；充能若为派生片段也可用 `cut`/`loop` 等后缀（如 `charge_cut`）。只登记最终采用的版本，其它版本留 `.local/` 或按注释保留。**不要在 `sounds = { ... }` 里把不同长度的版本并列**（会随机播到不同长度）。
- **音频目录**：推荐 `sound/weapons/`（原版与 mod 的武器音效都在这里；mod 实例 `sound/spth_weapon_sounds.asset:62-99`）。若项目希望“HD2 来源文件统一放 `sound/helldiver/`”，也可放 `sound/helldiver/`，但**务必**把 `file` 写成 `"helldiver/..."`，绝不要写 `hd2/`（见 §4）。
- **asset 放置**：`sound/spth_pw_rgs_nova.asset`（根 `sound/` 自动加载，和 `spth_weapon_sounds.asset` 一致）；新增实体放新文件 `gfx/models/combat_items/spth_pw_rgs_nova.asset`，或者追加到 `spth_danmuku.asset` 末尾 `1897` 行之后；两种都被自动加载。为了隔离和回退，推荐新文件。
- **`entity` 名**：`spth_pw_rgs_nova_windup_entity` / `spth_pw_rgs_nova_muzzle_flash_entity`；**`projectile_gfx` 名**：`spth_pw_rgs_nova_ballistic`。这样即使以后要做 S/M/L 变体，也可用 `spth_pw_rgs_nova_common_*` / `_large_*` 扩展（参考 WIP，§5.8）。

### 5.3 四版本与“充能 + 开火”映射

> 下面的时长来自 task-3 初步估算（`pristine ~10.47s`、`1s ~4.4s`、`3s1 ~3.2s`、`Ultrashort ~1.5s`），**以 task-3 最终 `.agent/HD2_AUDIO_EXTRACTION.md` 的实测为准**；这些版本看起来是同一发枪声的不同剪辑长度（评论提到“4 种变体，对应不同枪声长度”），不一定天然分成“充能/开火”两段。

**目标契约（建议向 task-3/后续剪辑提出）**：

| 段落 | 音频要求 | 建议命名 |
|---|---|---|
| 充能 `charge` | 从蓄力/充电起点开始，到主炮击发瞬态前 50–100 ms 结束；目标时长 **0.8–1.8 s**（与 windup 对齐；若更长需循环版）；首 50 ms 淡入、尾 50–150 ms 淡出，避免爆音 | `spth_pw_rgs_nova_charge_<ver>.wav`；可选循环版 `..._charge_loop.wav`（首尾无缝） |
| 开火 `fire`（近层） | 从主瞬态（枪声起点）开始，t=0 对齐瞬态；包含炮体+尾音；建议 1.5–5 s；峰值 ≤ -1 dBFS；末尾 100–300 ms 淡出（或由 `fade_out = 0.2` 处理）；**长度必须小于 muzzle entity 的 `state_time`** | `spth_pw_rgs_nova_fire_<ver>.wav` |
| 开火 `fire_distance`（远层，可选） | 同开火起点，可低通/减弱高频、降低电平（或直接复用同一 WAV） | `spth_pw_rgs_nova_fire_distance_<ver>.wav` |

**四个现成版本的推荐用途**（待 task-3 确认边界后二选一）：

| 版本 | 时长（估算） | 推荐用途 | 备注 |
|---|---|---|---|
| `pristine` | ~10.47s | **充能/开火分段的源素材**；若整段当开火音，需要专用 muzzle `state_time ≥ 12.0s` | 整段可能含较长蓄力+长尾；直接挂 7s 实体必截断；也会与下一发/下次开火重叠（Gungnir 开火间隔长，尚可接受但需试听） |
| `1s` | ~4.4s | 开火音候选 | `state_time` 7.0 足够；若开头带蓄力，需从瞬态裁切 |
| `3s1` | ~3.2s | **开火音默认候选** | 长度适中，7.0s 实体足够，尾音/冲击兼顾 |
| `Ultrashort` | ~1.5s | 开火音紧凑候选；或作为短促“速射”变体 | 7.0s 足够；适合不想长尾拖沓的场合 |
| 充能分段 | 待定（目标 0.8–1.8s） | 由 `pristine` 或 `1s` 的击发前段裁切；或单独剪辑 | 若没有干净前段，可先用旧 `titan_laser_windup_02` 占位，再替换 |

**如果 task-3 最终只给四个完整版本、不给充能/开火分段**：
- 方案 1（推荐）：由后续剪辑/脚本从 `pristine` 或 `1s` 裁出充能段，从 `3s1`/`Ultrashort`/`1s` 裁出开火段（见上方 ffmpeg 示例）。
- 方案 2（最小可用）：先只接开火音（`3s1` 或 `Ultrashort`），windup 继续用现有 `titan_laser_windup_02`/`_01`（或只换 `attack` 的音）；可用但“充能”不是 PW 音色。
- 方案 3（整段单发）：若必须整段播放 `pristine`，把它挂在**专用 muzzle entity**并把 `state_time` 设为 ≥ 12s，同时接受“声音开头有蓄力、开火瞬态晚于实体创建”的错位；**不推荐**，除非该武器本身是长蓄力武器且开火时间与音频对齐。

### 5.4 推荐方案 M1：新建专用 entity + 新 projectile_gfx，只改目标武器

**设计要点**：
- 新建专用 `spth_pw_rgs_nova_windup_entity` / `spth_pw_rgs_nova_muzzle_flash_entity`，从 `spth_gungnir_*` 克隆视觉与状态骨架（`0.8/0.6/0.4` + `state_time` 足够长），换声音事件。
- 新建 `spth_pw_rgs_nova_ballistic`，除 `muzzle_flash_entity` / `windup_entity` 外与 `spth_gungnir_ballistic` 完全一致（`entity = "spth_gungnir_bullet"`、`speed = 24.0`、`max_duration = 1.6`、`shield_impact` 同）；**不改数值**。
- 只改目标武器的 `projectile_gfx`（如 `TH_weapon_gungnir1` 的 `th_weapon.txt:119`）→ 只影响该武器，其它 Gungnir/Spark/crisis/Makai/Lunar/巨构全部不动。

**建议内容 1：新文件 `sound/spth_pw_rgs_nova.asset`**

```text
# PW RGS Nova 武器音效（仅武器充能/开火使用）
# file 相对 sound/；若改放 sound/helldiver/，将 weapons/ 改为 helldiver/。
# 版本后缀按 task-3 最终产物替换（pristine/1s/3s1/ultrashort）。

# 当前启用的版本（示例：充能采用裁切版 charge_cut，开火采用 3s1；按实际文件名替换）
sound = { name = "spth_pw_rgs_nova_charge_cut" file = "weapons/spth_pw_rgs_nova_charge_cut.wav" volume = 1.0 priority = 300 }
sound = { name = "spth_pw_rgs_nova_fire_3s1" file = "weapons/spth_pw_rgs_nova_fire_3s1.wav" volume = 1.0 priority = 3000 }
sound = { name = "spth_pw_rgs_nova_fire_distance_3s1" file = "weapons/spth_pw_rgs_nova_fire_distance_3s1.wav" volume = 1.0 priority = 3000 }

# 备选版本（只登记会用到的；切换时改下面 soundeffect 的 sounds 行即可）：
# sound = { name = "spth_pw_rgs_nova_fire_ultrashort" file = "weapons/spth_pw_rgs_nova_fire_ultrashort.wav" volume = 1.0 priority = 3000 }
# sound = { name = "spth_pw_rgs_nova_fire_1s" file = "weapons/spth_pw_rgs_nova_fire_1s.wav" volume = 1.0 priority = 3000 }
# sound = { name = "spth_pw_rgs_nova_charge_loop" file = "weapons/spth_pw_rgs_nova_charge_loop.wav" volume = 1.0 priority = 300 }

soundeffect = {
    name = spth_pw_rgs_nova_charge
    falloff = "falloff_weapons_xl"
    sounds = { sound = spth_pw_rgs_nova_charge_cut }
    is3d = yes
    loop = no
    max_audible = 2
    max_audible_behaviour = fail
    volume = 0.5
    volume_random_offset = { -0.05 0.05 }
    fade_in = 0.1
    fade_out = 0.15
}

soundeffect = {
    name = spth_pw_rgs_nova_fire
    falloff = "falloff_weapons_xl"
    sounds = { sound = spth_pw_rgs_nova_fire_3s1 }
    is3d = yes
    loop = no
    max_audible = 2
    max_audible_behaviour = fail
    volume = 0.85
    volume_random_offset = { -0.05 0.05 }
    playbackrate_random_offset = { -1.0 1.0 }
    fade_out = 0.2
}

soundeffect = {
    name = spth_pw_rgs_nova_fire_distance
    falloff = "falloff_weapons_distance"
    sounds = { sound = spth_pw_rgs_nova_fire_distance_3s1 }
    is3d = yes
    loop = no
    max_audible = 1
    max_audible_behaviour = fail
    volume = 0.3
    playbackrate_random_offset = { 0.0 -2.05 }
    fade_out = 0.2
}
```

说明：
- 这是**起点值**，最终 `volume` 需按 §5.6 的实测/A-B 调整；若远层暂时没有单独音频，把 `spth_pw_rgs_nova_fire_distance_3s1` 指向与近层相同的文件/`sound` 即可（同一 sound 可被两个 soundeffect 引用）。
- `priority` 可选：对齐原版 titan 开火（`3000`）/windup（`300`）；若 CWTools/加载报未知键（不建议出现），可删除。
- charge 若采用循环版：把 `loop = no` 改 `yes`、`sounds` 指向 loop 版，并可加 `looping_volume_random_offset = yes`；相应实体用 `attack_3 looping = yes`（见 §5.5）。

**建议内容 2：新文件 `gfx/models/combat_items/spth_pw_rgs_nova.asset`**

```text
# PW RGS Nova 专用充能/开火实体（视觉沿用 spth_gungnir_*；只换音效）。
# 不修改 spth_gungnir_muzzle_flash_entity / spth_gungnir_windup_entity。
entity = {
    name = "spth_pw_rgs_nova_windup_entity"

    default_state = "attack"
    get_state_from_parent = no
    state = {
        name = "attack" next_state = "attack_2" looping = no state_time = 0.8
        # 若充能片段长度 C < 1.8s，可把 time 设为 1.8 - C，使充能结束正好对齐开火（见 5.5）
        event = { trigger_once = yes sound = { soundeffect = "spth_pw_rgs_nova_charge" } }
        event = { time = 0 particle = "sato2_Gungnir_chargewave_effect_small" keep_particle = yes }
    }
    state = {
        name = "attack_2" next_state = "attack_3" looping = no state_time = 0.6
        event = { time = 0 particle = "sato2_Gungnir_chargewave_effect_small" keep_particle = yes }
    }
    state = {
        name = "attack_3" looping = no state_time = 0.4
        # 可选：若 windup 实测远长于 1.8s，改成 looping = yes，并在此放循环充能音
        event = { time = 0 particle = "sato2_Gungnir_chargewave_effect_small" keep_particle = yes }
    }
    scale = 0.5
}

entity = {
    name = "spth_pw_rgs_nova_muzzle_flash_entity"

    default_state = "attack"
    get_state_from_parent = no
    state = {
        name = "attack" looping = no state_time = 12.0
        event = { time = 0 particle = "sato2_Gungnir_shockwave_effect_small" keep_particle = yes }
        event = { trigger_once = yes sound = { soundeffect = "spth_pw_rgs_nova_fire" } }
        event = { trigger_once = yes sound = { soundeffect = "spth_pw_rgs_nova_fire_distance" } }
    }
    scale = 0.5
}
```

- `state_time = 12.0` 是为兼容 `pristine` 长尾；若确定用 `3s1`/`Ultrashort`，可改为 `7.0`（与旧 Gungnir 一致），减少实体存活时间。
- 如果只想要音效、不想保留 Gungnir 粒子，可去掉 `particle` 事件；但“只换音效”应保留，避免视觉变化。
- 若希望粒子/音效用单独的模型或 locator，可另加 `locator` / `pdxmesh`；本方案不需要。

**建议内容 3：在 `gfx/projectiles/thxl_weapons.txt` 末尾（`2922` 行后）追加**

```text
projectile_gfx_ballistic = {
	#common for all types of projectiles
	name = "spth_pw_rgs_nova_ballistic"
	color = { 0.0654 1.0 1.0 1.0 }
	hit_entity = "spth_bullet_large_hit_entity"
	shield_hit_entity = "spth_bullet_large_hit_entity"
	muzzle_flash_entity = "spth_pw_rgs_nova_muzzle_flash_entity"
	windup_entity = "spth_pw_rgs_nova_windup_entity"

	#ballistic specific
	entity = "spth_gungnir_bullet"
	speed = 24.0
	max_duration = 1.6

	shield_impact = {
		size = large
		delay = 1.0
	}
}
```

- 与 `spth_gungnir_ballistic`（`thxl_weapons.txt:1013-1031`）逐字段一致，仅替换两个 entity 名。放文件末尾可避免改动现有行号；若要与 Gungnir 块相邻，也可插在 `1031` 行后（注意会让后续行号 +19）。
- 如果目标武器是 Gungnir 但想连弹体循环音也换，另建 `spth_pw_rgs_nova_bullet` 实体并改 `entity = ...`；否则保留 `spth_gungnir_bullet`（`spth_danmuku.asset:161-181`，含 `plasma_fire`/`distance_plasma_fire`）。

**建议内容 4：目标武器改动**

- 推荐默认目标：`common/component_templates/th_weapon.txt:119`（`TH_weapon_gungnir1` 的 `projectile_gfx = "spth_gungnir_ballistic"`）→ 改为 `"spth_pw_rgs_nova_ballistic"`。只影响 `TH_weapon_gungnir1`（`th_weapon.txt:112-203`）。
- 如希望 `TH_weapon_gungnir2`（`th_weapon.txt:211`）也换：同样改 `211` 行。或改 `TH_weapon_gungnir_large`（`266` 行）。
- 如果目标是 `TH_weapon_gungnir1_non_genso`（`touhou_non_genso_parts.txt:141`）或 `TH_weapon_gungnir2_non_genso`（`230` 行），只改对应行；不会影响主线 Gungnir。
- 如果希望全部 `spth_gungnir_ballistic` 使用者（8 个模板）都换：改 `thxl_weapons.txt:1019-1020` 指向新实体，或改 8 个模板的 `projectile_gfx`；这是方案 B（§5.7），影响面明显扩大。

**可选改动：category**

- 若希望新声音与旧 Gungnir 走同一压缩器：在 `sound/spth_category.asset:31` 之后、`32` 行 `}` 之前追加：
  ```text
  spth_pw_rgs_nova_charge
  spth_pw_rgs_nova_fire
  spth_pw_rgs_nova_fire_distance
  ```
- 若先不注册：无需任何 category 改动，直接按 §5.6 用 `volume` 校准。**不要新建/复制一份 `Weapon` category 定义。**

### 5.5 两阶段时序设计（charge/windup 与 fire/muzzle）

**默认假设**：专用 windup entity 沿用 Gungnir 的 `0.8 + 0.6 + 0.4 = 1.8s` 骨架；muzzle 实体在开火时生成，`attack` 状态 `state_time` 覆盖开火音。若实测“windup 开始 → 开火”的间隔 T ≠ 1.8s，以实测 T 调整触发时刻，**不要改武器 `windup`/平衡**。

**充能片段时长 C 与触发位置**：
- 目标：让充能在开火前结束（或紧贴开火结束）。设 `t0 = max(0, T - C)`（T 默认按 1.8s）。
- 若 `0 ≤ t0 < 0.8`：放在 `attack` 状态的 `event`，`time = t0`；若 `t0 = 0` 即当前示例的 `trigger_once = yes`（不写 time 或 time=0）。
- 若 `0.8 ≤ t0 < 1.4`：放在 `attack_2`，`time = t0 - 0.8`。
- 若 `1.4 ≤ t0 < 1.8`：放在 `attack_3`，`time = t0 - 1.4`。
- 若 `C ≥ T`：`t0 = 0`，充能在开火时被截断；此时应裁短 C、加 fade_out，或改成循环音并让开火负责收尾（见下）。
- **最简单起点**：先按 `C ≈ 1.8s` 的充能剪辑，直接 `trigger_once` 在 `attack` 状态；试听后若发现充能早于/晚于开火，再用上式微调 `time`。
- **长 windup / 长充能兜底**：
  - 把 `attack_3` 改为 `looping = yes state_time = 0.4`（对齐 vanilla titan windup，`_xl_weapon_entities.asset:902`），把循环版充能音放在 `attack_3`（`trigger_once = yes`，可加 `stop_on_state_change = yes`）；这样 windup 持续多久，循环音就持续多久，开火时实体销毁/状态切换自动收尾。
  - 或者采用 `th_gravity_cannon_*_windup_entity`（`spth_danmuku.asset:1656-1679`）的单状态 `looping = yes state_time = 0.8` + 循环音模式；但会改变 Gungnir 三段视觉，需同时改粒子事件。
  - 如果 T 很长且没有循环版充能，可把充能触发点设为 `t0 = T - C`（需实测 T）；不要直接把 10.47s pristine 当充能挂上去然后期望它对齐。

**开火阶段**：
- muzzle entity 的 `attack` 状态内同时触发近/远 soundeffect（`trigger_once = yes`）。
- 若需要“先充能尾音/电磁延迟、再主炮响”的分层，可在 muzzle 加 `event = { trigger_once = yes time = 0.05 sound = { soundeffect = ... } }`；但单条成品音通常不需要。
- `state_time` 必须 ≥ 开火音时长 + 1s 左右；默认给 `12.0` 兼容 pristine；用 3s1/Ultrashort 时可回到 `7.0`。
- 若采用 Windup 阶段放充能、Muzzle 阶段放开火，两段音频的衔接由“实际开火时刻”决定；**不要**把开火音也提前挂到 windup 的 `attack_3`，除非实测开火恰好发生在状态末尾且引擎不会销毁 windup 实体。
- 若用户希望“充能 + 开火”一整段不拆分：只能走 §5.3 方案 3（整段放 muzzle、`state_time ≥ 12s`、接受前置蓄力/错位），或改用 §3.5 的 ambient object/多状态实体由脚本控制精确时间。**普通每发武器优先拆成两段。**

**事件顺序建议（默认 1.8s 骨架）**：

| 时刻 | windup entity | muzzle entity |
|---|---|---|
| 0.0s | `attack` 开始；触发 `spth_pw_rgs_nova_charge`（或按 `t0` 延后）；粒子 chargewave | — |
| 0.8s | `attack_2`；粒子 | — |
| 1.4s | `attack_3`；粒子（长 windup 时改为循环充能） | — |
| 1.8s（或实测 T） | windup 结束/被引擎回收 | 生成；`attack` 状态；粒子 shockwave；触发 `spth_pw_rgs_nova_fire` + `_distance` |
| 开火后 | — | 持续 `state_time` 秒后回收；其间声音自然播完 |

### 5.6 响度、随机化与混音建议

**实测参考（ffmpeg ebur128，本机静态测量；仅用于定标，不代表游戏内实际混音）**：

| 文件 | 时长 | 积分响度 | 峰值 |
|---|---|---|---|
| 原版 `titan_laser_fire_01.wav` | 3.82s | -6.6 LUFS | +0.1 dBFS |
| 原版 `titan_laser_fire_02.wav` | 2.05s | -13.2 LUFS | 0.0 dBFS |
| 原版 `titan_laser_fire_03.wav` | 2.79s | -6.1 LUFS | -0.2 dBFS |
| 原版 `distance_titan_laser_fire_01.wav` | 5.25s | -6.9 LUFS | -0.2 dBFS |
| 原版 `titan_laser_windup_01.wav` | 3.24s | -7.3 LUFS | +0.1 dBFS |
| 原版 `titan_laser_windup_02.wav` | 3.56s | -4.3 LUFS | -0.1 dBFS |
| mod `spth_kappa_missile_fire_01.wav` | 1.71s | -13.3 LUFS | -2.9 dBFS |
| mod `spth_kappa_missile_hit_01.wav` | 3.03s | -10.4 LUFS | 0.0 dBFS |
| mod `spth_kappa_missile_hit_distance_01.wav` | 2.97s | -13.1 LUFS | -0.5 dBFS |

- 原版 titan 音效本身非常响（峰值接近 0 dBFS）；Gungnir 通过 3 层叠加 + soundeffect volume 0.5–0.7 + `Weapon` compressor（`spth_category.asset:33-41`）混合。新音频若仅 1 层，应：
  1. 源文件峰值控制在 **≤ -1 dBFS**（避免再次削波）；
  2. 先用 `ebur128` 记录源响度；若源在 -12～-8 LUFS，把 `fire` 的 soundeffect `volume` 从 0.8–0.9 起调；若源更轻（-16 LUFS 以下），可能需要提高 `volume` 或补偿增益；
  3. 与旧 Gungnir 在同一场景 A/B：不要比旧音效明显更响或更轻；若注册进 `Weapon` category，注意压缩器 attack 0.5s/ratio 10 会压尾音，需试听。
- 建议起点（需 A/B）：`charge` near `volume = 0.5`、`fire` near `0.85`、`fire_distance` `0.3`；`volume_random_offset = { -0.05 0.05 }`；`fire` 近层 `playbackrate_random_offset = { -1.0 1.0 }`（细微音高变化），远层 `{ 0.0 -2.05 }`（原版远层风格）。若想更接近原版武器“每次略有差异”，可加 `delay_random_offset = { 0.0 0.05 }`（仅开火；不要用 0.5s，避免与粒子错位）；充能可用 `{ 0.0 0.1 }` 或不加。
- 如果不存在单独的远层剪辑：用同一 `sound` 供两个 soundeffect 引用，但保持 `falloff_weapons_distance` + 低音量（0.25–0.35），避免与近层同衰减导致重复叠加；有条件时给远层做低通/减弱高频版本（`ffmpeg -af "lowpass=f=3000"` 或按听感调），使远距离更自然。
- **不要把现有 HD2 效果块的参数照搬**：`spth_sound.asset:438-511` 的 `fade_in = 4`、`fade_out = 2`、`max_audible = 1`、`playbackrate_random_offset = { 0 -2.05 }` 是为 1–4 秒级战略/环境音设计的；武器开火用 `fade_out = 0.2`、无 4 秒淡入（参考原版 titan 与 kappa）。

### 5.7 影响面与方案对比

| 方案 | 改动 | 受影响武器 | 优点 | 缺点/风险 |
|---|---|---|---|---|
| **M1（推荐）** 新实体 + 新 projectile + 只改目标武器 | 新 `spth_pw_rgs_nova_*` 资产/实体/投射物；改 `th_weapon.txt:119`（可选 `211`/`266`） | 仅 1 个（或点名的 2–3 个）模板 | 隔离、可回退、不影响旧 Gungnir/Spark/巨构 | 新增文件略多；旧共享实体不动，后续若想全局换还要再做一次 |
| **M2** 改共享 `spth_gungnir_ballistic` 的 muzzle/windup | `thxl_weapons.txt:1019-1020` 指向新实体 | 8 个模板（`TH_weapon_gungnir1/2/large`、2 个测试、`touhou_animal_realm_titanic_1`、2 个 non-genso） | 一次覆盖所有 Gungnir 弹药型武器；保留 `th_gungnir1/2` 与 Spark 旧音 | 2 个测试武器、non-genso、动物界武器也被改；不影响 Spark/光束 |
| **M3** 直接改共享 `spth_gungnir_muzzle_flash_entity` / `spth_gungnir_windup_entity` | `spth_danmuku.asset:119-160` | 37 个模板 + 1 个巨构 attach + 11 个 `projectile_gfx`（8 个 muzzle+windup，3 个 Makai/Lunar 光束仅 windup）；若连 `spth_spark_windup_entity` 一起改则 41 个模板/13 个 `projectile_gfx` | 改动最少行 | 影响面最大；会覆盖 Spark、crisis、Makai/Lunar 光束、巨构；回退要改回共享定义；不推荐除非用户明确要求“全部冈格尼尔/激光统一新音” |
| **M4** 新武器 “PW RGS Nova” | 克隆 Gungnir1 模板 + component set + 本地化/科技/槽位 | 新增武器 | 保留旧武器、新武器独立名 | 工作量最大、涉及平衡/UI/科技；本任务不要求 |

**结论**：默认 M1；若用户明确说“所有冈格尼尔武器都换”，再选 M2；M3 仅作为“全局替换”的最后选项，并需完整回归 37 个（若连 Spark windup 一起改则 41 个）模板。

### 5.8 与 `WIP/muzzle_flash` 的 S/M/L 拆分关系

- `WIP/README.md:9-15` 记录了之前从 `499fb5f4` 提取的 muzzle/windup 改动（S/M/L 拆分、Marisa 魔炮/樱关特效等），并说明当前活动 mod 已恢复为 base（`a864b250 restore old combat effect`）；`WIP/muzzle_flash/diffs/` 保存了当时的完整 diff，`WIP/muzzle_flash/resources/utils/make_sml_common_muzzle_flash.py` 是 S/M/L 迁移生成器。
- 当时的做法（可作先例）：
  - 新增 `spth_gungnir_common_muzzle_flash_entity`（scale 0.25）、`spth_gungnir_large_muzzle_flash_entity`（scale 0.5）、`spth_gungnir_large_windup_entity` 等；
  - 把 `spth_gungnir_ballistic` 从旧 `spth_gungnir_*` 改挂到 `common` 版本，并修改 `th_spark`/`th_spark_extra` 等的 muzzle/windup 映射；
  - 同时改了 `common/component_templates/*` 的 `projectile_gfx` 拆分（`*_sml` 等）和粒子/贴图。
- 对本任务的启示：
  1. **“为某类武器新建专用实体，再只把对应 projectile_gfx 指过去”是项目里已经做过的模式**；M1 是它的窄化版（不拆 S/M/L，只拆“RGS Nova”）。
  2. **不要直接恢复/搬运 WIP 的大补丁**：它同时改了多个 `projectile_gfx`/武器模板、视觉缩放、粒子、component 模板与贴图（`WIP/muzzle_flash/diffs/all.patch`），和“只接音频”目标冲突；且已回退（`a864b250`）。
  3. 如果以后想给 RGS Nova 做 common/large 两套音量或实体，可沿用 `spth_pw_rgs_nova_common_*` / `spth_pw_rgs_nova_large_*` 命名，再设两个 `projectile_gfx`（如 `spth_pw_rgs_nova_ballistic` / `..._large_ballistic`），不要动共享 Gungnir 实体。
  4. WIP 当时把 `spth_gungnir_ballistic` 的 `windup_entity` 删掉了；这与我们“保留 windup、接两段音”的目标相反，不要照搬。

### 5.9 如果要做成新武器 “PW RGS Nova”（可选）

若用户希望新增独立武器而非改造现有 Gungnir：
1. 克隆 `common/component_templates/th_weapon.txt:112-203`（`TH_weapon_gungnir1`）到文件末尾（当前 `4500` 行后），改 `key`（如 `TH_weapon_pw_rgs_nova`）、`projectile_gfx = "spth_pw_rgs_nova_ballistic"`、`component_set`/`prerequisites`/本地化 key；数值保持与 Gungnir1 一致（不引入平衡变化）。
2. 在 `common/component_sets/!!!th_weapon_sets.txt` 增加对应 `component_set`（参考 `91-105` 行 Gungnir 系列）。
3. 在 `common/component_templates`/`common/section_templates`/科技/本地化（如 `localisation/simp_chinese/th_l_simp_chinese.yml`）挂到目标舰船或科技；这超出音效任务范围，需另开任务。
4. `gfx/projectiles/thxl_weapons.txt` 仍用 `spth_pw_rgs_nova_ballistic`，无需重复定义。

---

## 6. 操作手册：把一段新音频接成 mod 内的武器开火特效

> 本节是“照着做”的通用流程；具体到 PW RGS Nova 的值见 §5。

**Step 0：准备源音频**
- 来源与版权/出处记录在 `.local/pw_rgs_nova/SOURCE_RESEARCH.md`（task-4）；原始 HD2 资产/大文件不要入 repo。
- 先用 task-3 的脚本/文档确认解码结果和四版本时长；确定采用哪个版本作为 charge/fire。
- 如果只有完整版本：按 §5.3 裁出 `charge`（0.8–1.8s，末尾淡出）与 `fire`（从瞬态起，长度 < `state_time`）。

**Step 1：转成 Stellaris 友好 WAV**
- 16-bit PCM、44.1kHz、立体声；峰值 ≤ -1 dBFS；首尾去静音；开火瞬态对齐开头；充能末尾短淡出。
- 建议保留文件名小写、无空格、`spth_` 前缀、`.wav` 扩展名。
- 校验：
  ```bash
  ffprobe -v error -show_entries stream=codec_name,sample_rate,channels,bits_per_sample -of default=nw=1 sound/weapons/spth_pw_rgs_nova_fire_3s1.wav
  # 期望：pcm_s16le / 44100 / 2 / 16
  ffmpeg -hide_banner -nostats -i sound/weapons/spth_pw_rgs_nova_fire_3s1.wav -filter_complex ebur128=peak=true -f null -
  ```

**Step 2：放文件 + 定义 sound/soundeffect**
- 文件放 `sound/weapons/`（或 `sound/helldiver/`，但 `file` 必须对应）。
- 新建 `sound/spth_pw_rgs_nova.asset`（或追加到 `sound/spth_weapon_sounds.asset` 末尾 `152` 行后）；写 `sound` + `soundeffect`（模板见 §5.4）。
- 不需要注册表；`sound/*.asset` 自动加载。

**Step 3：新建专用 entity（充能 + 开火）**
- 新建 `gfx/models/combat_items/spth_pw_rgs_nova.asset`（或追加到 `spth_danmuku.asset` 末尾 `1897` 行后）。
- `windup_entity`：状态 `attack`/`attack_2`/`attack_3`，`trigger_once` 触发 charge；`muzzle_flash_entity`：`attack` 状态 `state_time` 足够长，触发 fire + distance。
- 视觉粒子直接复用 `sato2_Gungnir_chargewave_effect_small` / `sato2_Gungnir_shockwave_effect_small`（已存在于 Gungnir 实体，确保粒子存在；若改粒子名需先确认定义）。

**Step 4：新建 projectile_gfx 并绑定**
- 在 `gfx/projectiles/thxl_weapons.txt` 末尾（`2922` 行后）追加 `projectile_gfx_ballistic`，`name = "spth_pw_rgs_nova_ballistic"`，`muzzle_flash_entity` / `windup_entity` 指向新实体，其它字段与 `spth_gungnir_ballistic` 完全一致。
- 如果武器类型是 beam/missile，则用对应的 `projectile_gfx_beam` / `projectile_gfx_missile` 模板；字段名相同。本方案按 Gungnir 的 ballistic 处理。

**Step 5：把目标武器指到新 projectile_gfx**
- 改 `weapon_component_template` 的 `projectile_gfx`（如 `th_weapon.txt:119`）；不要改 damage/windup/total_fire_time/range。
- 若只是测试，建议先改 `TH_weapon_gungnir1`（一个武器），验证后再决定是否扩到 Gungnir2/其它。
- 若新增武器，按 §5.9 克隆；不要覆盖现有 key。

**Step 6（可选）：category / 混音**
- 若需要与旧 Gungnir 同压缩器，把三个新 soundeffect 名追加到 `sound/spth_category.asset:27-32` 的 Weapon 列表；否则不注册，手动 `volume` 校准。
- 不要复制 `Weapon` category；不要改 `sound/falloff.asset`（游戏文件只读）。

**Step 7：静态验证 + CWTools + 游戏内试听**
- 见 §7。先做静态引用/文件/格式检查与 `git diff --check`，再进游戏确认加载、声音、同步、响度、无截断。

---

## 7. 验证方法

### 7.1 静态检查（先做，成本最低）

以下检查已在分析阶段对当前仓库运行过；新增音效后应再跑一遍（脚本可放在临时命令中，不必入库）。

1. **sound 文件存在性 / soundeffect 引用闭包 / falloff**（Python 片段）：
   ```bash
   python3 - <<'PY'
   import re, glob, os
   V = '/home/koishi/SteamLibrary/steamapps/common/Stellaris'
   def blocks(t, kw):
       out = []
       for m in re.finditer(r'(?m)^\s*' + kw + r'\s*=\s*\{', t):
           i = m.end() - 1; d = 0; j = i
           while j < len(t):
               if t[j] == '{': d += 1
               elif t[j] == '}':
                   d -= 1
                   if d == 0: break
               j += 1
           out.append((m.start(), t[m.end():j]))
       return out
   def parse(files):
       sounds, effects = {}, {}
       for f in files:
           raw = open(f, encoding='utf-8', errors='replace').read()
           t = re.sub(r'#.*', '', raw)
           for st, b in blocks(t, 'sound'):
               n = re.search(r'name\s*=\s*"?([\w\.\-]+)"?', b)
               fm = re.search(r'file\s*=\s*"?([^"\s]+)"?', b)
               if n: sounds[n.group(1)] = (fm.group(1) if fm else None, f, raw[:st].count('\n') + 1)
           for st, b in blocks(t, 'soundeffect'):
               n = re.search(r'name\s*=\s*"?([\w\.\-]+)"?', b)
               sm = re.search(r'sounds\s*=\s*\{(.*?)\}', b, re.S)
               ss = re.findall(r'sound\s*=\s*"?([\w\.\-]+)"?', sm.group(1)) if sm else []
               fo = re.search(r'falloff\s*=\s*"?([\w\.\-]+)"?', b)
               if n: effects[n.group(1)] = (ss, fo.group(1) if fo else None, f, raw[:st].count('\n') + 1)
       return sounds, effects
   modf = glob.glob('sound/*.asset') + glob.glob('sound/*/*.asset')
   vanf = glob.glob(V + '/sound/**/*.asset', recursive=True)
   ms, me = parse(modf); vs, ve = parse(vanf)
   ok = True
   for n, (f, src, ln) in sorted(ms.items()):
       if f and not os.path.exists(os.path.join('sound', f)):
           ok = False; print(f'MISSING FILE: {n} -> sound/{f} ({src}:{ln})')
   for n, (ss, fo, src, ln) in sorted(me.items()):
       for s in ss:
           if s not in ms and s not in vs:
               ok = False; print(f'UNDEFINED SOUND: {n} -> {s} ({src}:{ln})')
       if fo and fo not in set(re.findall(r'(?m)^\s*name\s*=\s*"?([\w\.\-]+)"?', open(V + '/sound/falloff.asset').read())):
           ok = False; print(f'BAD FALLOFF: {n} -> {fo} ({src}:{ln})')
   print('STATIC SOUND CHECK:', 'OK' if ok else 'FAILED')
   PY
   ```
   当前仓库运行结果：**FAILED，仅 8 条 cyberstan 缺文件**（`hd2/` 前缀导致；其中 `cyberstan_idle_combat_bgm` 即便改前缀仍缺文件）。新音效接入后应显示 `OK`（除非你明确接受暂时缺失）。
2. **新音效引用链**（确保名字完全一致、目标武器确实改到）：
   ```bash
   grep -n 'spth_pw_rgs_nova' sound/spth_pw_rgs_nova.asset gfx/models/combat_items/spth_pw_rgs_nova.asset gfx/projectiles/thxl_weapons.txt common/component_templates/th_weapon.txt
   grep -n 'spth_pw_rgs_nova_ballistic' gfx/projectiles/thxl_weapons.txt common/component_templates/*.txt
   ```
   - 期望：sound/soundeffect/entity/projectile_gfx/weapon 五层引用闭合；目标武器只有一个模板变为新 `projectile_gfx`。
3. **共享影响面未扩大**（M1 下这些数字应与分析时相同）：
   ```bash
   grep -c 'muzzle_flash_entity = "spth_gungnir_muzzle_flash_entity"' gfx/projectiles/thxl_weapons.txt   # 期望 8
   grep -c 'windup_entity = "spth_gungnir_windup_entity"' gfx/projectiles/thxl_weapons.txt            # 期望 11
   grep -c 'windup_entity = "spth_spark_windup_entity"' gfx/projectiles/thxl_weapons.txt              # 期望 2
   grep -c 'spth_gungnir_ballistic' gfx/models/combat_items/spth_danmuku.asset gfx/projectiles/thxl_weapons.txt
   git diff --stat
   ```
   - M1 不应修改 `spth_danmuku.asset` 与 `spth_gungnir_*` 现有行（只新增文件/追加行）。
4. **WAV 格式/时长/峰值**：
   ```bash
   for f in sound/weapons/spth_pw_rgs_nova_*.wav; do
     echo "== $f"; ffprobe -v error -show_entries stream=codec_name,sample_rate,channels,bits_per_sample -of default=nw=1 "$f"
     ffmpeg -hide_banner -nostats -i "$f" -filter_complex ebur128=peak=true -f null - 2>&1 | grep -E 'I:|Peak:' | tail -2
   done
   ```
   - 期望 codec `pcm_s16le`、44100、2ch、16bit；时长：charge ≤ 1.8s（或明确的 loop 版）；fire < `state_time`；峰值 ≤ -1 dBFS。
5. **`git diff --check`**：按 `.agent/HANDOFF.md` §6 最低要求；新增文件/追加片段无空白错误。

### 7.2 CWTools / 编辑器校验

- 按 `.agent/HANDOFF.md:261-275` 的验证流程：CWTools Stellaris Language Server 检查语法、未知键、括号/引号错误；`local_config.json` 中 cwtools 路径为 `/home/koishi/.vscode-server/extensions/foreverskywalker.../CWTools Server`（3.3.0）。
- 重点确认 CWTools 不报：`muzzle_flash_entity` / `windup_entity`（`projectile_gfx_*`）、`soundeffect`（entity event）、`priority`/`playbackrate_random_offset` 等 sound 字段、新 `projectile_gfx` 名/`component_set`（若新增武器）。
- CWTools 通常**不能**验证 soundeffect 名字是否真的存在；名字闭包要跑 §7.1 的脚本/`grep`。

### 7.3 游戏日志与错误关键字

启用本 mod 后，检查 `~/.local/share/Paradox Interactive/Stellaris/logs/error.log`（以及 `game.log`）。与音效/实体相关的日志与源码位置如下（可 `grep -n` 搜索）：

| 日志文本（关键字） | 含义 | 源码行 |
|---|---|---|
| `Could not find sound file '<file>' for '<sound>' in ...` | sound 定义的文件路径不存在（如 `hd2/` 前缀 bug） | `cpp:7263389` |
| `Sound file '<file>' for sound '<sound>' does not exist (soundgroup: ...)` | 加载 sound 时文件缺失 | `cpp:8147261` |
| `Default sound file '<file>' for sound '<sound>' does not exist` | 同上（默认文件） | `cpp:8147180` |
| `No valid sound files for sound '<name>'` | sound 的所有文件都无效（如缺 `cyberstan_idle_combat_bgm`） | `cpp:8147275` |
| `Failed to load audio "<file>". SDL Error: "<err>"` | WAV 解码失败（OGG 误用、损坏、格式不支持等） | `cpp:8155909` |
| `For best performance and quality sound files should be in ...kHz` | 采样率非 44.1k（可播放但会转换） | `cpp:8155927` |
| `Missing sound: <name>` | 运行时找不到 sound | `cpp:8137294` |
| `Missing sound effect: <name>` / `Missing sound effect: <name>. <loc>` | 运行时找不到 soundeffect（事件/脚本/类别引用错误） | `cpp:8138354`、`1515731` |
| `couldn't find sound effect "<name>"` | 事件/脚本引用未知 soundeffect | `cpp:4975027` |
| `Sound effect with name '<name>' already added` | soundeffect 重名（重复定义/与其它 mod 冲突） | `cpp:8138202` |
| `Missing sound effect falloff: <name>` | `falloff` 名字拼错或未定义 | `cpp:8138259` |
| `Unable to find sound effect '<name>' when assigning category '<cat>'` | category 列表里写了不存在的 soundeffect | `cpp:7264135` |
| `Could not find any entity by the name "<name>"` | entity 名拼错/未加载（如新 muzzle/windup entity 名不一致） | `cpp:3792625`、`3792696` |
| `Texture "<path>" does not exist` | 粒子贴图/投射物贴图缺失（若复制粒子/视频资源时） | `cpp:4991601` |

- 额外检查：
  - `grep -n 'spth_pw_rgs_nova' error.log`：应**没有**报错（除非你故意保留日志对照）；
  - `grep -n 'cyberstan' error.log`：修完 cyberstan 后应没有对应 sound 缺失；
  - `grep -n 'For best performance and quality sound files' error.log`：应无新音频的警告；
  - 日志中若出现 `Could not find any entity by the name "spth_pw_rgs_nova_..."`，先查新 asset 是否在 `gfx/` 下、文件名/实体名是否一致。
- **注意**：错误可能只在首次加载/首次播放时出现；只启动游戏不进战斗，不能证明实体/声音绑定有效，只能验证加载与文件名。

### 7.4 是否值得启动游戏？

- **不值得**只为语法/引用/路径验证启动游戏：§7.1 静态检查 + CWTools + `git diff --check` 可以拦截绝大多数集成错误（拼写、路径、缺少引用、格式），成本低得多。
- **值得**在实现完成后做一次聚焦的游戏内测试，因为以下问题静态检查抓不到：
  - 充能是否在开火前结束、是否被截断；
  - 开火音是否在 7s/12s 内播完、是否有尾音被实体回收；
  - 与粒子/命中是否同步、是否被枪口/姿态遮挡/定位偏移；
  - 响度是否盖过其它武器/音效，是否与旧 Gungnir 有明显落差；
  - 多武器同时开火时 `max_audible` 是否导致声音丢失。
- 现行 4.6.2 最近一次启动**没有启用本 mod**（§4.5），所以要运行验证必须：
  1. 在启动器启用 `dev_touhou.mod`（或确认 workshop 版）并尽量只保留必要 mod；确认 `dlc_load.json` 含本 mod；
  2. 启动后检查 `error.log` 是否有本 mod 的基础加载错误（当前 4.6.2 下本 mod 的加载验证本身仍待完成，可能有无关错误干扰，见 `.agent/local_handoff.md:51-74`）；
  3. 进入实际战斗/测试存档，让装有 `TH_weapon_gungnir1` 的舰船对目标开火，镜头先后拉近/拉远，听充能与开火；或用临时测试武器/控制台触发（注意 `play_sound` 脚本测试只能验证音效播放，不能验证 projectile_gfx/entity 时序）。
- 若没有条件跑完整战斗，可退而求其次：
  - 静态检查 + 至少一次“启用 mod 启动到主菜单/读档”确认无 `Could not find sound file`/`Failed to load audio`/`Missing soundeffect` 等加载期错误；
  - 明确在交付说明中标注“游戏内听感/时序未验证”，不要写成已实测。

### 7.5 回退

- M1 的回退最简单：把 `th_weapon.txt:119`（及 `211`/`266` 若改过）改回 `"spth_gungnir_ballistic"`，删除或停用新增的 `sound/spth_pw_rgs_nova.asset`、`gfx/models/combat_items/spth_pw_rgs_nova.asset` 和末尾追加的 `spth_pw_rgs_nova_ballistic` 块即可；共享 Gungnir 定义完全没动，旧音效自动恢复。
- 若采用过 category 追加，回退时去掉 `sound/spth_category.asset` 新增行；若采用 M2/M3，回退需把 `spth_gungnir_ballistic` / 共享实体改回，并回归受影响武器。
- 音频文件可在 git 历史中删除/替换；未采用版本留在 `.local/`（不提交）。

---

## 8. 推荐改动清单（精确到文件与行号）

> 以下行号基于当前 `dev/4.6` 工作树 HEAD `74e9d643`（2026-12-25 读取）。本任务未执行这些改动。

### 8.1 M1（推荐）：PW RGS Nova 接入

| # | 文件 | 操作/位置 | 内容 |
|---|---|---|---|
| 1 | `sound/weapons/spth_pw_rgs_nova_charge_<ver>.wav` | 新增 | 充能片段；44.1k/16bit/stereo；目标 0.8–1.8s；末尾淡出 |
| 2 | `sound/weapons/spth_pw_rgs_nova_fire_<ver>.wav` | 新增 | 开火近层；从瞬态起；长度 < muzzle `state_time` |
| 3 | `sound/weapons/spth_pw_rgs_nova_fire_distance_<ver>.wav` | 新增（可选） | 开火远层；可低通/降电平；或复用 #2 |
| 4 | `sound/spth_pw_rgs_nova.asset` | 新增 | 定义 `sound` 与 `soundeffect`（见 §5.4；按最终选用的 `<ver>` 替换） |
| 5 | `gfx/models/combat_items/spth_pw_rgs_nova.asset` | 新增 | `spth_pw_rgs_nova_windup_entity` + `spth_pw_rgs_nova_muzzle_flash_entity`（见 §5.4） |
| 6 | `gfx/projectiles/thxl_weapons.txt` | 末尾 `2922` 行后追加 | `spth_pw_rgs_nova_ballistic`（克隆 `spth_gungnir_ballistic`，换两个 entity 名） |
| 7 | `common/component_templates/th_weapon.txt` | `119` 行 | `TH_weapon_gungnir1`：`projectile_gfx = "spth_gungnir_ballistic"` → `"spth_pw_rgs_nova_ballistic"` |
| 8 | `common/component_templates/th_weapon.txt` | `211` 行（可选） | `TH_weapon_gungnir2` 同理（仅当希望 Gungnir2 也换） |
| 9 | `common/component_templates/th_weapon.txt` | `266` 行（可选） | `TH_weapon_gungnir_large` 同理 |
| 10 | `sound/spth_category.asset` | `31` 行后、`32` 行 `}` 前（可选） | 追加 `spth_pw_rgs_nova_charge` / `spth_pw_rgs_nova_fire` / `spth_pw_rgs_nova_fire_distance`；不注册也可用 |
| 11 | `gfx/models/combat_items/spth_danmuku.asset` | **不修改** | 共享 Gungnir 实体保持原样（M1 约束） |
| 12 | `gfx/projectiles/thxl_weapons.txt` | `1019-1020` 等 | **不修改**（共享 Gungnir 绑定保持原样） |

**若要把目标换成其它既有武器**（只改一行，行号如下）：
- `TH_weapon_gungnir1_non_genso`：`common/component_templates/touhou_non_genso_parts.txt:141`
- `TH_weapon_gungnir2_non_genso`：`touhou_non_genso_parts.txt:230`
- `TH_weapon_spark` 系列：`th_weapon.txt:295/350/405` 等（但它们共用 `th_spark` 视觉/音效；若只给一个 Spark 换音，仍建议新 projectile_gfx）
- `TH_weapon_spark`（extra）：`th_weapon.txt:460`；`TH_weapon_spark1`：`528`；`spth_story_crisis_*_kinetic_weapon`：`spth_crisis_weapons.txt:61/193`；`touhou_animal_realm_titanic_1`：`th_weapon.txt:3669`
- 注意：改 `projectile_gfx` 行不会改变数值/槽位/本地化；若目标武器共用同一个模板 key，多个舰船/部件会同时变。

**M1 的“新增文件最少化”变体**：
- 若不想新增 `sound/spth_pw_rgs_nova.asset`，可把 §5.4 的 `sound`/`soundeffect` 定义追加到 `sound/spth_weapon_sounds.asset` 末尾（`152` 行后）；
- 若不想新增 `gfx/models/combat_items/spth_pw_rgs_nova.asset`，可把两个实体追加到 `gfx/models/combat_items/spth_danmuku.asset` 末尾（`1897` 行后）或 `160` 行后；但新文件更利于隔离/回退。

### 8.2 可选/后续

- 若需要“开火/充能”使用不同版本切换：修改 `sound/spth_pw_rgs_nova.asset` 中 `soundeffect.sounds` 的 sound 名（1 行）即可；也可改实体里的 soundeffect 名（2–3 行）。
- 若在游戏内发现充能/开火错位：按 §5.5 调整 `windup_entity` 事件的 `time`；若 windup 远长于 1.8s，将 `attack_3` 改 `looping = yes` + 循环充能音（局部改动 2–3 行）。
- 若需要更远/更近的距离感：调整 `falloff`（`falloff_weapons_xl` vs `falloff_weapons_close`）与 `volume`，不改 `falloff.asset`。
- 若用户最终要求“所有 Gungnir 都换音”：按 §5.7 方案 M2（改 `thxl_weapons.txt:1019-1020`）或 M3（改 `spth_danmuku.asset:119-160`）；做 M2/M3 前先列回归清单（8 / 37 个模板，或连 Spark windup 一起改的 41 个模板 + 巨构 attach）。

### 8.3 cyberstan 修复清单（后续任务，本次不改）

| # | 位置 | 改动 |
|---|---|---|
| 1 | `sound/spth_sound.asset:98-105` | 8 处 `file = "hd2/..."` → `file = "helldiver/..."` |
| 2 | `sound/helldiver/cyberstan_idle_combat_bgm.wav` | 补齐文件（HD2 原声）；若无法获得，选 §4.4 的 A/B/C 方案之一 |
| 3 | `sound/spth_sound.asset:101` 或 `gfx/models/ships/touhou_automaton_ship/touhou_automaton_ship.asset:197,215` | 若采用别名/改引用方案，二选一（见 §4.4） |
| 4 | `sound/spth_sound.asset:103,212-221` | 决定 `cyberstan_combat_bgm` 保留/删除/改为被引用 |
| 5 | `sound/spth_sound.asset:162-241` | 可选：按 `amb_battleship_hum` 增加 `is3d`/`falloff`/`fade_in`/`fade_out` |
| 6 | 验证 | 静态脚本 0 missing；启用 mod 后进入 automaton ship `combat_moving`/`death`，error.log 无 `Could not find sound file` / `No valid sound files` |

### 8.4 明确不改的文件

- `gfx/models/combat_items/spth_danmuku.asset:119-160`（共享 Gungnir 实体）——M1 不改。
- `gfx/projectiles/thxl_weapons.txt:6-7,50-51,95-96,142-143,186-187,1019-1020,1038-1039,1057-1058,1295,1339,1385,1429,1473`（共享绑定）——M1 不改。
- `gfx/models/ships/megastructures/spth_precursor_mega/forerunner_key_ship.asset:100`（巨构 attach）——M1 不改。
- `sound/falloff.asset`（游戏文件）——不改。
- `sound/spth_sound.asset` 的 cyberstan 行——留到单独修复任务（本次只记录建议）。
- 武器数值/windup/damage/total_fire_time/component set/科技/本地化——不改（除非另开新武器任务）。

---

## 9. 风险与回退

| 风险 | 触发条件 | 缓解/验证 | 回退 |
|---|---|---|---|
| 开火音被截断 | 使用 `pristine` 等长音，muzzle `state_time` 不足（如 7.0s） | 专用 muzzle `state_time = 12.0`；或使用 `3s1`/`Ultrashort`；实测听尾音 | 调小音量/换短版；改 `state_time` |
| 充能与开火错位 | 充能音长 ≠ 实际 windup T；`time` 未对齐 | 先测 T；按 §5.5 调 `time` 或改 `attack_3 looping=yes` + 循环充能；不要改武器 windup | 回退充能事件为旧 `titan_laser_windup_*`；或去掉充能只留开火 |
| 过响/削波/盖过其它音效 | 新素材 LUFS/峰值过高；或多层叠加；或 `Weapon` 压缩器影响 | 源峰值 ≤ -1 dBFS；单层近+远；A/B 旧 Gungnir；`volume_random_offset`；必要时不注册 category | 下调 `volume`；回退 `th_weapon.txt:119` |
| 影响共享武器 | 误改 `spth_gungnir_*` 或 `spth_gungnir_ballistic` | 保留共享定义；M1 只改目标武器 `projectile_gfx`；§7.1 计数校验 | 恢复共享文件（git checkout）；只改 `th_weapon.txt:119` 回旧值 |
| 名字/路径拼错 | soundeffect/entity/projectile_gfx 不一致；`file` 写错目录 | §7.1 静态闭包 + `grep`；CWTools；日志关键字 | 修正名字；删除未引用定义 |
| OGG 误用 | 直接把 OGG 当音效 | 只用 WAV；`ffprobe` 检查 `pcm_s16le`/44100/2ch | 重转 WAV |
| 实体/投射物未加载 | 新 `gfx` 文件未放对目录/扩展名、实体重名 | 放在 `gfx/models/combat_items/` 或追加 `spth_danmuku.asset`；检查日志 `Could not find any entity by the name` | 修正路径/删除重复 |
| 现有 cyberstan 问题扩大 | 修路径时漏文件、或误改 automaton 状态 | 按 §8.3 清单；静态 0 missing；日志验证 | 还原 `spth_sound.asset` cyberstan 段 |
| 游戏内测试受 4.6.2 其它错误干扰 | 当前 4.6.2 下本 mod 加载验证未完成 | 先单独验证加载；区分无关 mod/日志噪声；只关注本任务相关关键字 | 不把无关错误归因于音效 |

---

## 10. 附录

### A. 关键证据索引

**反编译源码 `stellaris4.6.2.cpp`**
- 音频格式/加载：`8155894`（`SDL_LoadWAV_RW_DEFAULT`）、`8155909`（`Failed to load audio`）、`8155927`（44.1kHz 性能提示）、`7787270-7787770`（SDL WAV RIFF 校验）、`8712070`（`ov_clear`/Vorbis，音乐路径）、`7306143/7306145/7306158`（mod 打包扩展名分类）。
- sound/soundeffect 解析/校验：`7263389`（缺文件）、`7264135`（category 列表中的 soundeffect 不存在）、`8137294`（Missing sound）、`8138202`（soundeffect 重名）、`8138259`（falloff 缺失）、`8138354`（Missing soundeffect）、`8147180/8147261/8147275`（sound 文件缺失/无有效文件）、`8146576-8146681`（`AudioCategoryCreate` 复用同名 category）、`8151849-8152080`（`PdxAudio::DoesFileExist`）。
- 实体/声音生命周期：`5025540-5025590`（muzzle flash 生成、挂载、`DestroyInstanceOnStateDone`）、`5026739-5026772`（`GetMuzzleFlashEntity`）、`4170384-4170451`（`DestroyInstanceOnStateDone`）。
- 其它：`7349217`（`start_events` 在状态切换时执行）、`83837`（`play_sound` 文档）、`3792625/3792696`（找不到 entity）、`4991601`（贴图不存在）、`4975027/1515731`（找不到 soundeffect）。

**游戏原版（`/home/koishi/SteamLibrary/steamapps/common/Stellaris/`）**
- `sound/falloff.asset:52-103`（`falloff_fleet` / `falloff_weapons_distance/close/xl` 的参数）。
- `sound/soundeffects.asset:2272-2303`（distance titan 开火）、`2306-2320`（`laser_fire`）、`2807-2825`（`railgun_fire`）、`2916-2975`（titan windup/fire）、`1628-1705`（distance 远层 `playbackrate_random_offset = { 0.0 -2.05 }` 及循环环境音）。
- `sound/sound.asset:959-992`（titan windup/fire 的 sound 层与 priority/volume）、`1603-1608`（`distance_titan_laser_fire_01`）。
- `gfx/models/combat_items/_xl_weapon_entities.asset:851-924`（titan windup 三段，`attack_3 looping = yes`）、`1233-1249`（titan muzzle 7.0s）。
- `gfx/projectiles/xl_weapons.txt:269-270`（titan muzzle/windup 绑定）。
- `gfx/models/combat_items/_apocalypse_weapon_entities.asset:1158,1219,...`（event 中 `stop_on_state_change = yes`）。
- `sound/category.asset`（原版 `Weapon`/`Effects` category）、`sound/compressor.asset`。
- 统计：`sound/**/*.wav` 7025 个，全部 WAV；`music/` 才使用 `.ogg`。
- 版本：`launcher-settings.json:3`（v4.6.2 (9281)）。

**本 mod**
- `sound/spth_sound.asset:98-105`（cyberstan `hd2/`）、`162-241`（cyberstan soundeffect；`192-201` idle_combat，`212-221` combat）、`438-511`（HD2 效果）、`343-374`（UI/选择音）。
- `sound/spth_weapon_sounds.asset:1-60`（自定义武器 soundeffect 约定）、`62-99`（sound 定义/always_load）、`101-113`（missile idle）、`114-152`（kappa fire/hit/distance）。
- `sound/spth_category.asset:4-23`（Effects）、`24-42`（Weapon/压缩器）。
- `sound/gui/spth_gui_sound_effects.asset:1-46`（GUI soundeffect）。
- `gfx/models/combat_items/spth_danmuku.asset:119-160`（Gungnir muzzle/windup）、`161-223`（Gungnir bullet 家族）、`224-305`（Spark/Yuzhu）、`1133-1173`（superlaser）、`1656-1679`（gravity windup）。
- `gfx/projectiles/thxl_weapons.txt`：见 §3.3 行号表；末尾 `2922`。
- `gfx/models/ships/AGS_Ships/_AGS_Weapons.asset:96-103`（kappa muzzle entity 事件写法）。
- `gfx/models/ships/touhou_automaton_ship/touhou_automaton_ship.asset:47,73,99,125,152,179,197,215`（cyberstan BGM 用法）。
- `gfx/models/ships/th_combat_effects.asset:493-527`（多状态长特效）、`630-640`（HD2 环境音实体）。
- `common/component_templates/th_weapon.txt:112-203`（Gungnir1）、`204-257`（Gungnir2）、`259+`（Gungnir large）、`3659+`（animal realm）、`1254`（on_hit play_sound）。
- `common/component_templates/touhou_non_genso_parts.txt:134-141,223-230`（non-genso Gungnir）。
- `common/component_templates/spth_crisis_weapons.txt:30-289`（crisis Gungnir/Spark 武器；windup 行 47/92/137 等）。
- `common/inline_scripts/ship_components/spth_component_attributes.txt:1-20`；`spth_component_basic.txt:1-7`。
- `common/scripted_variables/spth_component_variables.txt:219-220,2379`（windup 数值与倍率）。
- `common/ambient_objects/touhou_amibent_objects.txt:1-6`、`spth_combat_effect_objects.txt:61-62`；`common/scripted_effects/spth_misc_effects.txt:2307+`；`events/spth_fleet_events.txt:6093-6096,6528-6531`。
- `interface/touhou_ext_helldiver_ui.gui:201`、`interface/touhou_toyohime_spell_word_ui.gui:631`、`common/ship_sizes/th_ship.txt:184`、`events/touhou_specimens_events.txt:60`（GUI/脚本引用 soundeffect）。
- `WIP/README.md:9-15`、`WIP/muzzle_flash/diffs/...`、`WIP/muzzle_flash/resources/utils/make_sml_common_muzzle_flash.py`（S/M/L 先例与回退说明）。

**Git 历史**
- `1955cb64`（2026-03-06，“update ambient effect and helldiver ui”）：建立 `sound/helldiver/`，正确使用 `helldiver/`。
- `0517b432`（2026-03-11，“new ship”）：加入 automaton ship、cyberstan 文件与 `hd2/` 路径、idle_combat soundeffect（无文件）。
- `2086cb50`（2026-12-21）：最近一次改 `spth_sound.asset`，未修 cyberstan。
- `6b04f419`（2024-09-23，“update weapon effects*2”）：首次加入 Gungnir muzzle/windup 实体，沿用 titan laser 声音。
- `a864b250`（“restore old combat effect”）：恢复旧战斗效果；`WIP/README.md:9-15` 说明 WIP 拆分已回退。
- `74e9d643`（当前 HEAD，2026-12）。

### B. 待 task-3/task-4 确认/回填的项

1. 四个版本的**真实时长与起止边界**；pristine 是否含明显充能段、开火瞬态位置。
2. 是否存在“充能/开火”分段；若没有，是否按 §5.3 的契约补切 `charge` 与 `fire`。
3. 最终推荐采用哪两个/三个文件（charge + fire + 可选 distance）；文件名与 `.agent/HD2_AUDIO_EXTRACTION.md` 对齐。
4. 源音频的 LUFS/峰值，用于校准 §5.6 的 `volume`。
5. 若要把音频用于超武/事件而非普通武器，确认是否改走 §3.5 的 `ambient_object` + 多状态实体路线。

### C. 术语

- **sound**：一条音频文件及其文件级参数（volume/priority/always_load）。
- **soundeffect**：可播放的“音效实体”，含 3D/衰减/循环/随机化等；实体/脚本/UI 引用它。
- **muzzle_flash_entity**：`projectile_gfx` 声明的开火瞬间特效实体（通常粒子+开火声），开火时生成、状态结束回收。
- **windup_entity**：`projectile_gfx` 声明的蓄力阶段特效实体（粒子+充能声）。
- **windup 三段**：Gungnir/vanilla titan 的 `0.8 + 0.6 + 0.4 = 1.8s` 状态骨架。
- **近/远双层**：同一个开火事件同时触发近层（`falloff_weapons_xl`）和远层（`falloff_weapons_distance`），分别服务近景与远景可闻性。
- **RGS Nova**：源视频/HD2 mod 中的《僚机计划》碳铀轨道炮音频变体；本方案用 `spth_pw_rgs_nova_` 前缀以区分来源。

---

*本文只新增 `.agent/WEAPON_AUDIO_SYSTEM.md`；未修改 `sound/`、`gfx/`、`common/` 等任何现有文件。*
