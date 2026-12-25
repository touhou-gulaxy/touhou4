# PW_RGS_Nova 音频来源调研（SOURCE_RESEARCH）

- 调研日期：2026-12-25（Asia/Shanghai）
- 范围：B 站视频 `BV1wJHg6dEBC`（b23.tv/gPu0L98）、`archive.7z` 四个版本、本机已安装的 Project Wingman（Steam 895870）与 Helldivers 2（Steam 553850）资产、公开网络资料。
- 标注约定：**【事实】**= 本次直接验证（有脚本/文件/字节证据）；**【推断】**= 由多项证据推出但未做最终验证；**【未验证】**= 因访问限制或未测试，不能确认。
- 所有本地产物在 `source/`；工具在 `.local/tools/srcres/`（独立于 audio-extractor 的 `.local/tools/vgmstream/`）；解码/分析脚本在 `source/analysis/`。
- 版权说明：本目录内的游戏音频片段仅作本地对照与出处记录，不应再分发；未保存任何完整游戏 pak/大型资源。

> **归档说明（2026-12-25）**：本文件是 `.local/pw_rgs_nova/SOURCE_RESEARCH.md` 的仓库内副本，便于随 `.agent/` 交接保留。文中 `source/...`、`analysis/...` 等相对路径均相对于 `.local/pw_rgs_nova/`（该目录被 `.gitignore` 排除，仅本机保留）；`.local/pw_rgs_nova/source/` 内含从本机 PW/HD2 资产提取的对照音频，**版权归原游戏所有，仅本地对照，不入库、不再分发**。完整证据与脚本见 `.local/pw_rgs_nova/source/analysis/`。


---

## 0. 结论摘要（TL;DR）

1. **视频**：`b23.tv/gPu0L98` → `BV1wJHg6dEBC`，标题《僚机计划碳铀轨道炮sfx替代LAS-44 新星》，UP 主 **丨飞蛙**（mid 345717542），发布于 **2026-10-25 11:30:31 +08:00**，时长 24 s，简介与置顶评论都指向 Nexus Mods **helldivers2/mods/17869**。视频是 HD2 火山星球实机演示，共 **3 次开火**（约 2.96 s / 8.85 s / 14.24 s），开火前均有充能/环境声的 RMS 抬升。
2. **视频里实际播放的是 `pristine` 版**，不是 `1s` / `3s1` / `Ultrashort`，也不是未编辑的 PW 原始音频；三发全部是 `pristine`，不存在“四版一一对应”。视频发布（11:30）早于其余三版的构建时间（16:22–16:36），简介里“建议超短版本”是后加的。
3. **音频原始出处**：Project Wingman 的 `ProjectWingman/Content/Assets/Audio/WorldSound/Explosion/WingmanExplosion-06`（SoundWave，Ogg Vorbis，**30.208 s**，48 kHz 立体声，~47.8 kbps），它被 SoundCue `WingmanExplosion-06_Cue` 直接播放。**不是** `WorldSound/Cannon/Railgun` 这个 SoundCue（它只引用 `cannonwingman`），**也不是** `RAILGUNCHARGE`。
4. **四版都是同一条 `WingmanExplosion-06` 的截取/编辑**：
   - `pristine`（10.463 s）= 源 `[0.0397 s…约 3.94 s]` + `[约 3.96 s…约 10.06 s]`，在 3.90 s 处有一次约 20 ms 交叉淡化并跳过源约 **23 ms**，pristine 9.2–10.0 s 淡出，10.0 s 后静音；
   - `1s`（4.714 s）、`3s1`（2.929 s）、`Ultrashort`（1.536 s）都从同一个源偏移 `+0.0397 s` 开始，起始增益约 0.64–0.69（比 pristine 低约 3.3 dB），只是不同长度的淡出截短；`1s` 在约 2.5 s 后基本静音，`3s1` 慢衰减到结尾，`Ultrashort` 约 0.5 s 后急衰减。[事实]
5. **`pristine` 的 tail 不是别的 PW 资产**：4.0–9.0 s 段与 `WingmanExplosion-06` 在源偏移 **+0.06295 s** 处相关系数 **0.994**；0–3.88 s 与源偏移 `+0.0397 s` 相关 0.975。也就是说 tail 就是同一条 30 s 素材的后段。此前“tail 未匹配”是因为没考虑 3.9 s 接缝后偏移从 +0.040 s 变为 +0.063 s（约 23 ms 跳切）。其他 88 个 PW 候选对 tail 的最高相关仅约 0.29（疑似巧合），不是叠加了 reverb/其他音效。[事实]
6. **与 `Railgun` cue / `cannonwingman` / `RAILGUNCHARGE` 的关系**：`WorldSound/Cannon/Railgun.uasset` 是一个 SoundCue，导入项只有 `cannonwingman`（SoundNodeDoppler + JetSounds 衰减），不引用 `RAILGUNCHARGE`；`RAILGUNCHARGE` 是独立 SoundWave（0.853 s）。`cannonwingman`（1.032 s）与 `RAILGUNCHARGE` 均与 mod 音频无相关性（在 pristine 内滑窗 |corr| 最大分别只有 0.086 / 0.017）。PW 主程序字符串表里 `WingmanExplosion-06_Cue` 出现在 `ExecuteUbergraph_RAILGUN_1/2/3`、`KillRailgun`、`RailgunStartRef`、`TrailHitCooldown*` 同一块区域，且 `WingmanExplosion-06_Cue` 在整个 exe 中只出现一次；AssetRegistry 里有 `/Game/ProjectWingman/Blueprints/Weapons/WeaponProjectiles/Projectile/RAILGUN`（以及 `RAILGUN_PLAYER`）。因此 **推断**：`WingmanExplosion-06_Cue` 是 RAILGUN（弹体/开火）蓝图使用的音效，也就是 B 站作者所称“碳铀轨道炮”的开火 SFX。[事实 + 推断]
7. **HD2 侧**：mod 的 `9ba626afa44a3aa3.patch_0` 内嵌的是 `content/audio/wep_laser_rifle_ion` bank（LAS-44 Nova 的 bank），不是 `wep_railgun`；四个版本都只把 WEM **188–191**（四份媒体）替换成同一段 PW 音频。当前游戏 build **27243501**（2026-12-12）里，同一个 `wep_laser_rifle_ion` bank 已位于 `9ba626afa44a3aa3.patch_11`（219 WEM），而 `patch_0` 现在是另一个 bank `wep_sniper_rifle_simo`（257 WEM）。旧 mod 的 HIRC 与当前 bank 已不同（52957 vs 52657 字节），需要按新 bank 重建（NoroHime 的 patcher / hd2-audio-modder / filediver）。[事实 + 推断]
8. **Nexus 17869 页面被 Cloudflare 拦截**（2026-12-25 直接访问 HTTP 403 challenge；无 API key 的 API 返回 401），mod 标题/作者/文件列表/更新日期未能直接核验；只能确认视频简介与 UP 置顶评论指向它，`archive.7z` 名为 `PW_RGS_Nova`，且无 README。详见 §4.4 与 §5。[未验证]
9. 视频/评论区**没有**出现 `WingmanExplosion-06` 这个文件名；作者只说“我这是解包的原音频”，并把声音称作“碳铀轨道炮”“碳铀”。文件名是我们从本机 PW pak 里还原出来的。[事实]

---

## 1. 视频解析（B 站）

### 1.1 短链与元数据

- 短链 `https://b23.tv/gPu0L98` → 302 → `https://www.bilibili.com/video/BV1wJHg6dEBC/`。
- 元数据（`api.bilibili.com/x/web-interface/view?bvid=BV1wJHg6dEBC`，抓取于 2026-12-25）：
  - **BV**：`BV1wJHg6dEBC`；aid `117499416808111`；cid `43033232703`
  - **标题**：`僚机计划碳铀轨道炮sfx替代LAS-44 新星`
  - **UP 主**：`丨飞蛙`（mid `345717542`）
  - **发布时间**：`2026-10-25 11:30:31 +08:00`（pubdate `1792899031`）
  - **时长 / 分辨率**：24 s；2560×1440；copyright=3（自制）
  - **标签**：`MOD`、`绝地潜兵2创作者激励计划`、`新星`、`僚机计划`
  - **简介**：`已上传到N网，建议超短版本效果更好` + `https://www.nexusmods.com/helldivers2/mods/17869?tab=description`
  - **置顶评论（UP 自评）**：同一 Nexus 链接（12 赞）
  - **数据（抓取时）**：view 4677、like 154、reply 46、favorite 112、share 129、coin 9、danmaku 2
- 页面 HTML 的 JSON-LD 也重复了标题与简介；已保存 `source/view_api.json`、`source/bili_page.html`、`source/playurl_api.json`、`source/reply_main_api*.json`、`source/bili_metadata_and_comments.md`。

### 1.2 视频内容与音频下载

- 画面（`source/frames/contact_2s.png`、`contact_1s.png`）：Helldivers 2 火山/熔岩星球地表实机；玩家举枪瞄准（绿色圆形准星）、开火 3 次、之后走动；HUD 为中文。视频没有片头/片尾说明文字或文件名标注。
- 因未登录 B 站，playurl 只给到 DASH 480p（avc1 852×480 30 fps，23.9 s）与最多 174 kbps 的 AAC 音频；没有去下载 1440p 视频。音轨与分辨率无关，足够做对照。
- 下载：
  - 音频（DASH audio id `30280`，AAC 174 kbps，48 kHz 立体声，23.78 s）→ `source/bili_audio_30280.m4s` → ffmpeg 解成 `source/bili_audio_30280.wav`（PCM s16le 48 kHz 立体声）。
  - 视频（DASH video id `32`，avc1 480p）→ `source/bili_video_480p.m4s`；抽帧在 `source/frames/`。
  - 未安装 yt-dlp；直接用 `curl` 调 Bilibili API + 带 `Referer: https://www.bilibili.com/video/BV1wJHg6dEBC/` 与浏览器 UA 下载。

### 1.3 评论区里与来源相关的信息

完整评论见 `source/bili_metadata_and_comments.md`。关键几条（原文）：

| 用户 | 内容 | 意义 |
|---|---|---|
| EP_Antarcya | “发射时的低音有点不足一点，缺了一点淳厚感[doge]” | 对音色的反馈 |
| **丨飞蛙（UP）** | “**我这是解包的原音频**” / “那估计是游戏自己混响问题了（” | 作者自述音频是**解包的原音频**；低音不足归因于游戏混响 |
| 偽聖劍焰之翼 | “被冷落在一边的磁轨：这Tm原本是我的音效啊！！！” | 观众认为这是“磁轨”的声音；UP 回“磁轨还是哲学音效带劲” |
| 核子気水 → UP | “加速步枪是不是能整出碳铀轨道炮三连发” → UP：“你还真别说，**深红那个五连发有专门音轨的**，可以试试…” | UP 把 PW 的轨道炮称为“碳铀轨道炮”，并提到深红（Crimson）五连发有专门音轨 |
| 偽聖劍焰之翼 | “倒计时可以用 pw 里的城市防空警报音 或者联邦军 ATC 放碳铀导弹那段人声” | 社区把 PW 当音源库；但与本 SFX 无关 |

- **视频简介与置顶评论都没有写原始文件名/资产路径**；UP 只说“解包的原音频”“碳铀轨道炮”。`WingmanExplosion-06` 是本报告通过本机 PW 解包比对得出的技术出处。
- 评论区把该声音叫“碳铀轨道炮”/“碳铀”，而非 HD2 的“磁轨”；UP 也没有纠正称其为“WingmanExplosion”。

---

## 2. 视频音频 vs 四版 vs PW 原声：对照结果

### 2.1 四版 WEM 基本信息

用 vgmstream r2168 解码（`source/wem_decoded/*.wav`），WEM 来自各版 patch 的 188 号（每版 188–191 号内容相同，md5 一致）：

| 版本 | patch_0 大小 | WEM 188 大小 | 解码时长（44.1 kHz 立体声） | 峰值 | 全段 RMS | 0–1.2 s RMS | 相对 PW 源 |
|---|---:|---:|---:|---:|---:|---:|---|
| pristine | 2,873,408 | 119,682 | **10.463 s** | 0.871 | 0.0588 | 0.1537 | 源[0.0397…] + 跳 23 ms + 源[4.063…]；9.2–10.0 s 淡出 |
| 1s | 2,597,024 | 50,587 | **4.714 s** | 0.625 | 0.0521 | 0.1030 | 同起点；约 0.75 s 起衰减，约 2.5 s 后静音 |
| 3s1 | 2,542,448 | 36,943 | **2.929 s** | 0.625 | 0.0678 | 0.1026 | 同起点；缓慢淡出到结尾 |
| Ultrashort | 2,465,568 | 17,721 | **1.536 s** | 0.625 | 0.0715 | 0.0809 | 同起点；约 0.5 s 后急衰减 |

PW 源 `WingmanExplosion-06.ogg`：0–1.2 s RMS 0.1599（−15.9 dBFS），峰值 0.935；即 `pristine` 基本保持源电平（−0.4 dB），三个短版起始约低 3.3 dB（峰值统一 0.625）。
原版 HD2 `wep_laser_rifle_ion` 的 WEM 188–191（见 §4.3）0–1.2 s RMS 约 0.20–0.23（−12.9…−14.1 dBFS）、峰值 1.0；即 **`pristine` 前 1.2 s 比原版低约 3.4 dB，三个短版低约 6–7 dB**（全段看差更大，因为 mod 尾巴长、原版只有 1.2–1.44 s）；客观电平上 mod 比 HD2 原版轻，与评论“低音不足/偏轻”的听感方向一致（听感成因不唯一）。

### 2.2 pristine 的精确构造（对 `WingmanExplosion-06`）

脚本：`source/analysis/splice_and_shots.py`、`source/analysis/compare_pw.py`；数据：`source/analysis/splice_and_shots.json`、`variants_vs_pw.json`。

对 `pristine` 以 0.5 s 窗在 `WingmanExplosion-06` 内搜索最佳偏移（44.1 kHz 单声道重采样）：

| pristine 时间 | 匹配的源偏移 | 0.5 s 窗相关 |
|---|---|---|
| 0.0–0.5 | 0.0397 s | 0.958 |
| 0.5–1.0 | 0.5397 s | 0.994 |
| 1.0–1.5 | 1.0397 s | 0.993 |
| … | … | … |
| 3.0–3.5 | 3.0397 s | 0.995 |
| 3.5–4.0 | 3.5397 s | 0.874（接缝） |
| 4.0–4.5 | **4.0629 s** | 0.993 |
| 4.5–5.0 | 4.5629 s | 0.992 |
| 5.0–5.5 | 5.0629 s | 0.993 |
| … | … | … |
| 8.0–8.5 | 8.0629 s | 0.994 |
| 8.5–9.0 | 8.5629 s | 0.995 |
| 9.0–9.5 | 9.0629 s | 0.965（淡出开始） |
| 9.5–10.0 | 9.5629 s | 0.836（淡出） |

20 ms 双分量最小二乘拟合（`pristine ≈ wA·src[t+0.0397] + wB·src[t+0.0629]`）：

- 3.60–3.88 s：wA≈0.95–1.03、wB≈0；
- 3.89–3.90 s：wA≈0.59、wB≈0.83，拟合相关降到 0.777（交叉淡化区）；
- 3.92 s 起：wA≈0、wB≈0.99–1.05；
- 4.0–9.0 s 用 B 偏移精修：`0.06295 s`（±2 samples），整段相关 **0.9942**；
- 9.2→10.0 s 相对 B 的增益从 ~0.95 线性降到 0；10.0 s 后为数字静音（WEM 总长 10.463 s 中最后约 0.46 s 是静音）。
- 也就是：`pristine` 约等于源 `[0.0397…约 3.94]` 接 `[约 3.96…约 10.06]`（pristine 时间 4.0 s 对应源 4.063 s），**在 3.90 s 附近交叉淡化并跳掉约 23 ms**，然后从源 4.06 s 左右继续到源约 10.06 s 并淡出。源在 3.94–3.96 s 处并没有明显静音/削波/断点（2 ms RMS 连续），跳切原因不明，听觉上不可辨；【推断】是制作者用音频编辑器做的手工接缝/去瑕疵，或某种导出工具的切分产物，无法从现有文件确定。
- 四版中只有 `pristine` 有这段 3.9 s 接缝；`1s`/`3s1`/`Ultrashort` 的 0–2.5 s 与源 `+0.0397 s` 对齐、相关 0.95–0.99，之后是按各自时长的淡出，没有 3.9 s 接缝。 [事实]
- `WingmanExplosion-06` 本身是 30.208 s；`pristine` 只用前 ~10 s，所以 30 s 素材的 10–30 s 未进入 mod。 [事实]

### 2.3 视频三发开火与各版本的匹配

视频音轨与各版本都用 44.1 kHz 单声道做滑动归一化互相关。视频里三发开火对齐到的 WEM 起始点为：

- shot1 = **2.9580 s**（对 PW 原始 ogg 为 2.9183 s）
- shot2 = **8.8460 s**（对 PW 原始 ogg 为 8.8063 s）
- shot3 = **14.2434 s**（对 PW 原始 ogg 为 14.2036 s）
- 间隔 5.888 s / 5.397 s；与 LAS-44 Nova 1.6 s 充能 + 3 s 冷却的节奏吻合（视频里 shot1 在 1.4–2.8 s、shot2 在 8.2–8.8 s、shot3 在 13.9–14.2 s 可见 RMS 抬升，推断是原版充能声，见下）。

Pearson 相关（视频段 vs 版本模板，按上表 onset 对齐；`—` = 该版本已结束/静音，或不足 100 样本）：

| 版本 | shot1 1.5–2.9 | shot1 2.9–4.0 | shot1 4.0–4.7 | shot1 4.7–5.3 | shot1 5.3–5.8 | shot2 1.5–2.9 | shot2 4.7–5.3 | shot3 1.5–2.9 | shot3 2.9–4.7 | shot3 4.7–6.5 | shot3 6.5–8.5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **pristine** | **0.952** | **0.944** | **0.956** | **0.925** | **0.964** | **0.920** | **0.932** | **0.942** | **0.959** | **0.977** | **0.977** |
| 1s | 0.670 | 0.661 | — | — | — | 0.610 | — | 0.667 | 0.697 | — | — |
| 3s1 | 0.800 | 0.88* | — | — | — | 0.741 | — | 0.795 | 0.886 | — | — |
| Ultrashort | — | — | — | — | — | — | — | — | — | — | — |
| PW 原始 ogg | 0.959 | 0.912 | −0.040 | −0.022 | 0.032 | 0.929 | −0.026 | 0.936 | 0.852 | −0.009 | −0.058 |

\* 3s1 在 2.929 s 就结束，shot1 2.9–4.0 只剩最后 ~29 ms，该数字不具判别力。
（0–1.5 s 窗口各版本都较高：pristine 0.85–0.87、1s 0.82–0.83、3s1 0.85–0.86、Ultrashort 0.67–0.71；这是因为各版共享开头，单看开头无法区分。）

**判别依据：**

1. **长度**：shot1 在 4.0–5.8 s、shot2 在 4.7–5.3 s 仍与 `pristine` 有 0.93–0.96 相关；`1s` 在 4.0 s 后已静音（4.0–4.7 段方差为 0，无法计算相关），`3s1` 2.93 s 结束，`Ultrashort` 1.54 s 结束。所以 shot1/shot2 只能是 `pristine`。
2. **中段形状**：1.5–2.9 s 与 2.9–4.0 s，`pristine` 相关 0.92–0.96，而 `1s` 只有 0.61–0.72、`3s1` 只有 0.74–0.80；说明视频用的不是更短的淡出版。
3. **shot3 的完整尾巴**：4.7–8.5 s 与 `pristine` 相关 0.977/0.977，只有长版才可能。
4. **接缝指纹**：shot3 在 3.9–4.1 s 与 `pristine` 相关 **0.986**，与未编辑的 PW 原始 ogg 只有 **0.303**；4.1–4.5 s 与 `pristine` 0.940，与原始 ogg −0.002。说明视频播放的是带 3.9 s 接缝的 mod WEM（`pristine`），不是直接播 PW 原文件。
5. **时间线**：视频 pubdate 11:30:31；`archive.7z` 内 `pristine` mtime 11:20:25；`1s` 16:22:50、`3s1` 16:31:16、`Ultrashort` 16:36:30（均为 2026-10-25）。即视频发布时只有 `pristine` 可放，其余三版在发布后 5–6 小时才生成；简介中“建议超短版本效果更好”应是在之后更新。
6. 视频共 24 s（音轨 23.765 s），shot3 在 14.24 s 开始，其 10.46 s 尾巴到 24.7 s 才结束，因此视频结尾在 23.78 s 把最后一发的尾部截断了（不影响上述匹配）。

**结论**：视频三发**全部**使用 `pristine`；`1s`/`3s1`/`Ultrashort` 没有出现在视频里。视频音频是 `pristine` 与 HD2 游戏环境音/混音的叠加（干净窗口相关 0.92–0.98，非 1.0 是因为环境声与 AAC 压缩）。shot1/shot2 在 4.7 s 后直到下一发前（5.3–5.8 s）仍与 `pristine` 相关 0.93–0.96；下一发开始后的窗口被新开火与环境声占据，不能直接做整窗相关（例如 shot1 的 4.7–6.5 s 整窗只有 0.29），这不表示 tail 不同。

**充能声**：视频里 shot1 在 1.4–2.8 s、shot2 在 8.2–8.8 s、shot3 在 13.9–14.2 s 有 RMS 抬升（开火点前结束），推断为 LAS-44 Nova 原版充能音——因为 mod 只替换 bank 的 WEM 188–191（开火媒体），不改充能相关的其他 WEM。该点未单独做来源比对。 [推断]

---

## 3. Project Wingman 音源与解包

### 3.1 本机安装与音频格式

- 本机安装：`/home/koishi/.steam/debian-installation/steamapps/common/Project Wingman`（Steam app 895870，appmanifest buildid `16671873`；modman 文档针对 PW 2.1.1A / UE 4.27 / Pak V11）。
- PW **不是 Wwise**：其音效是 UE4 `SoundWave` 资产，音频负载为 **Ogg Vorbis**，多数直接放在 `.uexp` 里；长音乐可能拆到 `.uexp + .ubulk`（modman 文档的“streamed-track trap”）。这一点与 HD2 的 Wwise bank 完全不同。
- 单 pak：`ProjectWingman/Content/Paks/pakchunk0-WindowsNoEditor.pak`（17 GB，25,661 个文件）；`modman audio list` 列出 **5,119 个 SoundWave** 资产（另有 SoundCue、SoundAttenuation、SoundMix 等被计数/跳过）。
- 资产路径结构：`ProjectWingman/Content/Assets/Audio/WorldSound/...`、`.../Audio/Music/...`、`.../Audio/Dialog/...`、`.../Audio/Engines/...` 等；`WorldSound/Explosion/` 下是爆炸类音效，`WorldSound/Cannon/` 下是机炮/轨道炮类。
- 已用工具：
  - **modman 0.6.1**（`emberglazee/project-modman`，Nexus 875，GitHub，Rust；`audio list/extract`）
  - **repak 0.2.3**（`trumank/repak`；`get` 单个资产、`list`）
  - **vgmstream r2168**（解码 HD2 Wwise Vorbis WEM）
  - `ffmpeg` / `ffprobe`、Python 3.13 + numpy。

### 3.2 目标资产：`WingmanExplosion-06`

- 路径：`ProjectWingman/Content/Assets/Audio/WorldSound/Explosion/WingmanExplosion-06.{uasset,uexp}`
- 提取：`modman audio extract --filter "WorldSound/Explosion" -o source/pw_extract`（共 32 个 SoundWave，其中 7 个非 SoundWave 跳过）；输出 `source/pw_extract/Assets/Audio/WorldSound/Explosion/WingmanExplosion-06.ogg`。
- 属性：Ogg Vorbis，**30.208 s**，48 kHz 立体声，~47.8 kbps，峰值 0.935，全段 RMS 0.0360（前 1.2 s RMS 0.1599）。
- 同目录下 `WingmanExplosion-01…07` 时长为 3.23 / 6.21 / 6.00 / 15.30 / 1.04 / **30.21** / 5.42 s；`-06` 是其中唯一 30 s 级的长尾爆炸音。
- 关联 SoundCue：`WorldSound/Explosion/WingmanExplosion-06_Cue`。其 `.uasset/.uexp` 字符串显示：`SoundCue` → `SoundNodeWavePlayer` → 唯一 Wave 引用 `WingmanExplosion-06`，衰减 `NaturalSound`，SoundClass `AC_SFX`（无其他 SoundWave 引用）。即该 cue 就是单播 `WingmanExplosion-06`。
- 该 Ogg 直接嵌在 `.uexp`（文件内可见 `OggS` / `vorbis` 头），非 `.ubulk` 流式拆分；modman 可直接 strip 出来。

### 3.3 为什么不是 `Railgun` cue / `cannonwingman` / `RAILGUNCHARGE`

用 `repak get` 抽出的资产在 `source/pw_assets/`（`Railgun.uasset/.uexp`、`RAILGUNCHARGE.*`、`cannonwingman.*`）：

- **`WorldSound/Cannon/Railgun`** 是一个 **SoundCue**（不是 SoundWave）：`.uasset` 导入项为 `cannonwingman`（`.cannonwingman`）、`AttenuationSettings/JetSounds`、`AC_SFX`；类为 `SoundCue`、`SoundNodeDoppler`、`SoundNodeWavePlayer`。即它把 `cannonwingman` 经 Doppler 节点播放；**没有**引用 `RAILGUNCHARGE`，也没有引用 `WingmanExplosion-06`。其 `.uexp` 仅 498 字节。
- **`cannonwingman`**：SoundWave，1.032 s，峰值 1.014，RMS 0.366；在 `pristine` 内滑窗 |corr| 最大只有 **0.086**（正峰 0.082，负峰 −0.086；不显著），与 tail 亦不相关。[事实]
- **`RAILGUNCHARGE`**：独立 SoundWave，0.853 s，峰值 0.562，RMS 0.107；在 `pristine` 内滑窗 |corr| 最大只有 **0.017**（lag 0.192 s），不含在 mod 音频里。[事实]
- 对 88 个从 PW 抽出的 WorldSound 候选（Cannon / Explosion / Beam / LFE / sawnicboom / Siren / Aircraft）做滑窗匹配：`pristine` 整段最佳是 `WingmanExplosion-06`（分段 0.99）；`pristine[4:6]`、`[6:8]`、`[8:10.46]` 的 Top-1 全部是 `WingmanExplosion-06`（0.9935 / 0.9947 / 0.9615），第二名最高约 0.29（`Siren_PW`，疑似音调巧合）。[事实]
- 因而 `pristine` 是 `WingmanExplosion-06` 的截取/微编辑，不是 `Railgun` cue 的混音，也不是 `cannonwingman` + `RAILGUNCHARGE` 的叠加；tail 仍来自 `WingmanExplosion-06` 本身。

### 3.4 与“碳铀轨道炮 / RAILGUN”的关联（证据与推断）

**直接证据**

1. PW exe（`ProjectWingman/Binaries/Win64/ProjectWingman-Win64-Shipping.exe`）中 `WingmanExplosion-06_Cue` 只出现 **1 次**（offset 135313312）；紧邻的字符串块（offset 135310433–135313600）依次为：
   `ExecuteUbergraph_RAILGUN_1`、`ExecuteUbergraph_RAILGUN_2`、`ExecuteUbergraph_RAILGUN_3`、`KillRailgun`、`WingmanExplosion-06_Cue`、`RailgunStartRef`、`TrailHitCooldownLength`、`TrailHitCooldown`、`CallFunc_SpawnEmitterAtLocation_ReturnValue`。
2. `AssetRegistry.bin`（从 pak 抽出，`source/pw_assets/AssetRegistry.bin`）列出：
   - `/Game/ProjectWingman/Blueprints/Weapons/WeaponProjectiles/Projectile/RAILGUN`
   - `/Game/ProjectWingman/Blueprints/Weapons/WeaponProjectiles/Projectile/RAILGUN_PLAYER`
   - 另有 `RAILGUNPOD`、`BP_AreaRailgun`、`Attachment_Railgun`、`Attachment_AdvRailgun`、`Attachment_Railgun_Advanced_Battery` 等。
   但 `RAILGUN`/`RAILGUN_PLAYER`/`BP_AreaRailgun` 等路径**不在** `repak list` / `modman list` 的 pak 文件清单里（清单 25,661 条），而 exe 里存在 `ExecuteUbergraph_RAILGUN_*` —— 与“RAILGUN 蓝图被 nativize 编译进 exe”一致。
3. 整个 exe 中 `cannonwingman`、`RAILGUNCHARGE`、`Wingman_Cannon*` 均为 0 次出现（可能是资产导入而非字面量）；`WingmanExplosion-06_Cue` 是这块 RAILGUN 字符串表里唯一的声音资产名。
4. PW 的 `WingmanExplosion-06` 被独立 cue `WingmanExplosion-06_Cue` 包装；其他 `WingmanExplosion-0x` 被用于不同 cue（例如 `AA_Fire` 用 `-02`，`SC_ExtremeExplosion` 混 `DeepExplosion-09 + WingmanExplosion-04 + Thunder-01`），而 `-06` 有自己专用 cue，长度也显著更长（30.2 s vs 1–15 s），符合“轨道炮长尾开火”的用法。

**推断**

- `WingmanExplosion-06_Cue` 是 `RAILGUN`（`WeaponProjectiles/Projectile/RAILGUN`，大概率还有 `RAILGUN_PLAYER`）蓝图在开火/起始时播放的音效；也就是 B 站作者所称“碳铀轨道炮”的开火 SFX。
- 不能 100% 确认具体是玩家 SP-34R/PW-Mk.I 的 RG、Crimson 的 ADV-RAILGUN 五连发，还是 AI 轨道炮；它们可能共享同一弹体蓝图/同一 cue。评论区提到“深红那个五连发有专门音轨”，可能是另一条或同一 cue 的变体；本次未区分。
- `Railgun` SoundCue + `cannonwingman` 可能是轨道炮的飞行/掠过声或旧版/环境音；`RAILGUNCHARGE` 推测是充能音（0.853 s），但二者都不在 mod 音频内。
- 资产名 `WingmanExplosion-06` 本身是通用“爆炸”命名，不含“railgun/cordium”；“碳铀轨道炮”是游戏设定/作者称呼（PW wiki 称 railgun 为 cordium-powered heavy weapons），不是文件名。**“原始文件 = WingmanExplosion-06”是事实；“它就是碳铀轨道炮开火声”是与 RAILGUN 蓝图字符串表吻合的强推断。**

### 3.5 Project Wingman 社区解包资料

- **Project Modman**（`emberglazee/project-modman`，GitHub；Nexus `projectwingman/mods/875`）：Rust 版 PW 模组工具，支持 UE 4.27 / PW 2.0+ / Frontline-59；`modman audio list/extract` 可把 pak 内每个 `SoundWave` 按资产树导出为 `.ogg`（“strip rather than transcode”），文档详细说明了 `.uexp` 内嵌与 `.ubulk` 流式长曲的陷阱，以及 5,118 个可导出音效。本次正是用它的 0.6.1 版复现了作者的解包路径。
  - https://github.com/emberglazee/project-modman
  - https://github.com/emberglazee/project-modman/blob/main/docs/audio.md
  - https://www.nexusmods.com/projectwingman/mods/875
- **Project Sicario**（`agc93/project-sicario`）及社区 fork（`1Asahinamafuyu1/project-sicario-merger-v11`）：PW 的 DataTable patch/合并工具，modman 的前身/兼容目标；不直接做音频提取，但属于 PW 解包/模组生态。
  - https://github.com/agc93/project-sicario
  - https://github.com/1Asahinamafuyu1/project-sicario-merger-v11
- **UE Viewer（umodel）+ UAssetGUI**：Project Englishman 本地化 mod（Nexus `projectwingman/mods/702`）的作者明确写用 UE Viewer 提取游戏音频、UAssetGUI 处理 uasset；这是另一条社区解包路线（适用于 uasset/uexp，不限于 modman）。
  - https://www.nexusmods.com/projectwingman/mods/702
- **PW 轨道炮音效 mod**：Halo 4 Railgun Sound Replacer（Nexus `projectwingman/mods/859`）描述“替换原版 PW Railgun 的 chargeup 与 firing 声音”；说明 PW 的轨道炮确实有“充能 + 开火”两类音效，社区已有人替换。未找到专门解包并命名 `WingmanExplosion-06` 的公开帖子/仓库。
  - https://www.nexusmods.com/projectwingman/mods/859
- **PW Wiki – Railgun**：轨道炮为 cordium 驱动的重型武器，装备于 SP-34R、PW-Mk.I、LCS-R、Arcion 级空艇、地面炮塔、陆上战舰等；有普通与 ADV-RAILGUN（可连发）两型。
  - https://projectwingman.wiki.gg/wiki/Railgun
- 未找到公开的“PW 全音频 manifest/声音名列表”专门页面；modman 可在本地生成 `audio.csv`，本次生成了 `source/pw_audio_assets.txt`（5,119 条资产路径）。
- 第三方 soundboard **InstantsButton** 有 “Project Wingman Railgun Sound Button” 页面，搜索摘要称是“10-second railgun firing effect from Project Wingman, built around a rising charge and a huge, heavy blast”；时长（10 s）与 `pristine`（约 10 s 有效内容）吻合，可能是同一段/同源剪辑。但该站直接访问返回 HTTP 403（Cloudflare），本次未能核验其音频或来源，仅作弱佐证。
  - https://instantsbutton.com/sound/project-wingman-railgun

---

## 4. HD2 LAS-44 Nova 与音频 mod 机制

### 4.1 LAS-44 Nova 是什么

- **LAS-44 Nova**：Helldivers 2 的 **Support Weapon**（支援武器），能量狙击步枪；**不是轨道炮/磁轨炮**。需按住约 **1.6 s** 充能后发射高精度、非爆炸、无弹道下坠的 880 伤害热能弹（AP5 / Anti-Tank I），开火后立即过热、约 **3 s** 冷却；无限弹药。定位介于 **RS-422 Railgun** 与 **LAS-99 Quasar Cannon** 之间。
- 来源：2026-10-20 随 **Scope of Authority** 高级战争债券上线（patch 1.007.200 加入；2026-10-29 1.007.202 修复 traits 显示；2026-12-08 1.008.000 修复 ADS/缩放顺序等）。视频发布时（2026-10-25）它刚上线 5 天。
- 引用：
  - https://helldivers.wiki.gg/wiki/LAS-44_Nova
  - https://helldivers.wiki.gg/zh/wiki/LAS-44_%E6%96%B0%E6%98%9F
  - https://blog.playstation.com/2026/10/13/helldivers-2-scope-of-authority-premium-warbond-launches-oct-20/
  - https://store.steampowered.com/news/app/553850/view/715666559007198192
- 本机 HD2 `data/9ba626afa44a3aa3.patch_11` 内 bank 路径字符串为 `content/audio/wep_laser_rifle_ion`，WEM 188–191 原版是 1.2–1.44 s 的短音效；与 mod 的替换目标一致。当前 `patch_0` 是另一个 bank `content/audio/wep_sniper_rifle_simo`（257 WEM），不是本 mod 的 bank。 [事实]

### 4.2 Mod 包与四版关系（archive.7z）

- 来源文件：`/home/koishi/IdeaProjects/touhou_resources/sound_effect/PW_RGS_Nova/archive.7z`（2,434,566 字节；无 README/说明）。
- 内容（`7z l`）：

```
Ultrashort/9ba626afa44a3aa3.patch_0   2,465,568   2026-10-25 16:36:30
1s/9ba626afa44a3aa3.patch_0           2,597,024   2026-10-25 16:22:50
3s1/9ba626afa44a3aa3.patch_0          2,542,448   2026-10-25 16:31:16
pristine/9ba626afa44a3aa3.patch_0     2,873,408   2026-10-25 11:20:25
```

- 四个 patch 文件结构相同：前半是旧的 `wep_laser_rifle_ion` Wwise bank（`BKHD` @0x140、`DIDX` @0x17c、`DATA` @0xbc8、`HIRC` @0x2b0925，219 个 WEM），WEM 188–191 被替换成同一段 PW 音频（每版内 188–191 md5 相同）；其余 WEM 四版相同。
- 四版差异（详见 §2.1）：`pristine` 是 10.46 s 完整编辑版；`1s`/`3s1`/`Ultrashort` 是同日 16:22–16:36 追加的渐弱短版。
- 文件名 `9ba626afa44a3aa3.patch_0`：`9ba626afa44a3aa3` 是 HD2 的 bundle/归档 ID（本机 `data/` 下有同名 `.patch_0…patch_49`、`.stream`、`.gpu_resources`）；`.patch_0` 是“基础槽位”。mod 管理器/HDArsenal 等把 mod 放入/覆盖这个槽位（见 §4.3 引用）。 [事实 + 推断]
- 旧 build 下该槽位是 `wep_laser_rifle_ion`；当前 build 该 bank 已移至 `patch_11`、`patch_0` 变成 `wep_sniper_rifle_simo`。因此 archive 里的 `patch_0` 是**旧 build 的槽位快照**，不是当前游戏可直接无脑覆盖的文件。 [事实（bank 位置）+ 推断（槽位随更新移动）]

### 4.3 HD2 音频 mod / patch 机制

**机制要点**（据 NoroHime/helldivers2-audio-mod-patcher README 与源码、realityzero0/game-mods README、hd2-audio-modder README，以及本机文件核对）：

- HD2 音效是 **Wwise bank**：`[16B 资源头] | BKHD | DIDX | DATA | HIRC`（patcher README 的表述；实际从 patch 文件看，`.patch_N` 是包含资源条目的容器，bank 位于其中、`BKHD` 前有 16 字节资源头 + 其他资源数据；完整 bank 的四段结构为 `BKHD`（bank 头/ID）、`DIDX`（媒体索引：媒体 id、DATA 内偏移、大小）、`DATA`（所有 `.wem` 拼接）、`HIRC`（事件/声音层级，决定哪个事件播哪个媒体））。
- 游戏每次更新会重排 HIRC 里的事件/声音 id，并重新切分 `.patch_N` 槽位；旧音频 mod 的完整 bank 因此失效（装了没反应/错乱）。修复方法：取**当前 build 的同名原版 bank** 打底，把 old mod 的媒体字节替换进去，HIRC/DIDX 用当前 bank 的结构重建（patcher 的 `fix.ts`/`bankbuild.ts`）。
- 安装：mod 包是一个 `.patch_0` 归档，放进 `<Steam>/steamapps/common/Helldivers 2/data/`（或经 HD2 Mod Manager / HDArsenal，设置 load priority 到 base slot `patch_0`）。`realityzero0/game-mods` README 明确写“Set the load priority to the default base slot (`patch_0`)”“Extract the contents of the `data/` folder … `9ba626afa44a3aa3.patch_0`”。
- 基线：NoroHime 的 patcher 内置基线 `public/baseline/bank-27243501.bin`（4,424,354 字节，build **27243501**——与本机 HD2 `appmanifest_553850.acf` 的 buildid 完全一致），其默认导出目标是 `content/audio/wep_railgun.bnk`。**注意：这个默认基线是 `wep_railgun`，不是本 mod 的 `wep_laser_rifle_ion`**；patcher README 说“工具本身不绑定武器：修别的武器的 mod 时，把那个武器的原版 bank 拖进第二个框”。因此修 PW_RGS_Nova 要用当前 build 的 `wep_laser_rifle_ion` bank（当前在 `patch_11`，或用 filediver 按 `--types wwise_bank` 导出）。
- 工具/引用：
  - https://github.com/NoroHime/helldivers2-audio-mod-patcher （中文 README；在线版 https://norohime.github.io/helldivers2-audio-mod-patcher/）
  - https://github.com/RaidingForPants/hd2-audio-modder
  - filediver（`--types wwise_bank --audio-format wwise` 导出 bank；patcher README 中提及）
  - https://github.com/realityzero0/game-mods （HD2 安装说明示例，非本 mod）
- 游戏版本：本机 HD2 buildid **27243501**，data 文件 mtime 2026-12-12；当前 `9ba626afa44a3aa3.patch_0`=2,784,112 B / `wep_sniper_rifle_simo` / 257 WEM；`patch_11`=2,758,496 B / `wep_laser_rifle_ion` / 219 WEM、HIRC 52,657 B、BKHD 52 B。mod pristine 的旧 bank：HIRC 52,957 B（比当前多 300 B）、DATA 区 219 WEM。 [事实]
- 旧 mod bank vs 当前 `patch_11` 对比：219 个 WEM 中 **209 个字节完全相同**；10 个不同 = 188–191（mod 替换的 4 个）+ 168–170、175–177（推断为 10-25→12-12 期间游戏更新了这 6 个音效）；HIRC 不同。 [事实（字节对比）+ 推断（6 个差异成因）]
- 本机 `9ba626afa44a3aa3.patch_0` 与 `patch_11` 的 WEM 188–191 原版（`source/original_hd2/`）：

| WEM | 大小（file） | 时长 | 峰值 | 全段 RMS | 0–1.2 s RMS | 备注 |
|---|---:|---:|---:|---:|---:|---|
| orig 188 | 23,598 B | 1.440 s | 1.000 | 0.2077 | 0.2275 | 与 189 完全相同（md5 73061af3…） |
| orig 189 | 23,598 B | 1.440 s | 1.000 | 0.2077 | 0.2275 | 同上 |
| orig 190 | 22,575 B | 1.437 s | 0.969 | 0.1809 | 0.1980 | 独立 |
| orig 191 | 20,313 B | 1.226 s | 1.000 | 0.2117 | 0.2140 | 独立 |

  - 48 kHz 立体声 Wwise Vorbis；峰值 1.0，明显是热母带/限幅过的短爆发。
  - mod 用一段 10.46 s（pristine）的素材替换了原版 4 个短音效，导致四份媒体都变成同一条长音频（`1s` 等短版是后话）。[事实]

### 4.4 Nexus 17869

- 视频简介与 UP 置顶评论都指向 `https://www.nexusmods.com/helldivers2/mods/17869?tab=description`；archive 名为 `PW_RGS_Nova`。
- 2026-12-25 直接访问 Nexus 页面：`curl` 返回 **HTTP 403 + Cloudflare “Just a moment…” challenge**（保存 `source/nexus_17869.html`）；`r.jina.ai` / Google translate proxy / allorigins / codetabs / corsproxy 等代理均失败或超时；无 API key 的 Nexus API 返回 401。Bing 与 `web_search` 未检索到该 mod 页面或 “PW RGS Nova” 的索引（DuckDuckGo 连接超时）。
- **未验证**项：Nexus 页面标题、作者名、文件列表、版本/更新记录、是否有 README/安装说明、archive.7z 是否直接来自该页面。UP 主 `丨飞蛙` 很可能是作者/上传者，但无法从 Nexus 侧确认。相邻 Nexus ID（17844/17854/17871 等）都是 2026-10 末的 LAS-44 Nova 音效 mod，17869 处于同一批；仅作旁证。
- 因此“作者 = 丨飞蛙”“mod 名称 = PW RGS Nova”属于**合理推断/archive 命名**，不是已核验的 Nexus 元数据。

---

## 5. 证据强度、推断与不确定项

| 结论 | 证据 | 强度 |
|---|---|---|
| 视频 = BV1wJHg6dEBC，2026-10-25 11:30:31，UP 丨飞蛙，Nexus 17869 | Bilibili view API、页面 JSON-LD、置顶评论、playurl | 事实 |
| `pristine` 来自 PW `WingmanExplosion-06`（30.208 s Ogg） | 分段相关 0.99；88 个 PW 候选 Top-1；4–9 s 整段 0.9942 | 事实 |
| `pristine` 的 tail 也是同一条 `WingmanExplosion-06`，不是别的资产/叠加 | 4.0–9.0 s 与源 +0.06295 s 相关 0.994；接缝拟合；其他候选 ≤0.29 | 事实 |
| `pristine` 在 3.90 s 有约 20 ms 交叉淡化并跳掉源约 23 ms | 20 ms 双分量拟合 wA/wB；A、B 偏移分析 | 事实（现象）；原因未验证 |
| 视频三发全部用 `pristine` | 4.7–5.8 s 窗相关 0.93–0.96；shot3 4.7–8.5 s 0.977；3.9–4.1 s 接缝指纹 0.986 vs 原 ogg 0.303；mtime/发布时序 | 事实 |
| 1s/3s1/Ultrashort 是同日后续追加的渐弱短版 | mtime 16:22–16:36；对齐与增益/淡出分析 | 事实 |
| `WingmanExplosion-06_Cue` 是 RAILGUN 蓝图的音效（碳铀轨道炮开火声） | exe 字符串块紧邻 `ExecuteUbergraph_RAILGUN_*`/`KillRailgun`/`TrailHitCooldown*`；cue 只播 `-06`；RAILGUN 蓝图 nativized；作者称“解包原音频/碳铀轨道炮” | 强推断（未在游戏内逐一触发验证） |
| `Railgun` cue / `cannonwingman` / `RAILGUNCHARGE` 与 mod 音频无关 | cue 导入项、时长/波形对比、相关 ~0 | 事实 |
| mod bank = `wep_laser_rifle_ion`，当前在 patch_11；patch_0 已是 `wep_sniper_rifle_simo` | 文件内 bank 路径字符串、WEM 对比、当前 data 文件 | 事实 |
| mod 是旧 build（10-25）的 patch_0 快照，直接覆盖当前 patch_0 不安全，应重建 | bank 迁移、HIRC/WEM 差异、patcher 文档 | 强推断（未实机安装测试） |
| archive.7z 来自 Nexus 17869 | 视频简介/置顶只给 Nexus 链接；archive 内无 README/URL；本地文件来源为 `touhou_resources/.../PW_RGS_Nova/archive.7z` | 未验证 |
| Nexus 17869 标题/作者/文件列表 | Cloudflare 403 / API 401 | 未验证 |
| “碳铀轨道炮”这一具体武器归属（玩家 RG vs Crimson 五连发 vs AI） | 作者/评论称碳铀轨道炮；exe 有 RAILGUN/RAILGUN_PLAYER 与 `WingmanExplosion-06_Cue` 同块 | 推断，未区分具体武器 |
| 视频开火前的充能声仍是 HD2 原版 | mod 只换 WEM 188–191（开火媒体），充能相关 WEM 未改；视频开火前 RMS 有抬升，节奏与 1.6 s 充能吻合 | 推断（未比对充能音源） |
| InstantsButton 的 10 s PW railgun 音效与 pristine 同源 | 仅搜索摘要（页面 403）；时长吻合 | 未验证 / 弱 |

**其他不确定项 / 限制**

- 未登录 B 站，只拿到 480p 视频与 174 kbps AAC 音轨；未取得 1440p 原画（对音频对照无影响）。
- 未在游戏内加载 mod 验证安装；关于“装到当前 build 会冲突/需要 patcher”的结论基于 bank 位置与 HIRC 差异。
- `WingmanExplosion-06` 的 10–30 s 未被使用；30 s 素材是否是游戏内“轨道炮开火 + 长回响”的完整 cue，还是含其他层，取决于 PW 的混音/衰减；未在游戏内录音验证。
- `WingmanExplosion-06_Cue` 在 exe 字符串表中的邻近关系是强旁证，但 exe 字符串表是全局池，不能完全排除该 cue 也被其他蓝图引用；RAILGUN 蓝图的 `.uasset` 本身被 nativize/不在 pak 清单中，无法直接读取其节点连线。
- 评论提到的“深红五连发有专门音轨”未在本报告中定位具体资产；可能对应另一条 WEM/cue。
- Nexus 页面可能后来更新或下架；本报告只基于 2026-12-25 的访问结果和用户提供的 archive.7z。
- 未对 `wep_sniper_rifle_simo` 对应的具体武器做鉴定（只确认它不是本 mod 的 bank）。

---

## 6. 可引用 URL 汇总

**视频与社区**

- B 站视频（短链）：https://b23.tv/gPu0L98 → https://www.bilibili.com/video/BV1wJHg6dEBC/
- Nexus mod 页面（Cloudflare 拦截，未直接核验）：https://www.nexusmods.com/helldivers2/mods/17869
- InstantsButton（第三方 soundboard，页面 403）：https://instantsbutton.com/sound/project-wingman-railgun
- 评论中提到的 PW 轨道炮/磁轨讨论来自 B 站评论区（见 `source/bili_metadata_and_comments.md`）

**HD2 武器与 mod 机制**

- LAS-44 Nova（英文 wiki）：https://helldivers.wiki.gg/wiki/LAS-44_Nova
- LAS-44 Nova（中文 wiki）：https://helldivers.wiki.gg/zh/wiki/LAS-44_%E6%96%B0%E6%98%9F
- Scope of Authority 上线公告（PlayStation Blog）：https://blog.playstation.com/2026/10/13/helldivers-2-scope-of-authority-premium-warbond-launches-oct-20/
- Steam 新闻（LAS-44 Nova 介绍）：https://store.steampowered.com/news/app/553850/view/715666559007198192
- HD2 音频 mod 修复器（NoroHime）：https://github.com/NoroHime/helldivers2-audio-mod-patcher
  - 在线版：https://norohime.github.io/helldivers2-audio-mod-patcher/
- HD2 音频 mod 制作工具（RaidingForPants）：https://github.com/RaidingForPants/hd2-audio-modder
- HD2 安装说明示例（patch_0 slot）：https://github.com/realityzero0/game-mods
- 其他 LAS-44 Nova 音效 mod（同批 ID，仅说明生态）：https://www.nexusmods.com/helldivers2/mods/17854 、 https://www.nexusmods.com/helldivers2/mods/17871 （搜索可见，未逐一核验）

**Project Wingman 解包与设定**

- Project Modman（GitHub）：https://github.com/emberglazee/project-modman
- Project Modman 音频提取文档：https://github.com/emberglazee/project-modman/blob/main/docs/audio.md
- Project Modman（Nexus 875）：https://www.nexusmods.com/projectwingman/mods/875
- Project Sicario（agc93）：https://github.com/agc93/project-sicario
- Project Sicario Merger v11 fork：https://github.com/1Asahinamafuyu1/project-sicario-merger-v11
- Project Englishman（提到 UE Viewer/UAssetGUI 提取音频）：https://www.nexusmods.com/projectwingman/mods/702
- Halo 4 Railgun Sound Replacer（PW 轨道炮 chargeup + firing 音效替换）：https://www.nexusmods.com/projectwingman/mods/859
- PW Wiki – Railgun（cordium 驱动、SP-34R/PW-Mk.I/LCS-R 等）：https://projectwingman.wiki.gg/wiki/Railgun
- PW Wiki – Cordium：https://projectwingman.wiki.gg/wiki/Cordium
- 萌娘百科《僚机计划》RG 条目（中文“轨道炮/碳铀能源”）：https://zh.moegirl.org.cn/zh-cn/%E5%83%9A%E6%9C%BA%E8%AE%A1%E5%88%92
- repak：https://github.com/trumank/repak
- vgmstream：https://github.com/vgmstream/vgmstream

---

## 7. 本地产物与复现

### 7.1 产物清单（`source/`）

| 路径 | 说明 |
|---|---|
| `view_api.json`, `bili_page.html`, `playurl_api.json`, `reply_main_api.json`, `reply_main_api2.json` | B 站元数据/播放流/评论原始响应 |
| `bili_metadata_and_comments.md` | 人工整理的视频元数据、UP 置顶、热门评论全文 |
| `bili_audio_30280.m4s`, `bili_audio_30280.wav` | 视频音轨（AAC 174 kbps 48 kHz 立体声）与 PCM WAV |
| `bili_video_480p.m4s`, `frames/contact_1s.png`, `frames/contact_2s.png` | 480p 视频与抽帧联系表（画面核对） |
| `wem_decoded/{pristine,1s,3s1,Ultrashort}.wav` | 从 mod patch 的 WEM 188 解码出的 PCM（vgmstream） |
| `original_hd2/orig_wem_{188,189,190,191}.{wem,wav}` | 当前 build `patch_11`（`wep_laser_rifle_ion`）原版 WEM 188–191 及解码 |
| `pw_extract/` | 从 PW 抽出的 88 个候选音效（WorldSound/Cannon、Explosion、Beam、LFE、sawnicboom、Siren、Aircraft 等，共 5.9 MB） |
| `pw_extract/Assets/Audio/WorldSound/Explosion/WingmanExplosion-06.ogg` | 目标源音频（30.208 s） |
| `pw_assets/` | 从 PW pak 抽出的 `Railgun.uasset/.uexp`、`RAILGUNCHARGE.*`、`cannonwingman.*`、`AssetRegistry.bin` |
| `pw_audio_assets.txt` | modman `audio list` 的 5,119 条 SoundWave 资产路径 |
| `pw_pak_list.txt` | modman `list` 的 25,661 条 pak 文件路径 |
| `analysis/compare_pw.py`, `pw_xcorr.json` | 第一轮全量候选扫描（`pw_xcorr.json` 的整段 xcorr 不可引用，见 `analysis/README.md`） |
| `analysis/verify_sources.py`, `variants_vs_pw.json` | 四版相对 PW 源的最佳偏移/相关/逐窗结果 + `cannonwingman`/`RAILGUNCHARGE` 对照（权威数据） |
| `analysis/splice_and_shots.py`, `splice_and_shots.json`, `video_vs_variants.py`, `video_vs_variants.json` | 接缝拟合、视频三发与各版本逐窗相关（权威数据） |
| `modman_README.md`, `modman_audio.md`, `modman_release.json` | Project Modman 文档与版本 |
| `hd2_patcher_README.md`, `patcher_*.ts`, `patcher_update_baseline.mjs` | HD2 音频 mod patcher 文档/关键源码 |
| `game_mods_README.md`, `hd2_audio_modder_README.md` | HD2 安装槽位/工具说明 |
| `nexus_17869.html` | Nexus 403 Cloudflare challenge 页面（访问失败证据） |

### 7.2 关键命令

```bash
# 工具（本次下载到 .local/tools/srcres/，不影响其他 agent）
# modman: v0.6.1 (gh-proxy 镜像)；repak: v0.2.3；vgmstream: r2168

# 1) B 站解析
curl -sS -I -L -A "$UA" 'https://b23.tv/gPu0L98'           # → BV1wJHg6dEBC
curl -sS -L --compressed -A "$UA" -e 'https://www.bilibili.com/video/BV1wJHg6dEBC/' \
  'https://api.bilibili.com/x/web-interface/view?bvid=BV1wJHg6dEBC'
curl -sS -L --compressed -A "$UA" -e '...' \
  'https://api.bilibili.com/x/player/playurl?bvid=BV1wJHg6dEBC&cid=43033232703&fnval=4048&fnver=0&fourk=1&qn=127'
# 取 DASH audio id=30280 / video id=32；带 Referer 下载后：
ffmpeg -i source/bili_audio_30280.m4s -c:a pcm_s16le source/bili_audio_30280.wav

# 2) 解码 HD2 WEM（mod 四版）
VG=.local/tools/srcres/vgm/vgmstream-cli
$VG -o source/wem_decoded/pristine.wav .local/pw_rgs_nova/wem/pristine/wem_188.wem
# 1s / 3s1 / Ultrashort 同理；WEM 由 audio-extractor 的 carve 脚本从 patch 中切出

# 3) 从 PW 解包音频与资产
MODMAN=.local/tools/srcres/modman-linux-amd64
$MODMAN audio list > source/pw_audio_assets.txt
$MODMAN audio extract --filter "WorldSound/Explosion" -o source/pw_extract
$MODMAN audio extract --filter "WorldSound/Cannon" -o source/pw_extract
$MODMAN audio extract --filter "WorldSound/Beam" -o source/pw_extract
$MODMAN audio extract --filter "WorldSound/LFE" -o source/pw_extract
$MODMAN audio extract --filter "WorldSound/sawnicboom" -o source/pw_extract
$MODMAN audio extract --filter "WorldSound/Siren" -o source/pw_extract
$MODMAN audio extract --filter "WorldSound/Aircraft" -o source/pw_extract
REPAK=.local/tools/srcres/repak/repak_cli-x86_64-unknown-linux-gnu/repak
$REPAK get <PW pak> ProjectWingman/Content/Assets/Audio/WorldSound/Cannon/Railgun.uasset > ...
$REPAK get <PW pak> ProjectWingman/Content/Assets/Audio/WorldSound/Explosion/WingmanExplosion-06_Cue.uexp > ...
$REPAK get <PW pak> ProjectWingman/AssetRegistry.bin > source/pw_assets/AssetRegistry.bin

# 4) 对照分析
python3 source/analysis/compare_pw.py
python3 source/analysis/splice_and_shots.py
python3 source/analysis/video_vs_variants.py
# 5) 原版 HD2 bank 对照：从 data/9ba626afa44a3aa3.patch_11 切 WEM 188–191 并解码
```

### 7.3 复现注意

- WEM 188–191 的切出由 `audio-extractor` 的 carver 完成（`.local/pw_rgs_nova/wem/<variant>/` 已是切好的 WEM）；本报告不重复其容器解析。
- `source/analysis/compare_pw.py` 的首轮全量扫描中 `xcorr` 列因只取单一全局 lag（且 lag 索引/归一化在长模板下会错过真实对齐），`WingmanExplosion-06` 的整段 xcorr 很低（0.002）；这是实现问题 + 接缝偏移的假象，**不要引用该列**。有效数据是 `verify_sources.py` 生成的 `variants_vs_pw.json`（分段对齐）与 `splice_and_shots.json`、`video_vs_variants.json`。
- 比对时 PW 原始 Ogg 为 48 kHz，WEM 为 44.1 kHz；统一降采样到 44.1 kHz 单声道；视频音轨也是 48 kHz → 44.1 kHz 单声道。
- 所有写入均在 `.local/pw_rgs_nova/source/` 与本文件；没有改动 `sound/`、`gfx/` 或其他 agent 的产物。
