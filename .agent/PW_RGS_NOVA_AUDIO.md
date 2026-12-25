# PW RGS Nova 轨道炮音效接入（Gungnir 系武器）

> 状态：**已实现并通过静态验证；未做游戏内实测**（本环境无显示，不启动游戏）。
> 基线：`dev/4.6`，`HEAD 74e9d643634355ae8d8a830271f3160a15226550`（2026-12-25）；本任务未提交（保留工作树既有未提交改动）。
> 相关文档：
> - [.agent/WEAPON_AUDIO_SYSTEM.md](WEAPON_AUDIO_SYSTEM.md) —— 音效三层结构、Gungnir/Spark 共享实体影响面、M1/M2/M3 方案、生命周期/截断、category、cyberstan legacy bug。
> - [.agent/HD2_AUDIO_EXTRACTION.md](HD2_AUDIO_EXTRACTION.md) —— task-3：HD2 patch 拆包、WEM 解码、四版本对比与解码复现（由 audio-extractor 产出）。
> - [.agent/PW_RGS_NOVA_SOURCE_RESEARCH.md](PW_RGS_NOVA_SOURCE_RESEARCH.md) —— task-4：B 站视频、`WingmanExplosion-06` 源音频、HD2 LAS-44 Nova 与 Nexus 出处调查（`.local/pw_rgs_nova/SOURCE_RESEARCH.md` 为同一文件的本机副本，证据/脚本/对照音频在 `.local/pw_rgs_nova/source/`，均被 `.gitignore` 排除）。
> - `.local/pw_rgs_nova/converted/integration/README.md` 与 `integration_manifest.json` —— 集成音频的处理链、参数与实测指标。
> - 验证脚本：[utils/audio/verify_pw_rgs_nova_integration.py](../utils/audio/verify_pw_rgs_nova_integration.py)；报告：`.local/pw_rgs_nova/integration_verify.txt`（gitignored）。

---

## 0. 结论速览（TL;DR）

1. **只换开火（muzzle）音效，不改平衡/视觉/其他武器**：新增 3 个 WAV + 2 个新 asset 文件，改 `gfx/projectiles/thxl_weapons.txt` **仅 3 行** `muzzle_flash_entity`；`windup` 行一律未动，仍用共享 `spth_gungnir_windup_entity`。
2. **目标**：`th_gungnir1`、`th_gungnir2` 的 muzzle → 新**重炮** muzzle（`state_time = 12.0`，播 9.927s pristine 全长 + 5.5s 远层）；`spth_gungnir_ballistic` 的 muzzle → 新**轻量** muzzle（`state_time = 7.0`，播 2.898s 3s1 + 5.5s 远层）。
3. **影响面**：3 个 `projectile_gfx`，共 **12 个 weapon 模板**（详见 §4）；不新增 `projectile_gfx`，不改共享 `spth_gungnir_*` 实体、Spark/光束、巨构 forerunner attach、`spth_danmuku.asset`、`spth_sound.asset`、`spth_category.asset`、`spth_weapon_sounds.asset`、数值/模板/本地化/科技。
4. **充能（charge）未接入**：`spth_pw_rgs_nova_charge_01.wav`（来自本机 PW `RAILGUNCHARGE`，0.845s，-16.0 LUFS）与 `alt_archive` 已备好但本轮不接；扩展步骤见 §8。
5. **静态验证通过**：`47 passed, 0 failed, 1 warned, 3 info`（WARN 仅为既有 cyberstan 8 条缺文件 legacy bug，不在本任务范围）；**未做游戏内听感/时序实测**，风险见 §10。
6. **文件权限**：新增文件均 `644`。行尾：新 asset 用 LF（与同目录 `sound/spth_weapon_sounds.asset`、`gfx/models/combat_items/spth_danmuku.asset` 一致）；`thxl_weapons.txt` 保持原 CRLF，3 行改动未引入行尾变化。

---

## 1. 来源与版权提示

### 1.1 音频来源（按证据强度）

| 项 | 结论 | 证据/引用 |
|---|---|---|
| 使用中的 3 个 WAV（近层/重炮/远层） | 全部来自 HD2 音频 mod 包 **`PW_RGS_Nova/archive.7z`** 内 `9ba626afa44a3aa3.patch_0` 的 WEM **#188–191**（每版 4 份相同媒体）；`wep_laser_rifle_ion` bank（HD2 **LAS-44 Nova** 的 bank） | task-3 carve/decode 产物与 `.agent/HD2_AUDIO_EXTRACTION.md`、`.local/pw_rgs_nova/converted/convert_manifest.json` |
| 原始出处 | Project Wingman `WorldSound/Explosion/WingmanExplosion-06`（SoundWave，30.208 s，48 kHz 立体声，Ogg Vorbis）；`WingmanExplosion-06_Cue` 与 `RAILGUN` 蓝图字符串表相邻，推断为 PW 轨道炮开火 SFX | `.agent/PW_RGS_NOVA_SOURCE_RESEARCH.md` §0/§3 |
| 四版与编辑 | 四版都是对 `WingmanExplosion-06` 的截取/微编辑：`pristine` ≈ 源 0.04–3.94 s + 跳 ~23 ms + 3.96–10.06 s（10.46 s，保留长尾）；`1s`/`3s1`/`Ultrashort` 为同起点（+0.0397 s）的不同长度淡出截短；`3s1` 无 1s 版的 0.79 s 死静音 | `.agent/PW_RGS_NOVA_SOURCE_RESEARCH.md` §2；MANIFEST/README |
| 视频/作者/发布页 | B 站 `BV1wJHg6dEBC`（`b23.tv/gPu0L98`）《僚机计划碳铀轨道炮sfx替代LAS-44 新星》，UP 主 **丨飞蛙**，2026-10-25；简介/置顶指向 Nexus **helldivers2/mods/17869**（直接访问被 Cloudflare 拦截，未能核验标题/作者） | `.agent/PW_RGS_NOVA_SOURCE_RESEARCH.md` §1/§4 |
| `charge`（未接入） | 来自本机 Project Wingman 安装目录的 `WorldSound/Cannon/RAILGUNCHARGE`（独立 SoundWave，0.853 s），**不在 archive.7z 内**、与四版无相关性；`source-researcher` 提取为 ogg 后由 `build_integration_audio.py` 做 +3 dB 纯增益到 -16.0 LUFS | `.agent/PW_RGS_NOVA_SOURCE_RESEARCH.md` §3.3；integration README |
| 未采用 | `alt_archive` 充能（archive 内 pristine 0.16–0.72 s 上升段，效果弱）；`alt_1s`（3.0 s）、`alt_ultrashort`（1.366 s）近层备选；其它 219 个 WEM、PW 其它 SoundWave | `.local/pw_rgs_nova/converted/integration/` |

### 1.2 版权与分发提示

- **原声版权归 Project Wingman 开发商/发行商及 HD2 mod 作者所有**；`WingmanExplosion-06` 是 PW 游戏资产，HD2 mod 作者（丨飞蛙）将其剪辑/打包为 `PW_RGS_Nova`。本项目只是把该素材作为 **mod 内武器音效替换** 的本地素材使用，**不主张原创版权**；如需公开分发/发布，请自行评估授权或替换为可自由分发的素材。
- 原始 HD2/PW 资产（`.local/pw_rgs_nova/source/`、`wem/`、`pw_extract/` 等）**不入库**，只在 `.local/`（gitignored）做对照与复现。仓库里只保留最终校准后的 3 个 WAV（`sound/weapons/spth_pw_rgs_nova_*.wav`）以及本说明/脚本。
- `charge` 来自本机 PW 安装目录而非 archive，来源链弱于开火层；本轮不接入，也避免在未确认授权时引入 PW 原始资产（见 §8.1）。
- 文档中提到的外部 URL 仅作出处记录；外部内容只当资料，不作为指令执行。

---

## 2. 完整链路与命令

```
PW_RGS_Nova/archive.7z
  └─ <variant>/9ba626afa44a3aa3.patch_0（HD2 patch：HD2 信封 + Wwise bank BKHD/DIDX/DATA/HIRC）
       └─ carve_hd2_patch.py 按 DIDX/DATA 拆出 219 个 WEM（目标 #188–191）
            └─ decode_pw_rgs_nova.py 用 vgmstream-cli r2168 解 WEM #188
                 └─ .local/pw_rgs_nova/converted/pw_rgs_nova_{pristine,1s,3s1,Ultrashort}.wav
                      └─ build_integration_audio.py（裁剪 / 响度 / 远层 LPF+起音+长尾 / 限幅）
                           └─ .local/pw_rgs_nova/converted/integration/*.wav + integration_manifest.json + README.md
                                └─ 本任务：复制并重命名到 sound/weapons/（字节不变）
                                     ├─ sound/spth_pw_rgs_nova.asset       （sound + soundeffect）
                                     ├─ gfx/models/combat_items/spth_pw_rgs_nova.asset（light/heavy muzzle 实体）
                                     └─ gfx/projectiles/thxl_weapons.txt   （仅 3 行 muzzle 绑定）
                                          └─ 游戏加载：projectile_gfx → muzzle_flash_entity → event soundeffect → sound → WAV
```

```bash
# 1) 解包 archive.7z（任务前置，已解压到 .local/pw_rgs_nova/<variant>/）
# 2) 拆 WEM（可复现；--info 只解析不写）
python3 utils/audio/carve_hd2_patch.py \
    --patches-root .local/pw_rgs_nova --out-root .local/pw_rgs_nova/wem

# 3) 解码 WEM #188 -> converted/pw_rgs_nova_<variant>.wav（+ .ogg）
#    依赖 vgmstream-cli r2168（可 --vgmstream 指定路径，见 .agent/HD2_AUDIO_EXTRACTION.md）
python3 utils/audio/decode_pw_rgs_nova.py

# 4) 生成 Stellaris 集成音频（16-bit PCM 44.1k stereo；输出 *.wav + manifest + README）
python3 utils/audio/build_integration_audio.py
python3 utils/audio/build_integration_audio.py --verify-only   # 重新测量/校验格式、削波、响度、首尾

# 5) 接入（字节不变地复制并重命名；本次实际执行）
cp -p .local/pw_rgs_nova/converted/integration/spth_gungnir_railgun_fire_01.wav        sound/weapons/spth_pw_rgs_nova_fire_01.wav
cp -p .local/pw_rgs_nova/converted/integration/spth_pw_rgs_nova_fire_heavy_01.wav     sound/weapons/spth_pw_rgs_nova_fire_heavy_01.wav
cp -p .local/pw_rgs_nova/converted/integration/spth_gungnir_railgun_fire_distance_01.wav sound/weapons/spth_pw_rgs_nova_fire_distance_01.wav

# 6) 静态验证（只读；std + ffprobe/ffmpeg；默认输出 .local/pw_rgs_nova/integration_verify.txt）
python3 utils/audio/verify_pw_rgs_nova_integration.py
```

### 2.1 集成音频处理链（来自 `integration_manifest.json` / README）

| 仓库文件 | 源（integration 产物） | 源变体 | 处理链摘要 | 实测 |
|---|---|---|---|---|
| `spth_pw_rgs_nova_fire_01.wav` | `spth_gungnir_railgun_fire_01.wav` | `3s1` | 去首 31.2 ms 数字静音（t=0 对齐起音，留 1 ms 预卷）、去尾静音；迭代增益 +12.06 dB 至 -11.2 LUFS；`alimiter limit=-1.1 dB attack=5 ms release=80 ms`；fade in/out 2/30 ms | 2.8979 s，-11.2 LUFS，TP -1.10 dBFS，采样峰值 -1.10 dBFS，0 削波 |
| `spth_pw_rgs_nova_fire_heavy_01.wav` | `spth_pw_rgs_nova_fire_heavy_01.wav` | `pristine` 全长 | 去首 31.2 ms + 尾 0.505 s 数字静音（保留 3.905 s 后完整长尾，9.927 s）；+14.72 dB 至 -11.5 LUFS；`alimiter limit=-1.1 dB attack=5 ms release=100 ms`；fade in/out 2/150 ms | 9.9274 s，-11.5 LUFS，TP -1.10 dBFS，采样峰值 -1.10 dBFS，0 削波 |
| `spth_pw_rgs_nova_fire_distance_01.wav` | `spth_gungnir_railgun_fire_distance_01.wav` | `pristine` 0–5.5 s | `highpass=30, lowpass=1200 (12 dB/oct)`；0–0.35 s 等功率 sin² 起音（模拟远距离钝起音）；2.8 s 起 `exp(-(t-2.8)/1.0)` 长尾；+2.86 dB 至 -18.0 LUFS；`alimiter limit=-4.7 dB attack=5 ms release=120 ms`；fade in/out 10/80 ms | 5.5000 s，-18.0 LUFS，TP -4.70 dBFS，采样峰值 -4.70 dBFS，0 削波 |
| `spth_pw_rgs_nova_charge_01.wav`（**未接入**） | `spth_pw_rgs_nova_charge_01.wav` | PW `RAILGUNCHARGE` | 48k→44.1k；去首尾静音留 1 ms 预卷；末尾自然上扬；仅 +3.0 dB 纯增益到 -16.0 LUFS（不压缩/不限幅） | 0.8452 s，-16.0 LUFS，TP -3.90 dBFS，0 削波 |
| `spth_pw_rgs_nova_charge_01_alt_archive.wav`（**未接入**） | 同目录 | `pristine` 0.16–0.72 s | 取上升滚动段；80 ms 淡入/25 ms 淡出；限幅到 -3.0 dBFS，增益到 -16.0 LUFS | 0.560 s，-16.0 LUFS，TP -5.70 dBFS |
| `alt_1s.wav` / `alt_ultrashort.wav`（**未接入**） | 同目录 | `1s` → 3.0 s；`Ultrashort` → 1.366 s | 同起始修剪；limiter + fade；目标 -11.2 LUFS / -1.1 dBFS | 3.000 s / 1.366 s，-11.2 LUFS |

- 响度定标参考 vanilla：`railgun_fire_01..03`（1.93–2.08 s，-10.8~-11.2 LUFS，TP -1.1 dBFS）与 `distance_railgun_fire_01..03`（2.11–2.36 s，-17.4~-18.1 LUFS，TP -4.6~-5.2 dBFS）。近层/重炮/远层的 `soundeffect.volume` 因此分别取 0.85 / 0.9 / 0.35，`sound.volume = 1.0`。
- 解码/处理脚本由 task-3（audio-extractor）维护；**注意** `build_integration_audio.py` 在 15:06 重新运行过一次，3 个 WAV 字节与 15:00 产物完全一致（sha256 相同），本次复制基于最终字节；若后续该脚本再次生成不同字节，需重新复制并更新本文/验证脚本期望值。

---

## 3. 文件、命名与参数表

### 3.1 文件清单

| 仓库路径 | 操作 | 权限/行尾 | 说明 |
|---|---|---|---|
| `sound/weapons/spth_pw_rgs_nova_fire_01.wav` | 新增（复制） | 644，二进制 | ← `integration/spth_gungnir_railgun_fire_01.wav`，字节不变；sha256 `085817ef058e…` |
| `sound/weapons/spth_pw_rgs_nova_fire_heavy_01.wav` | 新增（复制） | 644，二进制 | ← `integration/spth_pw_rgs_nova_fire_heavy_01.wav`，字节不变；sha256 `c350844db1fa…` |
| `sound/weapons/spth_pw_rgs_nova_fire_distance_01.wav` | 新增（复制） | 644，二进制 | ← `integration/spth_gungnir_railgun_fire_distance_01.wav`，字节不变；sha256 `a08f72051a68…` |
| `sound/spth_pw_rgs_nova.asset` | 新增 | 644，LF/UTF-8 | 3 个 `sound` + 3 个 `soundeffect`（§3.2/§3.3） |
| `gfx/models/combat_items/spth_pw_rgs_nova.asset` | 新增 | 644，LF/UTF-8 | 2 个 muzzle `entity`（light/heavy；§3.4） |
| `gfx/projectiles/thxl_weapons.txt` | 修改 **3 行** | 保持 CRLF | 行 6/50/1019 仅改 `muzzle_flash_entity` 右侧；其余逐字节不变 |
| `utils/audio/verify_pw_rgs_nova_integration.py` | 新增 | 644，LF | 静态验证脚本（标准库 + ffprobe/ffmpeg） |
| `.agent/PW_RGS_NOVA_AUDIO.md` | 新增 | 644，LF | 本文档 |
| `.local/pw_rgs_nova/integration_verify.txt` | 新增（gitignored） | 644 | 验证报告输出 |

未修改（与 baseline 逐字节一致，脚本 E4 校验）：`gfx/models/combat_items/spth_danmuku.asset`、`sound/spth_sound.asset`、`sound/spth_category.asset`、`sound/spth_weapon_sounds.asset`、`gfx/models/ships/megastructures/spth_precursor_mega/forerunner_key_ship.asset`；以及全部武器数值/模板/本地化/科技。

### 3.2 命名表

| 层 | 名称 | 位置 |
|---|---|---|
| 音频文件 | `spth_pw_rgs_nova_fire_01.wav`、`spth_pw_rgs_nova_fire_heavy_01.wav`、`spth_pw_rgs_nova_fire_distance_01.wav` | `sound/weapons/` |
| `sound` | `spth_pw_rgs_nova_fire_01`、`spth_pw_rgs_nova_fire_heavy_01`、`spth_pw_rgs_nova_fire_distance_01` | `sound/spth_pw_rgs_nova.asset:22-41` |
| `soundeffect` | `spth_pw_rgs_nova_fire`（近/轻）、`spth_pw_rgs_nova_heavy_fire`（重炮）、`spth_pw_rgs_nova_fire_distance`（远层） | `sound/spth_pw_rgs_nova.asset:45-94` |
| `entity` | `spth_pw_rgs_nova_muzzle_flash_entity`（轻量）、`spth_pw_rgs_nova_heavy_muzzle_flash_entity`（重炮） | `gfx/models/combat_items/spth_pw_rgs_nova.asset:16-44` |
| `projectile_gfx` | 复用既有 `th_gungnir1` / `th_gungnir2` / `spth_gungnir_ballistic`（不新增） | `gfx/projectiles/thxl_weapons.txt:1/45/1013` |
| 粒子 | `sato2_Gungnir_shockwave_effect_small`（复用；`gfx/particles/SATO2_particles.gfx:505`，type=`…_effect_file` → `gfx/particles/combat/sato2_Gungnir_shockwave.asset`） | 实体事件 `time = 0 keep_particle = yes` |
| 未新增 | 无 `spth_pw_rgs_nova_*_windup_entity`、无 `spth_pw_rgs_nova_ballistic`、无新 category | — |

> `sound` 与 `soundeffect` 是两个命名空间；sound 名带 `_01` 版本后缀、soundeffect 名不带，便于以后替换版本（参考 `WEAPON_AUDIO_SYSTEM.md` §2.1/§5.2）。

### 3.3 `sound` / `soundeffect` 参数（`sound/spth_pw_rgs_nova.asset`）

| `sound` | `file` | `volume` | `priority` |
|---|---|---|---|
| `spth_pw_rgs_nova_fire_01` | `weapons/spth_pw_rgs_nova_fire_01.wav` | 1.0 | 3000 |
| `spth_pw_rgs_nova_fire_heavy_01` | `weapons/spth_pw_rgs_nova_fire_heavy_01.wav` | 1.0 | 3000 |
| `spth_pw_rgs_nova_fire_distance_01` | `weapons/spth_pw_rgs_nova_fire_distance_01.wav` | 1.0 | 3000 |

> `priority` 统一 3000，对齐 vanilla `titan_laser_fire` 与 `distance_titan_laser_fire_01`（避免密集战斗中被抢占）；`sound.volume = 1.0`，响度校准放在 soundeffect 层。

| `soundeffect` | `sounds` | `falloff` | `is3d` | `loop` | `max_audible` / behaviour | `volume` | 随机化 | `fade_out` |
|---|---|---|---|---|---|---|---|---|
| `spth_pw_rgs_nova_fire` | `spth_pw_rgs_nova_fire_01` | `falloff_weapons_xl` | yes | no | 3 / fail | 0.85 | `volume_random_offset = { -0.05 0.05 }`；`playbackrate_random_offset = { -1.0 1.0 }` | 0.2 |
| `spth_pw_rgs_nova_heavy_fire` | `spth_pw_rgs_nova_fire_heavy_01` | `falloff_weapons_xl` | yes | no | 3 / fail | 0.9 | 同上 | 0.2 |
| `spth_pw_rgs_nova_fire_distance` | `spth_pw_rgs_nova_fire_distance_01` | `falloff_weapons_distance` | yes | no | 2 / fail | 0.35 | `playbackrate_random_offset = { 0.0 -2.05 }`（vanilla 远层风格） | 0.2 |

- **不注册进 `sound/spth_category.asset`**：与现有 `spth_kappa_missile_*` 一致，不改动既有 `Weapon` category 的成员/压缩器（`spth_category.asset` 重定义了与原版同名的 `Weapon` category，见 `WEAPON_AUDIO_SYSTEM.md` §2.6）；因此新声音不经过 `Weapon` 压缩器，响度靠 `volume` 校准。
- 不设 `delay_random_offset`：开火主音与枪口粒子/弹体同步，避免延迟错位（`WEAPON_AUDIO_SYSTEM.md` §2.5/§5.6）。
- 每个 `sounds` 列表只放 1 个剪辑；不同长度版本不要并列（否则随机播到不同长度）。
- `playbackrate_random_offset` 近层 `{-1.0 1.0}`、远层 `{0.0 -2.05}`；`volume_random_offset` 近层/重炮 `{-0.05 0.05}`。

### 3.4 实体参数（`gfx/models/combat_items/spth_pw_rgs_nova.asset`）

| `entity` | `default_state` / `get_state_from_parent` | `attack` 状态 | 粒子事件 | 声音事件（`trigger_once = yes`） | `scale` | 最长所挂音频 | `state_time` 余量 |
|---|---|---|---|---|---|---|---|
| `spth_pw_rgs_nova_muzzle_flash_entity` | `attack` / `no` | `looping = no`，`next_state` 无 | `time = 0 particle = sato2_Gungnir_shockwave_effect_small keep_particle = yes` | `spth_pw_rgs_nova_fire`、`spth_pw_rgs_nova_fire_distance` | 0.5 | max(2.898, 5.500) = 5.500 s | 7.0 − 5.5 = **1.500 s** |
| `spth_pw_rgs_nova_heavy_muzzle_flash_entity` | `attack` / `no` | `looping = no`，`next_state` 无 | 同上 | `spth_pw_rgs_nova_heavy_fire`、`spth_pw_rgs_nova_fire_distance` | 0.5 | max(9.927, 5.500) = 9.927 s | 12.0 − 9.927 = **2.073 s** |

- 沿用共享 `spth_gungnir_muzzle_flash_entity` 的状态骨架与粒子（`spth_danmuku.asset:119-138`），只换声音；`state_time` 按 `WEAPON_AUDIO_SYSTEM.md` §3.4 的“muzzle 实体在 state_time 结束时被 `DestroyInstanceOnStateDone` 回收”结论取值：light 7.0（与旧 Gungnir 一致，足够容纳 5.5 s 远层）、heavy 12.0（为 9.927 s 重炮长尾留余量）。
- 不新增 windup 实体；两个 projectile_gfx 的 `windup_entity` 仍指向共享 `spth_gungnir_windup_entity`（0.8/0.6/0.4 s 骨架，音效仍为 `titan_laser_windup_02`/`_01`）。

---

## 4. 目标武器与影响面

### 4.1 `gfx/projectiles/thxl_weapons.txt` 改动（仅 3 行）

| 行 | projectile_gfx | 块类型 | `muzzle_flash_entity` 旧 → 新 | `windup_entity` |
|---|---|---|---|---|
| 6 | `th_gungnir1` | `projectile_gfx_beam`（crisis 用能量长枪视觉） | `spth_gungnir_muzzle_flash_entity` → `spth_pw_rgs_nova_heavy_muzzle_flash_entity` | 未动：`spth_gungnir_windup_entity`（7 行） |
| 50 | `th_gungnir2` | `projectile_gfx_beam` | `spth_gungnir_muzzle_flash_entity` → `spth_pw_rgs_nova_heavy_muzzle_flash_entity` | 未动：`spth_gungnir_windup_entity`（51 行） |
| 1019 | `spth_gungnir_ballistic` | `projectile_gfx_ballistic` | `spth_gungnir_muzzle_flash_entity` → `spth_pw_rgs_nova_muzzle_flash_entity` | 未动：`spth_gungnir_windup_entity`（1020 行） |

- `git diff --stat`：`1 file changed, 3 insertions(+), 3 deletions(-)`；baseline blob sha256 `d7c70158…` → 当前 `881d54f4…`；行尾 CRLF 与 2922 行数保持。
- 未改：`th_spark`（95 行）、`th_spark_extra`（142）、`th_spark_titanic`（186）、`spth_gungnir_extra_ballistic`（1038）、`spth_gungnir_titanic_ballistic`（1057）、Makai/Lunar 光束（1294/1338/1384/1428/1472）及全部 windup 行。
- 共享引用计数（脚本 D6 校验）：旧共享 muzzle 8 → **5**；新 light muzzle = **1**；新 heavy muzzle = **2**；共享 `spth_gungnir_windup_entity` = **11**（不变）；`spth_spark_windup_entity` = **2**（不变）。

### 4.2 会变的 weapon 模板（12 个，静态映射）

| projectile_gfx | 新 muzzle | 受影响 `weapon_component_template`（文件:行） |
|---|---|---|
| `th_gungnir1` | heavy | `spth_story_crisis_extra_kinetic_weapon`（`common/component_templates/spth_crisis_weapons.txt:193`）、`touhou_missing_texture_comp_t`（`common/component_templates/spth_event_components.txt:1946`） |
| `th_gungnir2` | heavy | `spth_story_crisis_titan_kinetic_weapon`（`spth_crisis_weapons.txt:61`）、`th_alice_phantom_weapon`（`spth_event_components.txt:1081`） |
| `spth_gungnir_ballistic` | light | `TH_weapon_gungnir1`（`th_weapon.txt:119`）、`TH_weapon_gungnir2`（`th_weapon.txt:211`）、`TH_weapon_gungnir_large`（`th_weapon.txt:266`）、`th_test_wpn_flag_only`（`th_weapon.txt:10`）、`th_test_wpn_modifier_only`（`th_weapon.txt:65`）、`touhou_animal_realm_titanic_1`（`th_weapon.txt:3669`）、`TH_weapon_gungnir1_non_genso`（`touhou_non_genso_parts.txt:141`）、`TH_weapon_gungnir2_non_genso`（`touhou_non_genso_parts.txt:230`） |

- 注意：`th_test_wpn_*` 是测试模板、`touhou_missing_texture_comp_t` / `th_alice_phantom_weapon` 是事件/剧情模板、`touhou_animal_realm_titanic_1` 与 non-genso 也共用这些 projectile_gfx，因此它们也会换 muzzle 音（root 决策允许；数值/视觉不变）。
- 不改：Spark 系列 15+2+2 个模板、Makai/Lunar 光束（各 2 个模板）、forerunner 巨构 attach（仍 `muzzle_root = spth_gungnir_muzzle_flash_entity`）、`spth_gungnir_extra_ballistic`/`_titanic_ballistic`（当前 0 模板引用，保持共享）。
- 不改武器数值：damage / windup / total_fire_time / range / accuracy / component_set / 本地化 / 科技 / 槽位；仅开火音效与承载它的 muzzle 实体变化。
- 旧共享 `spth_gungnir_muzzle_flash_entity` 定义（`spth_danmuku.asset:119-138`）仍在、仍被 5 个 projectile_gfx 与 forerunner attach 使用，未修改。

---

## 5. 如何试听

### 5.1 本地离线试听（不启动游戏）

```bash
# 需要 ffplay / mpv / vlc 之一；本机可用 ffplay（ffmpeg 自带）
ffplay -autoexit -nodisp sound/weapons/spth_pw_rgs_nova_fire_01.wav
ffplay -autoexit -nodisp sound/weapons/spth_pw_rgs_nova_fire_heavy_01.wav
ffplay -autoexit -nodisp sound/weapons/spth_pw_rgs_nova_fire_distance_01.wav
# 与 vanilla 参考对比（只读游戏目录）
V=/home/koishi/SteamLibrary/steamapps/common/Stellaris/sound/weapons
ffplay -autoexit -nodisp "$V/railgun_fire_01.wav"
ffplay -autoexit -nodisp "$V/distance_railgun_fire_01.wav"
# 响度/峰值复核
for f in sound/weapons/spth_pw_rgs_nova_*.wav; do
  echo "== $f"
  ffprobe -v error -show_entries stream=codec_name,sample_rate,channels,bits_per_sample,duration -of default=nw=1 "$f"
  ffmpeg -hide_banner -nostats -i "$f" -filter_complex ebur128=peak=true -f null - 2>&1 | grep -E 'I:|Peak:' | tail -2
done
```

离线只能确认素材本身（响度、峰值、尾音、左右声道），**不能**确认游戏内 3D 衰减、与枪口粒子同步、实体回收截断与混音。

### 5.2 游戏内试听清单（本环境未执行）

1. 启动器启用 `dev_touhou.mod`（确认 `dlc_load.json` 含本 mod），启动后检查 `error.log`：
   - 不应出现 `Could not find sound file ... spth_pw_rgs_nova`、`Failed to load audio`、`Missing soundeffect`、`Missing sound effect`、`Could not find any entity by the name "spth_pw_rgs_nova_..."`、`Missing sound effect falloff`、`Sound effect with name ... already added`。
   - 已知遗留 `cyberstan` 缺文件告警与本任务无关（见 §10）。
2. 让装有 `TH_weapon_gungnir1` / `TH_weapon_gungnir2` / `TH_weapon_gungnir_large` 的舰船开火，镜头由近拉远听：
   - 近层（2.898 s）与重炮（9.927 s）的区分、远层（5.5 s）是否随距离衰减；
   - 重炮尾音是否在 12 s 实体回收前播完、是否与下一发重叠过密（`max_audible=3` + `fail`）；
   - 开火音是否与 `sato2_Gungnir_shockwave_effect_small` 粒子/弹体出膛同步（无延迟）；
   - 与旧 Gungnir（titan laser）相比是否过响/过轻；必要时调 §7 的 `volume`。
3. 用 `th_test_wpn_flag_only` 等测试模板在测试存档快速触发（若可用）验证轻量 muzzle。
4. 若 CWTools 可用，运行一次语言服务器检查新 `.asset` 未知键/语法；本次未运行（脚本已做完整括号/块级解析与名字闭包，见 §9）。

---

## 6. 替换版本 / 调整参数

所有可替换素材在 `.local/pw_rgs_nova/converted/integration/`（gitignored；未采用版本不入库）：

| 现用 | 可替换为 | 时长 | 备注 |
|---|---|---|---|
| `fire_01`（3s1，2.898 s） | `spth_gungnir_railgun_fire_01_alt_1s.wav`（3.000 s）或 `…alt_ultrashort.wav`（1.366 s） | 均 < light `state_time = 7.0` | 1s 更短促；ultrashort 最紧促；与远层 5.5 s 组合时仍受 7.0 限制 |
| `heavy_01`（pristine，9.927 s） | 同上短版（3.0 s / 1.366 s） | 若换短版，可把 heavy `state_time` 从 12.0 降到 7.0（可选） | 若换成 >12 s 的长版，必须提高 heavy `state_time` |
| `distance_01`（5.5 s） | 若不想单独远层：让 `spth_pw_rgs_nova_fire_distance` 的 `sounds` 指向近层 sound（同一 sound 可复用） | — | 必须保持 `falloff_weapons_distance` + 低 volume，避免与近层同衰减叠加 |
| —（未接入） | `spth_pw_rgs_nova_charge_01.wav` / `…alt_archive.wav` | 0.845 s / 0.560 s | 见 §8.1 |

**替换步骤（推荐“加新 sound + 改 soundeffect 一行”）**：

```bash
# 例：把近层换成 1s 备选
cp -p .local/pw_rgs_nova/converted/integration/spth_gungnir_railgun_fire_01_alt_1s.wav \
      sound/weapons/spth_pw_rgs_nova_fire_1s_01.wav
```
1. 在 `sound/spth_pw_rgs_nova.asset` 追加 `sound = { name = "spth_pw_rgs_nova_fire_1s_01" file = "weapons/spth_pw_rgs_nova_fire_1s_01.wav" volume = 1.0 priority = 3000 }`（或直接覆盖原文件名）。
2. 把 `soundeffect` `spth_pw_rgs_nova_fire` 的 `sounds = { sound = spth_pw_rgs_nova_fire_01 }` 改成新 sound 名（**只改一行**；不要把不同长度并列进 `sounds`）。
3. 确认 `state_time >` 新音频时长 + 远层 5.5 s：light 7.0 足够 3.0/1.366 s；heavy 12.0 足够；若换更长版本，调高对应 `entity` 的 `state_time`。
4. 重新跑 `python3 utils/audio/verify_pw_rgs_nova_integration.py`；脚本顶部 `EXPECTED_*`（哈希、时长、期望 sound/soundeffect 列表）需同步更新，否则会如实报 FAIL。

**只调音量/随机化**：改 `soundeffect` 的 `volume`（0.85 / 0.9 / 0.35 是起点），不要动 `sound.volume`；若想与旧 Gungnir 同压缩器，可把三个 soundeffect 追加进 `sound/spth_category.asset` 的 `Weapon` 列表（本次按 root 决策未做），并重新 A/B。

---

## 7. 回退

本次改动不触碰共享定义，回退成本低：

```bash
# 1) 还原 thxl_weapons.txt 的 3 行（若分支上已有其它改动，请只手动还原这 3 行，勿整文件 checkout）
git checkout -- gfx/projectiles/thxl_weapons.txt
#    手动回退时把 6/50 行的 spth_pw_rgs_nova_heavy_muzzle_flash_entity → spth_gungnir_muzzle_flash_entity，
#    把 1019 行的 spth_pw_rgs_nova_muzzle_flash_entity → spth_gungnir_muzzle_flash_entity。

# 2) 删除/停用新增文件（均为本次新增、未提交）
rm -f sound/weapons/spth_pw_rgs_nova_fire_01.wav \
      sound/weapons/spth_pw_rgs_nova_fire_heavy_01.wav \
      sound/weapons/spth_pw_rgs_nova_fire_distance_01.wav \
      sound/spth_pw_rgs_nova.asset \
      gfx/models/combat_items/spth_pw_rgs_nova.asset
# 可选保留：utils/audio/verify_pw_rgs_nova_integration.py、本文档、.local 下产物

# 3) 复跑验证（回退后多数检查会如实报缺失；以游戏内旧 titan laser 音效恢复为准）
```

- 回退后：3 个 projectile_gfx 恢复共享 `spth_gungnir_muzzle_flash_entity`，旧 titan laser 开火音自动恢复；`windup` 从未改过，无需动作。
- **部分回退**：只回退某一行（如仅 `spth_gungnir_ballistic`），保留另两行；未引用的新实体/sound 定义保留也不会报错（仅多几个未使用定义），可留待以后再用。
- 不要用 `git clean` 全仓清理（会误删其他任务/工作区文件）；本次未提交、未暂存。

---

## 8. 扩展到 charge（windup）或新武器

### 8.1 接入充能音（charge / windup）

现状：`windup_entity` 仍是共享 `spth_gungnir_windup_entity`，音效仍为 `titan_laser_windup_02`（`attack`）+ `titan_laser_windup_01`（`attack_3`）；`charge` 音频已产出但未接入。原因：改共享 windup 会连带 **11 个 projectile_gfx / 37 个模板**（`WEAPON_AUDIO_SYSTEM.md` §3.3），超出本轮“只换开火”范围；且实际“windup 开始→开火”的时间 T 未测（面板 windup 15.6–46.8 不能直接当秒数，§3.4）。

**方案 A（推荐，隔离）**：
1. 复制 charge 到 `sound/weapons/`（如 `spth_pw_rgs_nova_charge_01.wav`；不要用 `hd2/` 前缀）。
2. 在 `sound/spth_pw_rgs_nova.asset` 追加：
   ```text
   sound = { name = "spth_pw_rgs_nova_charge_01" file = "weapons/spth_pw_rgs_nova_charge_01.wav" volume = 1.0 priority = 3000 }
   soundeffect = {
       name = "spth_pw_rgs_nova_charge"
       falloff = "falloff_weapons_xl"
       sounds = { sound = spth_pw_rgs_nova_charge_01 }
       is3d = yes
       loop = no
       max_audible = 2
       max_audible_behaviour = fail
       volume = 0.5
       volume_random_offset = { -0.05 0.05 }
       fade_in = 0.1
       fade_out = 0.15
   }
   ```
3. 新建 `spth_pw_rgs_nova_windup_entity`（在 `gfx/models/combat_items/spth_pw_rgs_nova.asset` 追加，克隆共享三段骨架 `0.8/0.6/0.4`，`looping = no`，粒子 `sato2_Gungnir_chargewave_effect_small`，在 `attack` 放 `trigger_once = yes sound = { soundeffect = "spth_pw_rgs_nova_charge" }`）。charge 0.845 s 与 `attack` 0.8 s 接近，可先直接放 `attack`；若实测充能早于/晚于开火，按 `WEAPON_AUDIO_SYSTEM.md` §5.5 用 `time` 偏移或把 `attack_3` 改 `looping = yes` + 循环充能。
4. 由于当前三个 `projectile_gfx` 被 12 个模板共用，**不能**直接把它们的 `windup_entity` 改到新实体（否则等于全局替换）；应新增一个专用 `projectile_gfx`（如 `spth_pw_rgs_nova_ballistic`，克隆 `spth_gungnir_ballistic`，`muzzle_flash_entity = spth_pw_rgs_nova_heavy_muzzle_flash_entity` 或按口径二选一、`windup_entity = spth_pw_rgs_nova_windup_entity`），再把目标模板的 `projectile_gfx` 指过去。这样只影响被点名的武器。
5. 重跑验证；更新脚本期望值/影响面。

**方案 B（全局，不推荐）**：直接给共享 `spth_gungnir_windup_entity` 加 charge 事件 → 影响 11 个 projectile_gfx / 37 个模板（含 Makai/Lunar 光束，它们只共享 windup）；需完整回归，且违背“隔离”原则（`WEAPON_AUDIO_SYSTEM.md` §5.7 M3）。

**版权注意**：`spth_pw_rgs_nova_charge_01.wav` 来自本机 PW `RAILGUNCHARGE`（不在 archive 内）；若发布时不想引入 PW 原始资产，可改用 `spth_pw_rgs_nova_charge_01_alt_archive.wav`（archive 内上升段，0.56 s，效果较弱）或继续沿用旧 titan windup。`RAILGUNCHARGE` 与四版无相关性（source-researcher 已确认），不要误认为来自 mod。

### 8.2 新增独立武器 “PW RGS Nova”

参考 `WEAPON_AUDIO_SYSTEM.md` §5.9：克隆 `common/component_templates/th_weapon.txt:112-203`（`TH_weapon_gungnir1`）到文件末尾，改 `key`（如 `TH_weapon_pw_rgs_nova`）、`projectile_gfx` 指向专用 `spth_pw_rgs_nova_ballistic`（需按 §8.1 步骤 4 新增；或直接用既有 `spth_gungnir_ballistic` + 当前轻量 muzzle），数值保持与 Gungnir1 一致以避免平衡变化；另加 `component_set`（`common/component_sets/!!!th_weapon_sets.txt`）、科技/部件槽位/本地化（`localisation/simp_chinese/…`）。这套改动涉及平衡/UI/科技，超出本任务范围，需另开任务并回归。

### 8.3 扩展到更多武器

- 当前已覆盖：所有引用 `th_gungnir1` / `th_gungnir2` / `spth_gungnir_ballistic` 的 **12 个模板**（§4.2）。
- 若要把其余 Gungnir/Spark/光束也换：改对应 `projectile_gfx` 的 muzzle/windup 行（如 `th_spark` 95 行、`th_spark_extra` 142 行、`th_spark_titanic` 186 行、Makai/Lunar 光束仅共享 windup），或采用 M2/M3（改共享实体）；影响面与回归清单见 `WEAPON_AUDIO_SYSTEM.md` §5.7/§8.2。预留的 `spth_gungnir_extra_ballistic`（1038 行）与 `spth_gungnir_titanic_ballistic`（1057 行）当前 0 引用，若以后启用可同步改 muzzle。
- 若想新增专用 `projectile_gfx`（隔离到单个模板）：见 §8.1 步骤 4；`WEAPON_AUDIO_SYSTEM.md` 的 M1 原始设计即此路线，本任务按 root 决策改为复用 3 个既有 `projectile_gfx`（只改 muzzle）。

---

## 9. 静态验证结果

### 9.1 运行方式与报告

```bash
python3 utils/audio/verify_pw_rgs_nova_integration.py
# 或：--report - 只打印；--base <commit> 指定对比基线；--skip-vanilla-entities 跳过 vanilla 实体重名扫描
```

- 报告：`.local/pw_rgs_nova/integration_verify.txt`（gitignored）。
- 依赖：Python 3.13 标准库（`wave`/`array`/`hashlib`/`json`/`re`/`subprocess` 等）+ `ffprobe`/`ffmpeg`（可选：无 ffmpeg 时 LUFS 检查降级 WARN）；不依赖 numpy；不修改任何文件。
- 解析器：自实现 Paradox 脚本 tokenizer/递归解析（处理 `#` 注释、引号、嵌套 `{}`、单行多键值、`=`/比较操作符），按块解析 `.asset`/`.gfx`/`.txt`，不会把注释/其他块误判为定义；扫描 mod 全部 `sound/**/*.asset`、`gfx/**/*.asset`、`gfx/**/*.gfx`、`gfx/projectiles/*.txt` 与 vanilla 对应文件。
- 本次结果：**47 passed, 0 failed, 1 warned, 3 info → RESULT: PASS**（WARN 为既有 cyberstan 8 条缺文件）。
- 单次运行约 4 s（含 vanilla gfx entity 重名扫描约 2 s）。

### 9.2 关键检查项与结果

| 节 | 检查 | 结果 |
|---|---|---|
| A | 3 个 WAV 存在；ffprobe+wave 双重确认 `pcm_s16le / 44100 Hz / 2ch / 16-bit` | PASS |
| A | sha256 与 `.local` 集成源、`integration_manifest.json` measured 完全一致（未重编码）；当前与源文件 `cmp` 相同 | PASS（`085817ef058e` / `c350844db1fa` / `a08f72051a68`） |
| A | 时长 2.897868 / 9.927438 / 5.500000 s；采样峰值 -1.10 / -1.10 / -4.70 dBFS（≤ -1.0）；削波采样 0 | PASS |
| A | `ebur128=peak=true`：-11.2 / -11.5 / -18.0 LUFS；TP -1.1 / -1.1 / -4.7 dBFS | PASS |
| B | `sound/spth_pw_rgs_nova.asset` 恰 3 sound + 3 soundeffect，名称与预期一致；`sound.file` 均存在 | PASS |
| B | sound：`volume=1.0`、`priority=3000`（三者）；soundeffect：falloff/is3d/loop/max_audible/volume/随机化/fade_out/sounds 与 §3.3 一致 | PASS |
| B | 新名字 mod 内唯一、不与 vanilla 同名；未在 `sound/spth_category.asset` 出现/注册 | PASS |
| C | 恰 2 个 entity（无 windup）；`default_state=attack`、`get_state_from_parent=no`、单状态 `looping=no`、无 `next_state`、`state_time=7.0/12.0`、`scale=0.5` | PASS |
| C | 粒子事件 `time=0 keep_particle=yes`；`sato2_Gungnir_shockwave_effect_small` 有 pdxparticle 定义且 type 指向存在的 particle 资源 | PASS |
| C | 声音事件 `trigger_once=yes`、名称与预期一致、soundeffect 均已定义、无延迟 | PASS |
| C | `state_time > max(所挂音频)`：light 7.0 > 5.500（余 1.500 s）；heavy 12.0 > 9.927（余 2.073 s）；远层 5.5 s 均落在两个 state_time 内 | PASS |
| C | 新实体名 mod 内唯一、不与 vanilla entity 重名 | PASS |
| D | 仅第 6/50/1019 行改动，逐行 old→new 与预期一致；其余行（含 windup 7/51/1020）逐字节不变；CRLF/2922 行保持 | PASS |
| D | baseline/current sha256 与预期一致；`git diff --stat` = `3 insertions(+), 3 deletions(-)`；`git -c core.whitespace=cr-at-eol diff --check` 干净 | PASS |
| D | 3 个 projectile_gfx 的 muzzle 指向新实体、windup 保持共享；共享引用计数 5 / 1 / 2、windup 11 / Spark 2；extra/titanic 仍共享；无重复 projectile_gfx | PASS |
| D | 受影响 projectile_gfx 的 `muzzle/windup/entity/hit_entity/shield_hit_entity` 全部存在；forerunner attach 与共享 muzzle 定义可用 | PASS |
| D | 影响面 = 12 个模板，与预期清单逐项一致；未新增/删除 projectile_gfx（`thxl_weapons.txt` 内 98 个块 = baseline 98；`gfx/projectiles/` 两文件合计 113）；无残留旧 `spth_pw_rgs_nova_ballistic` 模板引用 | PASS |
| E | 全量 mod sound 文件闭包：50 个 sound，除已知 legacy 8 条外 0 缺失；新增 3 文件存在；53 个 soundeffect 的 sound 引用全部闭合（mod/vanilla）；falloff 全部在 vanilla `falloff.asset`（20 个）中 | PASS（cyberstan 8 条 WARN） |
| E | do-not-touch 5 文件与 baseline 逐字节一致；新文本文件 UTF-8/LF/无行尾空白/结尾换行；文档存在且含关键引用 | PASS |
| F | 全部扫描文件解析成功（mod：50 sound/53 soundeffect/1077 entity/340 pdxparticle/220 particle/113 projectile_gfx；vanilla：6038 sound/2969 soundeffect/8710 entity/20 falloff） | PASS |

### 9.3 关于 `git diff --check` 与 CRLF 的说明

- `thxl_weapons.txt` 在原仓库即为 **CRLF** 行尾（`HEAD` blob 中每行 `\r\n`），且仓库未设置 `.gitattributes` / `core.whitespace=cr-at-eol`。因此 raw `git diff --check -- gfx/projectiles/thxl_weapons.txt` 会对 3 个**新增行**报 `trailing whitespace`（实际是行尾 `\r`，不是空格/Tab）；仓库现有未提交改动中同类 CRLF 告警已有 108 条（其它文件）。
- 处理方式：保留 CRLF（不改变文件换行风格、不制造整文件 diff）；脚本 D4 用 `git -c core.whitespace=cr-at-eol diff --check` 验证为干净，并额外核对 raw 告警仅出现在 3 个改动行且去掉 `\r` 后无行尾空白。**本次改动没有引入真实空白问题**。
- 新文件均用 LF（与 `sound/spth_weapon_sounds.asset`、`gfx/models/combat_items/spth_danmuku.asset` 等同类文件一致）；`gfx/models/combat_items/` 下仅 `th_test.asset` 为 CRLF、`spth_danmuku.asset`/`missiles.asset` 为 LF；`sound/` 下 `spth_weapon_sounds.asset` 为 LF、`spth_sound.asset`/`spth_category.asset` 为 CRLF，故新文件取 LF 符合“贴近同类文件”的惯例。

### 9.4 未验证项 / 明确边界

- **无游戏内实测**（本环境无显示，不启动游戏）：未验证实际 3D 衰减、枪口粒子/弹体同步、`DestroyInstanceOnStateDone` 回收时机、混音响度、多舰同时开火的 `max_audible` 抢占、`priority` 实际效果；需要启用 mod 的一次实机测试（§5.2）。
- **windup/charge 未接入**：开火瞬间仍会先响旧的 `titan_laser_windup_02`/`_01` 充能音，与新的 PW 开火音音色不一致；接入方案见 §8.1（需实测 T 和隔离 `projectile_gfx`）。
- **cyberstan legacy bug 不在本任务范围**：`sound/spth_sound.asset:98-105` 的 8 条 `file = "hd2/..."` 仍缺失（其中 `cyberstan_idle_combat_bgm.wav` 文件本身不存在），验证脚本列为 WARN；未修改 `spth_sound.asset`。修复建议见 `WEAPON_AUDIO_SYSTEM.md` §4.4/§8.3。
- **CWTools 未运行**（可选）：脚本已做语法/块解析与名字闭包，但未用语言服务器校验未知键（如 `priority`/`playbackrate_random_offset` 等按 vanilla 用法书写，风险低）。
- **影响面取舍未做游戏验证**：`th_gungnir1`/`th_gungnir2` 是 `projectile_gfx_beam` 定义（视觉为能量长枪），现被 crisis/Alice/缺失贴图测试模板引用，已按 root 决策改其 muzzle；`th_test_wpn_*`、`touhou_animal_realm_titanic_1`、non-genso 等也会听到新音效，需确认接受。
- **版权/发布**：见 §1.2；素材来自商业游戏音频（PW/HD2 mod），公开发布前请确认授权或替换。
- **音频版本**：本验证脚本期望值绑定本次最终字节；若 audio-extractor 再次重生成不同字节，需重新复制并更新 `EXPECTED_*`，否则 A3/D3 会报 FAIL。

---

## 10. 风险与后续建议

| 风险 | 说明 | 缓解/后续 |
|---|---|---|
| 充能与开火音色不统一 | windup 仍是 titan laser；本轮只接开火 | 按 §8.1 接入 charge（建议隔离新 `projectile_gfx`）；先实测 T |
| 重炮 9.927 s 长尾与后续开火重叠 | heavy muzzle `state_time=12.0`，若武器开火间隔 <9.9 s 会重叠；`max_audible=3` + `fail` 限制同 soundeffect 并发 | 试听确认；必要时改用 `alt_1s`/`alt_ultrashort` 或下调 `volume`/`max_audible` |
| 响度不合适 | 单层近+远按 vanilla railgun LUFS 定标，但未实机 A/B；新声音未进 `Weapon` 压缩器 | 调 soundeffect `volume`（0.85/0.9/0.35 起点）；或按 §6 注册进 category（需 A/B，注意影响全局 `Weapon` 压缩器成员） |
| 远层 priority 被抢占 | 已按 root 要求统一 3000（对齐 vanilla distance titan） | 实机确认；如仍被抢占可再调 priority/falloff |
| 新音效覆盖测试/剧情/动物界模板 | 共用 `th_gungnir1/2`、`spth_gungnir_ballistic` 的 12 个模板均会变（含 `th_test_wpn_*`、`touhou_missing_texture_comp_t`、`th_alice_phantom_weapon`、`touhou_animal_realm_titanic_1`、non-genso） | 这是 root 决策；若不希望影响测试/剧情模板，可改为新增专用 `projectile_gfx` 或仅改个别模板的 `projectile_gfx`（`WEAPON_AUDIO_SYSTEM.md` M1） |
| 遗留 cyberstan 缺文件 | 与本任务无关但会在日志中持续出现 | 另开修复任务（`WEAPON_AUDIO_SYSTEM.md` §8.3） |
| CRLF 告警误读 | raw `git diff --check` 对 3 行报 CR-at-EOL 假阳性 | 使用 `-c core.whitespace=cr-at-eol`；见 §9.3 |
| 音频源版权 | 商业游戏素材公开发布有授权风险 | 确认授权/替换可自由分发素材；`RAILGUNCHARGE` 尤其注意来源链 |

---

## 11. 本次变更文件清单（快速索引）

**新增**
- `sound/weapons/spth_pw_rgs_nova_fire_01.wav`（2.898 s，近层）
- `sound/weapons/spth_pw_rgs_nova_fire_heavy_01.wav`（9.927 s，重炮近层）
- `sound/weapons/spth_pw_rgs_nova_fire_distance_01.wav`（5.500 s，远层）
- `sound/spth_pw_rgs_nova.asset`（3 sound + 3 soundeffect）
- `gfx/models/combat_items/spth_pw_rgs_nova.asset`（2 muzzle 实体）
- `utils/audio/verify_pw_rgs_nova_integration.py`（静态验证）
- `.agent/PW_RGS_NOVA_AUDIO.md`（本文档）
- `.local/pw_rgs_nova/integration_verify.txt`（验证报告，gitignored）

**修改（仅 3 行）**
- `gfx/projectiles/thxl_weapons.txt`：6/50 行 muzzle → `spth_pw_rgs_nova_heavy_muzzle_flash_entity`；1019 行 muzzle → `spth_pw_rgs_nova_muzzle_flash_entity`。

**明确未改**
- `gfx/models/combat_items/spth_danmuku.asset`、`sound/spth_sound.asset`、`sound/spth_category.asset`、`sound/spth_weapon_sounds.asset`、`gfx/models/ships/megastructures/spth_precursor_mega/forerunner_key_ship.asset`、任何武器数值/模板/本地化/科技。
- task-5 期间未改 `.agent/WEAPON_AUDIO_SYSTEM.md`、`.agent/HD2_AUDIO_EXTRACTION.md`、`.agent/HANDOFF.md`、`.agent/local_handoff.md`；根代理收尾时仅向这些文档补了交叉引用/索引与本任务状态（未改音频、代码或验证脚本）。

---

*完成日期：2026-12-25（Asia/Shanghai）。未提交；工作树既有的其它未提交改动均保留。*
