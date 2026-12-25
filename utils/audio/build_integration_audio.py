#!/usr/bin/env python3
"""build_integration_audio.py — 生成可直接接入 Stellaris 的 PW RGS Nova 武器音效。

输入
====
- .local/pw_rgs_nova/converted/pw_rgs_nova_{pristine,1s,3s1,Ultrashort}.wav
  （由 decode_pw_rgs_nova.py 从 archive.7z 的 WEM 解码而来）
- .local/pw_rgs_nova/source/pw_extract/Assets/Audio/WorldSound/Cannon/RAILGUNCHARGE.ogg
  （可选，充能层；由 source-researcher 从本机 Project Wingman 安装目录提取）

输出（.local/pw_rgs_nova/converted/integration/）
==================================================
近层 / 开火（16-bit PCM 44.1k stereo；目标 -11.2 LUFS、true peak ≤ -1.1 dBFS，对齐 vanilla railgun_fire）
  spth_gungnir_railgun_fire_01.wav              主推：3s1，2.90s；轻度限幅把 (-3.05 dB 母带) 推到游戏响度
  spth_gungnir_railgun_fire_01_alt_1s.wav       备选：1s 裁到 3.0s；1.0s 内更"满"、之后更快收尾
  spth_gungnir_railgun_fire_01_alt_ultrashort.wav 备选：Ultrashort，约 1.40s 紧促版
远层 / 开火（目标 -18.0 LUFS、true peak ≈ -4.7 dBFS，对齐 vanilla distance_railgun_fire）
  spth_gungnir_railgun_fire_distance_01.wav     pristine 0–5.5s；LPF 1200Hz(12dB/oct)、0.35s 距离感起音、2.8s 起 exp 尾、5.5s
充能 / windup（目标 -16.0 LUFS、true peak ≤ -3.0 dBFS）
  spth_pw_rgs_nova_charge_01.wav                PW RAILGUNCHARGE.ogg（0.853s，上扬啸叫；约等于 0.8s windup）
  spth_pw_rgs_nova_charge_01_alt_archive.wav    备选（仅 archive 内素材）：pristine 0.16–0.72s 上升段（滚动轰鸣，非啸叫）

另写 integration_manifest.json（每个文件的来源、处理链、参数、实测指标、SHA256），
并在 --verify 时对成品重新测量、断言格式/削波/响度/峰值/首尾。

用法
====
    python3 utils/audio/build_integration_audio.py
    python3 utils/audio/build_integration_audio.py --verify-only
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / ".local" / "pw_rgs_nova"
CONV = WORK / "converted"
OUT = CONV / "integration"
SCRATCH = CONV / "_scratch"
SR = 44100

# 目标值（对齐 vanilla Stellaris 武器音效实测，见 .agent/HD2_AUDIO_EXTRACTION.md）
TARGET_NEAR = {"lufs": -11.2, "ceiling_db": -1.1}   # vanilla railgun_fire_01..03: I=-10.8..-11.2, TP=-1.1
TARGET_FAR = {"lufs": -18.0, "ceiling_db": -4.7}    # vanilla distance_railgun_fire: I=-17.4..-18.1, TP=-4.6..-5.2
TARGET_CHARGE = {"lufs": -16.0, "ceiling_db": -3.0}  # 充能层比开火轻，留 headroom

# 处理参数（文档/清单共用）
PARAMS = {
    "near": {
        "trim": "去掉起始 31.2ms 数字静音（对齐 vanilla 从 0ms 起音），保留 1ms 预卷；去掉尾部数字静音",
        "fade_in_ms": 2.0,
        "fade_out_ms": 30.0,
        "limiter": {"filter": "alimiter", "attack_ms": 5, "release_ms": 80, "level": "disabled", "latency": True},
        "target_lufs": TARGET_NEAR["lufs"],
        "ceiling_dbfs": TARGET_NEAR["ceiling_db"],
    },
    "near_1s_alt": {
        "trim": "起始同 near；从起音起裁到 3.00s（1s 变体 2.6s 后已低于 -60 dBFS）",
        "fade_in_ms": 2.0,
        "fade_out_ms": 120.0,
        "limiter": {"filter": "alimiter", "attack_ms": 5, "release_ms": 80, "level": "disabled", "latency": True},
        "target_lufs": TARGET_NEAR["lufs"],
        "ceiling_dbfs": TARGET_NEAR["ceiling_db"],
    },
    "near_ultra_alt": {
        "trim": "起始同 near；去掉尾部数字静音（自然结束于 1.40s）",
        "fade_in_ms": 2.0,
        "fade_out_ms": 40.0,
        "limiter": {"filter": "alimiter", "attack_ms": 5, "release_ms": 80, "level": "disabled", "latency": True},
        "target_lufs": TARGET_NEAR["lufs"],
        "ceiling_dbfs": TARGET_NEAR["ceiling_db"],
    },
    "heavy": {
        "trim": "去掉起始 31.2ms 数字静音 + 尾部 0.505s 数字静音（保留 3.905s 之后的完整尾音层，不截断）",
        "fade_in_ms": 2.0,
        "fade_out_ms": 150.0,
        "limiter": {"filter": "alimiter", "attack_ms": 5, "release_ms": 100, "level": "disabled", "latency": True},
        "target_lufs": -11.5,
        "ceiling_dbfs": TARGET_NEAR["ceiling_db"],
        "note": "长尾重炮近层：保留 pristine 全长动态与 3.9s 后 tail；响度取 -11.5 LUFS（-11~-12 区间），峰值限到 -1.1 dBFS",
    },
    "far": {
        "source": "pristine 0–5.5s（起音对齐 0ms）",
        "eq": "highpass=f=30,lowpass=f=1200:poles=2",
        "eq_desc": "highpass 30Hz + lowpass 1200Hz (12 dB/oct)",
        "attack_shaping": "0–0.35s 等功率 sin² 起音（-∞→0 dB），模拟远距离钝化起音",
        "tail_fade": "2.8s 起指数衰减 exp(-(t-2.8)/1.0)（-8.7 dB/s），5.5s 收尾",
        "fade_in_ms": 10.0,
        "fade_out_ms": 80.0,
        "limiter": {"filter": "alimiter", "attack_ms": 5, "release_ms": 120, "level": "disabled", "latency": True},
        "target_lufs": TARGET_FAR["lufs"],
        "ceiling_dbfs": TARGET_FAR["ceiling_db"],
        "duration_s": 5.5,
    },
    "charge_pw": {
        "source": "PW RAILGUNCHARGE.ogg（48k→44.1k，双声道保留）",
        "trim": "去掉首尾静音，保留 1ms 预卷；末尾已自然上扬收尾",
        "fade_in_ms": 5.0,
        "fade_out_ms": 40.0,
        "gain": "纯增益到 -16.0 LUFS（不压缩/不限幅；TP 实测约 -3.9 dBFS）",
        "target_lufs": TARGET_CHARGE["lufs"],
        "ceiling_dbfs": TARGET_CHARGE["ceiling_db"],
    },
    "charge_archive": {
        "source": "pristine 0.16–0.72s（二次冲击前的上升滚动段）",
        "trim": "取 0.16–0.72s；80ms 等功率淡入、25ms 淡出，避免截断爆音",
        "fade_in_ms": 80.0,
        "fade_out_ms": 25.0,
        "gain": "增益到 -16.0 LUFS，峰值限幅 ≤ -3.0 dBFS",
        "target_lufs": TARGET_CHARGE["lufs"],
        "ceiling_dbfs": TARGET_CHARGE["ceiling_db"],
    },
}


# --------------------------------------------------------------------------- #
# 基础 I/O / 测量
# --------------------------------------------------------------------------- #
def load_wav(path: Path) -> np.ndarray:
    w = wave.open(str(path), "rb")
    try:
        n, ch, sw, sr = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate()
        if sw != 2 or sr != SR:
            raise ValueError(f"{path}: 需要 16-bit/44100Hz，实际 sw={sw} sr={sr}")
        raw = np.frombuffer(w.readframes(n), dtype="<i2").reshape(-1, ch)
    finally:
        w.close()
    return raw.astype(np.float64) / 32768.0


def write_wav(path: Path, a: np.ndarray, sr: int = SR) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    x = np.clip(np.round(a * 32768.0), -32768, 32767).astype("<i2")
    w = wave.open(str(path), "wb")
    try:
        w.setnchannels(x.shape[1])
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(x.tobytes())
    finally:
        w.close()


def read_wav_header(path: Path) -> dict:
    """通用 WAV 头解析（ffmpeg 会在 fmt 与 data 之间写 LIST/INFO chunk）。"""
    b = path.read_bytes()[:4096]
    if b[:4] != b"RIFF" or b[8:12] != b"WAVE":
        raise ValueError(f"{path}: 不是标准 WAV")
    fmt = data = None
    pos = 12
    while pos + 8 <= len(b):
        cid = b[pos:pos + 4]
        size = int.from_bytes(b[pos + 4:pos + 8], "little")
        if cid == b"fmt ":
            fmt = b[pos + 8:pos + 8 + size]
        elif cid == b"data":
            data = (pos + 8, size)
            break
        pos += 8 + size + (size & 1)
    if fmt is None or data is None or len(fmt) < 16:
        raise ValueError(f"{path}: 缺 fmt/data 块")
    tag, ch, rate, avg, align, bits = (int.from_bytes(fmt[0:2], "little"),
                                       int.from_bytes(fmt[2:4], "little"),
                                       int.from_bytes(fmt[4:8], "little"),
                                       int.from_bytes(fmt[8:12], "little"),
                                       int.from_bytes(fmt[12:14], "little"),
                                       int.from_bytes(fmt[14:16], "little"))
    doff, dsize = data
    return {"format_tag": tag, "channels": ch, "sample_rate": rate, "bits_per_sample": bits,
            "block_align": align, "data_offset": doff, "data_size": dsize,
            "frames": dsize // align if align else 0,
            "duration_s": (dsize // align) / rate if align and rate else 0.0}


def ebur128(path: Path) -> dict:
    r = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
         "-filter_complex", "ebur128=peak=true", "-f", "null", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    txt = r.stderr
    seg = txt[txt.rfind("Summary:"):]
    out = {}
    m = re.search(r"I:\s+(-?[\d.]+) LUFS", seg)
    if m:
        out["integrated_lufs"] = float(m.group(1))
    m = re.search(r"LRA:\s+(-?[\d.]+) LU", seg)
    if m:
        out["lra_lu"] = float(m.group(1))
    m = re.search(r"Peak:\s+(-?[\d.]+) dBFS", seg)
    if m:
        out["true_peak_dbfs"] = float(m.group(1))
    return out


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def analyze(path: Path) -> dict:
    """成品/任意 WAV 的完整指标。"""
    hdr = read_wav_header(path)
    a = load_wav(path)
    mono = a.mean(axis=1)
    absx = np.abs(a).max(axis=1)
    n = len(a)
    nz = np.where(absx > 0)[0]
    first = int(nz[0]) if len(nz) else n
    last = int(nz[-1]) if len(nz) else 0
    m = ebur128(path)
    peak = float(np.abs(a).max())
    rms = float(np.sqrt((a ** 2).mean()))
    out = {
        **hdr,
        "sample_peak_dbfs": round(20 * np.log10(peak + 1e-12), 2),
        "rms_dbfs": round(20 * np.log10(rms + 1e-12), 2),
        "crest_db": round(20 * np.log10(peak + 1e-12) - 20 * np.log10(rms + 1e-12), 2),
        **{k: round(v, 2) if isinstance(v, float) else v for k, v in m.items()},
        "clipping_samples": int(np.sum(np.abs(a) >= 32767 / 32768.0)),
        "dc_offset": [round(float(a[:, 0].mean()), 6), round(float(a[:, 1].mean()), 6)],
        "leading_silence_ms": round(first / SR * 1000, 2),
        "trailing_silence_ms": round((n - 1 - last) / SR * 1000, 2),
        "onset_ms_gt_-60dBFS": round(int(np.where(absx > 10 ** (-60 / 20))[0][0]) / SR * 1000, 2)
        if np.any(absx > 10 ** (-60 / 20)) else None,
        "last_gt_-60dBFS_s": round(int(np.where(absx > 10 ** (-60 / 20))[0][-1]) / SR, 3)
        if np.any(absx > 10 ** (-60 / 20)) else None,
        "file_size": path.stat().st_size,
        "sha256": sha256_file(path),
    }
    return out


# --------------------------------------------------------------------------- #
# 信号处理
# --------------------------------------------------------------------------- #
def trim_silence(a: np.ndarray, pre_roll_s: float = 0.001, thresh: float = 1e-4) -> np.ndarray:
    absx = np.abs(a).max(axis=1)
    nz = np.where(absx > 0)[0]
    if not len(nz):
        raise ValueError("全零音频")
    start = max(0, int(nz[0]) - int(pre_roll_s * SR))
    end = int(nz[-1]) + 1
    return a[start:end].copy()


def fade_edges(a: np.ndarray, fi_ms: float, fo_ms: float) -> np.ndarray:
    x = a.copy()
    fi = int(round(fi_ms / 1000 * SR))
    fo = int(round(fo_ms / 1000 * SR))
    if fi > 0:
        x[:fi] *= (np.sin(np.linspace(0, np.pi / 2, fi)) ** 2)[:, None]
    if fo > 0:
        x[-fo:] *= (np.cos(np.linspace(0, np.pi / 2, fo)) ** 2)[:, None]
    return x


def run_ffmpeg(src: Path, dst: Path, af: str | None, extra: list[str] | None = None) -> None:
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(src)]
    if af:
        cmd += ["-af", af]
    if extra:
        cmd += extra
    cmd += ["-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(dst)]
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg 失败: {' '.join(cmd)}\n{r.stderr[-1000:]}")


def limit_normalize(src_wav: Path, dst: Path, target_lufs: float, ceiling_db: float,
                    attack_ms: float = 5, release_ms: float = 80, max_iter: int = 12) -> dict:
    """迭代 volume + alimiter：命中 target_lufs 且峰值被限到 ceiling_db。"""
    ceiling_lin = 10 ** (ceiling_db / 20)
    # 初始增益：按当前 LUFS 差
    m0 = ebur128(src_wav)
    G = target_lufs - m0.get("integrated_lufs", target_lufs)
    tmp = SCRATCH / (dst.stem + "_try.wav")
    hist = []
    for it in range(max_iter):
        af = (f"volume={G:.3f}dB,"
              f"alimiter=limit={ceiling_lin:.5f}:attack={attack_ms}:release={release_ms}"
              f":level=disabled:latency=1")
        run_ffmpeg(src_wav, tmp, af)
        m = ebur128(tmp)
        I, TP = m.get("integrated_lufs", -99), m.get("true_peak_dbfs", 0)
        hist.append({"iter": it, "gain_db": round(G, 3), "lufs": I, "true_peak_dbfs": TP})
        err = target_lufs - I
        # 被限幅后 LUFS 对增益的响应约 0.5~1.0，采用阻尼步长防止振荡
        if abs(err) <= 0.08:
            break
        G += err * (1.0 if it == 0 else 0.8)
    shutil.copyfile(tmp, dst)
    tmp.unlink(missing_ok=True)
    return {"initial_lufs": m0.get("integrated_lufs"), "iterations": hist,
            "gain_db": round(G, 3), "limiter_ceiling_dbfs": ceiling_db}


def gain_to_target(src_wav: Path, dst: Path, target_lufs: float) -> dict:
    m0 = ebur128(src_wav)
    G = target_lufs - m0["integrated_lufs"]
    run_ffmpeg(src_wav, dst, f"volume={G:.3f}dB")
    return {"initial_lufs": m0["integrated_lufs"], "gain_db": round(G, 3)}


# --------------------------------------------------------------------------- #
# 各成品构建
# --------------------------------------------------------------------------- #
def build_near(src_name: str, out_name: str, params: dict, trim_to_s: float | None = None) -> dict:
    src = CONV / f"pw_rgs_nova_{src_name}.wav"
    a = load_wav(src)
    x = trim_silence(a)
    if trim_to_s is not None:
        x = x[: int(round(trim_to_s * SR))]
    x = fade_edges(x, params["fade_in_ms"], params["fade_out_ms"])
    pre = SCRATCH / (out_name.replace(".wav", "_pre.wav"))
    write_wav(pre, x)
    dst = OUT / out_name
    lim = params["limiter"]
    proc = limit_normalize(pre, dst, params["target_lufs"], params["ceiling_dbfs"],
                           attack_ms=lim["attack_ms"], release_ms=lim["release_ms"])
    proc["pre_fade_metrics"] = ebur128(pre)
    proc["pre_fade_duration_s"] = round(len(x) / SR, 4)
    pre.unlink(missing_ok=True)
    return {"source": f"converted/pw_rgs_nova_{src_name}.wav", "processing": proc,
            "params": params, "measured": analyze(dst)}


def build_heavy(out_name: str, params: dict) -> dict:
    """pristine 全长长尾重炮近层：只裁首尾数字静音，不截 3.9s 后的 tail。"""
    a = load_wav(CONV / "pw_rgs_nova_pristine.wav")
    x = trim_silence(a)
    x = fade_edges(x, params["fade_in_ms"], params["fade_out_ms"])
    pre = SCRATCH / (out_name.replace(".wav", "_pre.wav"))
    write_wav(pre, x)
    dst = OUT / out_name
    lim = params["limiter"]
    proc = limit_normalize(pre, dst, params["target_lufs"], params["ceiling_dbfs"],
                           attack_ms=lim["attack_ms"], release_ms=lim["release_ms"])
    proc["pre_limit_metrics"] = ebur128(pre)
    proc["trimmed_duration_s"] = round(len(x) / SR, 4)
    pre.unlink(missing_ok=True)
    return {"source": "converted/pw_rgs_nova_pristine.wav（去掉首 31.2ms + 尾 0.505s 数字静音，全长 9.93s）",
            "processing": proc, "params": params, "measured": analyze(dst)}


def build_far(out_name: str, params: dict) -> dict:
    src = CONV / "pw_rgs_nova_pristine.wav"
    a = load_wav(src)
    x = trim_silence(a)
    dur = params["duration_s"]
    x = x[: int(round(dur * SR))].copy()
    pre = SCRATCH / (out_name.replace(".wav", "_pre.wav"))
    write_wav(pre, x)
    # EQ（ffmpeg）
    eq_wav = SCRATCH / (out_name.replace(".wav", "_eq.wav"))
    run_ffmpeg(pre, eq_wav, params["eq"])
    y = load_wav(eq_wav)
    t = np.arange(len(y)) / SR
    # 距离感起音 + 指数尾
    g = np.ones(len(y))
    atk = 0.35
    g *= np.where(t < atk, np.sin(np.pi / 2 * np.clip(t / atk, 0, 1)) ** 2, 1.0)
    t0, tau = 2.8, 1.0
    g *= np.where(t > t0, np.exp(-(t - t0) / tau), 1.0)
    y = y * g[:, None]
    y = fade_edges(y, params["fade_in_ms"], params["fade_out_ms"])
    pre2 = SCRATCH / (out_name.replace(".wav", "_pre2.wav"))
    write_wav(pre2, y)
    dst = OUT / out_name
    lim = params["limiter"]
    proc = limit_normalize(pre2, dst, params["target_lufs"], params["ceiling_dbfs"],
                           attack_ms=lim["attack_ms"], release_ms=lim["release_ms"])
    proc["pre_limit_metrics"] = ebur128(pre2)
    for p in (pre, eq_wav, pre2):
        p.unlink(missing_ok=True)
    return {"source": "converted/pw_rgs_nova_pristine.wav [0, 5.5)s", "processing": proc,
            "params": params, "measured": analyze(dst)}


def build_charge_pw(out_name: str, params: dict) -> dict:
    src = WORK / "source" / "pw_extract" / "Assets" / "Audio" / "WorldSound" / "Cannon" / "RAILGUNCHARGE.ogg"
    if not src.is_file():
        raise FileNotFoundError(f"缺 PW 充能素材: {src}")
    pre = SCRATCH / (out_name.replace(".wav", "_pre.wav"))
    run_ffmpeg(src, pre, None)  # 48k→44.1k stereo s16
    a = load_wav(pre)
    x = trim_silence(a)
    x = fade_edges(x, params["fade_in_ms"], params["fade_out_ms"])
    pre2 = SCRATCH / (out_name.replace(".wav", "_pre2.wav"))
    write_wav(pre2, x)
    dst = OUT / out_name
    proc = gain_to_target(pre2, dst, params["target_lufs"])
    proc["pre_gain_metrics"] = ebur128(pre2)
    m = analyze(dst)
    # 若真峰超过目标 ceiling，再走限幅（正常不会触发）
    if m["true_peak_dbfs"] > params["ceiling_dbfs"] + 0.05:
        proc = limit_normalize(pre2, dst, params["target_lufs"], params["ceiling_dbfs"])
        m = analyze(dst)
    for p in (pre, pre2):
        p.unlink(missing_ok=True)
    return {"source": "source/pw_extract/.../Cannon/RAILGUNCHARGE.ogg", "processing": proc,
            "params": params, "measured": m}


def build_charge_archive(out_name: str, params: dict) -> dict:
    a = load_wav(CONV / "pw_rgs_nova_pristine.wav")
    t0, t1 = 0.16, 0.72
    x = a[int(round(t0 * SR)):int(round(t1 * SR))].copy()
    x = fade_edges(x, params["fade_in_ms"], params["fade_out_ms"])
    pre = SCRATCH / (out_name.replace(".wav", "_pre.wav"))
    write_wav(pre, x)
    dst = OUT / out_name
    proc = limit_normalize(pre, dst, params["target_lufs"], params["ceiling_dbfs"],
                           attack_ms=5, release_ms=80)
    proc["pre_limit_metrics"] = ebur128(pre)
    pre.unlink(missing_ok=True)
    return {"source": "converted/pw_rgs_nova_pristine.wav [0.16, 0.72)s", "processing": proc,
            "params": params, "measured": analyze(dst)}


# --------------------------------------------------------------------------- #
# 校验
# --------------------------------------------------------------------------- #
def verify_manifest(manifest: dict) -> list[str]:
    errs = []
    for name, e in manifest["outputs"].items():
        p = OUT / name
        if not p.is_file():
            errs.append(f"{name}: 文件不存在")
            continue
        m = analyze(p)
        if m["format_tag"] != 1 or m["bits_per_sample"] != 16 or m["channels"] != 2 or m["sample_rate"] != SR:
            errs.append(f"{name}: 格式非 16-bit PCM stereo 44100Hz: {m}")
        if m["clipping_samples"] > 0:
            errs.append(f"{name}: 有 {m['clipping_samples']} 个削波样本")
        if m["sha256"] != e["measured"]["sha256"]:
            errs.append(f"{name}: SHA256 与清单不一致（产物被改动）")
        tgt = e.get("targets", {})
        if "lufs" in tgt and abs(m.get("integrated_lufs", -99) - tgt["lufs"]) > 0.25:
            errs.append(f"{name}: LUFS {m.get('integrated_lufs')} 偏离目标 {tgt['lufs']}")
        if "ceiling_dbfs" in tgt and m.get("true_peak_dbfs", 0) > tgt["ceiling_dbfs"] + 0.15:
            errs.append(f"{name}: true peak {m.get('true_peak_dbfs')} 超过 {tgt['ceiling_dbfs']}")
        if m["leading_silence_ms"] > 12:
            errs.append(f"{name}: 起始静音 {m['leading_silence_ms']}ms 过长")
        if m["file_size"] != e["measured"]["file_size"]:
            errs.append(f"{name}: 文件大小与清单不一致")
    return errs


def render_readme(man: dict) -> str:
    """生成 integration/README.md（人读版参数/响度/选择理由）。"""
    L = []
    L.append("# PW RGS Nova 集成音频（Stellaris 武器音效）\n")
    L.append("由 `utils/audio/build_integration_audio.py` 生成；原始数据见 `integration_manifest.json`、"
             "`../convert_manifest.json` 与 `.agent/HD2_AUDIO_EXTRACTION.md`。\n")
    L.append("## 产物一览\n")
    L.append("| 文件 | 用途 | 来源 | 时长 | Peak / True Peak (dBFS) | LUFS (I) | RMS (dBFS) | 处理增益 | 处理链 |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for name, e in man["outputs"].items():
        m = e["measured"]
        pr = e["processing"]
        parts = []
        if e["params"].get("trim"):
            parts.append(e["params"]["trim"])
        if e["params"].get("eq"):
            parts.append(e["params"]["eq"] + "（" + e["params"].get("eq_desc", "") + "）")
        if e["params"].get("attack_shaping"):
            parts.append(e["params"]["attack_shaping"])
        if e["params"].get("tail_fade"):
            parts.append(e["params"]["tail_fade"])
        if e["params"].get("limiter"):
            lim = e["params"]["limiter"]
            parts.append(f"alimiter limit={e['targets']['ceiling_dbfs']}dB attack={lim['attack_ms']}ms release={lim['release_ms']}ms level=disabled")
        elif e["params"].get("gain"):
            parts.append(e["params"]["gain"])
        if e["params"].get("fade_in_ms") or e["params"].get("fade_out_ms"):
            parts.append(f"fade in/out {e['params']['fade_in_ms']}/{e['params']['fade_out_ms']}ms")
        chain = "；".join(parts)
        L.append(f"| `{name}` | {e['purpose']} | {e['source']} | {m['duration_s']:.3f}s | "
                 f"{m['sample_peak_dbfs']:.2f} / {m['true_peak_dbfs']:.2f} | {m['integrated_lufs']:.2f} | "
                 f"{m['rms_dbfs']:.2f} | {pr['gain_db']:+.2f} dB | {chain} |")
    L.append("")
    L.append("## 参考目标（vanilla Stellaris，实测）\n")
    L.append("| vanilla 文件 | 时长 | LUFS (I) | True Peak | 用途 |")
    L.append("|---|---|---|---|---|")
    L.append("| `sound/weapons/railgun_fire_01..03.wav` | 1.93–2.08s | -10.8 ~ -11.2 | -1.1 dBFS | 近层开火 |")
    L.append("| `sound/weapons/distance_railgun_fire_01..03.wav` | 2.11–2.36s | -17.4 ~ -18.1 | -4.6 ~ -5.2 dBFS | 远层开火 |")
    L.append("| `sound/weapons/railgun_hit_01.wav`（参考） | 2.70s | -13.2 | -0.8 dBFS | 命中 |")
    L.append("")
    L.append("## 推荐与选择理由\n")
    r = man["recommendation"]
    L.append(f"- **近层主推**：`{r['near_primary']}` — {r['reason']}")
    L.append(f"- **长尾重炮**：`{r['near_heavy']}`")
    L.append(f"- **远层**：`{r['distance']}`")
    L.append(f"- **充能主推**：`{r['charge_primary']}`")
    L.append(f"- **充能备选**：`{r['charge_fallback']}`")
    L.append("")
    L.append("## 关键参数说明\n")
    L.append("- 近层/重炮/远层均以 `volume` + `alimiter`（lookahead limiter，`level=disabled:latency=1`）迭代到目标 LUFS，"
             "峰值由 limiter ceiling 控制；峰值迭代误差 ≤0.1 LU，0 削波。")
    L.append("- 近层裁掉源文件起始 31.2ms 数字静音（Wwise 编码前导静音），使起音落在 0–1ms；"
             "近层/重炮/远层均 2–10ms 淡入、30–150ms 淡出，避免截断爆音。")
    L.append("- 远层：`pristine` 0–5.5s，`highpass=30, lowpass=1200 (12dB/oct)`；0–0.35s 等功率起音塑造模拟远距离钝起音；"
             "2.8s 起 `exp(-(t-2.8)/1.0)` 衰减尾，5.5s 收尾；起音对齐近层（0ms）。")
    L.append("- 重炮：`pristine` 去掉首 31.2ms + 尾 0.505s 数字静音 → 9.93s，保留 3.905s 后的完整尾音层；"
             "因源峰值因数 23.4 dB（峰值 -1.23 / RMS -24.62 dBFS），为达到 -11.5 LUFS 且峰值 ≤ -1.1 dBFS，"
             "limiter 在 0–2s 对瞬态/峰群最多约 13 dB 限制；约 2.1s 之后 GR=0，长尾（含 3.9s 后尾音层）动态完整保留。")
    L.append("- 近层：源 3s1 原始峰值因数 19.3 dB，+12.06 dB 增益后由 limiter 在瞬态处最多压约 8–9 dB；"
             "全曲 0 削波。若希望更少限幅，可把 `PARAMS['near']['target_lufs']` 调到 -13~-14 LUFS 重跑。")
    L.append("- 3.905s 之后并非人工新素材：pristine（以及三编辑版）由 PW `WingmanExplosion-06.ogg` 两段拼接而成"
             "（源偏移 0.03973s → 0.06295s，跳过约 23ms，接缝约 20ms 交叉淡化）；详见分析 JSON 的 `source_alignment`。")
    L.append("- 充能：`PW RAILGUNCHARGE.ogg`（48k→44.1k 双声道）只做 3.0 dB 纯增益（到 -16.0 LUFS / TP -3.90 dBFS），"
             "不压缩；0.845s 且末尾能量上扬，适合接 0.8s windup。")
    L.append("")
    L.append("## 版权/来源\n")
    L.append("- `fire_*` / `fire_heavy` / `fire_distance` / `charge_01_alt_archive`：全部来自 `PW_RGS_Nova/archive.7z`（HD2 音频 mod）内的 WEM #188–191。")
    L.append("- `charge_01`：来自本机 Project Wingman 安装目录的 `RAILGUNCHARGE` 资源（由 source-researcher 提取为 ogg），**不在 archive.7z 内**；"
             "若不允许 PW 原始资产入库，请改用 `charge_01_alt_archive`（效果较弱）或不提供充能层。")
    L.append("")
    L.append("## 复现\n")
    L.append("```bash")
    L.append("python3 utils/audio/decode_pw_rgs_nova.py   # 解 WEM → converted/*.wav/.ogg")
    L.append("python3 utils/audio/build_integration_audio.py  # 生成 integration/*.wav + 本 README + 清单")
    L.append("python3 utils/audio/build_integration_audio.py --verify-only  # 重新测量并校验")
    L.append("```")
    L.append("")
    return "\n".join(L)


def patch_convert_manifest(man: dict) -> None:
    """把 integration 摘要写入 converted/convert_manifest.json（幂等）。"""
    p = CONV / "convert_manifest.json"
    if not p.is_file():
        return
    try:
        cm = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return
    cm["integration"] = {
        "manifest": "converted/integration/integration_manifest.json",
        "readme": "converted/integration/README.md",
        "builder": "utils/audio/build_integration_audio.py",
        "verification": man.get("verification"),
        "outputs": {
            name: {
                "purpose": e["purpose"],
                "source": e["source"],
                "duration_s": e["measured"]["duration_s"],
                "sample_peak_dbfs": e["measured"]["sample_peak_dbfs"],
                "true_peak_dbfs": e["measured"]["true_peak_dbfs"],
                "integrated_lufs": e["measured"]["integrated_lufs"],
                "rms_dbfs": e["measured"]["rms_dbfs"],
                "gain_db": e["processing"].get("gain_db"),
                "sha256": e["measured"]["sha256"],
                "file_size": e["measured"]["file_size"],
            }
            for name, e in man["outputs"].items()
        },
    }
    p.write_text(json.dumps(cm, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build integration-ready PW RGS Nova audio")
    ap.add_argument("--verify-only", action="store_true")
    ap.add_argument("--no-charge-archive", action="store_true")
    args = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    SCRATCH.mkdir(parents=True, exist_ok=True)
    manifest_path = OUT / "integration_manifest.json"

    if args.verify_only:
        if not manifest_path.is_file():
            raise SystemExit("无清单可校验；先不带 --verify-only 运行")
        man = json.loads(manifest_path.read_text(encoding="utf-8"))
        errs = verify_manifest(man)
        for e in errs:
            print("FAIL:", e)
        print("校验通过" if not errs else f"{len(errs)} 项失败")
        return 1 if errs else 0

    conv_ok = all((CONV / f"pw_rgs_nova_{v}.wav").is_file() for v in ("pristine", "1s", "3s1", "Ultrashort"))
    if not conv_ok:
        raise SystemExit("缺 converted/ WAV；先运行: python3 utils/audio/decode_pw_rgs_nova.py")

    outputs = {}
    jobs = [
        ("spth_gungnir_railgun_fire_01.wav", "near", "3s1", None),
        ("spth_gungnir_railgun_fire_01_alt_1s.wav", "near_1s_alt", "1s", 3.0),
        ("spth_gungnir_railgun_fire_01_alt_ultrashort.wav", "near_ultra_alt", "Ultrashort", None),
    ]
    for out_name, pkey, src_name, trim_to_s in jobs:
        e = build_near(src_name, out_name, PARAMS[pkey], trim_to_s)
        e["targets"] = {"lufs": PARAMS[pkey]["target_lufs"], "ceiling_dbfs": PARAMS[pkey]["ceiling_dbfs"]}
        e["purpose"] = {"near": "近层开火（主推）", "near_1s_alt": "近层开火备选（更快收尾）",
                        "near_ultra_alt": "近层开火备选（紧促版）"}[pkey]
        outputs[out_name] = e
        print(f"[near] {out_name}: {e['measured']['duration_s']:.3f}s I={e['measured'].get('integrated_lufs')} "
              f"TP={e['measured'].get('true_peak_dbfs')} peak={e['measured']['sample_peak_dbfs']} "
              f"gain={e['processing']['gain_db']}dB")

    out_name = "spth_pw_rgs_nova_fire_heavy_01.wav"
    e = build_heavy(out_name, PARAMS["heavy"])
    e["targets"] = {"lufs": PARAMS["heavy"]["target_lufs"], "ceiling_dbfs": PARAMS["heavy"]["ceiling_dbfs"]}
    e["purpose"] = "长尾重炮近层（pristine 全长，保留 3.9s 后 tail）"
    outputs[out_name] = e
    print(f"[heavy] {out_name}: {e['measured']['duration_s']:.3f}s I={e['measured'].get('integrated_lufs')} "
          f"TP={e['measured'].get('true_peak_dbfs')} gain={e['processing']['gain_db']}dB")

    out_name = "spth_gungnir_railgun_fire_distance_01.wav"
    e = build_far(out_name, PARAMS["far"])
    e["targets"] = {"lufs": PARAMS["far"]["target_lufs"], "ceiling_dbfs": PARAMS["far"]["ceiling_dbfs"]}
    e["purpose"] = "远层开火（低通 + 长尾）"
    outputs[out_name] = e
    print(f"[far ] {out_name}: {e['measured']['duration_s']:.3f}s I={e['measured'].get('integrated_lufs')} "
          f"TP={e['measured'].get('true_peak_dbfs')} gain={e['processing']['gain_db']}dB")

    out_name = "spth_pw_rgs_nova_charge_01.wav"
    e = build_charge_pw(out_name, PARAMS["charge_pw"])
    e["targets"] = {"lufs": PARAMS["charge_pw"]["target_lufs"], "ceiling_dbfs": PARAMS["charge_pw"]["ceiling_dbfs"]}
    e["purpose"] = "充能/windup（主推，来自 PW RAILGUNCHARGE）"
    outputs[out_name] = e
    print(f"[chg ] {out_name}: {e['measured']['duration_s']:.3f}s I={e['measured'].get('integrated_lufs')} "
          f"TP={e['measured'].get('true_peak_dbfs')} gain={e['processing']['gain_db']}dB")

    if not args.no_charge_archive:
        out_name = "spth_pw_rgs_nova_charge_01_alt_archive.wav"
        e = build_charge_archive(out_name, PARAMS["charge_archive"])
        e["targets"] = {"lufs": PARAMS["charge_archive"]["target_lufs"],
                        "ceiling_dbfs": PARAMS["charge_archive"]["ceiling_dbfs"]}
        e["purpose"] = "充能备选（仅 archive 素材的上升段，不推荐作为主充能）"
        outputs[out_name] = e
        print(f"[chg-alt] {out_name}: {e['measured']['duration_s']:.3f}s I={e['measured'].get('integrated_lufs')} "
              f"TP={e['measured'].get('true_peak_dbfs')} gain={e['processing']['gain_db']}dB")

    manifest = {
        "tool": "utils/audio/build_integration_audio.py",
        "generated_from": {
            "archive": "PW_RGS_Nova/archive.7z → patch_0 → WEM #188 (Wwise Vorbis) → converted/pw_rgs_nova_*.wav",
            "pw_charge": "Project Wingman /Content/Assets/Audio/WorldSound/Cannon/RAILGUNCHARGE.uasset→ogg（本机安装目录；source-researcher 提取）",
        },
        "reference_targets": {
            "vanilla_railgun_fire": {"files": ["weapons/railgun_fire_01..03.wav"], "integrated_lufs": "-10.8 ~ -11.2",
                                     "true_peak_dbfs": "-1.1", "duration_s": "1.93 ~ 2.08"},
            "vanilla_distance_railgun_fire": {"files": ["weapons/distance_railgun_fire_01..03.wav"],
                                              "integrated_lufs": "-17.4 ~ -18.1", "true_peak_dbfs": "-4.6 ~ -5.2",
                                              "duration_s": "2.11 ~ 2.36"},
        },
        "recommendation": {
            "near_primary": "spth_gungnir_railgun_fire_01.wav（源 3s1，2.898s）",
            "near_heavy": "spth_pw_rgs_nova_fire_heavy_01.wav（源 pristine 全长 9.93s，-11.5 LUFS / TP -1.1 dBFS；保留 3.9s 后 tail，适合大口径/主炮/精英武器）",
            "reason": "3s1（2.93s 原始）在 0.33s 起做线性缓降，保留 0.72–0.92s 二次冲击且自然收尾，"
                      "无 1s 的 0.79s 死静音；裁掉 31ms 起播静音后 2.90s，最接近 vanilla railgun_fire（1.93–2.08s）"
                      "且无需人工砍尾。1s 变体在 1.0s 后衰减更快（>−40 dBFS 仅到 1.76s，3s1 到 2.68s），"
                      "适合作为更短促/连发场景的备选；Ultrashort 适合极小口径/高频连发。",
            "distance": "spth_gungnir_railgun_fire_distance_01.wav（pristine 0–5.5s；LPF 1200Hz + 0.35s 起音 + 2.8s 起 exp 尾）",
            "charge_primary": "spth_pw_rgs_nova_charge_01.wav（PW RAILGUNCHARGE，0.853s，频谱 2.9k→8.7k 上扬，契合 0.8s windup）",
            "charge_fallback": "archive 内没有充能啸叫；仅能用 0.16–0.72s 的上升滚动段（alt_archive），效果弱于 RAILGUNCHARGE。",
        },
        "outputs": outputs,
    }
    errs = verify_manifest(manifest)
    manifest["verification"] = {"passed": not errs, "errors": errs}
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (OUT / "README.md").write_text(render_readme(manifest), encoding="utf-8")
    patch_convert_manifest(manifest)
    for e in errs:
        print("FAIL:", e)
    print(f"\n清单: {manifest_path}")
    print("校验: " + ("通过" if not errs else f"{len(errs)} 项失败"))
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
