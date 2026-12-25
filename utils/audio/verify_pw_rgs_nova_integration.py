#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PW RGS Nova 轨道炮音效接入 —— 静态验证脚本（task-5）

只使用 Python 标准库 + ffprobe/ffmpeg；不修改任何游戏/mod 文件，只读检查并输出报告。
默认把报告写到 .local/pw_rgs_nova/integration_verify.txt（gitignored），同时打印到标准输出。

验证内容：
  A. 3 个新 WAV：存在、格式（pcm_s16le/44100/2ch/16bit）、时长、采样峰值、削波、
     与 .local 集成源字节一致（sha256）、与 integration_manifest.json 一致、LUFS/True Peak。
  B. sound/spth_pw_rgs_nova.asset：sound/soundeffect 定义、字段与预期一致、
     sound.file 存在、无重名（mod + vanilla）、未注册 category。
  C. gfx/models/combat_items/spth_pw_rgs_nova.asset：2 个 muzzle 实体（light/heavy）结构、
     粒子与粒子资源链、soundeffect 引用、state_time > 所挂音频最长时长（含远层 5.5s）、无重名。
  D. gfx/projectiles/thxl_weapons.txt：仅第 6/50/1019 行 muzzle 绑定被改（逐字节对比 baseline）、
     windup 未动、共享实体引用计数不变、受影响 projectile_gfx 的 entity 引用均存在、
     forerunner attach 未受影响、影响面模板清单与预期一致、无新增 projectile_gfx。
  E. 全量 mod sound 闭包（已知遗留 cyberstan 8 条缺失单独列为 WARN，不算本任务失败）、
     do-not-touch 文件未改、新文本文件编码/空白规范、文档存在性。

用法：
  python3 utils/audio/verify_pw_rgs_nova_integration.py
  python3 utils/audio/verify_pw_rgs_nova_integration.py --base 74e9d643 --report .local/pw_rgs_nova/integration_verify.txt
  python3 utils/audio/verify_pw_rgs_nova_integration.py --skip-vanilla-entities   # 更快（跳过 vanilla gfx entity 重名扫描）

退出码：0 = 无 FAIL（WARN 允许）；1 = 有 FAIL。
说明：本脚本的期望值（哈希/时长/字段/3 行 diff）对应本次接入的最终文件；若以后替换音频版本或
      调整绑定/参数，请同步更新脚本顶部的 EXPECTED_* 常量，否则会如实报 FAIL。
"""

from __future__ import annotations

import argparse
import array
import datetime as dt
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import wave
from dataclasses import dataclass, field
from pathlib import Path

# ---------------------------------------------------------------------------
# 基本路径与常量
# ---------------------------------------------------------------------------

REPO = Path(__file__).resolve().parents[2]
SOUND_DIR = REPO / "sound"
GFX_DIR = REPO / "gfx"
TEMPLATE_DIR = REPO / "common" / "component_templates"
BASELINE_COMMIT = "74e9d643634355ae8d8a830271f3160a15226550"  # 实施时 HEAD（task-5 基于此对比）
DEFAULT_GAME_DIR = Path("/home/koishi/SteamLibrary/steamapps/common/Stellaris")
DEFAULT_REPORT = REPO / ".local" / "pw_rgs_nova" / "integration_verify.txt"

INTEGRATION_DIR = REPO / ".local" / "pw_rgs_nova" / "converted" / "integration"
MANIFEST_PATH = INTEGRATION_DIR / "integration_manifest.json"

THXL = "gfx/projectiles/thxl_weapons.txt"
THXL_SHA256_BASELINE = "d7c70158d46f76134edc73f2e1aa0cfd965729e1ba2cf790cadabcd15b119d1d"
THXL_SHA256_FINAL = "881d54f4aeed7636f89bb20f9ebab593b546e0212b47302cb4220143e2c97694"

# 目标：仅改 thxl_weapons.txt 的这 3 行（等号右侧名称）。行号为 1-based。
EXPECTED_LINE_EDITS = {
    6: (
        '\tmuzzle_flash_entity = "spth_gungnir_muzzle_flash_entity"',
        '\tmuzzle_flash_entity = "spth_pw_rgs_nova_heavy_muzzle_flash_entity"',
    ),
    50: (
        '\tmuzzle_flash_entity = "spth_gungnir_muzzle_flash_entity"',
        '\tmuzzle_flash_entity = "spth_pw_rgs_nova_heavy_muzzle_flash_entity"',
    ),
    1019: (
        '\tmuzzle_flash_entity = "spth_gungnir_muzzle_flash_entity"',
        '\tmuzzle_flash_entity = "spth_pw_rgs_nova_muzzle_flash_entity"',
    ),
}

# 新 WAV 期望值（来自 integration_manifest.json 的 measured，字节与集成源一致）。
EXPECTED_WAVS = {
    "spth_pw_rgs_nova_fire_01.wav": {
        "source": INTEGRATION_DIR / "spth_gungnir_railgun_fire_01.wav",
        "manifest_key": "spth_gungnir_railgun_fire_01.wav",
        "duration": 2.8978684807256236,
        "sample_peak_dbfs": -1.1,
        "true_peak_dbfs": -1.1,
        "integrated_lufs": -11.2,
        "sha256": "085817ef058e4c87cfd53a0d4c966a1f1fdd296d0b9bd9bf5dfce02a1d804313",
        "role": "近层开火（轻量/标准弹道，spth_pw_rgs_nova_muzzle_flash_entity）",
    },
    "spth_pw_rgs_nova_fire_heavy_01.wav": {
        "source": INTEGRATION_DIR / "spth_pw_rgs_nova_fire_heavy_01.wav",
        "manifest_key": "spth_pw_rgs_nova_fire_heavy_01.wav",
        "duration": 9.927437641723357,
        "sample_peak_dbfs": -1.1,
        "true_peak_dbfs": -1.1,
        "integrated_lufs": -11.5,
        "sha256": "c350844db1fa77811901439b1e80c10c0b89efb00bac6c904498f6b5c3b8a8d2",
        "role": "重炮近层（th_gungnir1/th_gungnir2，spth_pw_rgs_nova_heavy_muzzle_flash_entity）",
    },
    "spth_pw_rgs_nova_fire_distance_01.wav": {
        "source": INTEGRATION_DIR / "spth_gungnir_railgun_fire_distance_01.wav",
        "manifest_key": "spth_gungnir_railgun_fire_distance_01.wav",
        "duration": 5.5,
        "sample_peak_dbfs": -4.7,
        "true_peak_dbfs": -4.7,
        "integrated_lufs": -18.0,
        "sha256": "a08f72051a68ebf7d67bc6b78a5e380dc7dab907d208affcaa70d05ad4ad8909",
        "role": "远层开火（两个 muzzle 实体共用，falloff_weapons_distance）",
    },
}

NEW_SOUND_ASSET = "sound/spth_pw_rgs_nova.asset"
NEW_ENTITY_ASSET = "gfx/models/combat_items/spth_pw_rgs_nova.asset"
NEW_DOC = ".agent/PW_RGS_NOVA_AUDIO.md"
NEW_VERIFY_SCRIPT = "utils/audio/verify_pw_rgs_nova_integration.py"

EXPECTED_SOUNDS = {
    "spth_pw_rgs_nova_fire_01": {
        "file": "weapons/spth_pw_rgs_nova_fire_01.wav",
        "volume": 1.0,
        "priority": 3000,
    },
    "spth_pw_rgs_nova_fire_heavy_01": {
        "file": "weapons/spth_pw_rgs_nova_fire_heavy_01.wav",
        "volume": 1.0,
        "priority": 3000,
    },
    "spth_pw_rgs_nova_fire_distance_01": {
        "file": "weapons/spth_pw_rgs_nova_fire_distance_01.wav",
        "volume": 1.0,
        "priority": 3000,
    },
}

EXPECTED_SOUNDEFFECTS = {
    "spth_pw_rgs_nova_fire": {
        "sounds": ["spth_pw_rgs_nova_fire_01"],
        "scalars": {
            "falloff": "falloff_weapons_xl",
            "is3d": "yes",
            "loop": "no",
            "max_audible": "3",
            "max_audible_behaviour": "fail",
            "volume": "0.85",
            "fade_out": "0.2",
        },
        "ranges": {
            "volume_random_offset": [-0.05, 0.05],
            "playbackrate_random_offset": [-1.0, 1.0],
        },
    },
    "spth_pw_rgs_nova_heavy_fire": {
        "sounds": ["spth_pw_rgs_nova_fire_heavy_01"],
        "scalars": {
            "falloff": "falloff_weapons_xl",
            "is3d": "yes",
            "loop": "no",
            "max_audible": "3",
            "max_audible_behaviour": "fail",
            "volume": "0.9",
            "fade_out": "0.2",
        },
        "ranges": {
            "volume_random_offset": [-0.05, 0.05],
            "playbackrate_random_offset": [-1.0, 1.0],
        },
    },
    "spth_pw_rgs_nova_fire_distance": {
        "sounds": ["spth_pw_rgs_nova_fire_distance_01"],
        "scalars": {
            "falloff": "falloff_weapons_distance",
            "is3d": "yes",
            "loop": "no",
            "max_audible": "2",
            "max_audible_behaviour": "fail",
            "volume": "0.35",
            "fade_out": "0.2",
        },
        "ranges": {
            "playbackrate_random_offset": [0.0, -2.05],
        },
    },
}

EXPECTED_ENTITIES = {
    "spth_pw_rgs_nova_muzzle_flash_entity": {
        "state_time": 7.0,
        "particle": "sato2_Gungnir_shockwave_effect_small",
        "soundeffects": ["spth_pw_rgs_nova_fire", "spth_pw_rgs_nova_fire_distance"],
        "scale": 0.5,
    },
    "spth_pw_rgs_nova_heavy_muzzle_flash_entity": {
        "state_time": 12.0,
        "particle": "sato2_Gungnir_shockwave_effect_small",
        "soundeffects": ["spth_pw_rgs_nova_heavy_fire", "spth_pw_rgs_nova_fire_distance"],
        "scale": 0.5,
    },
}

EXPECTED_PROJECTILES = {
    "th_gungnir1": {
        "muzzle": "spth_pw_rgs_nova_heavy_muzzle_flash_entity",
        "windup": "spth_gungnir_windup_entity",
    },
    "th_gungnir2": {
        "muzzle": "spth_pw_rgs_nova_heavy_muzzle_flash_entity",
        "windup": "spth_gungnir_windup_entity",
    },
    "spth_gungnir_ballistic": {
        "muzzle": "spth_pw_rgs_nova_muzzle_flash_entity",
        "windup": "spth_gungnir_windup_entity",
    },
}

EXPECTED_TEMPLATE_REFS = {
    "th_gungnir1": [
        "spth_story_crisis_extra_kinetic_weapon",
        "touhou_missing_texture_comp_t",
    ],
    "th_gungnir2": [
        "spth_story_crisis_titan_kinetic_weapon",
        "th_alice_phantom_weapon",
    ],
    "spth_gungnir_ballistic": [
        "th_test_wpn_flag_only",
        "th_test_wpn_modifier_only",
        "TH_weapon_gungnir1",
        "TH_weapon_gungnir2",
        "TH_weapon_gungnir_large",
        "touhou_animal_realm_titanic_1",
        "TH_weapon_gungnir1_non_genso",
        "TH_weapon_gungnir2_non_genso",
    ],
}

# 已知遗留的 cyberstan 缺文件（sound/spth_sound.asset 的 file = "hd2/..." 写错目录 + idle_combat 文件不存在）。
# 来自 .agent/WEAPON_AUDIO_SYSTEM.md §4；本任务不修改，只在报告中列为 WARN。
KNOWN_LEGACY_MISSING_SOUNDS = {
    "cyberstan_idle_bgm",
    "cyberstan_idle2_bgm",
    "cyberstan_idle_city_bgm",
    "cyberstan_idle_combat_bgm",
    "cyberstan_idle_moving_bgm",
    "cyberstan_combat_bgm",
    "cyberstan_heavy_engage_bgm",
    "cyberstan_vox_engage_bgm",
}

# 本任务明确不得修改的既有文件（对比 baseline commit）。
DO_NOT_TOUCH_FILES = [
    "gfx/models/combat_items/spth_danmuku.asset",
    "sound/spth_sound.asset",
    "sound/spth_category.asset",
    "sound/spth_weapon_sounds.asset",
    "gfx/models/ships/megastructures/spth_precursor_mega/forerunner_key_ship.asset",
    "gfx/models/ships/megastructures/spth_precursor_mega/forerunner_key_ship.asset",
]
DO_NOT_TOUCH_FILES = list(dict.fromkeys(DO_NOT_TOUCH_FILES))

SHARED_MUZZLE = "spth_gungnir_muzzle_flash_entity"
SHARED_WINDUP = "spth_gungnir_windup_entity"
SPARK_WINDUP = "spth_spark_windup_entity"
NEW_LIGHT_MUZZLE = "spth_pw_rgs_nova_muzzle_flash_entity"
NEW_HEAVY_MUZZLE = "spth_pw_rgs_nova_heavy_muzzle_flash_entity"


# ---------------------------------------------------------------------------
# 报告器
# ---------------------------------------------------------------------------


class Report:
    def __init__(self) -> None:
        self.lines: list[str] = []
        self.counts = {"PASS": 0, "FAIL": 0, "WARN": 0, "INFO": 0}

    def raw(self, line: str = "") -> None:
        self.lines.append(line)

    def section(self, code: str, title: str) -> None:
        self.raw("")
        self.raw(f"== [{code}] {title} ==")

    def _row(self, status: str, code: str, msg: str, detail: str = "") -> None:
        self.counts[status] += 1
        self.raw(f"[{status}] {code} {msg}")
        if detail:
            for ln in str(detail).rstrip("\n").split("\n"):
                self.raw(f"       {ln}")

    def ok(self, code: str, msg: str, detail: str = "") -> None:
        self._row("PASS", code, msg, detail)

    def fail(self, code: str, msg: str, detail: str = "") -> None:
        self._row("FAIL", code, msg, detail)

    def warn(self, code: str, msg: str, detail: str = "") -> None:
        self._row("WARN", code, msg, detail)

    def info(self, code: str, msg: str, detail: str = "") -> None:
        self._row("INFO", code, msg, detail)

    def check(self, cond: bool, code: str, msg: str, detail: str = "") -> bool:
        if cond:
            self.ok(code, msg, detail)
        else:
            self.fail(code, msg, detail)
        return bool(cond)

    @property
    def failed(self) -> bool:
        return self.counts["FAIL"] > 0


# ---------------------------------------------------------------------------
# Paradox script 解析（注释/引号/嵌套块安全）
# ---------------------------------------------------------------------------

_TOKEN_RE = re.compile(
    r"""
      (?P<ws>\s+)
    | (?P<comment>\#[^\n]*)
    | (?P<quoted>"(?:[^"\\]|\\.)*")
    | (?P<op><=|>=|!=|\?=|==|=|<|>)
    | (?P<brace>[{}])
    | (?P<word>[^\s{}=<>#"]+)
    """,
    re.VERBOSE,
)


class ParseError(Exception):
    pass


@dataclass
class Block:
    key: str
    line: int
    scalars: list[tuple[str, str, int]] = field(default_factory=list)  # (key, value, line)
    subblocks: list["Block"] = field(default_factory=list)
    bare: list[tuple[str, int]] = field(default_factory=list)  # 列表值（无 key 的裸 token）

    def values(self, key: str) -> list[str]:
        return [v for k, v, _ in self.scalars if k == key]

    def value(self, key: str, default: str | None = None) -> str | None:
        vals = self.values(key)
        return vals[0] if vals else default

    def blocks(self, key: str) -> list["Block"]:
        return [b for b in self.subblocks if b.key == key]

    def first_block(self, key: str) -> "Block | None":
        for b in self.subblocks:
            if b.key == key:
                return b
        return None

    def scalar_dict(self) -> dict[str, str]:
        return {k: v for k, v, _ in self.scalars}


def tokenize(text: str) -> list[tuple[str, str, int]]:
    tokens: list[tuple[str, str, int]] = []
    line = 1
    for m in _TOKEN_RE.finditer(text):
        kind = m.lastgroup
        s = m.group()
        if kind in ("ws", "comment"):
            line += s.count("\n")
            continue
        if kind == "quoted":
            tokens.append(("quoted", s[1:-1], line))
        elif kind == "op":
            tokens.append(("op", s, line))
        elif kind == "brace":
            tokens.append(("brace", s, line))
        else:
            tokens.append(("word", s, line))
        line += s.count("\n")
    return tokens


def _parse_block(tokens: list[tuple[str, str, int]], i: int, key: str = "", line: int = 0):
    block = Block(key, line)
    n = len(tokens)
    while i < n:
        kind, text, ln = tokens[i]
        if kind == "brace" and text == "}":
            return block, i + 1
        if kind == "brace" and text == "{":
            sub, i = _parse_block(tokens, i + 1, "", ln)
            block.subblocks.append(sub)
            continue
        if kind == "op":
            i += 1
            continue
        k = text
        kline = ln
        i += 1
        if i < n and tokens[i][0] == "op":
            i += 1  # 消费操作符（= / < / > 等）
            if i < n and tokens[i][0] == "brace" and tokens[i][1] == "{":
                sub, i = _parse_block(tokens, i + 1, k, kline)
                block.subblocks.append(sub)
            elif i < n and tokens[i][0] in ("word", "quoted"):
                block.scalars.append((k, tokens[i][1], kline))
                i += 1
            else:
                block.scalars.append((k, "", kline))
        else:
            block.bare.append((k, kline))
    return block, i


def parse_script(text: str) -> Block:
    tokens = tokenize(text)
    # 先做花括号配平检查（tokenizer 已去掉注释与引号内文本），避免未闭合块被静默接受。
    depth = 0
    for kind, text_, _ln in tokens:
        if kind == "brace":
            depth += 1 if text_ == "{" else -1
            if depth < 0:
                raise ParseError("unbalanced '}'")
    if depth != 0:
        raise ParseError(f"unbalanced braces (depth={depth})")
    root, i = _parse_block(tokens, 0, "<root>", 1)
    if i != len(tokens):
        raise ParseError("trailing tokens after root block")
    return root


def parse_file(path: Path) -> Block:
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    return parse_script(text)


def parse_bytes(data: bytes) -> Block:
    return parse_script(data.decode("utf-8-sig", errors="replace"))


def walk_blocks(block: Block):
    for sub in block.subblocks:
        yield sub
        yield from walk_blocks(sub)


def strip_comments(text: str) -> str:
    out: list[str] = []
    in_quote = False
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == '"':
            in_quote = not in_quote
            out.append(c)
        elif c == "#" and not in_quote:
            while i < n and text[i] != "\n":
                i += 1
            continue
        else:
            out.append(c)
        i += 1
    return "".join(out)


# ---------------------------------------------------------------------------
# 索引加载
# ---------------------------------------------------------------------------


@dataclass
class SoundDef:
    name: str
    file: str | None
    volume: str | None
    priority: str | None
    src: str
    line: int


@dataclass
class SoundEffectDef:
    name: str
    sounds: list[str]
    falloff: str | None
    src: str
    line: int
    block: Block


@dataclass
class EntityDef:
    name: str
    src: str
    line: int
    block: Block


@dataclass
class ProjectileDef:
    name: str
    src: str
    line: int
    block: Block


def load_sound_index(root: Path, label: str):
    """返回 (sounds, soundeffects, categories, parse_errors)。"""
    sounds: dict[str, list[SoundDef]] = {}
    effects: dict[str, list[SoundEffectDef]] = {}
    categories: dict[str, list[tuple[str, int]]] = {}
    errors: list[str] = []
    for path in sorted((root / "sound").rglob("*.asset")):
        rel = str(path.relative_to(root))
        try:
            tree = parse_file(path)
        except Exception as exc:  # noqa: BLE001 - 报告解析失败即可
            errors.append(f"{rel}: {exc}")
            continue
        for blk in walk_blocks(tree):
            if blk.key == "sound":
                name = blk.value("name")
                if not name:
                    continue
                sounds.setdefault(name, []).append(
                    SoundDef(name, blk.value("file"), blk.value("volume"),
                             blk.value("priority"), rel, blk.line)
                )
            elif blk.key == "soundeffect":
                name = blk.value("name")
                if not name:
                    continue
                slist: list[str] = []
                for sb in blk.blocks("sounds"):
                    slist.extend(sb.values("sound"))
                effects.setdefault(name, []).append(
                    SoundEffectDef(name, slist, blk.value("falloff"), rel, blk.line, blk)
                )
            elif blk.key == "category":
                name = blk.value("name")
                if name:
                    categories.setdefault(name, []).append((rel, blk.line))
    return sounds, effects, categories, errors


def load_entity_index(root: Path, label: str):
    entities: dict[str, list[EntityDef]] = {}
    errors: list[str] = []
    for path in sorted((root / "gfx").rglob("*.asset")):
        rel = str(path.relative_to(root))
        try:
            tree = parse_file(path)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{rel}: {exc}")
            continue
        for blk in walk_blocks(tree):
            if blk.key == "entity":
                name = blk.value("name")
                if not name:
                    continue
                entities.setdefault(name, []).append(EntityDef(name, rel, blk.line, blk))
    return entities, errors


def load_particle_index(root: Path):
    """返回 (pdxparticle -> [(type, src)], particle -> [src], errors)。"""
    pdx: dict[str, list[tuple[str | None, str]]] = {}
    particles: dict[str, list[str]] = {}
    errors: list[str] = []
    for pattern in ("gfx/**/*.gfx", "gfx/**/*.asset"):
        for path in sorted(root.glob(pattern)):
            rel = str(path.relative_to(root))
            try:
                tree = parse_file(path)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{rel}: {exc}")
                continue
            for blk in walk_blocks(tree):
                if blk.key == "pdxparticle":
                    name = blk.value("name")
                    if name:
                        pdx.setdefault(name, []).append((blk.value("type"), rel))
                elif blk.key == "particle":
                    name = blk.value("name")
                    if name:
                        particles.setdefault(name, []).append(rel)
    return pdx, particles, errors


def load_projectile_index(root: Path):
    projectiles: dict[str, list[ProjectileDef]] = {}
    errors: list[str] = []
    for path in sorted((root / "gfx" / "projectiles").rglob("*.txt")):
        rel = str(path.relative_to(root))
        try:
            tree = parse_file(path)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{rel}: {exc}")
            continue
        for blk in tree.subblocks:
            if blk.key.startswith("projectile_gfx_"):
                name = blk.value("name")
                if name:
                    projectiles.setdefault(name, []).append(ProjectileDef(name, rel, blk.line, blk))
    return projectiles, errors


def load_falloff_names(game_dir: Path) -> set[str]:
    path = game_dir / "sound" / "falloff.asset"
    if not path.exists():
        return set()
    tree = parse_file(path)
    names: set[str] = set()
    for blk in walk_blocks(tree):
        if blk.key == "falloff":
            name = blk.value("name")
            if name:
                names.add(name)
    return names


def find_template_refs(targets: set[str]):
    """在 common/component_templates/*.txt 中查找 projectile_gfx = <target> 的模板 key。"""
    refs: dict[str, list[tuple[str, str, int]]] = {t: [] for t in targets}
    for path in sorted(TEMPLATE_DIR.glob("*.txt")):
        rel = str(path.relative_to(REPO))
        raw = path.read_text(encoding="utf-8-sig", errors="replace")
        text = strip_comments(raw)
        key_positions = [
            (m.start(), m.group(1))
            for m in re.finditer(r'(?m)^\s*key\s*=\s*"?([\w\.\-]+)"?', text)
        ]
        for m in re.finditer(r'projectile_gfx\s*=\s*"?([\w\.\-]+)"?', text):
            name = m.group(1)
            if name not in targets:
                continue
            line = text.count("\n", 0, m.start()) + 1
            prev = [k for pos, k in key_positions if pos < m.start()]
            template_key = prev[-1] if prev else "<unknown>"
            refs[name].append((template_key, rel, line))
    return refs


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run_cmd(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True)


def git_show_blob(commit: str, rel_path: str) -> bytes | None:
    r = subprocess.run(
        ["git", "-C", str(REPO), "show", f"{commit}:{rel_path}"],
        capture_output=True,
    )
    return r.stdout if r.returncode == 0 else None


def git_has_commit(commit: str) -> bool:
    r = subprocess.run(
        ["git", "-C", str(REPO), "cat-file", "-e", f"{commit}^{{commit}}"],
        capture_output=True,
    )
    return r.returncode == 0


def measure_wav_samples(path: Path) -> dict:
    """标准库读取 PCM：格式 + 采样峰值 + 削波计数。"""
    with wave.open(str(path), "rb") as w:
        ch = w.getnchannels()
        width = w.getsampwidth()
        rate = w.getframerate()
        nframes = w.getnframes()
        comptype = w.getcomptype()
        raw = w.readframes(nframes)
    info = {
        "channels": ch,
        "sampwidth": width,
        "framerate": rate,
        "frames": nframes,
        "comptype": comptype,
        "duration": nframes / rate if rate else 0.0,
    }
    if width != 2 or comptype != "NONE":
        info.update({"peak_dbfs": None, "clipping_samples": None})
        return info
    samples = array.array("h")
    samples.frombytes(raw)
    if sys.byteorder == "big":
        samples.byteswap()
    if not samples:
        info.update({"peak_dbfs": None, "clipping_samples": 0})
        return info
    max_abs = max(max(samples), -min(samples))
    info["peak_dbfs"] = 20.0 * math.log10(max_abs / 32768.0) if max_abs > 0 else -math.inf
    info["clipping_samples"] = sum(1 for s in samples if s >= 32767 or s <= -32768)
    return info


def ffprobe_audio(path: Path) -> dict:
    r = run_cmd(
        [
            "ffprobe", "-v", "error", "-select_streams", "a:0",
            "-show_entries",
            "stream=codec_name,sample_rate,channels,bits_per_sample,duration:format=duration,format_name",
            "-of", "json", str(path),
        ]
    )
    if r.returncode != 0:
        return {"error": (r.stderr or "").strip()[:300]}
    data = json.loads(r.stdout or "{}")
    stream = (data.get("streams") or [{}])[0]
    fmt = data.get("format") or {}
    return {
        "codec_name": stream.get("codec_name"),
        "sample_rate": stream.get("sample_rate"),
        "channels": stream.get("channels"),
        "bits_per_sample": stream.get("bits_per_sample"),
        "duration": float(stream.get("duration") or fmt.get("duration") or 0.0),
        "format_name": fmt.get("format_name"),
    }


def ffmpeg_ebur128(path: Path) -> dict:
    """可选：用 ffmpeg ebur128=peak=true 测积分响度与 True Peak。"""
    if not shutil.which("ffmpeg"):
        return {"available": False}
    r = run_cmd(
        [
            "ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
            "-filter_complex", "ebur128=peak=true", "-f", "null", "-",
        ]
    )
    err = r.stderr or ""
    lufs = re.findall(r"I:\s+(-?[\d.]+)\s+LUFS", err)
    peaks = re.findall(r"Peak:\s+(-?[\d.]+)\s+dBFS", err)
    if not lufs or not peaks:
        return {"available": True, "error": "could not parse ebur128 output"}
    return {
        "available": True,
        "integrated_lufs": float(lufs[-1]),
        "true_peak_dbfs": float(peaks[-1]),
    }


def fmt_float(v, digits: int = 2) -> str:
    if v is None:
        return "n/a"
    if isinstance(v, float) and math.isinf(v):
        return "-inf"
    return f"{v:.{digits}f}"


def approx(a, b, tol: float = 1e-6) -> bool:
    try:
        return abs(float(a) - float(b)) <= tol
    except (TypeError, ValueError):
        return False


# ---------------------------------------------------------------------------
# 验证各节
# ---------------------------------------------------------------------------


def section_a(rpt: Report):
    rpt.section("A", "音频文件（sound/weapons/）：存在 / 格式 / 时长 / 峰值 / 削波 / 字节一致性")

    rows: list[list[str]] = []
    all_ok = True
    for fname, exp in EXPECTED_WAVS.items():
        path = SOUND_DIR / "weapons" / fname
        code = f"A/{fname}"

        # A1 存在
        if not path.exists():
            rpt.fail("A1", f"{fname} 不存在：{path}")
            all_ok = False
            continue
        rpt.ok("A1", f"{fname} 存在于 sound/weapons/（{path.stat().st_size} bytes）")

        # A2 格式（ffprobe + stdlib wave）
        pr = ffprobe_audio(path)
        sm = measure_wav_samples(path)
        fmt_ok = (
            pr.get("codec_name") == "pcm_s16le"
            and str(pr.get("sample_rate")) == "44100"
            and pr.get("channels") == 2
            and pr.get("bits_per_sample") == 16
            and sm.get("channels") == 2
            and sm.get("sampwidth") == 2
            and sm.get("framerate") == 44100
            and sm.get("comptype") == "NONE"
        )
        rpt.check(
            fmt_ok,
            "A2",
            f"{fname} 格式 pcm_s16le / 44100 Hz / 2ch / 16-bit",
            f"ffprobe: codec={pr.get('codec_name')} rate={pr.get('sample_rate')} ch={pr.get('channels')} bits={pr.get('bits_per_sample')} container={pr.get('format_name')}\n"
            f"wave:   channels={sm.get('channels')} sampwidth={sm.get('sampwidth')} rate={sm.get('framerate')} frames={sm.get('frames')} comptype={sm.get('comptype')}",
        )

        # A3 字节一致性（与 .local 集成源、期望 sha256、manifest）
        act_sha = sha256_file(path)
        sha_ok = act_sha == exp["sha256"]
        detail_lines = [f"sha256: {act_sha}"]
        src_ok = None
        src = exp["source"]
        if src.exists():
            src_sha = sha256_file(src)
            src_ok = src_sha == act_sha
            detail_lines.append(
                f"集成源 {src.relative_to(REPO)}: {src_sha} -> {'一致' if src_ok else '不一致'}"
            )
        else:
            detail_lines.append(f"集成源不存在（{src.relative_to(REPO)}），仅校验硬编码 sha256")
        mf_ok = None
        if MANIFEST_PATH.exists():
            try:
                manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
                mout = manifest["outputs"][exp["manifest_key"]]["measured"]
                mf_ok = (
                    mout.get("sha256") == exp["sha256"]
                    and approx(mout.get("duration_s"), exp["duration"], 1e-6)
                    and approx(mout.get("integrated_lufs"), exp["integrated_lufs"], 0.05)
                    and approx(mout.get("true_peak_dbfs"), exp["true_peak_dbfs"], 0.05)
                )
                detail_lines.append(
                    "manifest measured: "
                    f"sha256={mout.get('sha256')} dur={mout.get('duration_s')} "
                    f"LUFS={mout.get('integrated_lufs')} TP={mout.get('true_peak_dbfs')} "
                    f"-> {'一致' if mf_ok else '不一致'}"
                )
            except Exception as exc:  # noqa: BLE001
                mf_ok = False
                detail_lines.append(f"manifest 解析失败: {exc}")
        # 字节一致性总判定：sha 必须一致；源存在时必须一致；manifest 存在时必须一致
        a3_ok = sha_ok and (src_ok is not False) and (mf_ok is not False)
        if not a3_ok:
            all_ok = False
        rpt.check(a3_ok, "A3", f"{fname} 字节与集成源/manifest 一致（未重编码）", "\n".join(detail_lines))

        # A4 时长
        dur = sm["duration"]
        dur_ok = approx(dur, exp["duration"], 0.01) and approx(pr.get("duration"), exp["duration"], 0.01)
        rpt.check(
            dur_ok,
            "A4",
            f"{fname} 时长 {dur:.6f}s ≈ 期望 {exp['duration']:.6f}s",
            f"wave: {dur:.6f}s ({sm['frames']} frames @ {sm['framerate']} Hz); ffprobe: {pr.get('duration')}",
        )

        # A5 采样峰值与削波
        peak = sm.get("peak_dbfs")
        clip = sm.get("clipping_samples")
        peak_ok = peak is not None and peak <= -1.0 and clip == 0
        rpt.check(
            peak_ok,
            "A5",
            f"{fname} 采样峰值 {fmt_float(peak)} dBFS ≤ -1.0 dBFS，削波采样 {clip}",
            f"期望采样峰值 {exp['sample_peak_dbfs']} dBFS；绝对峰值 |sample| ≤ 32767 计数={clip}",
        )

        # A6 LUFS / True Peak
        eb = ffmpeg_ebur128(path)
        if not eb.get("available"):
            rpt.warn("A6", f"{fname} 跳过 LUFS/True Peak（ffmpeg 不可用）")
        elif eb.get("error"):
            rpt.warn("A6", f"{fname} LUFS/True Peak 解析失败：{eb['error']}")
        else:
            lufs = eb["integrated_lufs"]
            tp = eb["true_peak_dbfs"]
            eb_ok = approx(lufs, exp["integrated_lufs"], 0.3) and tp <= -1.0 and approx(tp, exp["true_peak_dbfs"], 0.3)
            rpt.check(
                eb_ok,
                "A6",
                f"{fname} 积分响度 {lufs:.1f} LUFS / True Peak {tp:.1f} dBFS",
                f"期望 {exp['integrated_lufs']} LUFS / {exp['true_peak_dbfs']} dBFS（容差 ±0.3 LU / ±0.3 dB）",
            )

        rows.append([
            fname,
            f"{dur:.4f}",
            fmt_float(peak),
            fmt_float(eb.get("true_peak_dbfs")),
            fmt_float(eb.get("integrated_lufs"), 1),
            str(clip),
            act_sha[:12],
        ])

    if rows:
        header = ["file", "dur(s)", "peak", "TP", "LUFS", "clip", "sha256[:12]"]
        widths = [max(len(str(r[i])) for r in [header] + rows) for i in range(len(header))]
        table = ["  ".join(str(header[i]).ljust(widths[i]) for i in range(len(header)))]
        table.append("  ".join("-" * w for w in widths))
        for r in rows:
            table.append("  ".join(str(r[i]).ljust(widths[i]) for i in range(len(header))))
        rpt.info("A7", "WAV 测量汇总", "\n".join(table))
    return all_ok


def section_b(rpt: Report, mod_sounds, mod_effects, vanilla_sounds, vanilla_effects):
    rpt.section("B", "sound/spth_pw_rgs_nova.asset：sound / soundeffect 定义与字段")

    path = REPO / NEW_SOUND_ASSET
    if not path.exists():
        rpt.fail("B1", f"缺少文件 {NEW_SOUND_ASSET}")
        return False
    try:
        tree = parse_file(path)
    except Exception as exc:  # noqa: BLE001
        rpt.fail("B1", f"{NEW_SOUND_ASSET} 解析失败：{exc}")
        return False

    sound_blocks = [b for b in tree.subblocks if b.key == "sound"]
    effect_blocks = [b for b in tree.subblocks if b.key == "soundeffect"]
    local_sounds: dict[str, Block] = {}
    local_effects: dict[str, Block] = {}
    for b in sound_blocks:
        nm = b.value("name")
        if nm:
            local_sounds.setdefault(nm, b)
    for b in effect_blocks:
        nm = b.value("name")
        if nm:
            local_effects.setdefault(nm, b)

    ok = True
    b1_ok = (
        len(sound_blocks) == len(EXPECTED_SOUNDS)
        and len(effect_blocks) == len(EXPECTED_SOUNDEFFECTS)
        and set(local_sounds) == set(EXPECTED_SOUNDS)
        and set(local_effects) == set(EXPECTED_SOUNDEFFECTS)
    )
    ok &= rpt.check(
        b1_ok,
        "B1",
        f"{NEW_SOUND_ASSET} 可解析：含 {len(sound_blocks)} 个 sound、{len(effect_blocks)} 个 soundeffect，名称与预期一致",
        f"sounds: {sorted(local_sounds)}\nsoundeffects: {sorted(local_effects)}",
    )

    # B2 sound.file 存在
    file_lines = []
    b2_ok = True
    for sname, exp in EXPECTED_SOUNDS.items():
        blk = local_sounds.get(sname)
        if blk is None:
            b2_ok = False
            file_lines.append(f"{sname}: 未定义")
            continue
        fval = blk.value("file")
        exists = bool(fval) and (SOUND_DIR / fval).is_file()
        b2_ok &= exists
        file_lines.append(f"{sname}.file = {fval!r} -> sound/{fval} {'存在' if exists else '缺失'}")
    ok &= rpt.check(b2_ok, "B2", "3 个 sound.file 均存在（相对 sound/）", "\n".join(file_lines))

    # B3 sound 字段
    b3_lines = []
    b3_ok = True
    for sname, exp in EXPECTED_SOUNDS.items():
        blk = local_sounds.get(sname)
        if blk is None:
            b3_ok = False
            b3_lines.append(f"{sname}: 未定义")
            continue
        fval = blk.value("file")
        vol = blk.value("volume")
        prio = blk.value("priority")
        good = (
            fval == exp["file"]
            and approx(vol, exp["volume"], 1e-9)
            and str(prio) == str(exp["priority"])
        )
        b3_ok &= good
        b3_lines.append(
            f"{sname}: file={fval!r} volume={vol} priority={prio} "
            f"（期望 file={exp['file']!r} volume={exp['volume']} priority={exp['priority']}）"
            f" -> {'OK' if good else 'MISMATCH'}"
        )
    ok &= rpt.check(b3_ok, "B3", "sound 条目 volume=1.0、priority=3000（近层/重炮/远层，对齐 vanilla titan/railgun 开火）与预期一致", "\n".join(b3_lines))

    # B4 soundeffect 字段
    b4_lines = []
    b4_ok = True
    for ename, exp in EXPECTED_SOUNDEFFECTS.items():
        blk = local_effects.get(ename)
        if blk is None:
            b4_ok = False
            b4_lines.append(f"{ename}: 未定义")
            continue
        problems = []
        # sounds 列表
        got_sounds: list[str] = []
        for sb in blk.blocks("sounds"):
            got_sounds.extend(sb.values("sound"))
        if got_sounds != exp["sounds"]:
            problems.append(f"sounds={got_sounds} != {exp['sounds']}")
        # 标量字段
        table = blk.scalar_dict()
        for key, ev in exp["scalars"].items():
            av = table.get(key)
            if key in ("volume", "fade_out"):
                if not approx(av, ev, 1e-9):
                    problems.append(f"{key}={av!r} != {ev!r}")
            else:
                if (av or "").strip().lower() != str(ev).strip().lower():
                    problems.append(f"{key}={av!r} != {ev!r}")
        # 区间字段
        for key, ev in exp["ranges"].items():
            sub = blk.first_block(key)
            if sub is None:
                problems.append(f"缺少 {key}")
                continue
            got = [x for x, _ln in sub.bare]
            try:
                got_f = [float(x) for x in got]
            except ValueError:
                problems.append(f"{key} 不是数值列表: {got}")
                continue
            if len(got_f) != len(ev) or any(not approx(a, b, 1e-9) for a, b in zip(got_f, ev)):
                problems.append(f"{key}={got_f} != {ev}")
        b4_ok &= not problems
        b4_lines.append(
            f"{ename}: falloff={table.get('falloff')} max_audible={table.get('max_audible')} "
            f"volume={table.get('volume')} sounds={got_sounds} -> "
            + ("OK" if not problems else "MISMATCH: " + "; ".join(problems))
        )
    ok &= rpt.check(b4_ok, "B4", "3 个 soundeffect 的 falloff/is3d/loop/max_audible/volume/随机化/fade_out/sounds 与预期一致", "\n".join(b4_lines))

    # B5 无重名（mod 内 + vanilla）
    dup_problems = []
    for sname in EXPECTED_SOUNDS:
        mod_defs = mod_sounds.get(sname, [])
        if len(mod_defs) != 1 or mod_defs[0].src != NEW_SOUND_ASSET:
            dup_problems.append(f"sound {sname}: mod 定义 {[(d.src, d.line) for d in mod_defs]}")
        if sname in vanilla_sounds:
            dup_problems.append(f"sound {sname}: 与 vanilla sound 重名")
    for ename in EXPECTED_SOUNDEFFECTS:
        mod_defs = mod_effects.get(ename, [])
        if len(mod_defs) != 1 or mod_defs[0].src != NEW_SOUND_ASSET:
            dup_problems.append(f"soundeffect {ename}: mod 定义 {[(d.src, d.line) for d in mod_defs]}")
        if ename in vanilla_effects:
            dup_problems.append(f"soundeffect {ename}: 与 vanilla soundeffect 重名")
    ok &= rpt.check(
        not dup_problems,
        "B5",
        "新 sound/soundeffect 名称在 mod 内唯一，且不与 vanilla 重名",
        "\n".join(dup_problems) if dup_problems else "mod: 各 1 处定义（本文件）；vanilla: 无同名",
    )

    # B6 category 不注册
    cat_path = REPO / "sound" / "spth_category.asset"
    cat_text = cat_path.read_text(encoding="utf-8-sig", errors="replace") if cat_path.exists() else ""
    cat_tree = parse_file(cat_path) if cat_path.exists() else None
    cat_names: list[str] = []
    if cat_tree is not None:
        for blk in walk_blocks(cat_tree):
            if blk.key == "category":
                for sb in blk.blocks("soundeffects"):
                    cat_names.extend(x for x, _ln in sb.bare)
    hits = [n for n in list(EXPECTED_SOUNDEFFECTS) if n in cat_names or n in cat_text]
    ok &= rpt.check(
        not hits,
        "B6",
        "未注册进 sound/spth_category.asset（与现有自定义武器音效一致，避免改变已有 Weapon 压缩器成员）",
        f"spth_category.asset 中命中的新 soundeffect: {hits}" if hits else "category 列表与全文均未出现 spth_pw_rgs_nova_*",
    )
    return ok


def section_c(rpt: Report, mod_entities, mod_effects, mod_pdx, mod_particles,
              vanilla_entities, check_vanilla_entities: bool):
    rpt.section("C", "gfx/models/combat_items/spth_pw_rgs_nova.asset：light/heavy muzzle 实体与 state_time")

    path = REPO / NEW_ENTITY_ASSET
    if not path.exists():
        rpt.fail("C1", f"缺少文件 {NEW_ENTITY_ASSET}")
        return False
    try:
        tree = parse_file(path)
    except Exception as exc:  # noqa: BLE001
        rpt.fail("C1", f"{NEW_ENTITY_ASSET} 解析失败：{exc}")
        return False

    entity_blocks = [b for b in tree.subblocks if b.key == "entity"]
    local_entities: dict[str, Block] = {}
    for b in entity_blocks:
        nm = b.value("name")
        if nm:
            local_entities.setdefault(nm, b)
    ok = True
    c1_ok = (
        len(entity_blocks) == 2
        and set(local_entities) == set(EXPECTED_ENTITIES)
        and not any("windup" in n for n in local_entities)
    )
    ok &= rpt.check(
        c1_ok,
        "C1",
        f"{NEW_ENTITY_ASSET} 含恰好 2 个 entity（light/heavy muzzle；不新增 windup），名称与预期一致",
        f"entities: {sorted(local_entities)}",
    )

    # C2 结构 + C3 粒子 + C4 声音事件
    c2_lines, c3_lines, c4_lines = [], [], []
    c2_ok = c3_ok = c4_ok = True
    # 记录每个实体挂载的 soundeffect 列表
    entity_soundeffects: dict[str, list[str]] = {}
    particle_to_check: list[str] = []
    for ename, exp in EXPECTED_ENTITIES.items():
        blk = local_entities.get(ename)
        if blk is None:
            c2_ok = c3_ok = c4_ok = False
            c2_lines.append(f"{ename}: 未定义")
            continue
        ds = blk.value("default_state")
        gf = blk.value("get_state_from_parent")
        scale = blk.value("scale")
        states = blk.blocks("state")
        issues = []
        if ds != "attack":
            issues.append(f"default_state={ds!r}")
        if (gf or "").lower() != "no":
            issues.append(f"get_state_from_parent={gf!r}")
        if not approx(scale, exp["scale"], 1e-9):
            issues.append(f"scale={scale!r}")
        if len(states) != 1:
            issues.append(f"state 数量={len(states)}")
        st = states[0] if states else None
        state_time = None
        if st is not None:
            if st.value("name") != "attack":
                issues.append(f"state.name={st.value('name')!r}")
            if (st.value("looping") or "").lower() != "no":
                issues.append(f"looping={st.value('looping')!r}")
            if st.value("next_state") is not None:
                issues.append(f"next_state={st.value('next_state')!r}")
            st_val = st.value("state_time")
            try:
                state_time = float(st_val) if st_val is not None else None
            except ValueError:
                state_time = None
            if state_time is None or not approx(state_time, exp["state_time"], 1e-9):
                issues.append(f"state_time={st_val!r}")
        c2_ok &= not issues
        c2_lines.append(
            f"{ename}: default_state={ds} get_state_from_parent={gf} state_time={state_time} "
            f"looping={st.value('looping') if st else None} scale={scale} -> "
            + ("OK" if not issues else "MISMATCH: " + "; ".join(issues))
        )

        # 事件解析
        got_particle = None
        got_particle_time = None
        got_keep = None
        got_soundeffects: list[str] = []
        got_sound_trigger_once: list[tuple[str, str | None, str | None]] = []
        if st is not None:
            for ev in st.blocks("event"):
                p = ev.value("particle")
                if p is not None:
                    got_particle = p
                    got_particle_time = ev.value("time")
                    got_keep = ev.value("keep_particle")
                    particle_to_check.append(p)
                for sblk in ev.blocks("sound"):
                    se = sblk.value("soundeffect")
                    if se:
                        got_soundeffects.append(se)
                        got_sound_trigger_once.append((se, ev.value("trigger_once"), ev.value("time")))
        entity_soundeffects[ename] = got_soundeffects

        p_issues = []
        if got_particle != exp["particle"]:
            p_issues.append(f"particle={got_particle!r} != {exp['particle']!r}")
        if not approx(got_particle_time, 0.0, 1e-9):
            p_issues.append(f"particle.time={got_particle_time!r} != 0")
        if (got_keep or "").lower() != "yes":
            p_issues.append(f"keep_particle={got_keep!r} != yes")
        c3_ok &= not p_issues
        c3_lines.append(
            f"{ename}: particle={got_particle} time={got_particle_time} keep_particle={got_keep} -> "
            + ("OK" if not p_issues else "MISMATCH: " + "; ".join(p_issues))
        )

        s_issues = []
        if set(got_soundeffects) != set(exp["soundeffects"]) or len(got_soundeffects) != len(exp["soundeffects"]):
            s_issues.append(f"soundeffects={got_soundeffects} != {exp['soundeffects']}")
        for se, trig, tm in got_sound_trigger_once:
            if (trig or "").lower() != "yes":
                s_issues.append(f"{se}: trigger_once={trig!r} != yes")
            if tm is not None and not approx(tm, 0.0, 1e-9):
                s_issues.append(f"{se}: time={tm!r}（开火主音不应延迟）")
            if se not in mod_effects:
                s_issues.append(f"{se}: soundeffect 未定义")
            elif se not in EXPECTED_SOUNDEFFECTS:
                s_issues.append(f"{se}: 非预期 soundeffect")
        c4_ok &= not s_issues
        c4_lines.append(
            f"{ename}: soundevents={got_soundeffects} trigger_once={[t for _s, t, _tm in got_sound_trigger_once]} -> "
            + ("OK" if not s_issues else "MISMATCH: " + "; ".join(s_issues))
        )

    ok &= rpt.check(c2_ok, "C2", "实体结构：default_state=attack、get_state_from_parent=no、单状态 attack（looping=no、无 next_state）、state_time=7.0/12.0、scale=0.5", "\n".join(c2_lines))
    ok &= rpt.check(c3_ok, "C3", "粒子事件：sato2_Gungnir_shockwave_effect_small（time=0、keep_particle=yes）", "\n".join(c3_lines))
    ok &= rpt.check(c4_ok, "C4", "声音事件：trigger_once=yes，soundeffect 名称与预期一致且已定义", "\n".join(c4_lines))

    # C3b 粒子资源链（pdxparticle + type -> particle 定义）
    p_issues = []
    p_lines = []
    for pname in sorted(set(particle_to_check)):
        defs = mod_pdx.get(pname, [])
        if not defs:
            p_issues.append(f"{pname}: 未在 mod gfx/**/*.gfx 的 pdxparticle 中定义")
            p_lines.append(f"{pname}: 缺失")
            continue
        for ptype, src in defs:
            type_ok = bool(ptype) and ptype in mod_particles
            if not type_ok:
                p_issues.append(f"{pname}: pdxparticle type={ptype!r} 未找到对应 particle 定义（{src}）")
            p_lines.append(
                f"{pname}: pdxparticle={src} type={ptype!r} -> particle {'存在' if type_ok else '缺失'}"
            )
    ok &= rpt.check(not p_issues, "C5", "实体引用的粒子在 mod 内有 pdxparticle 定义，且其 type 指向存在的 particle 资源", "\n".join(p_lines))

    # C6 state_time > 所挂音频最长时长（动态从 soundeffect -> sound -> WAV 解析）
    c6_lines = []
    c6_ok = True
    for ename, exp in EXPECTED_ENTITIES.items():
        st_val = exp["state_time"]
        st = local_entities.get(ename)
        if st is not None:
            sblocks = st.blocks("state")
            if sblocks:
                sv = sblocks[0].value("state_time")
                if sv is not None:
                    try:
                        st_val = float(sv)
                    except ValueError:
                        pass
        attached = entity_soundeffects.get(ename, [])
        durs: list[tuple[str, str, float]] = []
        for se in attached:
            for edef in mod_effects.get(se, []):
                for snd in edef.sounds:
                    snd_defs = SOUND_LOOKUP.get(snd, [])
                    for sd in snd_defs:
                        if sd.file:
                            wav_path = SOUND_DIR / sd.file
                            if wav_path.exists():
                                try:
                                    d = measure_wav_samples(wav_path)["duration"]
                                except Exception:  # noqa: BLE001
                                    d = 0.0
                                durs.append((se, snd, d))
        max_d = max((d for _se, _snd, d in durs), default=0.0)
        good = bool(durs) and st_val > max_d
        c6_ok &= good
        detail = ", ".join(f"{se}->{snd}({d:.3f}s)" for se, snd, d in durs) or "未解析到音频"
        c6_lines.append(
            f"{ename}: state_time={st_val:.3f}s > max({detail})={max_d:.3f}s，余量 {st_val - max_d:.3f}s -> "
            + ("OK" if good else "FAIL")
        )
    ok &= rpt.check(c6_ok, "C6", "state_time 大于所挂全部音频时长（light: 7.0 > max(2.898, 5.5)；heavy: 12.0 > max(9.927, 5.5)）", "\n".join(c6_lines))

    # C7 无重名（mod + vanilla）
    c7_issues = []
    for ename in EXPECTED_ENTITIES:
        mod_defs = mod_entities.get(ename, [])
        if len(mod_defs) != 1 or mod_defs[0].src != NEW_ENTITY_ASSET:
            c7_issues.append(f"{ename}: mod 定义 {[(d.src, d.line) for d in mod_defs]}")
        if check_vanilla_entities and ename in vanilla_entities:
            c7_issues.append(f"{ename}: 与 vanilla entity 重名")
    ok &= rpt.check(
        not c7_issues,
        "C7",
        "新实体名称在 mod 内唯一，且不与 vanilla entity 重名"
        + ("" if check_vanilla_entities else "（已跳过 vanilla entity 扫描）"),
        "\n".join(c7_issues) if c7_issues else "mod: 各 1 处定义（本文件）；vanilla: 无同名",
    )
    return ok


# 在 section_c 中动态填充：sound 名 -> SoundDef 列表
SOUND_LOOKUP: dict[str, list[SoundDef]] = {}


def section_d(rpt: Report, baseline: str, mod_entities, vanilla_entities):
    rpt.section("D", "gfx/projectiles/thxl_weapons.txt：仅 3 行绑定 / windup 未动 / 影响面")

    path = REPO / THXL
    if not path.exists():
        rpt.fail("D1", f"缺少文件 {THXL}")
        return False
    cur_bytes = path.read_bytes()
    ok = True

    # D1 逐行对比 baseline
    base_bytes = git_show_blob(baseline, THXL) if baseline else None
    if base_bytes is None:
        rpt.fail("D1", f"无法从 baseline commit {baseline} 读取 {THXL}（可用 --base 指定）")
        ok = False
    else:
        base_lines = base_bytes.split(b"\r\n")
        cur_lines = cur_bytes.split(b"\r\n")
        eol_ok = cur_bytes.count(b"\r\n") == cur_bytes.count(b"\n") == base_bytes.count(b"\r\n")
        diff_lines = []
        max_len = max(len(base_lines), len(cur_lines))
        for idx in range(max_len):
            bl = base_lines[idx] if idx < len(base_lines) else None
            cl = cur_lines[idx] if idx < len(cur_lines) else None
            if bl != cl:
                diff_lines.append((idx + 1, bl, cl))
        expected_ok = (
            len(diff_lines) == len(EXPECTED_LINE_EDITS)
            and {ln for ln, _b, _c in diff_lines} == set(EXPECTED_LINE_EDITS)
            and eol_ok
            and len(base_lines) == len(cur_lines)
        )
        line_report = []
        for ln, bl, cl in diff_lines:
            line_report.append(
                f"L{ln}:\n  - {bl.decode('utf-8', 'replace') if bl is not None else '<none>'}\n"
                f"  + {cl.decode('utf-8', 'replace') if cl is not None else '<none>'}"
            )
            if ln in EXPECTED_LINE_EDITS:
                exp_old, exp_new = EXPECTED_LINE_EDITS[ln]
                if bl != exp_old.encode("utf-8") or cl != exp_new.encode("utf-8"):
                    expected_ok = False
                    line_report.append("    ^ 与预期 old/new 不一致")
        if expected_ok:
            rpt.ok(
                "D1",
                f"仅 {len(diff_lines)} 行改动，位于第 {sorted(ln for ln, _b, _c in diff_lines)} 行；其余行（含 windup）逐字节不变，CRLF 行尾/行数保持",
                "\n".join(line_report),
            )
        else:
            ok = False
            rpt.fail(
                "D1",
                f"改动不符合预期：差异行 {sorted(ln for ln, _b, _c in diff_lines)}（期望 {sorted(EXPECTED_LINE_EDITS)}），CRLF 保持={eol_ok}，行数 {len(base_lines)}->{len(cur_lines)}",
                "\n".join(line_report),
            )
        # 校验第 7/51/1020 行 windup 未动
        windup_ok = (
            cur_lines[6] == b'\twindup_entity = "spth_gungnir_windup_entity"'
            and cur_lines[50] == b'\twindup_entity = "spth_gungnir_windup_entity"'
            and cur_lines[1019] == b'\twindup_entity = "spth_gungnir_windup_entity"'
        )
        ok &= rpt.check(windup_ok, "D2", "三处 windup 行（7/51/1020）保持共享 spth_gungnir_windup_entity 未动")

    # D3 哈希与 git diff --check
    cur_sha = sha256_file(path)
    base_sha = hashlib.sha256(base_bytes).hexdigest() if base_bytes is not None else None
    hash_ok = cur_sha == THXL_SHA256_FINAL and (base_sha is None or base_sha == THXL_SHA256_BASELINE)
    ok &= rpt.check(
        hash_ok,
        "D3",
        "thxl_weapons.txt 内容哈希与预期最终/baseline 值一致",
        f"current sha256: {cur_sha}（期望 {THXL_SHA256_FINAL}）\n"
        f"baseline sha256: {base_sha}（期望 {THXL_SHA256_BASELINE}）",
    )

    # git diff --stat / --check
    r_stat = run_cmd(["git", "-C", str(REPO), "diff", "--stat", "--", THXL])
    stat_out = (r_stat.stdout or "").strip()
    stat_ok = ("3 insertions(+), 3 deletions(-)" in stat_out) or ("3 insertions(+)" in stat_out and "3 deletions(-)" in stat_out)
    r_check_crlf = run_cmd(
        ["git", "-C", str(REPO), "-c", "core.whitespace=cr-at-eol", "diff", "--check", "--", THXL]
    )
    crlf_ok = r_check_crlf.returncode == 0 and not (r_check_crlf.stdout or "").strip()
    # 原始 diff --check（不忽略 CR）：仓库未配置 cr-at-eol，CRLF 文件会报 "trailing whitespace"；
    # 允许且仅允许 3 个改动行上的 CR-at-EOL 提示（行的实际内容不以空格/Tab 结尾）。
    r_check_raw = run_cmd(["git", "-C", str(REPO), "diff", "--check", "--", THXL])
    raw_out = (r_check_raw.stdout or "") + (r_check_raw.stderr or "")
    raw_notices: list[tuple[int, str]] = []
    for m in re.finditer(r"thxl_weapons\.txt:(\d+): (.*)", raw_out):
        raw_notices.append((int(m.group(1)), m.group(2).strip()))
    raw_ok = True
    for ln, kind in raw_notices:
        if ln not in EXPECTED_LINE_EDITS or kind != "trailing whitespace.":
            raw_ok = False
    # 进一步确认真实内容无行尾空白（去掉 CR 后）
    cur_text_lines = cur_bytes.decode("utf-8-sig", errors="replace").split("\r\n")
    for ln in EXPECTED_LINE_EDITS:
        if ln <= len(cur_text_lines) and cur_text_lines[ln - 1] != cur_text_lines[ln - 1].rstrip():
            raw_ok = False
    d4_ok = stat_ok and crlf_ok and raw_ok
    detail = (
        f"git diff --stat: {stat_out or '(empty)'}\n"
        f"git -c core.whitespace=cr-at-eol diff --check: rc={r_check_crlf.returncode} {(r_check_crlf.stdout or '').strip() or 'clean'}\n"
        f"raw git diff --check notices: {raw_notices or 'none'} "
        f"（CRLF 文件未配置 core.whitespace=cr-at-eol 时会对 3 个新增行报 CR-at-EOL；已确认非真实行尾空白）"
    )
    ok &= rpt.check(d4_ok, "D4", "git diff 仅 3+/3-；cr-at-eol 下 diff --check 干净；raw 告警仅限 3 个改动行的 CRLF 假阳性", detail)

    # D5 解析当前 thxl: 3 个 projectile 绑定 + 共享引用计数
    try:
        thxl_tree = parse_file(path)
    except Exception as exc:  # noqa: BLE001
        rpt.fail("D5", f"{THXL} 解析失败：{exc}")
        return False
    projs = [b for b in thxl_tree.subblocks if b.key.startswith("projectile_gfx_")]
    proj_by_name: dict[str, Block] = {}
    dup_projs = []
    for b in projs:
        nm = b.value("name")
        if nm in proj_by_name:
            dup_projs.append(nm)
        if nm:
            proj_by_name[nm] = b

    d5_lines = []
    d5_ok = True
    for pname, exp in EXPECTED_PROJECTILES.items():
        blk = proj_by_name.get(pname)
        if blk is None:
            d5_ok = False
            d5_lines.append(f"{pname}: 未找到 projectile_gfx 块")
            continue
        mz = blk.value("muzzle_flash_entity")
        wu = blk.value("windup_entity")
        good = mz == exp["muzzle"] and wu == exp["windup"]
        d5_ok &= good
        d5_lines.append(
            f"{pname}: muzzle={mz} windup={wu} -> {'OK' if good else 'MISMATCH'}"
        )
    ok &= rpt.check(d5_ok, "D5", "3 个 projectile_gfx 的 muzzle 指向新实体、windup 仍为共享实体", "\n".join(d5_lines))

    # D6 共享引用计数
    counts: dict[str, int] = {}
    for nm, blk in proj_by_name.items():
        mz = blk.value("muzzle_flash_entity")
        wu = blk.value("windup_entity")
        if mz:
            counts[f"muzzle:{mz}"] = counts.get(f"muzzle:{mz}", 0) + 1
        if wu:
            counts[f"windup:{wu}"] = counts.get(f"windup:{wu}", 0) + 1
    expected_counts = {
        f"muzzle:{SHARED_MUZZLE}": 5,
        f"muzzle:{NEW_LIGHT_MUZZLE}": 1,
        f"muzzle:{NEW_HEAVY_MUZZLE}": 2,
        f"windup:{SHARED_WINDUP}": 11,
        f"windup:{SPARK_WINDUP}": 2,
    }
    count_ok = all(counts.get(k, 0) == v for k, v in expected_counts.items())
    count_lines = [
        f"{k}: {counts.get(k, 0)}（期望 {v}）" for k, v in expected_counts.items()
    ]
    any_other_new = {
        k: v for k, v in counts.items()
        if k.startswith(("muzzle:spth_pw_rgs_nova", "windup:spth_pw_rgs_nova"))
    }
    extra_new_ok = set(any_other_new) <= set(expected_counts)
    count_ok &= extra_new_ok
    count_ok &= not dup_projs
    ok &= rpt.check(
        count_ok,
        "D6",
        "共享实体引用计数不变（旧 muzzle=5、Gungnir windup=11、Spark windup=2）；新 muzzle light=1 / heavy=2；无重复 projectile_gfx",
        "\n".join(count_lines) + (f"\n意外新引用: {any_other_new}" if not extra_new_ok else "")
        + (f"\n重复 projectile_gfx: {dup_projs}" if dup_projs else ""),
    )

    # D7 受影响 projectile_gfx 的 entity 引用均存在
    all_entities = dict(mod_entities)
    for k, v in vanilla_entities.items():
        all_entities.setdefault(k, v)
    d7_lines = []
    d7_ok = True
    for pname in EXPECTED_PROJECTILES:
        blk = proj_by_name.get(pname)
        if blk is None:
            d7_ok = False
            continue
        for field_name in ("muzzle_flash_entity", "windup_entity", "entity", "hit_entity", "shield_hit_entity"):
            ent = blk.value(field_name)
            if ent is None:
                continue
            exists = ent in all_entities
            if not exists:
                d7_ok = False
            d7_lines.append(f"{pname}.{field_name} = {ent} -> {'存在' if exists else '缺失'}")
    ok &= rpt.check(d7_ok, "D7", "受影响 projectile_gfx 引用的全部 entity（muzzle/windup/entity/hit_entity/shield_hit_entity）均存在", "\n".join(d7_lines))

    # D8 额外检查 extra_ballistic / titanic_ballistic 仍共享 + forerunner attach 完整
    extra_ok = True
    extra_lines = []
    for pname in ("spth_gungnir_extra_ballistic", "spth_gungnir_titanic_ballistic"):
        blk = proj_by_name.get(pname)
        if blk is None:
            extra_ok = False
            extra_lines.append(f"{pname}: 未找到")
            continue
        good = blk.value("muzzle_flash_entity") == SHARED_MUZZLE and blk.value("windup_entity") == SHARED_WINDUP
        extra_ok &= good
        extra_lines.append(
            f"{pname}: muzzle={blk.value('muzzle_flash_entity')} windup={blk.value('windup_entity')} -> {'保持共享 OK' if good else 'MISMATCH'}"
        )
    # forerunner attach
    forerunner = REPO / "gfx/models/ships/megastructures/spth_precursor_mega/forerunner_key_ship.asset"
    fr_ok = False
    fr_detail = "缺少文件"
    if forerunner.exists():
        fr_text = forerunner.read_text(encoding="utf-8-sig", errors="replace")
        fr_clean = strip_comments(fr_text)
        fr_ok = bool(re.search(r"attach\s*=\s*\{\s*muzzle_root\s*=\s*spth_gungnir_muzzle_flash_entity\s*\}", fr_clean))
        fr_detail = "attach = { muzzle_root = spth_gungnir_muzzle_flash_entity } " + ("存在" if fr_ok else "缺失")
    sh_defs = mod_entities.get(SHARED_MUZZLE, [])
    sh_ok = len(sh_defs) >= 1 and any(d.src == "gfx/models/combat_items/spth_danmuku.asset" for d in sh_defs)
    extra_ok &= fr_ok and sh_ok
    extra_lines.append(fr_detail)
    extra_lines.append(
        f"共享 {SHARED_MUZZLE} 定义: {[(d.src, d.line) for d in sh_defs]} -> {'存在' if sh_ok else '缺失'}"
    )
    ok &= rpt.check(extra_ok, "D8", "预留 Gungnir 弹道（extra/titanic）仍共享实体；巨构 forerunner attach 与共享 muzzle 定义保持可用", "\n".join(extra_lines))

    # D9 影响面模板清单
    refs = find_template_refs(set(EXPECTED_PROJECTILES))
    total = sum(len(v) for v in refs.values())
    impact_lines = []
    impact_ok = total == 12
    for pname in EXPECTED_PROJECTILES:
        got = sorted({k for k, _f, _l in refs[pname]})
        exp = sorted(EXPECTED_TEMPLATE_REFS[pname])
        good = got == exp
        impact_ok &= good
        impact_lines.append(
            f"{pname} -> {len(refs[pname])} 个模板{'（OK）' if good else '（与预期不一致）'}:\n"
            + "\n".join(f"  - {k}  ({f}:{ln})" for k, f, ln in sorted(refs[pname]))
        )
        if not good:
            impact_lines.append(f"  期望: {exp}")
    # 模板是否引用了不存在的 spth_pw_rgs_nova_*（本方案不新增 projectile_gfx）
    extra_refs = find_template_refs({"spth_pw_rgs_nova_ballistic", "spth_pw_rgs_nova_large_ballistic"})
    stale = [k for v in extra_refs.values() for k, _f, _l in v]
    impact_ok &= not stale
    ok &= rpt.check(
        impact_ok,
        "D9",
        f"影响面与预期一致：3 个 projectile_gfx 共影响 {total} 个 weapon 模板（th_gungnir1=2、th_gungnir2=2、spth_gungnir_ballistic=8）",
        "\n".join(impact_lines) + (f"\n残留旧 projectile_gfx 引用: {stale}" if stale else ""),
    )

    # D10 无新增/删除 projectile_gfx：块数量与 baseline 相同
    base_projs = []
    if base_bytes is not None:
        try:
            base_projs = [b for b in parse_bytes(base_bytes).subblocks if b.key.startswith("projectile_gfx_")]
        except Exception:  # noqa: BLE001
            base_projs = []
    d10_ok = bool(base_projs) and len(projs) == len(base_projs)
    ok &= rpt.check(
        d10_ok,
        "D10",
        f"未新增/删除 projectile_gfx：当前 {len(projs)} 个块 = baseline {len(base_projs)} 个块",
        f"当前 blocks: {[b.value('name') for b in projs]}",
    )
    return ok


def section_e(rpt: Report, baseline: str, mod_sounds, mod_effects,
              vanilla_sounds, falloff_names):
    rpt.section("E", "全量闭包 / do-not-touch / 文件规范 / 文档")

    ok = True

    # E1 全量 mod sound 文件闭包
    missing: list[SoundDef] = []
    for name, defs in sorted(mod_sounds.items()):
        for sd in defs:
            if not sd.file:
                missing.append(sd)
                continue
            if not (SOUND_DIR / sd.file).is_file():
                missing.append(sd)
    missing_new = [sd for sd in missing if sd.name not in KNOWN_LEGACY_MISSING_SOUNDS]
    missing_known = [sd for sd in missing if sd.name in KNOWN_LEGACY_MISSING_SOUNDS]
    e1_ok = not missing_new
    ok &= rpt.check(
        e1_ok,
        "E1",
        f"全量 mod sound 文件闭包：除已知遗留 cyberstan {len(missing_known)} 条外无缺失（mod sound 总数 {len(mod_sounds)}）",
        ("新增/未知缺失:\n" + "\n".join(f"  {sd.name} -> sound/{sd.file} ({sd.src}:{sd.line})" for sd in missing_new))
        if missing_new else "无新增缺失；3 个新 sound 文件均存在",
    )
    if missing_known:
        rpt.warn(
            "E2",
            f"已知遗留 cyberstan 缺文件 {len(missing_known)} 条（sound/spth_sound.asset 的 hd2/ 路径 bug + 缺 idle_combat；本任务不修改，见 WEAPON_AUDIO_SYSTEM.md §4）",
            "\n".join(f"  {sd.name} -> sound/{sd.file} ({sd.src}:{sd.line})" for sd in missing_known),
        )

    # E3 soundeffect -> sound 引用闭合；falloff 有效
    unresolved: list[str] = []
    bad_falloff: list[str] = []
    for name, defs in sorted(mod_effects.items()):
        for ed in defs:
            for snd in ed.sounds:
                if snd not in mod_sounds and snd not in vanilla_sounds:
                    unresolved.append(f"{name} -> {snd} ({ed.src}:{ed.line})")
            if ed.falloff and falloff_names and ed.falloff not in falloff_names:
                bad_falloff.append(f"{name} -> {ed.falloff} ({ed.src}:{ed.line})")
    e3_ok = not unresolved and not bad_falloff
    # 显式检查新 soundeffect 的 falloff
    for ename, exp in EXPECTED_SOUNDEFFECTS.items():
        fo = exp["scalars"]["falloff"]
        if falloff_names and fo not in falloff_names:
            e3_ok = False
            bad_falloff.append(f"{ename} -> {fo}（新 soundeffect）")
    ok &= rpt.check(
        e3_ok,
        "E3",
        "全量 mod soundeffect -> sound 引用闭合（mod 或 vanilla），且 falloff 均在 vanilla sound/falloff.asset 中定义",
        (
            "\n".join(f"未定义 sound: {x}" for x in unresolved)
            + ("\n" if unresolved and bad_falloff else "")
            + "\n".join(f"无效 falloff: {x}" for x in bad_falloff)
        )
        if (unresolved or bad_falloff)
        else f"检查 {len(mod_effects)} 个 soundeffect；falloff 集合大小 {len(falloff_names) if falloff_names else 'n/a（未找到游戏目录）'}",
    )

    # E4 do-not-touch 文件与 baseline 一致
    e4_lines = []
    e4_ok = True
    for rel in DO_NOT_TOUCH_FILES:
        cur = (REPO / rel).read_bytes()
        base = git_show_blob(baseline, rel) if baseline else None
        if base is None:
            e4_ok = False
            e4_lines.append(f"{rel}: 无法读取 baseline blob")
            continue
        same = cur == base
        e4_ok &= same
        e4_lines.append(f"{rel}: {'与 baseline 一致' if same else '已改动！'}")
    ok &= rpt.check(
        e4_ok,
        "E4",
        "do-not-touch 文件与 baseline 完全一致（spth_danmuku / spth_sound / spth_category / spth_weapon_sounds / forerunner_key_ship）",
        "\n".join(e4_lines),
    )

    # E5 新文本文件编码/空白/结尾换行；文档存在与引用
    text_files = [NEW_SOUND_ASSET, NEW_ENTITY_ASSET, NEW_VERIFY_SCRIPT, NEW_DOC]
    e5_lines = []
    e5_ok = True
    for rel in text_files:
        p = REPO / rel
        if not p.exists():
            e5_ok = False
            e5_lines.append(f"{rel}: 不存在")
            continue
        raw = p.read_bytes()
        issues = []
        if raw.startswith(b"\xef\xbb\xbf"):
            issues.append("含 UTF-8 BOM")
        if b"\r" in raw:
            issues.append("含 CR/CRLF（新文件应为 LF）")
        if not raw.endswith(b"\n"):
            issues.append("末尾缺少换行")
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            issues.append(f"非 UTF-8: {exc}")
            text = ""
        bad_lines = [
            i + 1 for i, line in enumerate(text.split("\n"))
            if line != line.rstrip(" \t")
        ]
        if bad_lines:
            issues.append(f"行尾空白: {bad_lines[:10]}")
        if issues:
            e5_ok = False
        e5_lines.append(
            f"{rel}: {len(raw)} bytes, {len(text.splitlines())} 行 -> " + ("OK" if not issues else "; ".join(issues))
        )
    ok &= rpt.check(e5_ok, "E5", "新文本文件（2 个 asset、验证脚本、文档）编码/空白/结尾换行规范", "\n".join(e5_lines))

    # E6 文档引用检查
    doc_path = REPO / NEW_DOC
    if doc_path.exists():
        doc_text = doc_path.read_text(encoding="utf-8", errors="replace")
        refs = [
            "WEAPON_AUDIO_SYSTEM.md",
            "HD2_AUDIO_EXTRACTION.md",
            "SOURCE_RESEARCH.md",
            "archive.7z",
            "RAILGUNCHARGE",
            "state_time",
            "回退",
            "充能",
        ]
        missing_refs = [r for r in refs if r not in doc_text]
        ok &= rpt.check(
            not missing_refs,
            "E6",
            "文档 .agent/PW_RGS_NOVA_AUDIO.md 存在并包含关键引用/章节关键词",
            f"缺少: {missing_refs}" if missing_refs else "关键引用齐全",
        )
    else:
        ok &= rpt.check(False, "E6", f"缺少文档 {NEW_DOC}")

    return ok


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="PW RGS Nova audio integration static verification")
    ap.add_argument("--base", default=None, help=f"baseline commit（默认 {BASELINE_COMMIT[:8]}，回退 HEAD）")
    ap.add_argument("--game-dir", default=str(DEFAULT_GAME_DIR), help="vanilla Stellaris 目录")
    ap.add_argument("--report", default=str(DEFAULT_REPORT), help="报告输出路径（'.local/...'；用 '-' 只打印）")
    ap.add_argument("--skip-vanilla-entities", action="store_true", help="跳过 vanilla gfx entity 重名扫描（更快）")
    args = ap.parse_args(argv)

    game_dir = Path(args.game_dir)
    rpt = Report()

    # 选择 baseline
    baseline = args.base
    if baseline is None:
        baseline = BASELINE_COMMIT if git_has_commit(BASELINE_COMMIT) else "HEAD"
    elif not git_has_commit(baseline):
        print(f"[WARN] 指定的 baseline commit 不存在：{baseline}；回退 HEAD", file=sys.stderr)
        baseline = "HEAD"

    rpt.raw("=" * 78)
    rpt.raw("PW RGS Nova 轨道炮音效接入 —— 静态验证报告（task-5）")
    rpt.raw(f"仓库: {REPO}")
    rpt.raw(f"baseline commit: {baseline}")
    rpt.raw(f"生成时间: {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    rpt.raw(f"游戏目录（只读参考）: {game_dir} {'(存在)' if game_dir.exists() else '(不存在，vanilla 相关检查降级)'}")
    rpt.raw("=" * 78)

    # 加载索引
    mod_sounds, mod_effects, mod_categories, mod_sound_errs = load_sound_index(REPO, "mod")
    mod_entities, mod_sound_entity_errs = load_entity_index(REPO, "mod")
    mod_pdx, mod_particles, mod_particle_errs = load_particle_index(REPO)
    projs, proj_errs = load_projectile_index(REPO)
    vanilla_sounds, vanilla_effects, _vcats, van_sound_errs = (
        load_sound_index(game_dir, "vanilla") if game_dir.exists() else ({}, {}, {}, [])
    )
    vanilla_entities, van_ent_errs = (
        load_entity_index(game_dir, "vanilla")
        if game_dir.exists() and not args.skip_vanilla_entities
        else ({}, [])
    )
    falloff_names = load_falloff_names(game_dir) if game_dir.exists() else set()

    SOUND_LOOKUP.clear()
    SOUND_LOOKUP.update(mod_sounds)

    # 解析错误汇总（若存在，标记 WARN；不阻断）
    all_parse_errs = (
        [(f"mod sound: {e}") for e in mod_sound_errs]
        + [(f"mod entity: {e}") for e in mod_sound_entity_errs]
        + [(f"mod particle: {e}") for e in mod_particle_errs]
        + [(f"mod projectile: {e}") for e in proj_errs]
        + [(f"vanilla sound: {e}") for e in van_sound_errs]
        + [(f"vanilla entity: {e}") for e in van_ent_errs]
    )

    # 逐节运行；单节异常不影响其他节
    sections = [
        ("A", lambda: section_a(rpt)),
        ("B", lambda: section_b(rpt, mod_sounds, mod_effects, vanilla_sounds, vanilla_effects)),
        ("C", lambda: section_c(rpt, mod_entities, mod_effects, mod_pdx, mod_particles,
                                vanilla_entities, not args.skip_vanilla_entities)),
        ("D", lambda: section_d(rpt, baseline, mod_entities, vanilla_entities)),
        ("E", lambda: section_e(rpt, baseline, mod_sounds, mod_effects,
                                vanilla_sounds, falloff_names)),
    ]
    for code, fn in sections:
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            import traceback
            rpt.section(code, f"{code} 节执行异常")
            rpt.fail(f"{code}0", f"{code} 节检查因异常中断：{exc!r}", traceback.format_exc().strip())

    rpt.section("F", "解析器与备注")
    rpt.info(
        "F1",
        "Paradox 脚本解析统计（注释/引号/嵌套块安全）",
        f"mod: sounds={len(mod_sounds)} soundeffects={len(mod_effects)} categories={len(mod_categories)} "
        f"entities={len(mod_entities)} pdxparticles={len(mod_pdx)} particles={len(mod_particles)} "
        f"projectiles={len(projs)}\n"
        f"vanilla: sounds={len(vanilla_sounds)} soundeffects={len(vanilla_effects)} "
        f"entities={len(vanilla_entities)} falloffs={len(falloff_names)}",
    )
    if all_parse_errs:
        rpt.warn("F2", f"解析告警/失败 {len(all_parse_errs)} 条", "\n".join(all_parse_errs[:20]))
    else:
        rpt.ok("F2", "全部扫描的 .asset/.gfx/.txt 均解析成功（无解析异常）")
    rpt.info(
        "F3",
        "验证边界",
        "本脚本为静态验证：不启动游戏、不验证游戏内听感/时序/实际混音；"
        "已知遗留 cyberstan 缺文件不在本任务范围；thxl_weapons.txt 为 CRLF 文件，"
        "仓库未配置 core.whitespace=cr-at-eol，故 raw `git diff --check` 会对其新增行报 CR-at-EOL 假阳性（已在 D4 单独说明）。",
    )

    rpt.raw("")
    rpt.raw("-" * 78)
    rpt.raw(
        f"SUMMARY: {rpt.counts['PASS']} passed, {rpt.counts['FAIL']} failed, "
        f"{rpt.counts['WARN']} warned, {rpt.counts['INFO']} info"
    )
    rpt.raw(f"RESULT: {'PASS' if not rpt.failed else 'FAIL'}")
    rpt.raw("-" * 78)

    report_text = "\n".join(rpt.lines) + "\n"
    if args.report != "-":
        out = Path(args.report)
        if not out.is_absolute():
            out = REPO / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(report_text, encoding="utf-8")
        print(report_text, end="")
        print(f"\n[report written to {out}]")
    else:
        print(report_text, end="")
    return 1 if rpt.failed else 0


if __name__ == "__main__":
    sys.exit(main())
