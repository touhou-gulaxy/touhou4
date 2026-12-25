# HD2 音频 Mod 解包与 PW RGS Nova 轨道炮 WEM 解码/分析

> 任务：`task-3`（解包 HD2 patch 并解码 PW 轨道炮 WEM 为 wav/ogg）
> 日期：2026-12-25（Asia/Shanghai）
> 工作目录：`/home/koishi/IdeaProjects/touhou4`
> 产物根目录：`.local/pw_rgs_nova/`（不入库）；脚本：`utils/audio/`；本文档：`.agent/HD2_AUDIO_EXTRACTION.md`
> 相关文档：`.agent/WEAPON_AUDIO_SYSTEM.md`（sound-analyst，接入设计）、`.agent/PW_RGS_NOVA_AUDIO.md`（task-5，实际接入与验证）、`.agent/PW_RGS_NOVA_SOURCE_RESEARCH.md`（source-researcher 报告归档副本；`.local/pw_rgs_nova/SOURCE_RESEARCH.md` 为同一文件的本机副本）。
> 本文只负责**技术解码、格式判定、音频测量、四版关系与推荐剪辑/集成素材**；不修改 `sound/`、`gfx/`。

---

## 0. 摘要（TL;DR）

- **资源**：`~/IdeaProjects/touhou_resources/sound_effect/PW_RGS_Nova/archive.7z`（HD2 音频 mod，含 `pristine` / `1s` / `3s1` / `Ultrashort` 四个 `9ba626afa44a3aa3.patch_0`，各 2.4–2.9 MB）。
- **容器**：`patch_0` = `0x140` 字节 HD2 资源头 + 完整 Wwise bank（`BKHD`→`DIDX`→`DATA`→`HIRC`）+ 16 字节对齐的 trailer（含 `content/audio/wep_laser_rifle_ion`）。每个 bank 有 219 个 WEM；四版中 215 个字节相同，**仅 WEM #188–#191 不同**（每版内这 4 个副本完全相同）。
- **编码**：`fmt` tag `0xFFFF` = **Audiokinetic Wwise Vorbis（Custom Vorbis）**，新版 fmt（0x42 字节、extra 0x30，blocksize 0x08/0x0b，外部 aoTuV 6.03 码本，codebook id `0x229`）。不是 Opus/AAC/ADPCM。`ffmpeg` 不能直接识别；用 **vgmstream-cli r2168** 解码为 WAV，结果与 source-researcher 独立解码的 WAV **MD5 完全一致**；还原出的波形与 PW 原声 `WingmanExplosion-06.ogg` 两段相关 0.99+，交叉验证编码判定正确。
- **四版**（16-bit PCM stereo 44100 Hz）：`pristine` 10.463s、`1s` 4.714s、`3s1` 2.929s、`Ultrashort` 1.536s。它们**不是四段不同录音**，而是同一段波形（PW 的爆炸/轰鸣 SFX）：
  - `pristine` = 未加淡出的完整版（峰值 -1.23 dBFS，-20.4 LUFS，峰值因数 23.4 dB）；
  - `1s` / `3s1` / `Ultrashort` = 同一母带先 ×0.7035（**-3.05 dB**）再分别套 3 种 **fade-out** 后重新 Wwise 编码（三版共享 0.327s 逐样本相同的编码前缀；残差 SNR 25.5 dB，与同码率 Vorbis 编码噪声同量级）。
  - fade：`1s` ≈ 0.78s 起指数衰减（τ=0.411s）；`3s1` ≈ 0.41→2.89s 缓降（幂函数 p=0.8，近线性）；`Ultrashort` ≈ 0.39s 起快速指数衰减（τ=0.115s）。
- **内容性质**：这是一次**单次低频爆炸/轰鸣**（不是"充能→开火"两段式）。0.031s 起音，0.0785s 主峰；0.20–0.65s 低频余震；0.65–0.98s 二次冲击（0.72/0.78/0.84/0.92s 脉冲群）；0.98–3.90s 主衰减；3.90–9.96s 尾音层；9.96–10.46s 数字静音。**频谱能量集中在 60–1000 Hz**（120–500Hz 占 ~78%），>2 kHz 仅 ~0.1%，**没有充能啸叫**。
- **来源**：`pristine` 的 0–3.90s 与 3.93–10.0s 都来自 PW `WorldSound/Explosion/WingmanExplosion-06.ogg` 的**两段**：源偏移 `0.03973s`（相关 0.9935）与 `0.06295s`（相关 0.9943），中间在 3.894–3.908s 交叉淡化并**跳过约 23ms**；8.77–9.92s 为 pristine 自身线性淡出。3.9s 后不是另一层素材（补充并修正了初期"tail 不匹配 PW"的暂时结论；与 source-researcher 的独立结论一致）。
- **集成素材**（`converted/integration/`，全部 16-bit PCM 44.1k stereo、0 削波、校验通过）：
  | 文件 | 用途 | 时长 | 峰值 / TP | LUFS | 增益 |
  |---|---|---|---|---|---|
  | `spth_gungnir_railgun_fire_01.wav` | 近层开火（主推，源 `3s1`） | 2.898s | -1.10 / -1.10 dBFS | **-11.20** | +12.06 dB |
  | `spth_pw_rgs_nova_fire_heavy_01.wav` | 长尾重炮近层（源 `pristine` 全长） | 9.927s | -1.10 / -1.10 dBFS | -11.50 | +14.72 dB |
  | `spth_gungnir_railgun_fire_01_alt_1s.wav` | 近层备选（更快收尾） | 3.000s | -1.10 / -1.10 dBFS | -11.20 | +9.88 dB |
  | `spth_gungnir_railgun_fire_01_alt_ultrashort.wav` | 近层备选（紧促版） | 1.366s | -1.10 / -1.10 dBFS | -11.20 | +12.42 dB |
  | `spth_gungnir_railgun_fire_distance_01.wav` | 远层开火（LPF 1200Hz + 长尾） | 5.500s | -4.70 / -4.70 dBFS | **-18.00** | +2.86 dB |
  | `spth_pw_rgs_nova_charge_01.wav` | 充能/windup（PW `RAILGUNCHARGE`） | 0.845s | -4.13 / -3.90 dBFS | -16.00 | +3.00 dB |
  | `spth_pw_rgs_nova_charge_01_alt_archive.wav` | 充能备选（仅 archive 上升段，不推荐） | 0.560s | -5.67 / -5.70 dBFS | -16.00 | +1.80 dB |
- **充能/开火结论**：archive 内**没有**充能/蓄力段；开火瞬态在 **0.031s**（主爆 0.031–0.20s，二次冲击 0.65–0.98s）。充能层推荐用 PW 的 `RAILGUNCHARGE.ogg`（0.853s，频谱主峰 2.9k→8.7k 上扬、末尾最强，天然匹配 0.8s windup）。只允许 archive 素材时的退化方案见 §8.3。

---

## 1. 数据来源与边界

| 项 | 值 |
|---|---|
| 原始包 | `~/IdeaProjects/touhou_resources/sound_effect/PW_RGS_Nova/archive.7z`（2,434,566 B；7z LZMA；4 个 patch_0，合计 10,478,448 B） |
| 已解压副本 | `.local/pw_rgs_nova/{pristine,1s,3s1,Ultrashort}/9ba626afa44a3aa3.patch_0`（只读资源目录本身不可写） |
| 目标 bank | `content/audio/wep_laser_rifle_ion`（写在每个 patch 的 trailer；对应 HD2 的 LAS-44 Nova 武器 bank，不是 `wep_railgun`） |
| 替换的媒体 | WEM #188–#191（4 个副本）；其余 215 个 WEM 为原版/基线媒体，四版一致，未解码分析 |
| 参考 PW 素材 | `.local/pw_rgs_nova/source/pw_extract/.../Explosion/WingmanExplosion-06.ogg`、`.../Cannon/RAILGUNCHARGE.ogg`（source-researcher 从本机 Project Wingman 安装目录提取） |
| 参考游戏素材 | `/home/koishi/SteamLibrary/steamapps/common/Stellaris/sound/weapons/{railgun_fire_01..03,distance_railgun_fire_01..03}.wav`（只读） |
| 工具 | `vgmstream-cli r2168`（`.local/tools/vgmstream/bin/vgmstream-cli`，来自 `.local/tools/srcres/vgmstream-mirror.zip`，已 `unzip -t` 校验；另有 source-researcher 的 `.local/tools/srcres/vgm/vgmstream-cli` 同版本）、`ffmpeg 7.1.6`、`ffprobe`、`python3`（numpy 2.2.4 + Pillow 11.1.0） |

> 说明：source-researcher 已查明当前 HD2 build 27243501 的原版 `wep_laser_rifle_ion` bank 是 `patch_11`（不是根目录的 `patch_0`，后者是 `wep_sniper_rifle_simo`，257 WEM）；mod 的 `patch_0` 是旧 build 槽位、HIRC 为旧事件层级；原版 WEM 188–191 为 48 kHz、1.440/1.440/1.437/1.226s，与 mod 音频不相关（整段替换）。详细见 `.local/pw_rgs_nova/SOURCE_RESEARCH.md` 与本文 §7.4。本任务不依赖当前 build 的 vanilla bank，也未解析 HIRC 事件映射（群星集成不需要）。

---

## 2. 容器格式：`patch_0`（HD2 资源信封 + Wwise bank）

```
offset 0x000..0x140   HD2 资源头（320 B）
  +0x000 u32 0xF0000011（资源类型/魔数；四版相同）
  +0x004 u32 2, +0x008 u32 2, +0x010.. 资源身份/哈希（四版相同）
  +0x0c0 u32 = bank_size + 0x10
  +0x0e8 u32 = HIRC_end 后对齐到 16 字节的位置（trailer identity 偏移）
  +0x134 u32 = bank_size = HIRC_end - 0x140（校验用：pristine 2873034）
0x140..               Wwise bank，chunk 为 "fourcc + u32 size + payload"：
  BKHD  0x140 (payload 0x148, 52 B)     bank 头
  DIDX  0x17c (payload 0x184, 2628 B)   219 × 12 B：u32 media_id, u32 DATA内偏移, u32 size
  DATA  0xbc8 (payload 0xbd0, 可变)     219 个 WEM 首尾相接
  HIRC  可变 (payload 可变, 52957 B)     对象数 u32=422，后接事件/声音对象流（未解析）
  [16 字节对齐填充 0..10 B]
  trailer: u32 0x78a3f4a5 + u32 path_len(34) + "content/audio/wep_laser_rifle_ion\0" + 补零到 16 字节
```

四版布局实测：

| 变体 | patch 大小 | bank_size@0x134 | DATA size | HIRC 偏移/大小 | 对齐填充 | trailer 路径 |
|---|---:|---:|---:|---|---:|---|
| pristine | 2,873,408 | 2,873,034 | 2,817,365 | 0x2b0925 / 52,957 | 6 B | `content/audio/wep_laser_rifle_ion` |
| 1s | 2,597,024 | 2,596,654 | 2,540,985 | 0x26d189 / 52,957 | 2 B | 同上 |
| 3s1 | 2,542,448 | 2,542,078 | 2,486,409 | 0x25fc59 / 52,957 | 2 B | 同上 |
| Ultrashort | 2,465,568 | 2,465,190 | 2,409,521 | 0x24d001 / 52,957 | 10 B | 同上 |

（`DATA size` 即 219 个 WEM 大小之和；各 chunk 精确偏移/大小、DIDX 219 条、每个 WEM 的 SHA256 见 `wem/<variant>/manifest.json` 与 `wem/_cross_variant.json`；`carve_hd2_patch.py --info` 可随时重算。四版 BKHD 均为 52 B、DIDX 均为 2,628 B、HIRC 均为 52,957 B/422 对象。）

**解析校验（脚本强制）**：
1. 四个 chunk 顺序与 fourcc 正确；`DATA` payload 起于 `0xbd0`；
2. `DIDX` 219 条 × 12 B，偏移从 0 连续、总大小恰等于 `DATA` size；
3. 每个 WEM 以 `RIFF/WAVE` 开头且 `RIFF size + 8 == DIDX size`；
4. `header@0x134 == HIRC_end - 0x140`；HIRC 后对齐填充全零；trailer 路径长度与补零一致。

**跨版本比较**（`carve_hd2_patch.py --patches-root`）：219 个 WEM 中 **215 个四版 SHA256 完全相同**，不同者恰为索引 **188、189、190、191**；每版内 4 个副本 SHA256 两两相同（`copies_identical=True`）。WEM 大小：pristine 119,682；1s 50,587；3s1 36,943；Ultrashort 17,721 B。

---

## 3. WEM 内部与编码判定（Wwise Vorbis）

### 3.1 RIFF 块与 fmt 扩展

WEM #188 的 RIFF 块：`fmt `(66 B) → `hash`(16 B，Wwise hash) → `data`(可变)。`fmt` 标准头：`tag=0xFFFF`、2ch、44100 Hz、`avg_bytes_per_sec=11416/10696/12562/11453`、`block_align=0`、`bits=0`、`cbSize=0x30`（66 = 18 + 48）。随后是 vgmstream 所谓 **"new format"（fmt size 0x42, extra 0x30）** 的扩展：

| fmt 内偏移 | 字段（vgmstream `wwise.c` 研究注释） | pristine | 1s | 3s1 | Ultrashort |
|---|---|---:|---:|---:|---:|
| +0x14 | 伪 channel layout（`0x3102`：低 8 位=2ch，type=1，mask=0x3=FL/FR） | 0x3102 | 同 | 同 | 同 |
| +0x18 | **dwTotalPCMFrames** | 461,423 | 207,869 | 129,169 | 67,716 |
| +0x1c | setup 包总大小（无循环时复用） | 217 | 217 | 217 | 217 |
| +0x20 | `data_size - seek_size` | 119,452 | 50,421 | 36,797 | 17,587 |
| +0x24 | loop begin extra | 0 | 0 | 0 | 0 |
| +0x26 | loop end extra（=uLastGranuleExtra） | 721 | 707 | 559 | 956 |
| +0x28 | **dwSeekTableSize** | 112 | 48 | 28 | 16 |
| +0x2c | **dwVorbisDataOffset**（setup 包之后音频包起点） | 329 | 265 | 245 | 233 |
| +0x30 | uMaxPacketSize | 321 | 320 | 314 | 319 |
| +0x34/+0x38 | decode alloc / x64 alloc（固定 16080/16560） | 16080/16560 | 同 | 同 | 同 |
| +0x3c | **uHashCodebook** | 0xd54ba8e8 | 同 | 同 | 同 |
| +0x40/+0x41 | blocksize_1_exp / blocksize_0_exp | 0x08 / 0x0b (256/2048) | 同 | 同 | 同 |

### 3.2 `data` 布局（实测严丝合缝）

```
data payload:
  [seek table: seek_size 字节]      4 B/条 = u16 相对样本增量, u16 相对字节偏移增量（相对 setup 包起点）
                                    pristine 28 条 / 1s 12 条 / 3s1 7 条 / Ultra 4 条
  [setup packet: 2 B LE 长度 + 215 B payload]  总长 217 B；四版 payload 完全相同（SHA256 e6984d3a989e7d08…）
  [audio packets: 每包 2 B LE 长度 + 改造过的 Vorbis 包]  逐包走完直到 data 末尾
```

- 音频包数量：pristine **500**、1s **234**、3s1 **157**、Ultrashort **79**；所有包长度之和 + 2B/包头 + seek + setup **精确等于 DATA size**（如 pristine 118,235 + 1,000 + 112 + 217 = 119,564）。
- 每包是 1 个 Vorbis 包（长块 2048→1024 新样本、短块 256→128 新样本；500 包/461,423 样本 ≈ 923 样本/包，符合长短块混合）。前几个包只有 1 字节（静音/编码器起播）；`max_packet` ≈ 321 B。
- Wwise 对音频包做了 **modified Vorbis** 改造（去掉 packet type/window 位，由解码器按前后包重建；见 vgmstream `vorbis_custom_utils_wwise.c`，源自 hcs 的 ww2ogg），setup 是**精简 setup**（215 B），码本不内嵌而是按 10-bit 索引引用外部固定码本，本文件索引 `0x229`（553），`hashCodebook=0xd54ba8e8` → vgmstream 的 **WWVORBIS_V62 / aoTuV 6.03 码本表**；`.wem` 默认先试 v62，一次成功（未触发 V56 回退）。

### 3.3 判定结论与证据链

| 证据 | 结果 |
|---|---|
| `fmt` tag | `0xFFFF` → vgmstream 映射 `VORBIS`（Wwise Vorbis）；非 0x3040/0x3041（Opus）、0xAAC0（AAC）、0x0001/0xFFFE（PCM）、0x0002/0x8311（ADPCM） |
| fmt 扩展 | 0x42/extra 0x30 的 new-format 字段（总样本、seek、audio offset、blocksize 0x08/0x0b、codebook hash）与 Wwise Vorbis 完全吻合 |
| vgmstream `-m` | `encoding: Custom Vorbis` / `metadata from: Audiokinetic Wwise RIFF header` / `stream total samples: 461423 (0:10.463)` |
| 解码结果交叉验证 | 解出的 WAV 与 source-researcher 独立解码的 `source/wem_decoded/*.wav` **MD5 逐字节一致**（如 pristine `005271585fe9d675a7d941b86e43d233`） |
| 与 PW 原声对齐 | pristine 两段分别与 `WingmanExplosion-06.ogg` 相关 **0.9935 / 0.9943**（0.5s 窗 0.98–0.997），若编码/码本错误不可能还原出该波形 |
| ffmpeg 直接读 | 失败（`ffmpeg` 不认 0xFFFF + 自定义包）→ 必须走 Wwise Vorbis 解码器或 ww2ogg 重建；本任务用 vgmstream |

### 3.4 为何用 vgmstream；替代方案与踩坑记录

- `.local/tools/vgmstream/vgmstream-linux.zip`（GitHub r2168）下载极慢（~5–9 KB/s），停在 ~1.6 MB/3.5 MB；**未依赖它**。source-researcher 从镜像拿到完整 `vgmstream-mirror.zip`（3,545,186 B，仅含 `vgmstream-cli` 7,780,232 B），解到 `.local/tools/vgmstream/bin/vgmstream-cli` 后直接可用。残留的 `vgmstream-linux.zip` 是未完成下载，未删除、未使用。
- 备选可行路径（未采用，供无 vgmstream 时参考）：`ww2ogg + revorb`（同一套 ww2ogg 变换，需匹配 v62/aoTuV603 码本，实际码本数据在 vgmstream 的 `src/coding/libs/vorbis_codebooks_wwise.h` 中）；或自写脚本：按 §3.2 解析 seek/setup/包 → 按 ww2ogg 算法重建 Vorbis 包与 setup → 补齐 ID/comment 头封 Ogg → ffmpeg/libvorbis 解码。工作量明显更大，故直接使用 vgmstream。
- vgmstream 读取的是独立 WEM 文件；把 `.wem` 改名/拼接进 `.bnk` 不必要（直接解 `.wem` 即可）。

---

## 4. 脚本与可复现命令

全部脚本在 `utils/audio/`，只用标准库 + numpy + Pillow + ffmpeg/ffprobe + vgmstream-cli；默认路径基于仓库根目录，可在任意 cwd 运行。

| 脚本 | 作用 |
|---|---|
| `utils/audio/carve_hd2_patch.py` | 解析 `patch_0`（HD2 头/BKHD/DIDX/DATA/HIRC/trailer），按 DIDX 导出 219 个 WEM + `manifest.json`；批量模式生成 `_cross_variant.json`；`--info` 只校验 |
| `utils/audio/decode_pw_rgs_nova.py` | 校验 #188–#191 副本一致 → vgmstream 解 #188 → `converted/pw_rgs_nova_<v>.wav`（16-bit PCM stereo 44100）→ ffmpeg libvorbis `-q:a 6` 出 OGG → `convert_manifest.json`；校验帧数=WEM `dwTotalPCMFrames`、格式、OGG 时长 |
| `utils/audio/analyze_pw_rgs_nova.py` | 四版响度/峰值/静音/包络/频带/谱质心、fade 拟合、共同前缀、与 PW 源的 A/B 两段对齐/接缝/淡出、与 vanilla 对比；生成 `converted/analysis/` 的 JSON/CSV/摘要/10 张图 |
| `utils/audio/build_integration_audio.py` | 生成 `converted/integration/` 的 7 个接入 WAV + `integration_manifest.json` + `integration/README.md`，并把摘要写回 `convert_manifest.json`；`--verify-only` 重新测量校验 |

复现顺序（工作目录为仓库根）：

```bash
# 0) 依赖检查
.local/tools/vgmstream/bin/vgmstream-cli -h | head -1     # vgmstream CLI decoder r2168
ffmpeg -version | head -1                                  # 7.1.6，含 libvorbis
python3 -c "import numpy, PIL; print(numpy.__version__, PIL.__version__)"

# 1) 拆 WEM（4 个 patch → wem/<v>/wem_0..218.wem + manifest + 跨版本对比）
python3 utils/audio/carve_hd2_patch.py \
  --patches-root .local/pw_rgs_nova --out-root .local/pw_rgs_nova/wem
#    单文件只校验：python3 utils/audio/carve_hd2_patch.py --patch <patch_0> --info

# 2) 解码 + OGG + 清单（会先重新 carve；已有 wem/ 时可加 --skip-carve）
python3 utils/audio/decode_pw_rgs_nova.py --skip-carve
#    强制重解：加 --force；只出 WAV：加 --no-ogg

# 3) 分析与图
python3 utils/audio/analyze_pw_rgs_nova.py

# 4) 生成集成素材（README/清单/校验）
python3 utils/audio/build_integration_audio.py
python3 utils/audio/build_integration_audio.py --verify-only
```

单步解码命令（等价于 `decode_pw_rgs_nova.py` 内部，便于排查）：

```bash
.local/tools/vgmstream/bin/vgmstream-cli -m \
  .local/pw_rgs_nova/wem/3s1/wem_188.wem
.local/tools/vgmstream/bin/vgmstream-cli \
  -o .local/pw_rgs_nova/converted/raw/3s1.vgmstream.wav \
  .local/pw_rgs_nova/wem/3s1/wem_188.wem
ffmpeg -hide_banner -loglevel error -y \
  -i .local/pw_rgs_nova/converted/pw_rgs_nova_3s1.wav \
  -c:a libvorbis -q:a 6 -ar 44100 -ac 2 \
  .local/pw_rgs_nova/converted/pw_rgs_nova_3s1.ogg
```

输出目录树：

```
.local/pw_rgs_nova/
├── wem/{pristine,1s,3s1,Ultrashort}/wem_0..218.wem, manifest.json
├── wem/_cross_variant.json
├── converted/
│   ├── pw_rgs_nova_{pristine,1s,3s1,Ultrashort}.wav   # 16-bit PCM stereo 44100（最终 WAV）
│   ├── pw_rgs_nova_{pristine,1s,3s1,Ultrashort}.ogg   # libvorbis -q:a 6（预览/交付）
│   ├── raw/<variant>.vgmstream.wav                    # vgmstream 原始输出（与最终 WAV 同字节）
│   ├── convert_manifest.json                          # 解码清单 + integration 摘要
│   ├── integration/                                   # 接入素材 + integration_manifest.json + README.md
│   └── analysis/                                      # analysis.json, metrics.csv, summary.md, *.png
└── source/...                                         # source-researcher 的素材/分析（只读，不覆盖）
```

---

## 5. 四版解码结果与指标

WAV/OGG 产物（`converted/`）：

| 变体 | WEM 大小 | 帧数 | 时长 | WAV 大小 / SHA256(前16) | OGG 大小 / SHA256(前16) |
|---|---:|---:|---:|---|---|
| pristine | 119,682 | 461,423 | 10.4631s | 1,845,736 B / `0f931f0c8df05b78` | 166,364 B / `04ad7ae2edca8703` |
| 1s | 50,587 | 207,869 | 4.7136s | 831,520 B / `8b733c3bfea89bc6` | 70,707 B / `0405a6a9d44957c5` |
| 3s1 | 36,943 | 129,169 | 2.9290s | 516,720 B / `8254ce738f77a8b1` | 52,017 B / `504017b2935ec9cc` |
| Ultrashort | 17,721 | 67,716 | 1.5355s | 270,908 B / `8bbbd3fb2c14107d` | 26,266 B / `d638706d728bb512` |

全部为 16-bit PCM / 2ch / 44100 Hz（与 vanilla Stellaris 武器 WAV 一致）。完整 SHA256 在 `convert_manifest.json`。

测量（`analysis.json` / `metrics.csv`；EBU R128 = ffmpeg `ebur128=peak=true`，true peak；RMS 为整段立体声均方根；LUFS 对 <3s 素材的 LRA 可能为 0/N/A）：

| 指标 | pristine | 1s | 3s1 | Ultrashort |
|---|---:|---:|---:|---:|
| 时长 | 10.4631s | 4.7136s | 2.9290s | 1.5355s |
| 采样峰值 / true peak | -1.23 / -1.20 dBFS | -4.09 / -4.10 | -4.09 / -4.10 | -4.09 / -4.10 |
| 积分响度 I | -20.40 LUFS | -19.40 | -20.80 | -19.70 |
| LRA | 20.6 LU | 22.2 LU | 0.0* | 0.0* |
| RMS | -24.62 dBFS | -25.66 | -23.38 | -22.91 |
| 峰值因数（crest） | 23.39 dB | 21.57 | 19.29 | 18.82 |
| 削波样本（≥32767） | 0 | 0 | 0 | 0 |
| DC 偏置 L/R | +0.000101/+0.000015 | +0.000096/+0.000020 | +0.000158/+0.000057 | +0.000345/+0.000074 |
| L/R 相关 | 0.8438 | 0.8439 | 0.8419 | 0.8631 |
| 首非零样本 | 0.03116s | 0.03122s | 0.03122s | 0.03122s |
| 起音 > -60 dBFS | 0.0327s | 0.0329s | 0.0329s | 0.0329s |
| 末次 > -60 dBFS | 9.7357s | 2.6031s | 2.9089s | 1.0126s |
| 末次 > -40 dBFS | 8.8782s | 1.7635s | 2.6756s | 0.7836s |
| 末次 > -30 dBFS | 7.7600s | 1.4912s | 2.2293s | 0.6047s |
| 首部数字静音 | 1,374 样本 (31.16ms) | 1,377 (31.22ms) | 1,377 (31.22ms) | 1,377 (31.22ms) |
| 尾部数字静音 | 22,293 样本 (0.5055s) | 34,968 (0.7929s) | 40 (0.0009s) | 6,140 (0.1392s) |
| 全局峰值时刻 | 0.0785s | 0.0446s | 0.0446s | 0.0446s |
| 频带占比 20-60/60-120/120-250/250-500/500-1k/1-2k/2-4k/4k+ | 0.1/2.5/38.2/40.1/16.9/2.0/0.1/0 % | 0.3/4.2/34.5/33.7/21.3/5.0/0.9/0 % | 0.3/4.1/33.5/36.1/21.0/4.3/0.7/0 % | 0.6/16.1/25.7/32.2/20.4/4.2/0.8/0 % |

\* 3s1/Ultrashort 时长 <3s，`ebur128` 的 LRA 门限失效，显示 0.0 属工具行为，不是"无动态"（其峰值因数 18.8–19.3 dB 仍明显）。

要点：
- **无削波、DC 极小、立体声正常**（L/R 相关 0.84）。三个编辑版峰值/响度几乎一致（峰值均 -4.09 dBFS、-3.05 dB 增益直接可见）。
- 四版**起播结构完全相同**：首 31ms 数字静音 → 0.033s 起音 → 主爆；编辑版峰值时刻 0.0446s vs pristine 0.0785s，是淡出/增益差异造成的 10ms 窗 RMS 峰位置差异，不是时间偏移（PCM 前缀逐样本相同，见 §6）。
- 1s 有 0.79s 尾静音、3s1 几乎无尾静音、Ultrashort 0.14s；pristine 尾部 0.51s 数字静音。使用原文件直接做 SFX 时需裁掉起播 31ms 静音（否则枪声延迟 ~1.4 帧@60fps）。

---

## 6. 四版编辑关系（确实只是"同波形 + gain + fade"）

以 pristine 为基准，用 20ms 窗最小二乘估计 `gain(t)=<p,e>/<p,p>`、相关与残差：

| 变体 | 基准增益 | 相对 pristine | 残差 SNR（vs 0.7035×pristine） | 最佳 fade 拟合 | 关键增益时点 |
|---|---:|---:|---:|---|---|
| 1s | 0.70354 | **-3.054 dB** | 25.46 dB | 指数：t0=0.783s, τ=0.411s（-21.1 dB/s），**R²=0.9992**；幂 (1-u)^p: 0.73→2.49s, p=3.0, R²=0.991；线性 R²=0.947 | 首次<0.99 @0.59s；<0.9 @0.83s；<0.5 @1.07s；<0.1 @1.75s；<0.01 @2.65s |
| 3s1 | 0.70354 | -3.054 dB | 25.46 dB | 幂 (1-u)^p: **t0=0.41s, t1=2.89s, p=0.80，R²=0.9977**（近似线性缓降）；线性 0.53→3.07s, R²=0.991；指数 R²=0.60 | <0.99 @0.37s；<0.9 @0.77s；<0.5 @1.89s；<0.1 @2.75s |
| Ultrashort | 0.70354 | -3.054 dB | 25.46 dB | 指数：t0=0.386s, τ=0.115s（-75.5 dB/s），**R²=0.9988**；幂 0.37→0.87s, p=3.0, R²=0.991 | <0.99 @0.39s；<0.9 @0.41s；<0.5 @0.47s；<0.1 @0.67s；<0.01 @0.93s |

- 三编辑版相对 pristine 的基准增益都是 **0.70354**（≈ -3.05 dB，即作者把编辑版整体压低约 3 dB），残差 SNR 都是 **25.46 dB**（同一编码残差，说明三版来自同一次编码/同一母带）。波形相关在 fade 区仍保持 0.96–0.997（只乘增益，不改波形）。
- 三编辑版**逐样本完全相同的前缀**：`1s vs 3s1` = **0.3268s**（14,411 样本）；`3s1 vs Ultrashort` = **0.3268s**；`1s vs Ultrashort` = **0.3499s**（15,429 样本）。这与 Wwise 长块 1024 样本的包边界一致：`3s1` 的 fade 从 ~0.33s 影响第 14 个包，`Ultrashort` 从 ~0.35s 影响第 15 个包，`1s` 直到 ~0.78s 才影响。
- 结论：`1s`/`3s1`/`Ultrashort` = 同一个"淡出前 PCM"分别套 3 条 fade 后由 Wwise 编码的产物；`pristine` 是**未加 fade 的原始版**、单独编码（电平高 3.05 dB）。不是四段不同素材，也不是同一 WAV 的简单重编码（fade 曲线不同）。
- 注意 `1s` 并非"更长尾"：它在 1.0s 后衰减比 3s1 快（>-40 dBFS 只到 1.76s，而 3s1 到 2.68s），只是保留了一段 0.79s 的数字静音拖到 4.71s；`3s1` 才是"有 2.7s 可闻尾音"的版本。

（图：`analysis/envelopes_compare.png` 上半 50ms RMS、下半相对增益曲线；`analysis/waveforms_all.png`。）

---

## 7. pristine 时间线、源对齐与接缝

### 7.1 分段（分析定义，依据 10ms RMS、频带能量、谱质心与 PW 源对齐）

| 段 | 起止 (s) | 说明 | RMS (dBFS) | 峰值 (dBFS) | 主要频带 |
|---|---|---:|---:|---:|---|
| lead_silence | 0.000–0.0312 | 起播数字静音（1,374 样本） | -∞ | -∞ | — |
| blast（主爆） | 0.0312–0.200 | 起音→主峰(0.0785s)→初段衰减；低频宽带 | -11.34 | **-1.23** | 60–120Hz 44%、250–500Hz 21%、120–250Hz 20% |
| rumble（余震） | 0.200–0.650 | 低频滚动平台，10ms RMS -19…-22 dBFS | -20.49 | -7.47 | 250–500Hz 37%、120–250Hz 25%、500–1k 23% |
| surge（二次冲击） | 0.650–0.980 | 0.72/0.78/0.84/0.92s 脉冲群；能量上移到 200–700Hz | -16.13 | -2.97 | 120–250Hz 38%、250–500Hz 34%、500–1k 18% |
| decay_source（主衰减） | 0.980–3.905 | 与 PW 源段 A 一致；带 1.15/1.30/1.70/2.15s 等拍点 | -25.56 | -6.45 | 120–500Hz 75%、500–1k 19% |
| tail_layer（尾音层） | 3.905–9.958 | = PW 源段 B（跳过 23ms 后）；带 4.4/4.75/5.3/5.6/6.2–6.6s 拍点；8.77–9.92s 线性淡出 | -39.23 | -18.72 | 250–500Hz 46%、120–250Hz 39%、500–1k 12% |
| tail_silence | 9.958–10.463 | 尾部数字静音（22,293 样本） | -∞ | -∞ | — |

10ms RMS 最高峰（相对能量事件）：0.075s(-7.6)、0.725s(-10.9)、0.135s(-12.4)、0.785s(-12.7)、0.185s(-13.0)、0.845s(-13.3)、0.925s(-14.0)、1.145s(-14.8)、0.465s(-16.5)、1.695s(-16.6) dBFS；其后为长衰减，>-60 dBFS 直到 9.74s。

### 7.2 与 PW `WingmanExplosion-06.ogg` 的两段对齐（脚本 `analysis.json → source_alignment`）

- PW 源文件 30.208s（`source/pw_extract/Assets/Audio/WorldSound/Explosion/WingmanExplosion-06.ogg`；I=-20.5 LUFS、峰值 -0.59 dBFS）。
- **段 A**：`pristine[0.00–3.90s] ≈ 源[0.03973s 起]`（偏移 1,752 样本，相关 **0.9935**；10ms 窗 0.98–0.997）。
- **段 B**：`pristine[3.93–10.0s] ≈ 源[0.06295s 起]`（偏移 2,776 样本，相关 **0.9943**；4–9s 相关 0.99+）。
- **接缝**：2ms 窗二元拟合 `p ≈ a·srcA + b·srcB` 显示 B 权重在 **3.894–3.908s** 从 ~0.1 升到 ~0.9（约 14–20ms 交叉淡化，中心 ~3.901s）；源被**跳过 23.22ms**（0.06295−0.03973s）。
- **尾淡出**：相对段 B 的增益在 8.77s 前 ≈1.0，之后线性下降至 9.921s ≈0（斜率 -0.868/s，R²=0.9904）；9.92–9.96s 收尾，9.958s 后数字静音。
- 结论：`pristine` = `WingmanExplosion-06` 的 `[0.0397s, ~3.94s]` + 约 20ms 交叉淡化 + `[~3.96s, ~10.0s]`，再在 8.77–9.92s 淡出、10.0s 后静音。**3.9s 后的 tail 不是另一层素材**，此前"整段单偏移对齐失败"正是因为 0.0397→0.06295 的 23ms 跳切；该发现由 source-researcher 首先指出（`source/analysis/splice_and_shots.py`），本文用独立脚本复核（`analyze_pw_rgs_nova.py` 的 2ms 权重拟合与 50ms 尾增益拟合）。
- 听感上 23ms 跳切不可闻；它只影响"是否能把 pristine 当作源文件的连续片段"这一复现问题（不能；必须按两段拼）。

### 7.3 与原始的语义关系

- `WingmanExplosion-06` 是 PW 里名为 "WingmanExplosion-06" 的爆炸/轰鸣（SoundCue 唯一子节点，source-researcher 已核对）；PW 的 `Railgun` SoundCue 只引用 `cannonwingman`，`RAILGUNCHARGE` 是独立 SoundWave，二者都不在 pristine 里。
- 因此这段音频本质是**爆炸/轰鸣 SFX**，被 mod 作者拿来当作"碳铀轨道炮开火"音效；开头是爆炸主爆 + 二次冲击，并非"蓄力啸叫→炮击"。

### 7.4 与视频、HD2 原版 bank 的对照（source-researcher 核实，本文引用）

- **视频**（B 站【僚机计划碳铀轨道炮 sfx 替代 LAS-44 新星】`https://b23.tv/gPu0L98`）：音频中三次开火 onset = **2.958 / 8.846 / 14.243s**，三次都匹配 **`pristine`**（clean 窗相关 0.92–0.96；第三发 4.7–8.5s tail 相关 0.977/0.975）；3.9–4.1s 接缝处匹配 pristine 0.986、而匹配 PW 原始 ogg 仅 0.303 → 视频播放的是 `pristine`（不是 1s/3s1/Ultrashort，也不是未编辑的 PW 原始音频）。时间线：视频发布 2026-10-25 11:30，`pristine` mtime 11:20，其余三版 mtime 16:22–16:36（视频之后才做），简介里"建议超短版本"是后话。
- **HD2 原版 bank**（当前 build 27243501，`patch_11` = `content/audio/wep_laser_rifle_ion`）：219 个 WEM 中 188–191 原版为 **48 kHz 立体声**，时长 **1.440 / 1.440 / 1.437 / 1.226 s**（188 与 189 完全相同），峰值 1.0、RMS ≈0.20–0.23；mod 的 pristine 前 1.2s RMS 0.154、峰值 0.871，比原版低约 3–4 dB。原版 WEM 188–191 与 mod 音频无相关性（mod 是整段替换）。
- **不要混淆**：当前 build 根目录的 `patch_0` 是另一个 bank `wep_sniper_rifle_simo`（257 WEM）；mod 的 `patch_0` 是**旧 build 槽位**，其 HIRC 事件层级也属旧 build。`wep_laser_rifle_ion` 才是本 mod 的目标 bank（trailer 已写明，见 §2）。
- 以上细节与证据文件见 `.local/pw_rgs_nova/SOURCE_RESEARCH.md` 与 `source/analysis/{compare_pw.py,splice_and_shots.py}`；本文 §7.2 的 A/B 两段对齐、2ms 交叉淡化权重与尾淡出拟合是独立复算，结果一致。

---

## 8. 充能/蓄力 vs 开火：边界判定与推荐

### 8.1 为什么 archive 内没有充能段

1. **没有起音前的渐强**：0–0.031s 为数字静音，0.031s 起音，0.0327s 已 >-60 dBFS、0.0371s 已 >-20 dBFS、0.0785s 达主峰（全程约 47ms 起音）。典型的风琴/充能啸叫应有数百 ms 的渐强与音高上扬，这里没有。
2. **没有充能频谱**：全曲 2–4kHz 仅 ~0.1%，4kHz 以上 ≈0%；能量集中在 60–1000Hz（120–500Hz 占 78%）。0–1s 内最强频率在 75–700Hz 间跳动，没有单调上扫的窄带啸叫。对照 PW `RAILGUNCHARGE.ogg`（§8.2）则是 4–16kHz 为主（>65%）、主峰 2.9k→8.7k 上扬，二者性质完全不同。
3. **能量结构是"冲击—余震—二次冲击—衰减"**：0.65–0.98s 的二次冲击（10ms RMS 峰值 0.72s -10.9 / 0.785s -12.7 / 0.845s -13.3 / 0.925s -14.0 dBFS）是全曲除主爆外最强的能量事件，且频谱上移到 200–700Hz；它更像"炮击回响/二次爆炸"，不是"充能"。
4. **三编辑版都保留同一开头**（0–0.33s 逐样本相同），说明作者从未把"前段"当充能另存；四版差异只在 fade-out 长度。

### 8.2 推荐的"充能"来源：PW `RAILGUNCHARGE`

- 实测（`analysis.json → references.railguncharge`）：0.853s，48k→44.1k 双声道，I=-19.0 LUFS，峰值 -7.13 dBFS，RMS -21.78 dBFS；频带 4–8kHz 20%、8–16kHz 10%、20–60Hz 30%（低频底座）、2–4kHz 0.2%；40ms 谱峰从 2.86k→3.4k→3.9k→…→5.9k→6.2k→7.5k→8.6k **持续上扫**，末尾 0.64–0.76s 最强（10ms RMS -18.9 dBFS）。这是明确的"充能/蓄力"型电子啸叫，且**时长 0.853s 恰好匹配 Stellaris 0.8s windup**（见 `.agent/WEAPON_AUDIO_SYSTEM.md` 的 state 时间）。
- 处理为 `spth_pw_rgs_nova_charge_01.wav`：转 16-bit 44.1k stereo、裁首尾静音、5ms 淡入/40ms 淡出、纯增益 +3.0 dB → **-16.0 LUFS / TP -3.90 dBFS**（不压缩，保留上扬形态）。
- 版权注意：该文件来自本机 PW 安装目录，**不在 archive.7z 内**；若不允许 PW 原始资产入库/分发，见 §8.3 备选。

### 8.3 只用 archive 素材时的退化方案

- 可取 `pristine`（或 3s1）的 **0.16–0.72s**（0.56s）作为"蓄势"垫底：RMS 约 -20…-22 dBFS，末 150ms 升到 -14 dBFS（因 0.65s 起进入二次冲击前缘）。生成 `spth_pw_rgs_nova_charge_01_alt_archive.wav`（80ms 淡入/25ms 淡出，-16.0 LUFS / TP -5.70 dBFS）。**它只是低频滚动的能量渐强，没有上扬音高，做充能明显弱于 RAILGUNCHARGE**，故标为 fallback。
- 若必须"archive 内充能→开火"：用 0.16–0.72s 作 windup，再用 0.65–2.90s 作 fire（会丢掉 0.031–0.20s 的原始主爆，不推荐）；或保留主爆、把 0.16–0.72s 只当 pre-rumble 叠在开火前（效果有限）。不推荐对尾音做反向合成冒充充能。

### 8.4 推荐剪辑方案

| 用途 | 推荐文件 | 源与剪辑 | 理由 |
|---|---|---|---|
| 近层开火（主推） | `spth_gungnir_railgun_fire_01.wav` | `3s1`，裁首 31.2ms/尾 6ms → 2.898s，2ms 淡入+30ms 淡出；+12.06 dB + alimiter → -11.2 LUFS / TP -1.1 dBFS | 0.33s 起缓降、保留 0.72–0.92s 二次冲击并自然收尾；无 1s 的 0.79s 死静音；2.90s 最接近 vanilla `railgun_fire`（1.93–2.08s）；0 削波 |
| 远层开火 | `spth_gungnir_railgun_fire_distance_01.wav` | `pristine` 0–5.5s；HP30+LP1200(12dB/oct)；0–0.35s 等功率起音；2.8s 起 exp(-(t-2.8)/1.0)；5.5s；-18.0 LUFS / TP -4.7 dBFS | 对齐 vanilla `distance_railgun_fire`（-17.4~-18.1 LUFS / TP -4.6~-5.2）；5.5s 在 4–6s 要求内；钝起音+长尾 |
| 长尾重炮近层 | `spth_pw_rgs_nova_fire_heavy_01.wav` | `pristine` 去首 31.2ms+尾 0.505s → 9.927s；不截 3.9s 后 tail；2ms/150ms 淡入出；+14.72 dB + alimiter → -11.5 LUFS / TP -1.1 dBFS | 保留完整长尾与拍点（5.6/6.2–6.6s 等）；适合大口径/主炮/精英；limiter 仅在 0–2s 作用（最多 ~13 dB），2.1s 后 GR=0 |
| 近层备选（更快收尾） | `spth_gungnir_railgun_fire_01_alt_1s.wav` | `1s` 从起音裁到 3.00s，120ms 淡出；-11.2 LUFS / TP -1.1 | 1.0s 内更满、1.0s 后收得更快（>-40 dBFS 到 1.76s）；适合更短促/连发场景 |
| 近层备选（紧促） | `spth_gungnir_railgun_fire_01_alt_ultrashort.wav` | `Ultrashort` 去尾静音 → 1.366s，40ms 淡出；-11.2 LUFS / TP -1.1 | 0.4s 主爆+快衰减；适合极小口径/高频连发/点防御，避免多武器同时开火糊成一团 |
| 充能/windup | `spth_pw_rgs_nova_charge_01.wav` | PW `RAILGUNCHARGE.ogg` → 0.845s，-16.0 LUFS / TP -3.90 | 上扬啸叫、末尾最强；匹配 0.8s windup；比开火低 4.8 LU 作为层次 |
| 充能备选（仅 archive） | `spth_pw_rgs_nova_charge_01_alt_archive.wav` | `pristine` 0.16–0.72s → 0.560s，-16.0 LUFS / TP -5.70 | 仅有能量渐强、无音高上扬；fallback |

**近层为何选 3s1 而非 1s**（lead 问）：以 3s1 为 2.898s 主推；1s 的"长"是尾部 0.79s 数字静音，实际可闻衰减在 1.0s 后比 3s1 更快；3s1 保留了更长的可闻余震（>-40 dBFS 直到 2.68s vs 1.76s），自然收尾、无死静音，且更接近 vanilla 近层时长。1s/Ultrashort 以 alt 形式提供，供连发/小口径调度。

---

## 9. 集成产物（`converted/integration/`）

处理链总览（所有文件 16-bit PCM stereo 44100 Hz，`alimiter` 参数 `level=disabled:latency=1`，迭代 `volume` 命中目标 LUFS，峰值由 ceiling 控制）：

| 文件 | 用途 | 源 | 时长 | Peak / TP (dBFS) | I (LUFS) | RMS (dBFS) | 增益 | 限幅/淡入出 | 削波 | SHA256(前16) |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---|
| `spth_gungnir_railgun_fire_01.wav` | 近层开火（主推） | `3s1` 裁首尾 | 2.898s | -1.10 / -1.10 | **-11.20** | -14.67 | +12.06 dB | lim -1.1dB a5/r80ms；2/30ms | 0 | `085817ef058e4c87` |
| `spth_pw_rgs_nova_fire_heavy_01.wav` | 长尾重炮 | `pristine` 全长 | 9.927s | -1.10 / -1.10 | -11.50 | -15.59 | +14.72 dB | lim -1.1dB a5/r100ms；2/150ms | 0 | `c350844db1fa7781` |
| `spth_gungnir_railgun_fire_01_alt_1s.wav` | 近层备选 | `1s` 裁 3.0s | 3.000s | -1.10 / -1.10 | -11.20 | -16.39 | +9.88 dB | lim -1.1dB a5/r80ms；2/120ms | 0 | `ec237290d6e4f393` |
| `spth_gungnir_railgun_fire_01_alt_ultrashort.wav` | 近层备选 | `Ultrashort` | 1.366s | -1.10 / -1.10 | -11.20 | -15.26 | +12.42 dB | lim -1.1dB a5/r80ms；2/40ms | 0 | `659e1e644f5eb5f6` |
| `spth_gungnir_railgun_fire_distance_01.wav` | 远层开火 | `pristine` 0–5.5s | 5.500s | -4.70 / -4.70 | **-18.00** | -22.30 | +2.86 dB | HP30+LP1200；0.35s 起音；2.8s exp τ1.0；lim -4.7dB a5/r120ms；10/80ms | 0 | `a08f72051a68ebf7` |
| `spth_pw_rgs_nova_charge_01.wav` | 充能/windup | PW `RAILGUNCHARGE.ogg` | 0.845s | -4.13 / -3.90 | -16.00 | -18.77 | +3.00 dB | 纯增益；5/40ms | 0 | `23e7f14a100ddeb5` |
| `spth_pw_rgs_nova_charge_01_alt_archive.wav` | 充能备选 | `pristine` 0.16–0.72s | 0.560s | -5.67 / -5.70 | -16.00 | -18.34 | +1.80 dB | lim -3.0dB；80/25ms | 0 | `312847945d060a0f` |

- 参考目标（实测 vanilla）：`railgun_fire_01/02/03` = 1.94/2.08/1.93s，-11.2/-10.8/-10.9 LUFS，TP -1.1 dBFS，峰值因数 ~10.4 dB（重压缩）；`distance_railgun_fire_01/02/03` = 2.36/2.32/2.11s，-18.1/-17.4/-17.5 LUFS，TP -4.7/-4.6/-5.2 dBFS。近层/远层分别对齐到 -11.2/-1.1 与 -18.0/-4.7。
- 近层/重炮的响度代价：源峰值因数高（23.4/19.3 dB），要在峰值 ≤ -1.1 dBFS 下做到 -11.2~-11.5 LUFS，必然靠限幅压缩瞬态。实测 `alimiter` 在近层起音处最大 GR ≈ 8–9 dB（全曲其余时间 0–5 dB）；重炮 0–2s 最大 ≈ 13 dB，2.1s 后 GR=0（长尾动态完整）。若更看重瞬态动态，可把 `PARAMS['near'/'heavy']['target_lufs']` 调到 -13~-14 LUFS 重跑（命令行无需改其他）。
- 重炮的 9.927s = `pristine` 10.463s − 首 31.2ms − 尾 0.505s 数字静音；3.905s 后的 tail 完整保留（拍点 4.4/4.75/5.3/5.6/6.2–6.6s 等）。
- 远层低通后能量仍以 120–500Hz 为主（20–60Hz 仅 ~0%）；与 vanilla 远层（20–60Hz 占 ~69%）相比偏中低音。这是源本身特性（PW 源 120–500Hz 占 ~78%，vanilla railgun 20–60Hz 占 ~59–69%）；未做低架 EQ。如需更贴近 vanilla 轰隆感，可在 `PARAMS['far']['eq']` 前加 `lowshelf=f=70:g=4` 重跑（会改变响度/峰值，脚本会自动重新迭代）。
- 参数、实测、SHA256、处理链全部见 `converted/integration/integration_manifest.json` 与 `converted/integration/README.md`；`converted/convert_manifest.json` 的 `integration` 字段有摘要。`build_integration_audio.py --verify-only` 会重新测量并断言：格式、0 削波、LUFS 偏差 ≤0.25、TP 不超 ceiling+0.15、首静音 ≤12ms、SHA256/大小与清单一致（当前全部通过）。

---

## 10. 分析产物（`converted/analysis/`）

| 文件 | 内容 |
|---|---|
| `analysis.json` | 全量数据：四版指标/包络峰、fade 拟合与增益曲线、共同前缀、pristine 分段统计、源 A/B 对齐与 2ms 交叉淡化权重、尾淡出拟合、PW/vanilla 参考、集成摘要、推荐 |
| `metrics.csv` | 四版关键指标表（UTF-8 BOM，便于 Excel） |
| `summary.md` | 自动生成的摘要（与本文数字一致，便于引用） |
| `waveforms_all.png` | 四版波形 + 50ms RMS 同时间轴对比，标出起音/峰值/分段线 |
| `waveform_detail_<v>.png`（4 张） | 每版波形与 10ms RMS 细节，标注起音/主峰/末次>-60dBFS |
| `envelopes_compare.png` | 四版 50ms RMS 对比 + 相对 pristine 的增益/淡出曲线 |
| `energy_timeline.png` | pristine 10ms/100ms RMS、8 频带占比、谱质心/最强频率时间线（定位开火边界） |
| `spectrogram_pristine.png` | pristine 对数频谱图（30Hz–16kHz，STFT 4096/441） |
| `spectrograms_all.png` | 四版频谱图对比（0–10.5s） |
| `integration_compare.png` | 集成 7 成品（近层/重炮/远层/充能）与 vanilla 近/远层 50ms RMS 对比 |

> 重跑 `analyze_pw_rgs_nova.py` 会重建这些文件；图用 Pillow 绘制（环境无 matplotlib，且 pip 安装失败），中文字体为 Noto Sans CJK。

---

## 11. 验证记录

1. **容器**：四个 patch 的 chunk 顺序、DIDX 连续覆盖 DATA、RIFF size、header@0x134、trailer 对齐与路径全部断言通过；跨版本恰 188–191 不同、每版 188–191 相同。`wem/_cross_variant.json` 记录 215/4。
2. **解码可复现**：vgmstream-cli r2168 解 `wem_188.wem` 得到 WAV；与 source-researcher 的 `source/wem_decoded/*.wav` **MD5 完全一致**（pristine `005271585fe9d675a7d941b86e43d233`；其余三版同）；脚本还断言解码帧数 == WEM `dwTotalPCMFrames`（461,423 / 207,869 / 129,169 / 67,716）、44100Hz/2ch/16-bit。
3. **编码正确性**：pristine 两段与 PW `WingmanExplosion-06.ogg` 相关 0.9935/0.9943；若码本或包重建有误，不可能还原出该波形。`analysis.json` 的 `source_alignment` 可复查。
4. **无削波/无异常**：四版与 7 个集成文件 `clipping_samples=0`；DC 偏置 ≤0.00035；无 NaN/全零；起音/静音与表格一致。
5. **响度/峰值**：集成文件由脚本迭代 `volume+alimiter` 并 `--verify-only` 重新测量；实测 I 与目标差 ≤0.05 LU，TP ≤ 目标 ceiling+0.05 dBFS（近层 -1.10 vs -1.1；远层 -4.70 vs -4.7；充能 -3.90 vs -3.0 上限）。目标对齐 vanilla（§9 参考值）。
6. **OGG 可解码**：libvorbis `-q:a 6`，`ffprobe` 校验时长与 WAV 差 <0.05s；OGG 仅作预览/交付，游戏武器音效用 WAV（与 vanilla 相同 16-bit PCM 44.1k stereo）。
7. **未做**：主观听感试听（本环境无音频输出）、游戏内实际加载、HIRC 事件映射解析（本任务不需要）、原始 HD2 资源对比（由 source-researcher 完成并记录在 `SOURCE_RESEARCH.md`）。建议集成后在游戏内试听并确认与其它武器音效的相对响度/叠音。

---

## 12. 限制与未决事项

- **archive 内无充能段**：这是素材本身性质，不是解码/剪辑遗漏；充能只能外借 PW `RAILGUNCHARGE`（版权见 §13）或用 0.16–0.72s 退化替代。
- **3s1/1s/Ultrashort 是 Wwise 重编码的 faded 版本**：与 pristine 相差 -3.05 dB 基准增益与编码噪声（残差 SNR 25.5 dB）；不是同一 PCM 的简单缩放。若将来需要"无损编辑"应直接编 pristine（但 pristine 为 Wwise 编码，非无损源；真正无损母带不在 archive 中）。
- **pristine 不可当源连续片段使用**：3.9s 有 23ms 源跳切（需两段拼），且 8.77–9.92s 有线性淡出；对集成无影响（heavy 直接用整段）。
- **限幅对瞬态的影响**：近层 +12.06 dB、重炮 +14.72 dB 的增益换来游戏级响度，代价是起音/二次冲击被限幅（最多 ~9/13 dB）；对"炮击"类 SFX 通常可接受，但没有主观听感确认。可降目标 LUFS 或改用压缩器+限幅的链重跑。
- **频谱风格差异**：PW 源以 120–500Hz 为主，vanilla Stellaris railgun 以 20–60Hz 为主；未做低架 EQ/音高处理，近层听感会与 vanilla 不同（更"中低音轰鸣"而非"超低音炮"）。
- **远层时长**：5.5s 比 vanilla 远层（2.1–2.4s）长，是按 lead 的 4–6s 要求设计；若要更贴近 vanilla 可把 `PARAMS['far']['duration_s']` 调短并重跑。
- **HIRC/事件**：未解析 `HIRC`（422 对象，52,957 B）。mod 的 HIRC 是旧 build 槽位；不影响群星集成，也不影响音频解码。原生 HD2 中 188–191 的 4 个副本对应哪些事件未查（需要当前 build 的 vanilla bank 对照，见 `SOURCE_RESEARCH.md`）。
- **四版命名含义未官方确认**：`1s/3s1/Ultrashort` 是 mod 作者命名；本文只按实测 fade/时长描述。视频三发均演示 `pristine`（source-researcher 核对：onset 2.958/8.846/14.243s 均匹配 pristine），其余三版在视频发布后才制作。
- **HIRC/trailer 字段解释**：HD2 头 0x0c0/0x0e8 等字段的具体语义未完全逆向，只记录了与 payload 长度的稳定关系；不影响 WEM 提取（DIDX 是权威索引）。

---

## 13. 版权与来源注意

- **`archive.7z` 的来源**：用户提供的资源目录 `~/IdeaProjects/touhou_resources/sound_effect/PW_RGS_Nova/`；对应 B 站视频【僚机计划碳铀轨道炮 sfx 替代 LAS-44 新星】（`https://b23.tv/gPu0L98`）与 HD2 音频 mod（详见 `.local/pw_rgs_nova/SOURCE_RESEARCH.md`、`source/` 下的页面/视频证据）。视频发布日期 2026-10-25，`pristine` mtime 11:20，其余三版 16:22–16:36。
- **HD2 原版资产**：`patch_0` 内除 188–191 外的 215 个 WEM 属于原版/基线音频；本任务未导出到 `converted/`，也未分发。`converted/` 中只有 mod 替换的 4 个版本（及其编辑/处理产物）。
- **Project Wingman 资产**：`spth_pw_rgs_nova_charge_01.wav` 源自本机 PW 安装目录的 `RAILGUNCHARGE`（`source/pw_assets/RAILGUNCHARGE.uexp` → `source/pw_extract/.../RAILGUNCHARGE.ogg`，source-researcher 提取），**不在 archive.7z 内**；`fire_*`/`distance`/`heavy` 的源（WingmanExplosion-06 的两段）虽属 PW，但已由 mod 作者编码进 archive 的 WEM，随 archive 一并提供。若项目要求"仅使用 archive 内容"，请勿将 `charge_01` 入库/分发，改用 `charge_01_alt_archive`（仅 archive 的 0.16–0.72s 片段）或不提供充能层。
- **入库策略**：`.local/` 已被 `.gitignore` 忽略（工作区约定），原始 HD2/PW 资产与 `.local/pw_rgs_nova/` 产物不入库；如需把最终确认的集成 WAV 放进 `sound/`，由集成任务（sound-analyst/后续）决定并记录来源。建议只入库最终采用的少量 WAV（以及必要的 README/来源说明），不要提交 `archive.7z`、原始 WEM、`source/pw_extract` 等完整素材。
- **使用范围**：这些音频仅适合用户本地 Stellaris mod 使用；HD2、Project Wingman 的音频版权归各自权利人（Arrowhead / Sector D2 等），公开分发前请自行评估；本仓库只保留来源记录与处理脚本。

---

## 14. 交付物清单

**仓库内（应入库）**
- `utils/audio/carve_hd2_patch.py`
- `utils/audio/decode_pw_rgs_nova.py`
- `utils/audio/analyze_pw_rgs_nova.py`
- `utils/audio/build_integration_audio.py`
- `.agent/HD2_AUDIO_EXTRACTION.md`（本文）
- 注：`utils/audio/verify_pw_rgs_nova_integration.py` 是**接入验证任务（task-5）**的脚本，不在本任务交付范围；它读取本任务的 `converted/integration/integration_manifest.json` 与 `sound/weapons/spth_pw_rgs_nova_*.wav` 做静态校验，勿与 `build_integration_audio.py --verify-only` 混淆。

**工作区 `.local/`（不入库）**
- `.local/pw_rgs_nova/wem/<v>/wem_0..218.wem` + `manifest.json` + `_cross_variant.json`
- `.local/pw_rgs_nova/converted/pw_rgs_nova_{pristine,1s,3s1,Ultrashort}.{wav,ogg}`、`raw/`、`convert_manifest.json`
- `.local/pw_rgs_nova/converted/integration/`：7 个 WAV + `integration_manifest.json` + `README.md`
- `.local/pw_rgs_nova/converted/analysis/`：`analysis.json`、`metrics.csv`、`summary.md`、10 张 PNG
- `.local/tools/vgmstream/bin/vgmstream-cli`（r2168；由 `source-researcher` 的 mirror zip 解出，供本管线默认使用）
- `.local/pw_rgs_nova/source/`、`SOURCE_RESEARCH.md`：source-researcher 所有（本文只读引用，未覆盖）

**接入（不在本任务范围）**：`sound/`、`gfx/`、`sound/*.asset`、`gfx/models/combat_items/spth_danmuku.asset`、`gfx/projectiles/thxl_weapons.txt` 等由 `.agent/WEAPON_AUDIO_SYSTEM.md` 规划、后续任务实施（实施记录见 `.agent/PW_RGS_NOVA_AUDIO.md`，其中 `sound/weapons/spth_pw_rgs_nova_fire_01.wav` / `..._fire_heavy_01.wav` / `..._fire_distance_01.wav` 即从本目录 `converted/integration/` 字节不变复制）；本任务未改动这些文件。
