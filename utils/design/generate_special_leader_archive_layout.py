#!/usr/bin/env python3
"""Build the editable source layers for the special-leader archive mockup.

The generated layers are assembled into an XCF by
``assemble_special_leader_archive_layout.py`` under GIMP 3.
"""

from __future__ import annotations

import json
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


ROOT = Path(__file__).resolve().parents[2]
OUT = Path("/tmp/spth_special_leader_archive_layers")
WIDTH = 1200
HEIGHT = 720
S = 2
FONT_PATH = ROOT / "gfx/fonts/spth_ui_fonts.ttf"
BASE_PATH = ROOT / "gfx/interface/spth_ui/touhou_spellcard_outliner_tile.dds"
PREVIEW_PATH = ROOT / "gfx/interface/spth_ui/spth_special_leader_archive_layout_preview.png"


LEADERS = [
    ("reimu", "博丽灵梦", "乐园的巫女", "THMG2Style/THSPMG2_36.dds", "ruler", True),
    ("marisa", "雾雨魔理沙", "普通的魔法使", "THMG2Style/THSPMG2_24.dds", "got", True),
    ("remilia", "蕾米莉亚", "永远鲜红的幼月", "THMG2Style/THSPMG2_38.dds", "got", True),
    ("sakuya", "十六夜咲夜", "完美而潇洒的从者", "THMG2Style/THSPMG2_42.dds", "got", True),
    ("flandre", "芙兰朵露", "恶魔之妹", "THMG2Style/THSPMG2_8.dds", "missing", True),
    ("patchouli", "帕秋莉", "不动的大图书馆", "THMG2Style/THSPMG2_34.dds", "got", True),
    ("yukari", "八云紫", "境界的妖怪", "THMG2Style/THSPMG2_53.dds", "missing", True),
    ("yuyuko", "西行寺幽幽子", "幽冥楼阁的亡灵少女", "THMG2Style/THSPMG2_56.dds", "got", True),
    ("youmu", "魂魄妖梦", "半人半灵", "THMG2Style/THSPMG2_52.dds", "got", True),
    ("sanae", "东风谷早苗", "现人神", "THMG2Style/THSPMG2_43.dds", "got", True),
    ("satori", "古明地觉", "地狱的读心术师", "THMG2Style/THSPMG2_44.dds", "got", True),
    ("koishi", "古明地恋", "紧闭的恋之瞳", "THMG2Style/THSPMG2_18.dds", "got", True),
    ("suwako", "洩矢诹访子", "土著神的顶点", "THMG2Style/THSPMG2_46.dds", "got", True),
    ("kanako", "八坂神奈子", "山坂与湖水的化身", "THMG2Style/THSPMG2_14.dds", "got", True),
    ("tenshi", "比那名居天子", "有顶天的大小姐", "THMG2Style/THSPMG2_47.dds", "got", True),
    ("utsuho", "灵乌路空", "地狱鸦与八咫乌", "THMG2Style/THSPMG2_50.dds", "missing", True),
    ("cirno", "琪露诺", "冰之妖精", "THMG2Style/THSPMG2_5.dds", "got", True),
    ("mokou", "藤原妹红", "蓬莱人的形貌", "THMG2Style/THSPMG2_28.dds", "got", True),
]


CARD_W = 152
CARD_H = 142
CARD_X0 = 74
CARD_Y0 = 162
CARD_DX = 180
CARD_DY = 158

LAYERS: list[dict[str, object]] = []


def rgba(hex_color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    value = hex_color.lstrip("#")
    return (
        int(value[0:2], 16),
        int(value[2:4], 16),
        int(value[4:6], 16),
        alpha,
    )


def canvas(scale: int = S) -> Image.Image:
    return Image.new("RGBA", (WIDTH * scale, HEIGHT * scale), (0, 0, 0, 0))


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_PATH), size * S)


def save_layer(name: str, image: Image.Image, *, visible: bool = True) -> None:
    path = OUT / f"{name}.png"
    image.save(path, "PNG")
    LAYERS.append(
        {
            "name": name,
            "file": str(path),
            "width": image.width,
            "height": image.height,
            "visible": visible,
        }
    )


def save_scaled_layer(name: str, image: Image.Image, *, visible: bool = True) -> None:
    image = image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    save_layer(name, image, visible=visible)


def cut_corner_box(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    cut: int,
    fill: tuple[int, int, int, int] | None,
    outline: tuple[int, int, int, int] | None,
    width: int = 1,
) -> None:
    x0, y0, x1, y1 = box
    points = [
        (x0 + cut, y0),
        (x1 - cut, y0),
        (x1, y0 + cut),
        (x1, y1 - cut),
        (x1 - cut, y1),
        (x0 + cut, y1),
        (x0, y1 - cut),
        (x0, y0 + cut),
    ]
    draw.polygon(points, fill=fill)
    if outline is not None:
        draw.line(points + [points[0]], fill=outline, width=width, joint="curve")


def draw_tracked_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    text: str,
    text_font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int, int],
    tracking: int = 0,
) -> None:
    x, y = xy
    for char in text:
        draw.text((x, y), char, font=text_font, fill=fill, anchor="lt")
        x += draw.textlength(char, font=text_font) + tracking


def draw_background() -> None:
    base = Image.open(BASE_PATH).convert("RGBA")
    save_layer("00_background_base", base)

    atmosphere = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    atmosphere_px = atmosphere.load()
    for y in range(HEIGHT):
        for x in range(WIDTH):
            top_glow = max(
                0.0,
                1.0 - math.hypot((x - 520) / 640, (y - 60) / 310),
            )
            side_glow = max(
                0.0,
                1.0 - math.hypot((x - 1110) / 390, (y - 425) / 470),
            )
            vignette = max(
                0.0,
                min(1.0, math.hypot((x - WIDTH / 2) / 760, (y - HEIGHT / 2) / 520)),
            )
            r = int(15 + top_glow * 8 + side_glow * 36 - vignette * 7)
            g = int(31 + top_glow * 30 + side_glow * 5 - vignette * 10)
            b = int(41 + top_glow * 36 + side_glow * 24 - vignette * 12)
            a = int(min(235, 165 + top_glow * 35 + side_glow * 24))
            atmosphere_px[x, y] = (max(0, r), max(0, g), max(0, b), a)
    save_layer("01_background_atmosphere", atmosphere)

    decor = canvas()
    d = ImageDraw.Draw(decor)
    for x in range(40, WIDTH, 40):
        d.line((x * S, 0, x * S, HEIGHT * S), fill=rgba("#7AB3C1", 10), width=1)
    for y in range(40, HEIGHT, 40):
        d.line((0, y * S, WIDTH * S, y * S), fill=rgba("#7AB3C1", 8), width=1)

    rng = random.Random(1917)
    for _ in range(95):
        x = rng.randrange(30, WIDTH - 30) * S
        y = rng.randrange(32, HEIGHT - 30) * S
        radius = rng.choice((1, 1, 1, 2)) * S
        alpha = rng.randrange(26, 105)
        color = rgba("#BDEBF2", alpha)
        d.ellipse((x - radius, y - radius, x + radius, y + radius), fill=color)
    for x, y, r in ((1008, 112, 2), (1064, 210, 1), (932, 508, 1), (196, 612, 1)):
        d.line(
            ((x - r * 4) * S, y * S, (x + r * 4) * S, y * S),
            fill=rgba("#91D4DF", 50),
            width=1,
        )
        d.line(
            (x * S, (y - r * 4) * S, x * S, (y + r * 4) * S),
            fill=rgba("#91D4DF", 50),
            width=1,
        )
    save_scaled_layer("02_background_ornament", decor)


def draw_header_and_filters() -> None:
    chrome = canvas()
    d = ImageDraw.Draw(chrome)

    # Corner fold, emblem and main top rule.
    d.polygon(
        [
            (0, 0),
            (180 * S, 0),
            (138 * S, 34 * S),
            (0, 34 * S),
        ],
        fill=rgba("#79DDEB", 35),
    )
    d.line((77 * S, 95 * S, 1124 * S, 95 * S), fill=rgba("#7EC4D0", 110), width=1 * S)
    d.line((77 * S, 96 * S, 354 * S, 96 * S), fill=rgba("#8FEAEF", 220), width=2 * S)
    d.rectangle((77 * S, 95 * S, 91 * S, 99 * S), fill=rgba("#EF97C3", 230))

    # Archive badge at far right.
    cut_corner_box(
        d,
        (1000 * S, 28 * S, 1164 * S, 78 * S),
        8 * S,
        rgba("#0A1720", 165),
        rgba("#6DABB8", 125),
        1 * S,
    )
    d.line((1027 * S, 39 * S, 1027 * S, 67 * S), fill=rgba("#7ED7E2", 130), width=1 * S)

    # Active and inactive filter pills.
    tabs = [
        (77, 132, "active"),
        (217, 96, "idle"),
        (321, 96, "idle"),
        (425, 118, "idle"),
    ]
    for x, width, state in tabs:
        if state == "active":
            cut_corner_box(
                d,
                (x * S, 109 * S, (x + width) * S, 142 * S),
                7 * S,
                rgba("#194B58", 220),
                rgba("#8DEAF0", 210),
                1 * S,
            )
            d.rectangle(
                ((x + 8) * S, 139 * S, (x + width - 8) * S, 141 * S),
                fill=rgba("#E879B0", 230),
            )
        else:
            cut_corner_box(
                d,
                (x * S, 109 * S, (x + width) * S, 142 * S),
                7 * S,
                rgba("#0B1922", 150),
                rgba("#5B8792", 90),
                1 * S,
            )

    # Scrollbar rail and thumb.
    d.rounded_rectangle(
        (1141 * S, 162 * S, 1144 * S, 620 * S),
        radius=2 * S,
        fill=rgba("#071018", 170),
        outline=rgba("#6B9AA5", 100),
        width=1 * S,
    )
    d.rounded_rectangle(
        (1138 * S, 169 * S, 1147 * S, 314 * S),
        radius=4 * S,
        fill=rgba("#65BECB", 160),
    )
    save_scaled_layer("03_header_filter_chrome", chrome)


def draw_card_frames() -> None:
    base = canvas()
    foreground = canvas()
    selection = canvas()
    db = ImageDraw.Draw(base)
    df = ImageDraw.Draw(foreground)
    ds = ImageDraw.Draw(selection)

    for index, (leader_id, _, _, _, status, _) in enumerate(LEADERS):
        col = index % 6
        row = index // 6
        x = CARD_X0 + col * CARD_DX
        y = CARD_Y0 + row * CARD_DY
        box = (x * S, y * S, (x + CARD_W) * S, (y + CARD_H) * S)

        if leader_id == "reimu":
            glow = Image.new("RGBA", (WIDTH * S, HEIGHT * S), (0, 0, 0, 0))
            gd = ImageDraw.Draw(glow)
            cut_corner_box(
                gd,
                (
                    (x - 5) * S,
                    (y - 5) * S,
                    (x + CARD_W + 5) * S,
                    (y + CARD_H + 5) * S,
                ),
                13 * S,
                rgba("#61E3EE", 55),
                rgba("#B8FAFF", 220),
                3 * S,
            )
            glow = glow.filter(ImageFilter.GaussianBlur(4 * S))
            ds.bitmap((0, 0), glow)
            cut_corner_box(
                ds,
                box,
                11 * S,
                None,
                rgba("#B8FAFF", 245),
                2 * S,
            )
            ds.rectangle(
                ((x + 15) * S, (y + CARD_H - 3) * S, (x + CARD_W - 15) * S, (y + CARD_H) * S),
                fill=rgba("#F189BD", 230),
            )

        fill = rgba("#0B1A24", 220)
        if leader_id == "reimu":
            fill = rgba("#0D2530", 238)
        elif status == "missing":
            fill = rgba("#0A151D", 205)

        cut_corner_box(
            db,
            box,
            11 * S,
            fill,
            rgba("#547D88", 145 if leader_id != "reimu" else 220),
            1 * S,
        )
        db.line(
            ((x + 14) * S, (y + 1) * S, (x + CARD_W - 17) * S, (y + 1) * S),
            fill=rgba("#B3EFF2", 86 if leader_id != "reimu" else 155),
            width=1 * S,
        )
        db.rectangle(
            ((x + 16) * S, (y + CARD_H - 19) * S, (x + CARD_W - 16) * S, (y + CARD_H - 18) * S),
            fill=rgba("#52818C", 65),
        )

        # Top-right index/corner detail and status lamp.
        df.line(
            (
                (x + CARD_W - 38) * S,
                (y + 10) * S,
                (x + CARD_W - 10) * S,
                (y + 10) * S,
            ),
            fill=rgba("#79C9D3", 75),
            width=1 * S,
        )
        status_color = {
            "got": "#66D7B7",
            "missing": "#B85F79",
            "ruler": "#E6BC63",
        }[status]
        cx = (x + 12) * S
        cy = (y + 12) * S
        radius = 3 * S
        df.ellipse(
            (cx - radius, cy - radius, cx + radius, cy + radius),
            fill=rgba("#071119", 220),
            outline=rgba(status_color, 230),
            width=1 * S,
        )
        inner = 1 * S
        df.ellipse(
            (cx - inner, cy - inner, cx + inner, cy + inner),
            fill=rgba(status_color, 245),
        )

    save_scaled_layer("04_card_bases", base)
    save_scaled_layer("05_card_selection", selection)
    save_scaled_layer("06_card_foreground", foreground)


def portrait_crop(path: Path) -> Image.Image:
    image = Image.open(path).convert("RGBA")
    crop = image.crop((112, 115, 390, 338))
    crop = crop.resize((120, 96), Image.Resampling.LANCZOS)
    mask = Image.new("L", crop.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, 119, 95), radius=6, fill=255)
    crop.putalpha(Image.composite(crop.getchannel("A"), Image.new("L", crop.size, 0), mask))
    return crop


def draw_portraits() -> None:
    for index, (leader_id, _, _, rel_path, _, _) in enumerate(LEADERS):
        col = index % 6
        row = index // 6
        x = CARD_X0 + col * CARD_DX + 16
        y = CARD_Y0 + row * CARD_DY + 10
        portrait = portrait_crop(ROOT / "gfx/models/portraits" / rel_path)
        name = f"{20 + index:02d}_portrait_{leader_id}"
        path = OUT / f"{name}.png"
        portrait.save(path)
        LAYERS.append(
            {
                "name": name,
                "file": str(path),
                "width": portrait.width,
                "height": portrait.height,
                "offset": [x, y],
                "visible": True,
            }
        )


def draw_card_text() -> None:
    names = canvas()
    roles = canvas()
    dn = ImageDraw.Draw(names)
    dr = ImageDraw.Draw(roles)
    name_font = font(14)
    role_font = font(9)
    for index, (leader_id, name, role, _, status, _) in enumerate(LEADERS):
        col = index % 6
        row = index // 6
        x = CARD_X0 + col * CARD_DX
        y = CARD_Y0 + row * CARD_DY
        name_fill = rgba("#F0FAFC", 245 if status != "missing" else 165)
        role_fill = rgba("#9DC2C9", 220 if status != "missing" else 130)
        if leader_id == "reimu":
            name_fill = rgba("#FFFFFF", 255)
            role_fill = rgba("#A9EFF3", 245)
        dn.text(
            ((x + CARD_W / 2) * S, (y + 108) * S),
            name,
            font=name_font,
            fill=name_fill,
            anchor="mt",
        )
        dr.text(
            ((x + CARD_W / 2) * S, (y + 128) * S),
            role,
            font=role_font,
            fill=role_fill,
            anchor="mt",
        )
    save_scaled_layer("40_card_names", names)
    save_scaled_layer("41_card_roles", roles)


def draw_ui_text() -> None:
    header = canvas()
    dh = ImageDraw.Draw(header)

    # Emblem: a small eight-point star inside two rings.
    cx, cy = 52 * S, 51 * S
    dh.ellipse(
        (cx - 22 * S, cy - 22 * S, cx + 22 * S, cy + 22 * S),
        outline=rgba("#83DCE6", 190),
        width=1 * S,
    )
    dh.ellipse(
        (cx - 15 * S, cy - 15 * S, cx + 15 * S, cy + 15 * S),
        fill=rgba("#102D38", 200),
        outline=rgba("#E78DBA", 180),
        width=1 * S,
    )
    points = []
    for i in range(16):
        radius = 11 if i % 2 == 0 else 4
        angle = -math.pi / 2 + i * math.pi / 8
        points.append((cx + math.cos(angle) * radius * S, cy + math.sin(angle) * radius * S))
    dh.polygon(points, fill=rgba("#D6FAFC", 230))

    dh.text(
        (78 * S, 23 * S),
        "幻想乡领袖名录",
        font=font(28),
        fill=rgba("#F1FBFD", 255),
        anchor="lt",
    )
    draw_tracked_text(
        dh,
        (80 * S, 61 * S),
        "SPECIAL LEADER ARCHIVE  /  TOUHOU SYMPHONY",
        font(9),
        rgba("#9FC7CF", 205),
        tracking=1 * S,
    )
    dh.text(
        (1040 * S, 35 * S),
        "59",
        font=font(23),
        fill=rgba("#E9FCFF", 255),
        anchor="lt",
    )
    dh.text(
        (1071 * S, 40 * S),
        "SPECIAL\nLEADERS",
        font=font(7),
        fill=rgba("#8FBCC6", 220),
        spacing=2 * S,
    )
    save_scaled_layer("50_header_text", header)

    filter_text = canvas()
    df = ImageDraw.Draw(filter_text)
    df.text((99 * S, 115 * S), "全部", font=font(13), fill=rgba("#F3FCFD", 250), anchor="lt")
    df.text((141 * S, 115 * S), "59", font=font(13), fill=rgba("#8DE7EF", 245), anchor="lt")
    df.text((235 * S, 115 * S), "已获得", font=font(13), fill=rgba("#B7D4D9", 220), anchor="lt")
    df.text((339 * S, 115 * S), "未获得", font=font(13), fill=rgba("#B7D4D9", 220), anchor="lt")
    df.text((443 * S, 115 * S), "统治者", font=font(13), fill=rgba("#B7D4D9", 220), anchor="lt")
    df.text((491 * S, 115 * S), "5", font=font(13), fill=rgba("#E6C477", 235), anchor="lt")
    df.text(
        (832 * S, 116 * S),
        "单击肖像选择  ·  右下角确认",
        font=font(9),
        fill=rgba("#82ADB7", 185),
        anchor="lt",
    )
    save_scaled_layer("51_filter_text", filter_text)


def draw_footer() -> None:
    chrome = canvas()
    d = ImageDraw.Draw(chrome)
    d.rectangle((0, 638 * S, WIDTH * S, HEIGHT * S), fill=rgba("#071119", 210))
    d.line((0, 638 * S, WIDTH * S, 638 * S), fill=rgba("#7FC3CD", 95), width=1 * S)
    d.line((39 * S, 650 * S, 1161 * S, 650 * S), fill=rgba("#36535C", 95), width=1 * S)

    cut_corner_box(
        d,
        (39 * S, 654 * S, 492 * S, 700 * S),
        7 * S,
        rgba("#0D1E28", 205),
        rgba("#557E88", 100),
        1 * S,
    )
    cut_corner_box(
        d,
        (514 * S, 654 * S, 835 * S, 700 * S),
        7 * S,
        rgba("#0B1922", 160),
        rgba("#4B7079", 85),
        1 * S,
    )
    d.ellipse(
        (64 * S, 661 * S, 106 * S, 703 * S),
        fill=rgba("#13323D", 255),
        outline=rgba("#83E2EB", 190),
        width=1 * S,
    )
    save_scaled_layer("60_footer_chrome", chrome)

    footer_portrait = portrait_crop(
        ROOT / "gfx/models/portraits/THMG2Style/THSPMG2_36.dds"
    ).resize((40, 40), Image.Resampling.LANCZOS)
    path = OUT / "61_footer_portrait_reimu.png"
    footer_portrait.save(path)
    LAYERS.append(
        {
            "name": "61_footer_portrait_reimu",
            "file": str(path),
            "width": 40,
            "height": 40,
            "offset": [65, 662],
            "visible": True,
        }
    )

    text = canvas()
    dt = ImageDraw.Draw(text)
    dt.text(
        (116 * S, 655 * S),
        "博丽灵梦  ·  乐园的巫女",
        font=font(12),
        fill=rgba("#F0FAFC", 250),
        anchor="lt",
    )
    dt.ellipse((117 * S, 679 * S, 122 * S, 684 * S), fill=rgba("#E6BC63", 240))
    dt.text(
        (128 * S, 676 * S),
        "已获得 / 初始统治者",
        font=font(8),
        fill=rgba("#AECCD2", 210),
        anchor="lt",
    )
    dt.text(
        (533 * S, 659 * S),
        "筛选：全部",
        font=font(9),
        fill=rgba("#8EB7C0", 210),
        anchor="lt",
    )
    dt.text(
        (533 * S, 676 * S),
        "LIST 01–18  /  59",
        font=font(10),
        fill=rgba("#DFF7FA", 235),
        anchor="lt",
    )
    dt.text(
        (698 * S, 668 * S),
        "向下滚动继续浏览",
        font=font(8),
        fill=rgba("#769EA7", 180),
        anchor="lt",
    )
    save_scaled_layer("62_footer_text", text)


def draw_buttons() -> None:
    chrome = canvas()
    d = ImageDraw.Draw(chrome)
    cut_corner_box(
        d,
        (870 * S, 655 * S, 1005 * S, 698 * S),
        7 * S,
        rgba("#0B1922", 200),
        rgba("#789DA6", 165),
        1 * S,
    )
    cut_corner_box(
        d,
        (1019 * S, 655 * S, 1163 * S, 698 * S),
        7 * S,
        rgba("#123D47", 235),
        rgba("#A1F0F4", 230),
        1 * S,
    )
    d.line((1034 * S, 698 * S, 1148 * S, 698 * S), fill=rgba("#EB8AB9", 235), width=2 * S)

    # Exit glyph.
    d.line((889 * S, 670 * S, 899 * S, 682 * S), fill=rgba("#B8D2D7", 220), width=2 * S)
    d.line((899 * S, 670 * S, 889 * S, 682 * S), fill=rgba("#B8D2D7", 220), width=2 * S)

    # Confirm check.
    d.line(
        ((1036 * S, 677 * S), (1042 * S, 684 * S), (1053 * S, 669 * S)),
        fill=rgba("#BFF9FA", 250),
        width=2 * S,
        joint="curve",
    )
    save_scaled_layer("70_custom_buttons", chrome)

    labels = canvas()
    dl = ImageDraw.Draw(labels)
    dl.text((909 * S, 663 * S), "退出", font=font(12), fill=rgba("#D5E5E8", 235), anchor="lt")
    dl.text((1060 * S, 663 * S), "确认", font=font(12), fill=rgba("#F4FFFF", 255), anchor="lt")
    dl.text(
        (909 * S, 681 * S),
        "EXIT",
        font=font(7),
        fill=rgba("#6F98A1", 190),
        anchor="lt",
    )
    dl.text(
        (1060 * S, 681 * S),
        "CONFIRM",
        font=font(7),
        fill=rgba("#79C8D1", 225),
        anchor="lt",
    )
    save_scaled_layer("71_custom_button_text", labels)


def draw_guides() -> None:
    guide = canvas()
    d = ImageDraw.Draw(guide)
    orange = rgba("#FF9B64", 185)
    teal = rgba("#72EAF2", 170)
    d.rectangle((0, 0, WIDTH * S - 1, HEIGHT * S - 1), outline=orange, width=2 * S)
    d.rectangle((32 * S, 20 * S, 1168 * S, 708 * S), outline=orange, width=1 * S)
    d.line((32 * S, 98 * S, 1168 * S, 98 * S), fill=teal, width=1 * S)
    d.line((32 * S, 638 * S, 1168 * S, 638 * S), fill=teal, width=1 * S)
    for col in range(6):
        x = CARD_X0 + col * CARD_DX
        d.rectangle(
            (x * S, 162 * S, (x + CARD_W) * S, 620 * S),
            outline=teal,
            width=1 * S,
        )
    for row in range(3):
        y = CARD_Y0 + row * CARD_DY
        d.rectangle(
            (74 * S, y * S, 1126 * S, (y + CARD_H) * S),
            outline=teal,
            width=1 * S,
        )
    d.text(
        (43 * S, 103 * S),
        "FILTER EFFECT BUTTONS",
        font=font(8),
        fill=orange,
        anchor="lt",
    )
    d.text(
        (43 * S, 642 * S),
        "FIXED FOOTER: SELECTED / EXIT / CONFIRM",
        font=font(8),
        fill=orange,
        anchor="lt",
    )
    save_scaled_layer("90_layout_guides", guide, visible=False)

    interaction = canvas()
    di = ImageDraw.Draw(interaction)
    interaction_color = rgba("#7FF3E3", 190)
    for index, (leader_id, _, _, _, _, _) in enumerate(LEADERS):
        col = index % 6
        row = index // 6
        x = CARD_X0 + col * CARD_DX
        y = CARD_Y0 + row * CARD_DY
        di.rounded_rectangle(
            (x * S, y * S, (x + CARD_W) * S, (y + CARD_H) * S),
            radius=9 * S,
            outline=interaction_color,
            width=2 * S,
        )
        di.text(
            ((x + 8) * S, (y + 7) * S),
            f"EB {index + 1:02d}",
            font=font(7),
            fill=interaction_color,
            anchor="lt",
        )
    for box, label in (
        ((77, 109, 209, 142), "EB FILTER ALL"),
        ((217, 109, 313, 142), "EB FILTER GOT"),
        ((321, 109, 417, 142), "EB FILTER MISSING"),
        ((425, 109, 543, 142), "EB FILTER RULER"),
        ((870, 655, 1005, 698), "EB EXIT"),
        ((1019, 655, 1163, 698), "EB CONFIRM"),
    ):
        x0, y0, x1, y1 = box
        di.rectangle(
            (x0 * S, y0 * S, x1 * S, y1 * S),
            outline=interaction_color,
            width=2 * S,
        )
        di.text(
            ((x0 + 4) * S, y0 * S),
            label,
            font=font(6),
            fill=interaction_color,
            anchor="lt",
        )
    save_scaled_layer("91_interaction_hotspots", interaction, visible=False)


def write_manifest_preview() -> None:
    visible = [
        layer
        for layer in LAYERS
        if bool(layer.get("visible", True))
    ]
    preview = Image.new("RGBA", (WIDTH, HEIGHT), (24, 31, 38, 255))
    for layer in visible:
        image = Image.open(str(layer["file"])).convert("RGBA")
        offset = tuple(layer.get("offset", [0, 0]))
        preview.alpha_composite(image, offset)
    preview.convert("RGB").save(PREVIEW_PATH, "PNG", optimize=True)

    manifest = {
        "width": WIDTH,
        "height": HEIGHT,
        "layers": LAYERS,
    }
    (OUT / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    draw_background()
    draw_header_and_filters()
    draw_card_frames()
    draw_portraits()
    draw_card_text()
    draw_ui_text()
    draw_footer()
    draw_buttons()
    draw_guides()
    write_manifest_preview()
    print(f"Wrote {len(LAYERS)} layers and preview to {OUT}")


if __name__ == "__main__":
    main()
