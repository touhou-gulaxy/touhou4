# 特殊领袖名录 UI 排版模板

## 当前结论

模板画布沿用现有事件 UI 的 `1200x720`。首屏以 `6x3` 卡阵展示 18 名领袖，
列表可纵向滚动浏览当前目录中的 59 名特殊领袖。卡阵右侧保留标准列表滚动条，
底部固定显示当前选中项、结果范围和自定义退出/确认按钮。

视觉源：

- `spth_special_leader_archive_layout.xcf`
- `spth_special_leader_archive_layout_preview.png`

XCF 中的 `90_layout_guides` 和 `91_interaction_hotspots` 默认隐藏，开启后可查看
卡片、筛选按钮、退出按钮和确认按钮的建议热区。图像在 `1200x720` 基准分辨率下
设计；已有 UI 的 1440p 缩放规则需要在实现阶段通过 `if_scaled_resolution` 补齐。

## 坐标与层级

| 区域 | 基准坐标 | 说明 |
|---|---:|---|
| 整体安全区 | `x=32 y=20 w=1136 h=688` | 与描边底图留边一致 |
| 标题区 | `x=77 y=24 h=61` | 标题、英文副标题、总数徽标 |
| 筛选条 | `x=77 y=109 h=33` | 全部 / 已获得 / 未获得 / 统治者 |
| 卡阵 | `x=74 y=162` | 6 列、3 行可见 |
| 单卡 | `152x142` | 列距 `180`，行距 `158` |
| 卡片肖像 | `120x96` | 卡内偏移 `x=16 y=10` |
| 姓名 | 卡片内 `y=108` | 居中，14px 等价字号 |
| 称号 | 卡片内 `y=128` | 居中，9px 等价字号 |
| 滚动条 | `x=1141 y=162 h=458` | 复用标准 listbox slider |
| 固定底栏 | `y=638 h=82` | 不随 option list 滚动 |
| 自定义退出 | `x=870 y=655 135x43` | `effectButtonType` |
| 自定义确认 | `x=1019 y=655 144x43` | `effectButtonType` |

## GUI 落地结构

顶层窗口继续使用事件窗口骨架：

```text
spth_special_leader_archive_window
├─ portrait / background              # 沿用 spellcard/decode_data 的 1200x720 底
├─ hidden close / confirm_button      # 位置放到 23333，只保留事件引擎所需节点
├─ EVENT_DIPLO
│  ├─ action_title
│  ├─ option_list                     # 右侧标准滚动条
│  └─ fixed archive footer
└─ custom effect buttons
   ├─ filter_all / filter_got / filter_missing / filter_ruler
   ├─ option_exit
   └─ option_confirm
```

`spth_leader_display_options.txt` 当前枚举 59 个 ID，可直接整理成排序清单。
每个可见行使用一个事件 option 和独立 `custom_gui` 行模板；行内放 6 个
`effectButtonType` 子按钮。这个结构与
`touhou_gateway_config_quantum_catapult` 的“外层 option 承载内层按钮”一致。

事件侧建议：

```text
option = {
    name = BUTTON_TEXT_NULL
    is_dialog_only = yes
    response_text = spth_special_leader_archive.desc
    custom_gui = spth_special_leader_archive_row_01
}
```

每个行模板内的子按钮使用唯一的 button effect：

```text
effectButtonType = {
    name = spth_special_leader_reimu
    quadTextureSprite = GFX_invisible_transparent
    position = { x = 0 y = 0 }
    size = { width = 152 height = 142 }
    effect = spth_special_leader_select_reimu
}
```

如果该版本对 `effectButtonType` 的显式 `size` 支持不稳定，则用一个透明
`GFX_invisible_transparent` 按钮覆盖卡面，肖像和文字由同位置的 `iconType` /
`instantTextBoxType` 渲染。不要依赖 option 自身的 `OPTION_TEXT` 作为领袖名。

## 交互

- 单击卡片：写入 `spth_special_leader_archive_selected`，刷新同一事件，只改变
  选中边框和底栏摘要，不立即关闭窗口。
- 顶部筛选：写入一个筛选 flag，清除旧筛选，然后重新打开目录事件。
- 退出：`effectButtonType` 调用关闭 effect，清理临时筛选/选中 flag。
- 确认：`effectButtonType` 检查是否已有选中项；有选中项时保存 leader ID 并进入
  现有领袖详情/功能链，无选中项时保持窗口并显示 fail tooltip。
- 原 `close` 与 `confirm_button` 继续存在但放在不可见坐标，仅满足事件窗口查找；
  视觉和点击入口全部由自定义 effect buttons 承担。

## 数据注意

- `touhou_special_leader.txt` 中大量条目是同一领袖的阶段、形态或子特质，不能直接
  按 `leader_trait_*` 块数生成卡片。
- 模板以 `spth_leader_display_options.txt` 的 59 项作为当前“可展示特殊领袖”
  名单；若新领袖没有进入该清单，需要同时补 portrait source、卡面 sprite key、
  名称/称号 localisation 和行模板映射。
- “已获得/未获得”以及“初始统治者”需由 country leader 检索判定；模板中的状态灯
  只是视觉占位，不代表固定存档状态。
