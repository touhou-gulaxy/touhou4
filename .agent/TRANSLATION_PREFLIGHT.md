# 中译英开工前预检

日期：2026-11-28 Asia/Shanghai

依据：

- `.agent/HANDOFF.md`
- `.agent/local_handoff.md`
- `.agent/LLM_TRANSLATION_PROMPT.md`
- `.agent/skills/stellaris-localisation/SKILL.md`
- `/home/koishi/IdeaProjects/touhou_resources/utf8/`
- `localisation/simp_chinese/`
- Paratranz 术语 API

## 1. 结论

当前可以进入“术语确认”，尚不能开始正式翻译。需要先确认专有名词、角色姓名顺序、
既有译文冲突和几个新机制名称，然后按 `LLM_TRANSLATION_PROMPT.md` 的规则写入译文。

本轮优先范围：

- 工作树中新增或改写的 148 个含中文条目。
- 完整复核 `touhou.1550` 至 `touhou.1800` 的 26 个事件，共 118 个本地化条目。
- 同一批涉及的 29 个 tenet 名称、44 个修正类短文本、15 个派系名称部件和
  3 个殖民地修正 `FIX_KEY`。

两个当前改动中的空值不得自行补写：

- `tenet_gensokyo_city_desc`
- `tenet_touhou_automation_desc`

## 2. 当前文件与条目统计

2026-11-28 读取时，导出目录包含 34 个文件、31,107 个可识别条目：

| 项目 | 数量 |
|---|---:|
| 导出文件 | 34 |
| 条目总数 | 31,107 |
| 仍含中日韩字符 | 6,188 |
| 空值 | 675 |
| 纯英文/非中文值 | 24,244 |
| UTF-8 BOM 正确 | 34/34 |
| 语言头为 `l_english:` | 34/34 |
| 严格 YAML 行解析异常 | 6 |

高优先级文件：

| 文件 | 条目 | 含中文 | 空值 |
|---|---:|---:|---:|
| `th_l_english.yml` | 4,485 | 2,230 | 137 |
| `new_spth_l_english.yml` | 5,111 | 1,514 | 206 |
| `spth_modifier_l_english.yml` | 1,095 | 504 | 0 |
| `spth_leader_trait_l_english.yml` | 1,149 | 479 | 10 |
| `th_ships_l_english.yml` | 1,322 | 321 | 37 |
| `th_ship_actions_l_english.yml` | 331 | 190 | 2 |
| `spth_concept_l_english.yml` | 288 | 165 | 13 |
| `spth_names_l_english.yml` | 359 | 153 | 68 |

当前工作树优先范围：

| 位置 | 含中文新增/改写键 | 导出现状 |
|---|---:|---|
| `new_spth_l...` | 88 | 88 个均存在，且值仍为中文 |
| `spth_modifier_l...` | 45 | 45 个均存在，且值仍为中文 |
| `spth_names_l...` | 15 | 15 个均存在，且值仍为中文 |
| 合计 | 148 | 148 个均存在，且值原为中文 |

完整意识形态事件族：

- 26 个事件 ID：`touhou.1550` 至 `touhou.1800`，每 10 号一组。
- 共 118 个本地化键，当前导出值全部仍为中文。
- 其中 58 个键属于工作树新增/改写范围，另外 60 个键属于同一事件族。

## 3. 英文基准状态

`localisation/english/` 不是当前中文语义的可靠英文基准。

改译前对 148 个当前中文键交叉检查：

| 本地英文状态 | 键数 |
|---|---:|
| 存在旧英文译文 | 87 |
| 仍为中文 | 9 |
| 键不存在 | 52 |

例如 `touhou.1550` 至 `touhou.1720` 的本地英文保留了旧版事件译文，但当前简中事件、
选项和数值已重写。旧英文只能用于确认既有专名和语气先例，不能直接视为当前中文的
已审核译文。

Paratranz 导出中，这些键在本轮写译前仍为中文，与当时工作树改动一致。

## 4. 键集合与格式风险

全局比对当前简中与 34 个导出文件：

- 简中共有 30,824 个唯一键。
- 导出共有 30,816 个唯一键。
- 导出独有的键 71 个。
- 简中独有的键 79 个。

两个简中文件当前没有对应 Paratranz 导出：

- `batw_l_simp_chinese.yml`：15 个条目。
- `uis_names_l_simp_chinese.yml`：66 个条目。

导出独有的 71 个键主要集中于 `spth_trait_l_english.yml`、`th_l_english.yml` 和
`spth_ap_l_english.yml`。在确认当前简中仍拥有这些键之前，不应把它们纳入正式翻译
批次。

6 条严格解析异常都使用了双反斜杠转义引号 `\\"`：

- `new_spth_l_english.yml:1118`：`03_gsk_HOSTILE_GREETING`
- `new_spth_l_english.yml:1233`：`spth_precursor.117.desc`
- `new_spth_l_english.yml:1235`：`spth_precursor.118.desc`
- `new_spth_l_english.yml:1237`：`spth_precursor.119.desc`
- `new_spth_l_english.yml:2426`：`spth_th143_hammer_desc_details`
- `th_l_english.yml:32`：`civic_gensokyo_desc`

正式翻译前应将 `\\"` 修正为本地化文件使用的单反斜杠转义 `\"`，或将引号改成不会
和 YAML 转义冲突的写法。该问题不应混入批量翻译提交，建议单独修复并复验。

## 5. Paratranz 术语核对

2026-11-28 在线 API 返回 146 条术语，分页总数与 `rowCount` 均为 146。

当时 148 个工作树条目命中 17 个有效术语：

`妖怪`、`幻想星`、`博丽`、`幻想乡`、`灵力`、`神社`、`结界`、
`妖怪之山`、`河童`、`贤者`、`魔法使`、`外界`、`小型`、`星球飞升`、
`月都`、`科学世纪`、`山童`。

另有一个单字词 `黄` 因命中“黄金时代”等普通词语产生假阳性，不应按颜色术语处理。

### 5.1 用户已确认术语

完整规则见 `.agent/TRANSLATION_GLOSSARY.md`。

| 中文 | 固定英文 | 使用规则 |
|---|---|---|
| 妖怪 | `Youkai` | 作为种族名或种族修饰词时首字母大写 |
| 人名 | given name + family name | 例：`Yukari Yakumo`；术语表优先，未知项查 Wiki |
| 地名 | 以术语表和 Wiki 页面标题为准 | 例：`Hakurei Shrine`、`Moriya Shrine` |
| 幻想城 | `Fantasy Ecumenopolis` | 固定 |
| 博丽大结界 | `Great Hakurei Barrier` | 固定 |
| 月都、月之都 | `Lunar Capital` | 固定 |
| 贤者 | `Sage` | 固定 |
| 灵力 | `spiritual power` | 正文小写；资源名、标题或重点机制用 `Spiritual Power` |

以下旧英文已确定属于待分批清理项，不得用于新译文：

- `Yakumo Yukari`
- `Gensokyo Ecumenopolis`
- `Hakurei Great Barrier`
- `Great Hakurei Border`
- `Moon Capital`
- `Yuedu`
- 普通正文中的 `spirit power`
- 族名 `youkai` / `Yokai`

按“术语表优先、Wiki 补充”规则，下列现有冲突也已有明确标准：

- `Fantasy Ring World`
- `Gap`
- `Hakugyokurou`
- `Swallowstone Naturalis Historia`
- `Rendaino`
- `Bamboo Forest of the Lost`
- `Genbu Ravine`
- `Koishi Komeiji`
- `Torifune Ruins`

## 6. 待确认术语

以下均为术语表未按完整词条收录、但会影响 UI 或剧情一致性的新词。候选只是开工前
建议，不代表已定稿。人物姓名顺序、地名来源和通用游戏机制规则已经确认；下列
tenet 与机制词按已确认规则给出默认候选，只有语义仍有明显分歧的词需要逐项选择。

### 6.1 Tenet 名称

| 中文 | 键名 | 建议英文 | 备选 | 影响范围 |
|---|---|---|---|---|
| 幻想之梦 | `tenet_gensokyo` | Dream of Fantasy | 无 | 用户确认 |
| 红魔城传说 | `tenet_scarlet` | Legend of the Scarlet Devil Mansion | 无 | 常规游戏命名 |
| 科学世纪 | `tenet_gensokyo_planet_1` | Age of Science | 无 | 术语表确认 |
| 梦幻主义 | `tenet_gensokyo_planet_2` | Fantasism | 无 | 用户确认 |
| 灵力工业 | `tenet_gensokyo_city` | Spiritual Power Industry | 无 | 按灵力大小写规则 |
| 妖怪之山 | `tenet_youkai_mountain` | Youkai Mountain | 无 | 术语表确认 |
| 月之净土 | `tenet_lunar_capital` | Lunar Pure Land | 无 | 常规游戏命名 |
| 月都科技 | `tenet_lunar_capital_tech` | Lunar Capital Technology | 无 | 用户确认的月都名 |
| 妖精享乐主义 | `tenet_baka` | Fairy Hedonism | 无 | 常规游戏命名 |
| 战斗魔法使 | `tenet_patchouil` | Combat Magician | 无 | 常规游戏命名 |
| 大图书馆 | `tenet_touhou_library` | Great Library | 无 | 项目既有专名 |
| 人里常世 | `tenet_human_village` | Everlasting Human Village | 无 | 用户确认 |
| 信仰奇迹 | `tenet_sanae` | Miracle of Faith | 无 | 常规游戏命名 |
| 城管执法中 | `tenet_reimu` | Shrine Maiden on Patrol | 无 | 用户确认 |
| 幽明结界 | `tenet_yuyuko` | Netherworld Barrier | 无 | 常规游戏命名 |
| 夜之女王 | `tenet_remilla` | Queen of the Night | 无 | 常规游戏命名 |
| 心灵终结 | `tenet_satori` | Mental Omega | 无 | 用户确认 |
| 乾坤之神 | `tenet_touhou_suwa` | God of Heaven and Earth | 无 | 常规游戏命名 |
| 百鬼夜行 | `tenet_touhou_oni` | Night Parade of One Hundred Demons | 无 | 通用东方译名 |
| 魔女之家 | `tenet_touhou_witch` | Witch's House | 无 | 常规游戏命名 |
| 天狗要塞 | `tenet_tangu` | Tengu Fortress | 无 | 常规游戏命名 |
| 河童秩序 | `tenet_kappa` | Kappa Order | 无 | 常规游戏命名 |
| 无国界组织 | `tenet_borderless` | Borderless Organization | 无 | 常规游戏命名 |
| 妖怪们的归家 | `tenet_youkai` | Youkai Homecoming | 无 | 常规游戏命名 |
| 巫女祭坛 | `tenet_miko` | Shrine Maiden Altar | 无 | 常规游戏命名 |
| 山童投行 | `tenet_touhou_trader` | Yamawaro Investment Bank | 无 | 术语表种族名 + 游戏化表达 |
| 地底世界 | `tenet_touhou_underground` | Underground World | 无 | 常规游戏命名 |
| 灼热地狱 | `tenet_touhou_ancient_hell` | Blazing Hell | 无 | 常规游戏命名 |
| 自动化先锋 | `tenet_touhou_automation` | Automation Vanguard | 无 | 常规游戏命名 |

### 6.2 事件与机制词

| 中文 | 出现位置 | 建议英文 | 备选 | 影响范围 |
|---|---|---|---|---|
| 幻想网络 | `touhou.1730`、`touhou.1770` | Fantasy Network | Gensokyo Network | 事件标题、机制修正 |
| 灵脉 | `touhou.1740`、`touhou.1780` | Leyline | Spirit Vein | 计算与医疗事件 |
| 认知节点 | `touhou.1740`、`touhou.1800` | Cognitive Node | Cognition Node | 格式塔事件 |
| 子个体 | `touhou.1740`、`touhou.1780` | Subunit | Drone、Sub-individual | 需与 Stellaris 格式塔术语统一 |
| 教义 | 意识形态事件与修正 | Doctrine | Tenet | “tenet”与“doctrine”可能按键语境区分 |
| 异变 | 多组事件 | Incident | Anomaly | 东方专有机制词，不能与 Stellaris Anomaly 混淆 |
| 异变退治者 | `touhou.1590` 等 | Incident Solver | Incident Resolver | 既有英文使用 `Incident Solver` |
| 弹幕 | 多组事件与名词列表 | danmaku | Danmaku（句首） | 全库大小写需确认 |
| 符卡 | 多组事件与修正 | spell card | Spell Card（标题） | 全库大小写需确认 |
| 寺子屋 | `touhou.1560`、修正名 | Terakoya | Terakoya School | 事件与修正标题 |
| 赛钱箱 | `touhou.1550`、`touhou.1620` | offering box | donation box | 现有英文两者都有 |
| 奉纳 | `touhou.1550`、修正名 | offering | donation | 与 `赛钱箱` 联动 |
| 龙神像 | `touhou.1570`、修正名 | Dragon God Statue | Statue of the Dragon God | 人里事件 |
| 妖怪狸 | `touhou.1630`、`touhou.1660` | bake-danuki | tanuki youkai | 贸易与市场事件 |
| 妖怪兔 | `touhou.1670` | rabbit youkai | youkai rabbit | 刺杀事件 |
| 全息网 | `touhou.1640`、修正名 | Holo-Net | Holo-Network | Stellaris 4.6 社会舆论语境 |
| 思想工作 | `touhou_ideology_increased_investment*` | ideological work | ideological outreach | 修正名与描述 |
| 舆论场 | `touhou.1640.name` | public discourse | public sphere | 事件标题 |
| 大天狗 | `touhou.1600.desc` | Great Tengu | 无 | 既有英文先例 |
| 白狼天狗 | `touhou.1600.desc` | White Wolf Tengu | 无 | 既有英文先例 |
| 博丽神社 | `touhou.1550`、`touhou.1620` | Hakurei Shrine | 无 | 既有英文先例 |
| 守矢神社 | `touhou.1550` | Moriya Shrine | 无 | 既有英文先例 |
| 香霖堂 | `touhou.1630`、`touhou.1660` | Kourindou | 无 | 既有英文先例 |
| 人里 | 多组事件 | Human Village | 无 | 既有英文先例 |

### 6.3 派系名称部件

| 中文 | 键名 | 建议英文 | 影响范围 |
|---|---|---|---|
| 幻想探索 | `NAME_touhou_faction_non_genso_generic_prefix_1` | Fantasy Seekers | 派系随机名 |
| 梦幻追寻 | `..._prefix_2` | Seekers of Dreams | 派系随机名 |
| 神道传播 | `..._prefix_3` | Shinto Mission | 派系随机名 |
| 守矢信仰 | `..._prefix_4` | Moriya Faith | 派系随机名 |
| 博丽神道 | `..._prefix_5` | Hakurei Shinto | 派系随机名 |
| 八百万神 | `..._prefix_6` | Eight Million Gods | 派系随机名 |
| 净土崇拜 | `..._prefix_7` | Pure Land Worship | 派系随机名 |
| 境界追随 | `..._prefix_8` | Boundary Seekers | 派系随机名 |
| 协会 | `..._postfix_1` | Association | 派系随机名 |
| 议会 | `..._postfix_2` | Council | 派系随机名 |
| 组织 | `..._postfix_3` | Organization | 派系随机名 |
| 运动 | `..._postfix_4` | Movement | 派系随机名 |
| 团体 | `..._postfix_5` | Society | 派系随机名 |
| 秩序 | `..._postfix_6` | Order | 派系随机名 |
| 联合 | `..._postfix_7` | Coalition | 派系随机名 |

## 7. 建议翻译批次

### 批次 0：术语冻结

- 先确认第 5、6 节冲突和建议。
- 只更新术语决定或 Paratranz 术语表，不改写正文。
- 单独修复 6 条 `\\"` 格式异常。

### 批次 1：界面短文本与名称

- 29 个 tenet 名称及其非空描述。
- 44 个意识形态及配套修正短文本。
- 15 个派系名称部件。
- 3 个殖民地修正 `FIX_KEY`。
- 优先保持 UI 简洁，逐键复核 `$NAME$`、`$VALUE$`、`§` 和 `[...]`。

### 批次 2：意识形态事件正文

- `touhou.1550` 至 `touhou.1800`，26 组、118 个键。
- 每组按 `.name`、`.desc`、`.a/.b/.c`、`.tt` 整体处理。
- 旧英文只能作为重新翻译时的参考。
- 核对口语、梗和选项承诺，不能保留旧版事件已经不存在的情节或数值。

### 批次 3：高优先级大型文件

按文件及键族处理：

1. `th_l_english.yml`
2. `new_spth_l_english.yml`
3. `spth_modifier_l_english.yml`
4. `spth_leader_trait_l_english.yml`
5. `th_ships_l_english.yml`
6. `th_ship_actions_l_english.yml`
7. `spth_concept_l_english.yml`
8. `spth_names_l_english.yml`

### 批次 4：其余导出文件

- 仅处理当前简中仍存在的键。
- 排除未确认归属的 71 个导出独有键。
- `batw_l` 和 `uis_names_l` 需要先进入 Paratranz 导出，不能直接从其他语言的
  英文回退文本反推译文。

## 8. 每批验收

- 键集合、键顺序、条目数不变。
- UTF-8 BOM 和语言头不变。
- `$...$`、`£...£`、`§...§!`、`[...]`、`<...>`、`\n` 的种类和数量一致。
- 机制可叠加层数使用 `stack(s) of`，物理、空间或叙事层次才使用 `layer(s)`。
- 已翻译条目不再含中日韩字符。
- 空值不被补写。
- 旧英文与新中文发生语义变化时，旧英文不直接保留。
- 每批运行格式校验；正式写回英文基准后再运行
  `utils/loc/sync_english_localisation.sh --dry-run`。

第一批术语已确认并写入本地术语表。

## 9. 第一批执行记录

2026-11-28 已写入英文本地化：

- 29 个 tenet 名称及非空描述。
- `touhou.1550` 至 `touhou.1800` 的 26 个意识形态事件。
- 意识形态事件修正文本及配套修正短文本。
- 15 个非幻想乡派系名称部件。

覆盖同一事件族、tenet、修正和派系名称后，共校验 263 个唯一目标键：

- 缺失英文键：0。
- 已翻译目标仍含中文：0。
- `$...$`、`[...]`、`§`、`£...£`、`<...>`、`\n`、数字数量不一致：0。
- 英文文件 UTF-8 BOM：3/3 正确。
- 英文语言头：3/3 正确。
- 重复键：0。

`utils/loc/sync_english_localisation.sh --dry-run` 正常完成；尚未执行正式同步，
因此其他语言文件没有被改写。

`touhou.1670.desc` 中三名护卫的现实人物拼贴梗已由用户确认，采用
`Vyacheslav Barannikov`、`Anton Yudintsev` 和 `Nikita Buyanov`。

## 10. 第二、第三批执行记录

2026-11-28 继续完成 14 个小型本地化文件，共 276 个原有中文条目：

- `izakaya_l_english.yml`
- `spth_edict_l_english.yml`
- `spth_gal_l_english.yml`
- `spth_line_l_english.yml`
- `touhou_initializers_names_l_english.yml`
- `spth_subject_specialist_l_english.yml`
- `spth_trait_l_english.yml`
- `th_council_l_english.yml`
- `spth_job_l_english.yml`
- `th_timeline_l_english.yml`
- `spth_tech_l_english.yml`
- `spth_astral_rifts_l_english.yml`
- `spth_building_l_english.yml`
- `touhou_crisis_extra_l_english.yml`

上述文件当前均无中文值残留。另同步修正：

- `NAME_lku` → `Iku Nagae`
- `NAME_satsuki_rin` → `Rin Satsuki`
- `spth_name_lists_thchs_full_names_8` → `Rin Satsuki`

第二批和第三批的逐键检查结果：

- 原有中文目标：276 个，全部有英文。
- 缺失键：0。
- 目标中文残留：0。
- 占位符、scope、图标、格式标签、换行和数字数量不一致：0。
- 14 个文件的 UTF-8 BOM 与语言头：全部正确。

当前仍含中文的英文文件及条目数：

| 文件 | 剩余中文 |
|---|---:|
| `th_l_english.yml` | 2,200 |
| `new_spth_l_english.yml` | 1,223 |
| `spth_modifier_l_english.yml` | 416 |
| `spth_leader_trait_l_english.yml` | 407 |
| `th_ships_l_english.yml` | 311 |
| `th_ship_actions_l_english.yml` | 180 |
| `spth_concept_l_english.yml` | 165 |
| `spth_ap_l_english.yml` | 122 |
| `th_arc_l_english.yml` | 80 |
| `uis_names_l_english.yml` | 66 |
| `spth_names_l_english.yml` | 63 |
| `spth_name_lists_l_english.yml` | 57 |

下一步优先处理 `spth_name_lists`、`spth_names` 和 `uis_names`，先核实尚未进入术语表的人名及
其他作品专名，再翻译名称数据库。

## 11. 舰船、修正与领袖批次执行记录

2026-11-28 按当前工作树完成四个核心英文文件：

| 文件 | 翻译目标 | 补入缺失键 | 剩余中文 | 最终条目 |
|---|---:|---:|---:|---:|
| `spth_modifier_l_english.yml` | 417 | 3 | 0 | 1,096 |
| `spth_leader_trait_l_english.yml` | 479 | 75 | 0 | 1,150 |
| `th_ship_actions_l_english.yml` | 190 | 18 | 0 | 331 |
| `th_ships_l_english.yml` | 319 | 30 | 0 | 1,322 |

合计完成 1,405 个翻译目标并补入 126 个缺失键。缺失键中有 35 个为源文件中的
合法空值或纯 `$变量$`，均按原值保留。`spth_leader_trait` 继续保留已有的英文独有
键 `leader_trait_lilywhite_skill`。

验证结果：

- 四个文件均包含当前简中源文件的全部唯一键。
- 四个文件玩家可见值中的中日韩字符：0。
- `$...$`、`£...£`、`§...§`、scope、尖括号结构、`\n` 和数字不匹配：0。
- UTF-8 BOM 与 `l_english:` 语言头：4/4 正确。
- 重复键与未转义内部双引号：0；异常 `\\"`：0。
- `git diff --check`：通过。
- `utils/loc/sync_english_localisation.sh --dry-run`：正常完成，未写回其他语言。

本批次未启动游戏，因此舰船组件、舰船动作、修正与领袖特质的实际 UI 展示仍属
运行未验证。

## 12. 飞升、概念、考古与 new_spth 批次执行记录

2026-11-28 继续完成四个英文文件：

| 文件 | 翻译目标 | 补入缺失键 | 剩余中文 | 最终条目 |
|---|---:|---:|---:|---:|
| `spth_ap_l_english.yml` | 122 | 0 | 0 | 448 |
| `spth_concept_l_english.yml` | 165 | 0 | 0 | 288 |
| `th_arc_l_english.yml` | 107 | 32 | 0 | 320 |
| `new_spth_l_english.yml` | 1,314 | 137 | 0 | 5,105 |

合计完成 1,708 个翻译目标并补入 169 个缺失键。缺失键中有 51 个为源文件中的
合法空值或纯 `$变量$`，均按原值保留。`spth_ap` 保留 2 个既有英文独有键，
`new_spth` 保留 9 个既有英文独有键。

验证结果：

- 四个文件均包含当前简中源文件的全部唯一键。
- 四个文件玩家可见值中的中文、日文字符：0。
- `$...$`、`£...£`、`§...§`、scope、`\n` 与数字不匹配：0。
- 数字按中文“万”单位展开后逐一比较，数值一致。
- UTF-8 BOM 与 `l_english:` 语言头：4/4 正确。
- 重复键、未转义内部双引号、异常 `\\"`：0。
- `git diff --check`：通过。
- `utils/loc/sync_english_localisation.sh --dry-run`：正常完成，未写回其他语言。

源文件 `lunar_capital_psi.503.desc` 的起始 scope 缺少左方括号
`[Root.GetName]`；英文目标已补成有效的 `[Root.GetName]§!`。这是本批次唯一
有意偏离源格式不变量之处。

本批次未启动游戏，飞升天赋、概念提示、考古事件和 `new_spth` 事件的实际 UI
展示仍属运行未验证。

`new_spth` 的长文本英文初稿使用受控机器翻译生成；发送前对动态表达式与格式
标签做了占位保护，写入前再统一校正术语、标点、scope 顺序与占位符数量。

## 13. 术语纠正记录

2026-11-28 根据用户反馈统一以下规则：

- 源文“梦想”“梦幻”的普通文本改用 `Fantasy`，包括 `Fantasy Seal`、
  `Fantasy Express`、`Fantasy Realm`、`Fantasy Maiden`、`Fantasy Illusion`
  和夜雀食堂的 `Fantasy` 料理档位。
- 表达实际睡眠或梦境的 `Dream` 保留，例如 `Dream Level`、`dream world`
  相关叙事中的梦境语境，以及正式专名 `Mugenkan`。
- “月枪”系列统一为 `LunarSpear-<型号>`；同时把
  `Lunar Gun-03A`、`Lunar Gun-03AG`、`Lunar Gun-03F`
  改为 `LunarSpear-03A`、`LunarSpear-03AG`、`LunarSpear-03F`，
  `Lunar Gun Type I/II` 改为 `LunarSpear Type I/II`。

当前工作树没有 `LunarGun-03E` 或 `Lunar Gun-03E` 键；已对现存的全部
`Lunar Gun` 写法执行同一规则。术语表已补充 Fantasy/Dream 区分和型号命名规则。

## 14. 剩余英文本地化完成记录

2026-11-28 完成英文基准中最后五个含中文的文件：

| 文件 | 翻译目标 | 补入缺失键 | 最终条目 |
|---|---:|---:|---:|
| `batw_l_english.yml` | 10 | 10 | 15 |
| `spth_name_lists_l_english.yml` | 57 | 0 | 2,035 |
| `spth_names_l_english.yml` | 136 | 74 | 360 |
| `th_l_english.yml` | 2,223 | 39 | 4,485 |
| `uis_names_l_english.yml` | 66 | 0 | 70 |

合计完成 2,492 个翻译目标并补入 123 个缺失键。复杂行先用受控机器翻译生成
初稿，再对 73 个带变量、图标、scope 或换行的条目进行结构分段翻译；人物名和
名称库使用项目内精确翻译记忆和已确认的东方英文名覆盖。

全库验证结果：

- `localisation/english/` 共 37 个文件，中文及日文假名残留：0。
- 35 个有简中对应的英文文件均包含全部源键。
- 重复键、未闭合引号、异常 `\\"`、孤立 `$`/`£`/scope 占位符：0。
- UTF-8 BOM 与 `l_english:` 语言头：全部正确。
- `git diff --check`：通过。
- `utils/loc/sync_english_localisation.sh --dry-run`：通过，未写回其他语言。

两个英文独有文件 `spth_arkship_weapon_common_l_english.yml` 和
`spth_arkship_weapon_spinal_l_english.yml` 已覆盖简中
`touhou_arkship_l_simp_chinese.yml` 的全部 141 个键，因此不会重复创建同名
英文文件。游戏内 UI 尚未进行最终实测。
