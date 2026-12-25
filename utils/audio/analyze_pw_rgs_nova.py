#!/usr/bin/env python3
"""analyze_pw_rgs_nova.py — 四版 PW RGS Nova 音频的响度/能量/裁剪关系分析 + 波形/频谱图。

输入
====
- .local/pw_rgs_nova/converted/pw_rgs_nova_{pristine,1s,3s1,Ultrashort}.wav
- .local/pw_rgs_nova/converted/integration/*.wav（若存在，一起对比）
- 可选参考（存在才用）：
    .local/pw_rgs_nova/source/pw_extract/Assets/Audio/WorldSound/Explosion/WingmanExplosion-06.ogg
    .local/pw_rgs_nova/source/pw_extract/Assets/Audio/WorldSound/Cannon/RAILGUNCHARGE.ogg
    /home/koishi/SteamLibrary/steamapps/common/Stellaris/sound/weapons/{railgun_fire_01,distance_railgun_fire_01}.wav

输出（.local/pw_rgs_nova/converted/analysis/）
=============================================
- analysis.json   全部分析数据
- metrics.csv     四版关键指标表
- summary.md      人读摘要（关键数字、时间线、裁剪关系、推荐）
- waveforms_all.png / waveform_detail_<variant>.png
- envelopes_compare.png
- spectrogram_pristine.png / spectrograms_all.png
- integration_compare.png（若 integration/ 存在）
- energy_timeline.png（pristine 10ms RMS/频带/质心时间线，用于定位充能与开火边界）

用法
====
    python3 utils/audio/analyze_pw_rgs_nova.py
    python3 utils/audio/analyze_pw_rgs_nova.py --no-plots

依赖：python3 + numpy + Pillow（PIL）+ ffmpeg/ffprobe。
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_integration_audio as bia  # noqa: E402

ROOT = bia.ROOT
WORK = bia.WORK
CONV = bia.CONV
ANA = CONV / "analysis"
SR = bia.SR
VARIANTS = ("pristine", "1s", "3s1", "Ultrashort")
SRC_DIR = WORK / "source" / "pw_extract" / "Assets" / "Audio" / "WorldSound"
VANILLA_WEAPONS = Path("/home/koishi/SteamLibrary/steamapps/common/Stellaris/sound/weapons")

# 分析定义的时间线段（依据 10ms/100ms 能量包络、频带能量与 PW 源对齐；脚本仍给出原始测量）
PRISTINE_SECTIONS = [
    # (start, end, key, 中文说明)
    (0.000, 0.0312, "lead_silence", "起播数字静音"),
    (0.0312, 0.200, "blast", "主爆瞬态（起音–主峰–初段衰减）"),
    (0.200, 0.650, "rumble", "低频余震/滚动（能量平台）"),
    (0.650, 0.980, "surge", "二次冲击（0.72/0.78/0.84/0.92s 脉冲群）"),
    (0.980, 3.905, "decay_source", "主衰减（=PW WingmanExplosion-06 片段）"),
    (3.905, 9.958, "tail_layer", "尾音层（=PW 源后段；3.9s 处跳过约 23ms 拼接）"),
    (9.958, 10.463, "tail_silence", "尾部数字静音"),
]
FADE_ZERO_GAIN = 0.70354  # 三编辑版相对 pristine 的基准增益（脚本会实测覆盖）
NEAR_MARKS = [  # 10ms RMS 局部峰（用于标注"击发/冲击"事件）
    (0.0312, "起音"), (0.0785, "主峰"), (0.72, "二次冲击"), (0.78, "脉冲"),
    (0.84, "脉冲"), (0.92, "脉冲"),
]


# --------------------------------------------------------------------------- #
# 绘图基础（Pillow）
# --------------------------------------------------------------------------- #
def _find_font(bold: bool = False) -> str | None:
    cands = [
        "/usr/share/fonts/opentype/noto/NotoSansCJK-%s.ttc" % ("Bold" if bold else "Regular"),
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf" % ("-Bold" if bold else ""),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for c in cands:
        if Path(c).is_file():
            return c
    return None


_FONT_CACHE: dict = {}


def font(size: int, bold: bool = False):
    key = (size, bold)
    if key not in _FONT_CACHE:
        path = _find_font(bold)
        if path:
            try:
                _FONT_CACHE[key] = ImageFont.truetype(path, size, index=0)
            except Exception:
                _FONT_CACHE[key] = ImageFont.load_default()
        else:
            _FONT_CACHE[key] = ImageFont.load_default()
    return _FONT_CACHE[key]


# 语义色板（深色背景）
BG = (18, 20, 26)
PANEL = (26, 29, 38)
GRID = (52, 57, 70)
TEXT = (228, 232, 240)
MUTED = (150, 158, 172)
# 四个变体颜色
VCOL = {
    "pristine": (120, 190, 255),
    "1s": (255, 170, 80),
    "3s1": (130, 230, 140),
    "Ultrashort": (255, 120, 170),
}
ACCENT = (255, 210, 90)
WARN = (255, 110, 110)


class Canvas:
    def __init__(self, w: int, h: int, title: str = "", subtitle: str = ""):
        self.w, self.h = w, h
        self.img = Image.new("RGB", (w, h), BG)
        self.d = ImageDraw.Draw(self.img)
        self.title = title
        self.subtitle = subtitle
        if title:
            self.text(34, 18, title, 26, TEXT, bold=True)
        if subtitle:
            self.text(34, 54, subtitle, 15, MUTED)

    def text(self, x, y, s, size=15, fill=TEXT, bold=False, anchor="la"):
        self.d.text((x, y), s, font=font(size, bold), fill=fill, anchor=anchor)

    def lw(self, x0, y0, x1, y1, fill=GRID, w=1):
        self.d.line((x0, y0, x1, y1), fill=fill, width=w)

    def rect(self, x, y, w, h, fill=None, outline=None, width=1):
        self.d.rectangle((x, y, x + w, y + h), fill=fill, outline=outline, width=width)

    def vline(self, x, y0, y1, fill=GRID, w=1):
        self.d.line((x, y0, x, y1), fill=fill, width=w)

    def save(self, path: Path):
        self.img.save(path)


def _load_wav_f(path: Path) -> np.ndarray:
    return bia.load_wav(path)


def stft_mag(x: np.ndarray, n_fft: int = 4096, hop: int = 441) -> tuple[np.ndarray, np.ndarray]:
    """返回 (freqs, dB magnitude [frames, bins])，dB 相对全局最大值。"""
    win = np.hanning(n_fft)
    if len(x) < n_fft:
        x = np.pad(x, (0, n_fft - len(x)))
    frames = 1 + (len(x) - n_fft) // hop
    idx = np.arange(n_fft)[None, :] + hop * np.arange(frames)[:, None]
    X = np.fft.rfft(x[idx] * win[None, :], axis=1)
    mag = np.abs(X)
    freqs = np.fft.rfftfreq(n_fft, 1 / SR)
    db = 20 * np.log10(mag / (mag.max() + 1e-12) + 1e-12)
    return freqs, db


# 简单热力图（黑→蓝→紫→橙→黄→白）
_STOPS = np.array([
    [0.00, 0, 0, 0], [0.15, 10, 12, 40], [0.32, 40, 24, 110], [0.48, 110, 35, 130],
    [0.62, 190, 60, 90], [0.76, 245, 120, 40], [0.88, 255, 200, 70], [1.00, 255, 255, 235],
], dtype=float)


def heat_rgb(v: np.ndarray) -> np.ndarray:
    """v in [0,1] → uint8 RGB."""
    v = np.clip(v, 0, 1)
    out = np.zeros(v.shape + (3,), dtype=float)
    for i in range(len(_STOPS) - 1):
        a, b = _STOPS[i], _STOPS[i + 1]
        m = (v >= a[0]) & (v <= b[0])
        t = (v[m] - a[0]) / (b[0] - a[0] + 1e-12)
        out[m] = a[1:] + t[:, None] * (b[1:] - a[1:])
    return out.astype(np.uint8)


def logfreq_image(x: np.ndarray, t0: float, t1: float, width: int, height: int,
                  fmin: float = 30.0, fmax: float = 16000.0, db_floor: float = -85.0,
                  n_fft: int = 4096, hop: int = 441) -> np.ndarray:
    """取 [t0,t1] 区间的对数频率谱图，返回 (height,width,3) uint8。"""
    i0, i1 = max(0, int(t0 * SR)), min(len(x), int(t1 * SR))
    seg = x[i0:i1]
    freqs, db = stft_mag(seg, n_fft=n_fft, hop=hop)
    # 时间重采样到 width
    fi = np.linspace(0, db.shape[0] - 1, width)
    # 频率按 log 映射：每行一个频率
    frow = np.geomspace(fmax, fmin, height)
    bi = np.searchsorted(freqs, frow)
    bi = np.clip(bi, 0, len(freqs) - 1)
    # 先按时间线性插值，再取频点
    out = np.zeros((height, width), dtype=float)
    for r in range(height):
        out[r] = np.interp(fi, np.arange(db.shape[0]), db[:, bi[r]])
    v = (out - db_floor) / (-db_floor)
    return heat_rgb(v)


def draw_time_axis(cv: Canvas, x0: int, x1: int, y: int, t0: float, t1: float,
                   ticks: int = 10, label: str = "时间 (s)"):
    for k in range(ticks + 1):
        t = t0 + (t1 - t0) * k / ticks
        x = x0 + (x1 - x0) * k / ticks
        cv.vline(x, y - 4, y + 4, fill=MUTED)
        cv.text(x, y + 7, f"{t:.1f}", 13, MUTED, anchor="ma")
    cv.text((x0 + x1) / 2, y + 28, label, 13, MUTED, anchor="ma")


# --------------------------------------------------------------------------- #
# 分析计算
# --------------------------------------------------------------------------- #
def env_db(x: np.ndarray, win_s: float = 0.01) -> tuple[np.ndarray, np.ndarray]:
    """mono 短时 RMS（dBFS）与窗口中心时间。"""
    mono = x.mean(axis=1)
    hop = int(round(win_s * SR))
    L = len(mono) // hop
    if L == 0:
        return np.array([0.0]), np.array([0.0])
    e = np.sqrt((mono[:L * hop].reshape(L, hop) ** 2).mean(axis=1))
    t = (np.arange(L) + 0.5) * hop / SR
    return 20 * np.log10(e + 1e-12), t


def band_fractions(x: np.ndarray, t0: float | None = None, t1: float | None = None) -> dict:
    i0 = int((t0 or 0) * SR)
    i1 = int(t1 * SR) if t1 else len(x)
    m = x[i0:i1].mean(axis=1)
    if len(m) < 64:
        return {}
    X = np.abs(np.fft.rfft(m * np.hanning(len(m)))) ** 2
    f = np.fft.rfftfreq(len(m), 1 / SR)
    tot = X.sum() + 1e-20
    bands = [(20, 60), (60, 120), (120, 250), (250, 500), (500, 1000), (1000, 2000),
             (2000, 4000), (4000, 8000), (8000, 16000)]
    return {
        f"{lo}-{hi}Hz": round(float(X[(f >= lo) & (f < hi)].sum() / tot), 4)
        for lo, hi in bands
    }


def short_metrics(x: np.ndarray) -> dict:
    mono = x.mean(axis=1)
    absx = np.abs(x).max(axis=1)
    n = len(x)

    def first_gt(thr):
        idx = np.where(absx > thr)[0]
        return round(float(idx[0] / SR), 4) if len(idx) else None

    def last_gt(thr):
        idx = np.where(absx > thr)[0]
        return round(float(idx[-1] / SR), 4) if len(idx) else None

    nz = np.where(absx > 0)[0]
    return {
        "frames": n,
        "duration_s": round(n / SR, 4),
        "first_nonzero_s": round(float(nz[0] / SR), 5) if len(nz) else None,
        "last_nonzero_s": round(float(nz[-1] / SR), 5) if len(nz) else None,
        "leading_zeros": int(nz[0]) if len(nz) else n,
        "trailing_zeros": int(n - 1 - nz[-1]) if len(nz) else n,
        "first_gt_-60dBFS_s": first_gt(10 ** (-60 / 20)),
        "first_gt_-40dBFS_s": first_gt(10 ** (-40 / 20)),
        "first_gt_-20dBFS_s": first_gt(10 ** (-20 / 20)),
        "last_gt_-60dBFS_s": last_gt(10 ** (-60 / 20)),
        "last_gt_-40dBFS_s": last_gt(10 ** (-40 / 20)),
        "last_gt_-30dBFS_s": last_gt(10 ** (-30 / 20)),
        "last_gt_-20dBFS_s": last_gt(10 ** (-20 / 20)),
        "global_peak_time_s": round(float(np.argmax(absx) / SR), 4),
        "lr_corr": round(float(np.corrcoef(x[:, 0], x[:, 1])[0, 1]), 4),
        "dc_l_r": [round(float(x[:, 0].mean()), 6), round(float(x[:, 1].mean()), 6)],
        "band_fractions": band_fractions(x),
    }


def env_peaks(t: np.ndarray, db: np.ndarray, thr: float = -25.0, min_gap_s: float = 0.03) -> list[dict]:
    pk = []
    for i in range(1, len(db) - 1):
        if db[i] >= db[i - 1] and db[i] > db[i + 1] and db[i] > thr:
            if pk and (t[i] - pk[-1]["t"]) < min_gap_s:
                if db[i] > pk[-1]["rms_dbfs"]:
                    pk[-1] = {"t": round(float(t[i]), 3), "rms_dbfs": round(float(db[i]), 2)}
            else:
                pk.append({"t": round(float(t[i]), 3), "rms_dbfs": round(float(db[i]), 2)})
    return pk


def fade_analysis(pristine: np.ndarray, edit: np.ndarray) -> dict:
    """相对 pristine 的增益曲线与 fade 拟合。"""
    p, e = pristine, edit
    i0, i1 = int(0.05 * SR), int(0.30 * SR)
    x, y = p[i0:i1].mean(axis=1), e[i0:i1].mean(axis=1)
    base = float(np.dot(x, y) / np.dot(x, x))
    res = y - base * x
    snr = float(10 * np.log10(np.dot(base * x, base * x) / (np.dot(res, res) + 1e-20)))

    hop = int(0.02 * SR)
    n = min(len(p), len(e))
    L = n // hop
    t = (np.arange(L) + 0.5) * hop / SR
    px = p[:L * hop].mean(axis=1).reshape(L, hop)
    ex = e[:L * hop].mean(axis=1).reshape(L, hop)
    p_rms = np.sqrt((px ** 2).mean(axis=1))
    e_rms = np.sqrt((ex ** 2).mean(axis=1))
    g = (px * ex).sum(axis=1) / ((px ** 2).sum(axis=1) + 1e-20)
    corr = (px * ex).sum(axis=1) / (np.sqrt((px ** 2).sum(axis=1) * (ex ** 2).sum(axis=1)) + 1e-20)
    gn = g / base
    gn[p_rms < 0.001] = 1.0  # 起播数字静音段增益无意义，置 1

    def fit_exp(mask):
        tt, yy = t[mask], gn[mask]
        k, b = np.polyfit(tt, np.log(np.clip(yy, 1e-6, None)), 1)
        t0, tau = -b / k, -1 / k
        pr = np.exp(k * tt + b)
        r2 = 1 - ((yy - pr) ** 2).sum() / (((yy - yy.mean()) ** 2).sum() + 1e-20)
        return {"t0_s": round(float(t0), 4), "tau_s": round(float(tau), 4),
                "slope_db_per_s": round(float(-8.686 / tau), 2), "r2": round(float(r2), 5),
                "n": int(mask.sum())}

    def fit_power(mask):
        tt, yy = t[mask], gn[mask]
        best = (1e9, None)
        for t0c in np.arange(0.20, 1.01, 0.01):
            for t1c in np.arange(t0c + 0.2, 4.7, 0.02):
                u = np.clip((tt - t0c) / (t1c - t0c), 0, 1)
                for pc in np.arange(0.4, 3.01, 0.05):
                    pr = (1 - u) ** pc
                    r = ((yy - pr) ** 2).sum()
                    if r < best[0]:
                        best = (r, (t0c, t1c, pc))
        t0c, t1c, pc = best[1]
        u = np.clip((tt - t0c) / (t1c - t0c), 0, 1)
        pr = (1 - u) ** pc
        r2 = 1 - ((yy - pr) ** 2).sum() / (((yy - yy.mean()) ** 2).sum() + 1e-20)
        return {"t0_s": round(float(t0c), 3), "t1_s": round(float(t1c), 3), "p": round(float(pc), 2),
                "r2": round(float(r2), 5), "n": int(mask.sum())}

    def fit_linear(mask):
        tt, yy = t[mask], gn[mask]
        best = (1e9, None)
        for t0c in np.arange(0.20, 1.01, 0.01):
            for t1c in np.arange(t0c + 0.2, 4.7, 0.02):
                pr = np.clip(1 - (tt - t0c) / (t1c - t0c), 0, 1)
                r = ((yy - pr) ** 2).sum()
                if r < best[0]:
                    best = (r, (t0c, t1c))
        t0c, t1c = best[1]
        pr = np.clip(1 - (tt - t0c) / (t1c - t0c), 0, 1)
        r2 = 1 - ((yy - pr) ** 2).sum() / (((yy - yy.mean()) ** 2).sum() + 1e-20)
        return {"t0_s": round(float(t0c), 3), "t1_s": round(float(t1c), 3), "r2": round(float(r2), 5),
                "n": int(mask.sum())}

    mask = (p_rms > 0.002) & (gn < 0.97) & (gn > 0.01)
    fits = {}
    if mask.sum() >= 6:
        fits["exp"] = fit_exp(mask)
        fits["power_(1-u)^p"] = fit_power(mask)
        fits["linear"] = fit_linear(mask)

    landmarks = {}
    for thr in (0.99, 0.95, 0.9, 0.5, 0.1, 0.01):
        idx = np.where((t > 0.2) & (gn < thr))[0]
        landmarks[f"first_gain_lt_{thr}"] = round(float(t[idx[0]]), 3) if len(idx) else None

    return {
        "baseline_gain": round(base, 5),
        "baseline_gain_db": round(float(20 * np.log10(base)), 3),
        "residual_snr_db_vs_scaled_pristine": round(snr, 2),
        "fits": fits,
        "gain_landmarks": landmarks,
        "gain_curve": {"t": [round(float(v), 3) for v in t[::2]],
                       "gain_rel": [round(float(v), 4) for v in gn[::2]],
                       "corr": [round(float(v), 4) for v in corr[::2]]},
    }


def xcorr_offset(seg: np.ndarray, src: np.ndarray, search: tuple[int, int]) -> tuple[int, float]:
    """在 search 范围内找 seg≈src[offset:offset+len(seg)] 的最佳偏移（粗搜+精搜）。返回 (offset, corr)。"""
    x = seg.mean(axis=1)
    best = (-1, -2.0)
    for off in range(search[0], search[1] + 1, 11):
        if off + len(x) > len(src):
            continue
        y = src[off:off + len(x)].mean(axis=1)
        c = float(np.dot(x, y) / (np.linalg.norm(x) * np.linalg.norm(y) + 1e-20))
        if c > best[1]:
            best = (off, c)
    o = best[0]
    for off in range(max(0, o - 12), o + 13):
        if off + len(x) > len(src):
            continue
        y = src[off:off + len(x)].mean(axis=1)
        c = float(np.dot(x, y) / (np.linalg.norm(x) * np.linalg.norm(y) + 1e-20))
        if c > best[1]:
            best = (off, c)
    return best


def source_alignment(pristine: np.ndarray, variants: dict) -> dict:
    """与 PW WingmanExplosion-06 的两段对齐/接缝/淡出定位（文件存在才做）。

    pristine 并不是源文件的连续前缀：源在约 3.90s 处被跳过约 23ms（0.0397s→0.06295s 偏移），
    接缝处约 20ms 交叉淡化；之后 9.2–10.0s 是 pristine 自己的淡出，10.0s 后数字静音。
    """
    f = SRC_DIR / "Explosion" / "WingmanExplosion-06.ogg"
    if not f.is_file():
        return {"available": False, "note": f"未找到 {f}"}
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-ar", str(SR), "-ac", "2",
                          "-f", "f32le", "-"], stdout=subprocess.PIPE).stdout
    src = np.frombuffer(out, dtype=np.float32).reshape(-1, 2).astype(np.float64)

    segA_t0, segA_t1 = 0.05, 3.50
    segB_t0, segB_t1 = 4.20, 9.00
    segA = pristine[int(segA_t0 * SR):int(segA_t1 * SR)]
    segB = pristine[int(segB_t0 * SR):int(segB_t1 * SR)]
    # 段内偏移 = 该段起点对应源时间；再换算回 pristine t=0 处的源偏移
    offA_seg, cA = xcorr_offset(segA, src, (int((0.039 + segA_t0) * SR) - 150, int((0.039 + segA_t0) * SR) + 150))
    offB_seg, cB = xcorr_offset(segB, src, (int((0.063 + segB_t0) * SR) - 500, int((0.063 + segB_t0) * SR) + 500))
    offA = offA_seg - int(segA_t0 * SR)
    offB = offB_seg - int(segB_t0 * SR)

    hop = int(0.01 * SR)
    tmax = 10.0
    ts, c_a, c_b = [], [], []
    for i in range(0, int(tmax * SR) - hop + 1, hop):
        t = i / SR
        x = pristine[i:i + hop].mean(axis=1)
        nx = np.linalg.norm(x) + 1e-20
        ya = src[offA + i:offA + i + hop].mean(axis=1) if offA + i + hop <= len(src) else None
        yb = src[offB + i:offB + i + hop].mean(axis=1) if offB + i + hop <= len(src) else None
        c_a.append(round(float(np.dot(x, ya) / (nx * (np.linalg.norm(ya) + 1e-20))), 4) if ya is not None else None)
        c_b.append(round(float(np.dot(x, yb) / (nx * (np.linalg.norm(yb) + 1e-20))), 4) if yb is not None else None)
        ts.append(round(t, 2))

    # 接缝：3.5s 之后 A 相关首次跌破 0.7；B 相关首次升破 0.9
    a_fail = next((t for t, c in zip(ts, c_a) if t > 3.5 and c is not None and c < 0.7), None)
    b_ok = next((t for t, c in zip(ts, c_b) if t > 3.5 and c is not None and c > 0.9), None)
    # 接缝细查：2ms 窗二元最小二乘 p ≈ a*srcA + b*srcB，求交叉淡化权重
    hop2 = 88  # 2ms
    xf_pts = []
    for i in range(int(3.86 * SR), int(3.97 * SR), hop2):
        x = pristine[i:i + hop2].mean(axis=1)
        ya = src[offA + i:offA + i + hop2].mean(axis=1)
        yb = src[offB + i:offB + i + hop2].mean(axis=1)
        if len(x) < hop2 or len(ya) < hop2 or len(yb) < hop2:
            continue
        M = np.stack([ya, yb], axis=1)
        ab, *_ = np.linalg.lstsq(M, x, rcond=None)
        tot = abs(ab[0]) + abs(ab[1]) + 1e-20
        xf_pts.append({"t": round(float(i / SR), 4), "w_a": round(float(ab[0]), 3),
                       "w_b": round(float(ab[1]), 3), "share_b": round(float(abs(ab[1]) / tot), 3)})
    # 交叉淡化区间：share_b 从 <0.15 升到 >0.85 的时间范围
    xf_start = next((q["t"] for q in xf_pts if q["share_b"] > 0.1), None)
    xf_end = next((q["t"] for q in xf_pts if q["share_b"] > 0.9), None)
    xf = [xf_start, xf_end] if xf_start is not None and xf_end is not None else None

    # 尾部淡出：pristine 相对 src+offB 的增益（50ms 窗），并拟合线性淡出
    fade_pts = []
    hopf = int(0.05 * SR)
    for i in range(int(8.4 * SR), int(10.0 * SR), hopf):
        x = pristine[i:i + hopf].mean(axis=1)
        y = src[offB + i:offB + i + hopf].mean(axis=1)
        if len(x) < hopf or len(y) < hopf:
            continue
        g = float(np.dot(x, y) / (np.dot(y, y) + 1e-20))
        cc = float(np.dot(x, y) / (np.linalg.norm(x) * np.linalg.norm(y) + 1e-20))
        fade_pts.append({"t": round(i / SR, 3), "gain": round(g, 3), "corr": round(cc, 3)})
    tail_fade_fit = None
    pts = [(q["t"], q["gain"]) for q in fade_pts if 0.03 < q["gain"] < 0.97 and q["corr"] > 0.8]
    if len(pts) >= 5:
        tt = np.array([q[0] for q in pts]); gg = np.array([q[1] for q in pts])
        k, b = np.polyfit(tt, gg, 1)
        t0f, t1f = (1 - b) / k, -b / k
        pred = k * tt + b
        r2 = 1 - ((gg - pred) ** 2).sum() / (((gg - gg.mean()) ** 2).sum() + 1e-20)
        tail_fade_fit = {"t0_s": round(float(t0f), 3), "t1_s": round(float(t1f), 3),
                         "slope_per_s": round(float(k), 3), "r2": round(float(r2), 4)}

    # 整体相关（0–3.8 与 4.0–9.2）
    def seg_corr(seg, off):
        x = seg.mean(axis=1)
        y = src[off:off + len(x)].mean(axis=1)
        return round(float(np.dot(x, y) / (np.linalg.norm(x) * np.linalg.norm(y) + 1e-20)), 4)

    return {
        "available": True,
        "source": str(f.relative_to(ROOT)),
        "source_duration_s": round(len(src) / SR, 3),
        "segment_a": {
            "pristine_range_s": [0.0, 3.90],
            "source_offset_samples": int(offA), "source_offset_s": round(offA / SR, 5),
            "corr_seg": seg_corr(pristine[int(segA_t0 * SR):int(segA_t1 * SR)], offA_seg),
        },
        "segment_b": {
            "pristine_range_s": [3.93, 10.0],
            "source_offset_samples": int(offB), "source_offset_s": round(offB / SR, 5),
            "corr_seg": seg_corr(pristine[int(segB_t0 * SR):int(segB_t1 * SR)], offB_seg),
        },
        "source_skip_ms": round((offB - offA) / SR * 1000, 2),
        "crossfade_window_s": xf,
        "crossfade_points_2ms": xf_pts,
        "corr_10ms": {"t": ts, "corr_a": c_a, "corr_b": c_b},
        "splice_time_s": round((xf[0] + xf[1]) / 2, 3) if xf else a_fail,
        "first_a_corr_lt_0.7_s": a_fail,
        "first_b_corr_gt_0.9_s": b_ok,
        "tail_fade_relative_to_source": fade_pts,
        "tail_fade_fit_linear": tail_fade_fit,
        "conclusion": "pristine = WingmanExplosion-06 两段拼接：源 [0.0397s, ~3.94s] + 约 20ms 交叉淡化 + 源 [0.06295s, ~10.0s]，"
                      "中间跳过约 23ms；约 8.9–9.9s 为 pristine 自身线性淡出；3.9s 后仍是该源的后段，不是另一层素材。",
    }


def analyze_reference(name: str, path: Path, thresholds: dict | None = None) -> dict:
    """参考素材（ogg 或 wav）：用 ffmpeg 解码成 f32le，测量响度/峰值/频谱。"""
    if path.suffix.lower() == ".wav":
        x = _load_wav_f(path)
        eb = bia.ebur128(path)
        frame_n = len(x)
    else:
        out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ar", str(SR), "-ac", "2",
                              "-f", "f32le", "-"], stdout=subprocess.PIPE).stdout
        x = np.frombuffer(out, dtype=np.float32).reshape(-1, 2).astype(np.float64)
        frame_n = len(x)
        # 写临时 wav 供 ebur128 测量
        tmp = ANA / "_ref_tmp.wav"
        bia.write_wav(tmp, x)
        eb = bia.ebur128(tmp)
        tmp.unlink(missing_ok=True)
    peak = float(np.abs(x).max())
    rms = float(np.sqrt((x ** 2).mean()))
    m = {
        "frames": frame_n, "duration_s": round(frame_n / SR, 4),
        "sample_peak_dbfs": round(20 * np.log10(peak + 1e-12), 2),
        "rms_dbfs": round(20 * np.log10(rms + 1e-12), 2),
        "crest_db": round(20 * np.log10(peak + 1e-12) - 20 * np.log10(rms + 1e-12), 2),
        "clipping_samples": int(np.sum(np.abs(x) >= 32767 / 32768.0)),
        **{k: (round(v, 2) if isinstance(v, float) else v) for k, v in eb.items()},
        "short": short_metrics(x),
        "env100_dbfs": [round(float(v), 1) for v in env_db(x, 0.1)[0]],
        "env50_dbfs": [round(float(v), 1) for v in env_db(x, 0.05)[0]],
        "band_fractions": band_fractions(x),
    }
    return {"name": name, "path": str(path), "metrics": m}


def analyze_variant(v: str) -> dict:
    p = CONV / f"pw_rgs_nova_{v}.wav"
    x = _load_wav_f(p)
    m = bia.analyze(p)
    m["short"] = short_metrics(x)
    e10, t10 = env_db(x, 0.01)
    e50, _ = env_db(x, 0.05)
    e100, _ = env_db(x, 0.1)
    m["env10_peaks"] = sorted(env_peaks(t10, e10, thr=-20.0, min_gap_s=0.04),
                              key=lambda d: -d["rms_dbfs"])[:14]
    m["env100_dbfs"] = [round(float(val), 1) for val in e100]
    return {"file": str(p.relative_to(ROOT)), "metrics": m}


# --------------------------------------------------------------------------- #
# 绘图
# --------------------------------------------------------------------------- #
def plot_waveforms_all(data: dict, out: Path):
    W, H = 1600, 980
    cv = Canvas(W, H, "PW RGS Nova 四版波形与能量包络（同一时间轴 0–10.5s）",
                "上=振幅波形（mono min/max，按各版自身归一化显示），下叠 50ms RMS 包络；虚线=各版起播静音结束/主峰，竖带=pristine 结构分段")
    x0, x1 = 110, W - 50
    t0, t1 = 0.0, 10.5
    rows = len(VARIANTS)
    top = 96
    row_h = 190
    for ri, v in enumerate(VARIANTS):
        x = _load_wav_f(CONV / f"pw_rgs_nova_{v}.wav")
        mono = x.mean(axis=1)
        y0 = top + ri * row_h
        ph = 150
        cv.rect(x0, y0, x1 - x0, ph, fill=PANEL)
        # 区域底色（pristine 分段）
        for (s0, s1, key, _desc) in PRISTINE_SECTIONS:
            if key in ("blast", "surge"):
                xa = x0 + (x1 - x0) * (s0 - t0) / (t1 - t0)
                xb = x0 + (x1 - x0) * (min(s1, len(mono) / SR) - t0) / (t1 - t0)
                cv.rect(xa, y0, max(1, xb - xa), ph, fill=(44, 40, 30))
        # 波形 min/max
        n = len(mono)
        for px in range(x0, x1 + 1):
            a = min(n, max(0, int((px - x0) / (x1 - x0) * n)))
            b = min(n, max(0, int((px + 1 - x0) / (x1 - x0) * n)))
            if b <= a:
                continue
            seg = mono[a:b]
            lo, hi = float(seg.min()), float(seg.max())
            ya = y0 + ph / 2 - hi * ph / 2 * 0.92
            yb = y0 + ph / 2 - lo * ph / 2 * 0.92
            cv.lw(px, ya, px, yb, fill=VCOL[v], w=1)
        # RMS 包络 50ms
        e50, t50 = env_db(x, 0.05)
        pts = []
        for tt, dd in zip(t50, e50):
            # 把 -60..0 dBFS 映射到下半区（避免与波形重叠太多），画在 y0+ph*0.95 处向上
            if tt > t1:
                break
            px = x0 + (x1 - x0) * tt / (t1 - t0)
            frac = max(0.0, min(1.0, (dd + 60.0) / 60.0))
            py = y0 + ph - 4 - frac * (ph * 0.30)
            pts.append((px, py))
        if len(pts) > 1:
            cv.d.line(pts, fill=(255, 255, 255), width=2)
        cv.text(x0 + 8, y0 + 6, f"{v}  ({len(x)/SR:.3f}s)", 16, VCOL[v], bold=True)
        # 峰值标记
        m = data["variants"][v]["metrics"]
        gp = m["short"]["global_peak_time_s"]
        px = x0 + (x1 - x0) * gp / (t1 - t0)
        cv.vline(px, y0, y0 + ph, fill=ACCENT, w=1)
        cv.text(px + 4, y0 + 26, f"峰 {gp:.3f}s / {m['sample_peak_dbfs']:.1f} dBFS", 12, ACCENT)
        # 首尾静音标记
        onset = m["short"]["first_gt_-60dBFS_s"]
        if onset:
            pxo = x0 + (x1 - x0) * onset / (t1 - t0)
            cv.vline(pxo, y0, y0 + ph, fill=(120, 200, 120), w=1)
    # 纵向 landmark 线（在 pristine 行与整图）
    for (s0, s1, key, desc) in PRISTINE_SECTIONS:
        if key in ("lead_silence", "tail_silence"):
            continue
        xa = x0 + (x1 - x0) * s0 / (t1 - t0)
        cv.vline(xa, top, top + rows * row_h - 20, fill=(90, 96, 112), w=1)
    draw_time_axis(cv, x0, x1, top + rows * row_h, t0, t1, ticks=10)
    cv.text(x0, H - 50, "竖线分段: 0.031 起音/主爆 | 0.20 余震 | 0.65 二次冲击 | 0.98 主衰减 | 3.905 源拼接/尾音层 | 9.96 结束（详见 energy_timeline.png）", 13, MUTED)
    cv.text(x0, H - 26, "白色曲线=50ms RMS (映射 -60..0 dBFS)；黄线=全局峰值；绿线=起音(>-60dBFS)；暗色竖带=pristine 主爆/二次冲击段", 13, MUTED)
    cv.save(out)


def plot_waveform_detail(v: str, data: dict, out: Path):
    W, H = 1600, 620
    x = _load_wav_f(CONV / f"pw_rgs_nova_{v}.wav")
    dur = len(x) / SR
    m = data["variants"][v]["metrics"]
    cv = Canvas(W, H, f"{v} 波形/包络细节（{dur:.3f}s）",
                f"峰值 {m['sample_peak_dbfs']:.2f} dBFS @ {m['short']['global_peak_time_s']:.3f}s；I={m['integrated_lufs']:.2f} LUFS；"
                f"起音(>-60dBFS) {m['short']['first_gt_-60dBFS_s']}s；末次>-60dBFS {m['short']['last_gt_-60dBFS_s']}s")
    x0, x1 = 80, W - 40
    wy0, wh = 110, 220
    cv.rect(x0, wy0, x1 - x0, wh, fill=PANEL)
    mono = x.mean(axis=1)
    n = len(mono)
    for px in range(x0, x1 + 1):
        a = min(n, max(0, int((px - x0) / (x1 - x0) * n)))
        b = min(n, max(0, int((px + 1 - x0) / (x1 - x0) * n)))
        if b <= a:
            continue
        seg = mono[a:b]
        lo, hi = float(seg.min()), float(seg.max())
        cv.lw(px, wy0 + wh / 2 - hi * wh / 2 * 0.92, px, wy0 + wh / 2 - lo * wh / 2 * 0.92,
              fill=VCOL[v], w=1)
    # 10ms RMS 包络图
    ey0, eh = 390, 150
    cv.rect(x0, ey0, x1 - x0, eh, fill=PANEL)
    e10, t10 = env_db(x, 0.01)
    pts = []
    for tt, dd in zip(t10, e10):
        px = x0 + (x1 - x0) * tt / dur
        frac = max(0.0, min(1.0, (dd + 70.0) / 70.0))
        pts.append((px, ey0 + eh - frac * (eh - 8)))
    if len(pts) > 1:
        cv.d.line(pts, fill=VCOL[v], width=2)
    for dbv in (-10, -20, -30, -40, -50, -60):
        yy = ey0 + eh - max(0.0, min(1.0, (dbv + 70.0) / 70.0)) * (eh - 8)
        cv.lw(x0, yy, x1, yy, fill=GRID, w=1)
        cv.text(x0 - 6, yy, f"{dbv}", 12, MUTED, anchor="rm")
    cv.text(x0 - 6, ey0 - 6, "10ms RMS (dBFS)", 13, MUTED, anchor="lm")
    # 标记（错开高度避免重叠）
    marks = [(m["short"]["first_gt_-60dBFS_s"], "起音", 4), (m["short"]["global_peak_time_s"], "主峰", 22),
             (m["short"]["last_gt_-60dBFS_s"], "末次>-60dBFS", 4)]
    for (tt, lab, dy) in marks:
        if tt is None:
            continue
        px = x0 + (x1 - x0) * tt / dur
        cv.vline(px, wy0, ey0 + eh, fill=ACCENT, w=1)
        anchor = "ra" if tt > dur * 0.8 else "la"
        cv.text(px + (-4 if anchor == "ra" else 4), wy0 + dy, f"{lab} {tt:.3f}s", 12, ACCENT, anchor=anchor)
    # 淡出曲线不在本图重复；见 envelopes_compare.png 下半部分
    draw_time_axis(cv, x0, x1, ey0 + eh + 16, 0.0, dur, ticks=8)
    cv.save(out)


def plot_envelopes_compare(data: dict, out: Path):
    W, H = 1600, 760
    cv = Canvas(W, H, "四版能量包络与裁剪/淡出关系",
                "上：50ms RMS (dBFS) 对比；下：相对 pristine 的增益曲线（20ms 窗最小二乘），展示淡出起点/形状/时长")
    x0, x1 = 90, W - 40
    t1 = 10.5
    # panel 1
    y0, h = 110, 250
    cv.rect(x0, y0, x1 - x0, h, fill=PANEL)
    dmin, dmax = -80, 0
    for dbv in (-10, -20, -30, -40, -50, -60, -70):
        yy = y0 + h - (dbv - dmin) / (dmax - dmin) * (h - 10) - 5
        cv.lw(x0, yy, x1, yy, fill=GRID, w=1)
        cv.text(x0 - 6, yy, f"{dbv}", 12, MUTED, anchor="rm")
    for v in VARIANTS:
        x = _load_wav_f(CONV / f"pw_rgs_nova_{v}.wav")
        e, t = env_db(x, 0.05)
        pts = [(x0 + (x1 - x0) * tt / t1, y0 + h - (max(dmin, min(dmax, dd)) - dmin) / (dmax - dmin) * (h - 10) - 5)
               for tt, dd in zip(t, e) if tt <= t1]
        cv.d.line(pts, fill=VCOL[v], width=2)
    # legend
    lx = x0 + 20
    for v in VARIANTS:
        cv.rect(lx, y0 + 10, 16, 5, fill=VCOL[v])
        cv.text(lx + 22, y0 + 4, v, 13, TEXT)
        lx += 110
    for (s0, s1, key, _d) in PRISTINE_SECTIONS:
        if key in ("lead_silence", "tail_silence"):
            continue
        cv.vline(x0 + (x1 - x0) * s0 / t1, y0, y0 + h, fill=(90, 96, 112), w=1)
    draw_time_axis(cv, x0, x1, y0 + h + 4, 0.0, t1, ticks=10)
    # panel 2: relative gain
    y2, h2 = 430, 240
    cv.rect(x0, y2, x1 - x0, h2, fill=PANEL)
    for gv in (0.0, 0.25, 0.5, 0.75, 1.0):
        yy = y2 + h2 - gv * (h2 - 10) - 5
        cv.lw(x0, yy, x1, yy, fill=GRID, w=1)
        cv.text(x0 - 6, yy, f"{gv:.2f}", 12, MUTED, anchor="rm")
    cv.text(x0 - 6, y2 - 8, "增益/基准", 13, MUTED, anchor="lm")
    for v in ("1s", "3s1", "Ultrashort"):
        g = data["fade"][v]["gain_curve"]
        pts = [(x0 + (x1 - x0) * tt / t1, y2 + h2 - max(0.0, min(1.0, gg)) * (h2 - 10) - 5)
               for tt, gg in zip(g["t"], g["gain_rel"]) if tt <= t1]
        cv.d.line(pts, fill=VCOL[v], width=2)
        lx = x0 + 20 + (("1s", "3s1", "Ultrashort").index(v)) * 200
        cv.rect(lx, y2 + 10, 16, 5, fill=VCOL[v])
        cv.text(lx + 22, y2 + 4, f"{v}  (基准 {data['fade'][v]['baseline_gain_db']:+.2f} dB)", 13, TEXT)
        # fade 起点
        t0 = data["fade"][v]["fits"]["exp"]["t0_s"] if "exp" in data["fade"][v]["fits"] else None
    draw_time_axis(cv, x0, x1, y2 + h2 + 4, 0.0, t1, ticks=10)
    cv.save(out)


def plot_spectrogram_pristine(pristine: np.ndarray, out: Path, source_info: dict | None = None):
    W, H = 1600, 780
    cv = Canvas(W, H, "pristine 频谱图（对数频率 30Hz–16kHz，STFT 4096/441，0–10.5s）",
                "能量几乎全部位于 60–1000Hz；0.03–0.20s 主爆为低频宽带，0.65–0.98s 二次冲击上移到 200–700Hz；3.905s 处为源拼接（跳过约 23ms，尾音层仍是同一 PW 源后段）")
    x0, x1 = 90, W - 50
    y0, h = 100, 540
    img = logfreq_image(pristine.mean(axis=1), 0.0, 10.5, x1 - x0, h, fmin=30, fmax=16000,
                        db_floor=-85.0, n_fft=4096, hop=441)
    cv.img.paste(Image.fromarray(img), (x0, y0))
    cv.rect(x0, y0, x1 - x0, h, outline=(70, 75, 90), width=1)
    # 频率刻度
    for fq in (50, 100, 200, 500, 1000, 2000, 5000, 10000):
        yy = y0 + h - int(np.log(fq / 30.0) / np.log(16000.0 / 30.0) * (h - 1))
        cv.lw(x0 - 6, yy, x0, yy, fill=MUTED)
        cv.text(x0 - 10, yy, f"{fq}", 12, MUTED, anchor="rm")
    cv.text(x0 - 10, y0 - 8, "Hz", 12, MUTED, anchor="lm")
    # 结构线
    for (s0, s1, key, desc) in PRISTINE_SECTIONS:
        if key in ("lead_silence", "tail_silence"):
            continue
        px = x0 + (x1 - x0) * s0 / 10.5
        cv.vline(px, y0, y0 + h, fill=(255, 255, 255), w=1)
    labels = {"blast": ("0.03 主爆", 8), "rumble": ("0.20 余震", 26), "surge": ("0.65 二次冲击", 8),
              "decay_source": ("0.98 衰减", 26), "tail_layer": ("3.905 尾音层(源拼接)", 8)}
    for (s0, s1, key, desc) in PRISTINE_SECTIONS:
        if key in ("lead_silence", "tail_silence"):
            continue
        px = x0 + (x1 - x0) * s0 / 10.5
        if key in labels:
            lab, dy = labels[key]
            cv.text(px + 4, y0 + dy, lab, 14, (255, 255, 255), bold=True)
    draw_time_axis(cv, x0, x1, y0 + h + 6, 0.0, 10.5, ticks=10)
    # 色标
    cb_x, cb_y, cb_w, cb_h = x1 - 230, y0 + 20, 14, 200
    grad = heat_rgb(np.linspace(0, 1, cb_h))[::-1]
    cv.img.paste(Image.fromarray(grad.reshape(cb_h, 1, 3)), (cb_x, cb_y))
    cv.text(cb_x + 20, cb_y - 2, "0 dB", 12, TEXT)
    cv.text(cb_x + 20, cb_y + cb_h - 12, "-85 dB", 12, TEXT)
    cv.save(out)


def plot_spectrograms_all(variants: dict, out: Path):
    W, H = 1600, 900
    cv = Canvas(W, H, "四版频谱图对比（0–10.5s，对数频率 30Hz–16kHz）",
                "短版只是同一波形的淡出；3s1/1s/Ultrashort 均在淡出后进入数字静音")
    x0, x1 = 80, W - 40
    top = 96
    rh = 170
    for ri, v in enumerate(VARIANTS):
        x = variants[v]
        y0 = top + ri * rh
        img = logfreq_image(x.mean(axis=1), 0.0, 10.5, x1 - x0, rh - 28, fmin=30, fmax=16000,
                            db_floor=-85.0, n_fft=2048, hop=441)
        cv.img.paste(Image.fromarray(img), (x0, y0))
        cv.rect(x0, y0, x1 - x0, rh - 28, outline=(70, 75, 90), width=1)
        cv.text(x0 + 8, y0 + 4, f"{v}  ({len(x)/SR:.3f}s)", 14, VCOL[v], bold=True)
        cv.rect(x0 + 8, y0 + 24, 180, 22, fill=(18, 20, 26))
        cv.text(x0 + 12, y0 + 27, f"{len(x)/SR:.3f}s", 13, VCOL[v])
    draw_time_axis(cv, x0, x1, top + 4 * rh - 20, 0.0, 10.5, ticks=10)
    cv.save(out)


def plot_energy_timeline(data: dict, out: Path):
    """pristine 的 10ms RMS、频带能量与谱质心时间线（用于论证充能/开火边界）。"""
    W, H = 1600, 820
    cv = Canvas(W, H, "pristine 能量/频谱时间线（定位充能与开火边界）",
                "上：10ms RMS 与 100ms RMS；中：8 个频带能量占比（4096 点窗/100ms 步进）；下：谱质心与最强频率；竖线=结构边界（3.905s 为源拼接）")
    x = _load_wav_f(CONV / "pw_rgs_nova_pristine.wav")
    mono = x.mean(axis=1)
    x0, x1 = 90, W - 40
    t1 = 10.5
    # panel 1: RMS
    y0, h = 100, 180
    cv.rect(x0, y0, x1 - x0, h, fill=PANEL)
    e10, t10 = env_db(x, 0.01)
    e100, t100 = env_db(x, 0.1)
    for dbv in (-10, -20, -30, -40, -50, -60):
        yy = y0 + h - (dbv + 70) / 70 * (h - 8)
        cv.lw(x0, yy, x1, yy, fill=GRID, w=1)
        cv.text(x0 - 6, yy, f"{dbv}", 12, MUTED, anchor="rm")
    cv.d.line([(x0 + (x1 - x0) * tt / t1, y0 + h - (max(-70, min(0, dd)) + 70) / 70 * (h - 8)) for tt, dd in zip(t10, e10)],
              fill=VCOL["pristine"], width=1)
    cv.d.line([(x0 + (x1 - x0) * tt / t1, y0 + h - (max(-70, min(0, dd)) + 70) / 70 * (h - 8)) for tt, dd in zip(t100, e100)],
              fill=ACCENT, width=3)
    cv.text(x0 + 8, y0 + 6, "10ms RMS（蓝）/ 100ms RMS（黄）", 13, TEXT)
    draw_time_axis(cv, x0, x1, y0 + h + 2, 0, t1, ticks=10)
    # panel 2: band energy stacked area
    y2, h2 = 372, 190
    cv.rect(x0, y2, x1 - x0, h2, fill=PANEL)
    N = 4096
    hop = int(0.1 * SR)
    bands = [(20, 60), (60, 120), (120, 250), (250, 500), (500, 1000), (1000, 2000), (2000, 4000), (4000, 8000)]
    bnames = ["20-60", "60-120", "120-250", "250-500", "500-1k", "1-2k", "2-4k", "4-8k"]
    bcols = [(70, 90, 200), (60, 140, 230), (60, 200, 220), (80, 220, 150), (200, 220, 80),
             (240, 170, 70), (235, 110, 90), (200, 80, 160)]
    fracs = []
    times = []
    win = np.hanning(N)
    for i in range(0, len(mono) - N, hop):
        seg = mono[i:i + N]
        X = np.abs(np.fft.rfft(seg * win)) ** 2
        f = np.fft.rfftfreq(N, 1 / SR)
        tot = X.sum() + 1e-20
        fracs.append([X[(f >= lo) & (f < hi)].sum() / tot for lo, hi in bands])
        times.append((i + N / 2) / SR)
    fracs = np.array(fracs)  # (T, B)
    times = np.array(times)
    # 重采样到像素
    px_t = np.linspace(0, t1, x1 - x0)
    base = np.zeros(len(px_t))
    for bi in range(len(bands)):
        vals = np.interp(px_t, times, fracs[:, bi])
        topy = base + vals
        for px in range(1, len(px_t)):
            xa = x0 + px - 1
            xb = x0 + px
            cv.rect(xa, y2 + h2 - topy[px] * h2, xb - xa + 1,
                    max(1, (topy[px] - base[px]) * h2), fill=bcols[bi])
        base = topy
    # legend（画在面板外侧上方一行的独立条带，避免遮挡面积图）
    cv.rect(x0, y2 - 24, x1 - x0, 20, fill=BG)
    lx = x0 + 8
    for bi, nm in enumerate(bnames):
        cv.rect(lx, y2 - 18, 12, 10, fill=bcols[bi])
        cv.text(lx + 16, y2 - 22, nm, 11, TEXT)
        lx += 92
    cv.text(x1 - 430, y2 - 22, "频带能量占比（0–1 线性堆叠，≥250Hz 以上的中高频占比较小）", 11, MUTED)
    draw_time_axis(cv, x0, x1, y2 + h2 + 2, 0, t1, ticks=10)
    # panel 3: centroid & dominant freq
    y3, h3 = 628, 124
    cv.rect(x0, y3, x1 - x0, h3, fill=PANEL)
    cen, dom = [], []
    for i in range(0, len(mono) - N, hop):
        seg = mono[i:i + N]
        X = np.abs(np.fft.rfft(seg * win)) ** 2
        f = np.fft.rfftfreq(N, 1 / SR)
        tot = X.sum() + 1e-20
        cen.append(float((f * X).sum() / tot))
        mask = f > 40
        dom.append(float(f[mask][np.argmax(X[mask])]))
    cen = np.array(cen)
    dom = np.array(dom)
    # 对数频率 40..1000
    def ymap(fq):
        return y3 + h3 - np.clip((np.log10(np.clip(fq, 40, 1200)) - np.log10(40)) / (np.log10(1200) - np.log10(40)), 0, 1) * (h3 - 8)
    cv.d.line([(x0 + (x1 - x0) * tt / t1, ymap(v)) for tt, v in zip(times, cen)], fill=(120, 190, 255), width=2)
    cv.d.line([(x0 + (x1 - x0) * tt / t1, ymap(v)) for tt, v in zip(times, dom)], fill=(255, 170, 80), width=2)
    for fq in (50, 100, 200, 400, 800):
        yy = ymap(fq)
        cv.lw(x0, yy, x1, yy, fill=GRID, w=1)
        cv.text(x0 - 6, yy, f"{fq}", 12, MUTED, anchor="rm")
    cv.text(x0 + 8, y3 + 4, "谱质心（蓝）/ 最强频率（橙）", 13, TEXT)
    # 边界竖线
    marks = [(0.0312, "起音", 0), (0.65, "二次冲击", -16), (0.98, "衰减", 0),
             (3.905, "尾音层(源拼接)", 0), (9.958, "结束", 0)]
    for tt, lab, dy in marks:
        px = x0 + (x1 - x0) * tt / t1
        cv.vline(px, y0, y3 + h3, fill=(200, 200, 200), w=1)
        cv.text(px + 3, y3 + h3 - 14 + dy, lab, 12, TEXT)
    draw_time_axis(cv, x0, x1, y3 + h3 + 2, 0, t1, ticks=10)
    cv.save(out)


def plot_integration_compare(out: Path):
    int_dir = CONV / "integration"
    if not int_dir.is_dir():
        return
    W, H = 1600, 780
    cv = Canvas(W, H, "集成音频 vs vanilla Stellaris：能量包络对比",
                "近层/重炮/远层/充能成品 50ms RMS；参考 vanilla railgun_fire_01 与 distance_railgun_fire_01")
    x0, x1 = 90, W - 40
    t1 = 10.2
    y0, h = 150, 500
    cv.rect(x0, y0, x1 - x0, h, fill=PANEL)
    for dbv in (-10, -20, -30, -40, -50, -60, -70, -80):
        yy = y0 + h - (dbv + 90) / 90 * (h - 8)
        cv.lw(x0, yy, x1, yy, fill=GRID, w=1)
        cv.text(x0 - 6, yy, f"{dbv}", 12, MUTED, anchor="rm")
    items = [
        (int_dir / "spth_gungnir_railgun_fire_01.wav", "集成 near (3s1)", (130, 230, 140), 3),
        (int_dir / "spth_pw_rgs_nova_fire_heavy_01.wav", "集成 fire_heavy (pristine)", (120, 190, 255), 2),
        (int_dir / "spth_gungnir_railgun_fire_distance_01.wav", "集成 distance", (255, 170, 80), 3),
        (int_dir / "spth_pw_rgs_nova_charge_01.wav", "集成 charge (PW RAILGUNCHARGE)", (255, 120, 170), 3),
    ]
    if (VANILLA_WEAPONS / "railgun_fire_01.wav").is_file():
        items.append((VANILLA_WEAPONS / "railgun_fire_01.wav", "vanilla railgun_fire_01", (200, 200, 200), 1))
        items.append((VANILLA_WEAPONS / "distance_railgun_fire_01.wav", "vanilla distance_railgun_fire_01", (150, 150, 150), 1))
    for p, name, col, lw in items:
        if not p.is_file():
            continue
        x = _load_wav_f(p)
        e, t = env_db(x, 0.05)
        pts = [(x0 + (x1 - x0) * tt / t1, y0 + h - (max(-90, min(0, dd)) + 90) / 90 * (h - 8))
               for tt, dd in zip(t, e) if tt <= t1]
        cv.d.line(pts, fill=col, width=lw)
    # legend（面板上方两行，避免遮挡曲线）
    lx, ly = x0 + 10, 96
    for i, (p, name, col, lw) in enumerate(items):
        if not p.is_file():
            continue
        cv.rect(lx, ly + 5, 20, 6, fill=col)
        cv.text(lx + 28, ly - 4, name, 13, TEXT)
        lx += 260
        if lx > x1 - 240:
            lx = x0 + 10
            ly += 26
    draw_time_axis(cv, x0, x1, y0 + h + 6, 0.0, t1, ticks=10)
    cv.save(out)


# --------------------------------------------------------------------------- #
# 主流程
# --------------------------------------------------------------------------- #
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Analyze PW RGS Nova variants and integration outputs")
    ap.add_argument("--no-plots", action="store_true")
    args = ap.parse_args(argv)
    ANA.mkdir(parents=True, exist_ok=True)

    wavs = {v: _load_wav_f(CONV / f"pw_rgs_nova_{v}.wav") for v in VARIANTS}
    pristine = wavs["pristine"]

    data: dict = {"tool": "utils/audio/analyze_pw_rgs_nova.py", "variants": {}, "fade": {}}
    for v in VARIANTS:
        data["variants"][v] = analyze_variant(v)
    # 编辑关系
    for v in ("1s", "3s1", "Ultrashort"):
        data["fade"][v] = fade_analysis(pristine, wavs[v])

    # 三编辑版共享前缀（逐样本完全一致的长度）
    def common_prefix(a, b):
        n = min(len(a), len(b))
        d = np.abs(a[:n] - b[:n]).max(axis=1)
        idx = np.where(d > 1e-6)[0]
        return int(idx[0]) if len(idx) else n

    data["edit_relation"] = {
        "note": "三编辑版为同一母带/同一 Wwise 编码：0~0.327s PCM 逐样本相同，之后各自按 fade 曲线分叉；"
                "1s 与 Ultrashort 在 0~0.350s 仍相同。pristine 为单独编码（增益比三编辑版高 3.05 dB）。",
        "common_prefix_samples": {
            "1s_vs_3s1": common_prefix(wavs["1s"], wavs["3s1"]),
            "1s_vs_Ultrashort": common_prefix(wavs["1s"], wavs["Ultrashort"]),
            "3s1_vs_Ultrashort": common_prefix(wavs["3s1"], wavs["Ultrashort"]),
        },
        "common_prefix_s": {k: round(v / SR, 4) for k, v in {
            "1s_vs_3s1": common_prefix(wavs["1s"], wavs["3s1"]),
            "1s_vs_Ultrashort": common_prefix(wavs["1s"], wavs["Ultrashort"]),
            "3s1_vs_Ultrashort": common_prefix(wavs["3s1"], wavs["Ultrashort"]),
        }.items()},
    }

    # pristine 分段统计
    sec = []
    for (s0, s1, key, desc) in PRISTINE_SECTIONS:
        i0, i1 = int(s0 * SR), min(len(pristine), int(s1 * SR))
        seg = pristine[i0:i1]
        if len(seg) == 0:
            continue
        m = seg.mean(axis=1)
        rms = float(np.sqrt((m ** 2).mean()))
        sec.append({
            "key": key, "start_s": s0, "end_s": s1, "desc": desc,
            "rms_dbfs": round(20 * np.log10(rms + 1e-12), 2),
            "peak_dbfs": round(20 * np.log10(np.abs(seg).max() + 1e-12), 2),
            "band_fractions": band_fractions(pristine, s0, s1),
        })
    data["pristine_sections"] = sec

    # 与 PW 源对齐
    data["source_alignment"] = source_alignment(pristine, wavs)

    # 参考素材
    refs = {}
    for nm, p in [
        ("wingman_explosion_06", SRC_DIR / "Explosion" / "WingmanExplosion-06.ogg"),
        ("railguncharge", SRC_DIR / "Cannon" / "RAILGUNCHARGE.ogg"),
    ]:
        if p.is_file():
            try:
                refs[nm] = analyze_reference(nm, p)
            except Exception as e:  # pragma: no cover
                refs[nm] = {"name": nm, "error": str(e)}
    for nm, p in [("vanilla_railgun_fire_01", VANILLA_WEAPONS / "railgun_fire_01.wav"),
                  ("vanilla_distance_railgun_fire_01", VANILLA_WEAPONS / "distance_railgun_fire_01.wav")]:
        if p.is_file():
            try:
                refs[nm] = analyze_reference(nm, p)
            except Exception as e:  # pragma: no cover
                refs[nm] = {"name": nm, "error": str(e)}
    data["references"] = refs

    # 集成产物
    int_manifest = CONV / "integration" / "integration_manifest.json"
    if int_manifest.is_file():
        man = json.loads(int_manifest.read_text(encoding="utf-8"))
        data["integration"] = {
            "manifest": "converted/integration/integration_manifest.json",
            "outputs": {k: {"purpose": v["purpose"], "source": v["source"],
                            "measured": {kk: v["measured"][kk] for kk in
                                         ("duration_s", "sample_peak_dbfs", "true_peak_dbfs",
                                          "integrated_lufs", "rms_dbfs", "crest_db",
                                          "clipping_samples", "leading_silence_ms")}}
                        for k, v in man["outputs"].items()},
            "verification": man.get("verification"),
        }

    # 推荐剪辑方案（基于以上测量）
    data["recommendations"] = {
        "fire_near": {
            "primary": "spth_gungnir_railgun_fire_01.wav（3s1 → -11.2 LUFS / TP -1.1 dBFS / 2.898s）",
            "alt_short": "spth_gungnir_railgun_fire_01_alt_1s.wav（1s 裁 3.0s）",
            "alt_ultra": "spth_gungnir_railgun_fire_01_alt_ultrashort.wav（Ultrashort 1.366s）",
            "alt_heavy": "spth_pw_rgs_nova_fire_heavy_01.wav（pristine 9.927s，长尾重炮）",
            "reason": "3s1 在 0.33s 起平缓衰减、保留 0.72–0.92s 二次冲击并自然收尾；无 1s 的 0.79s 死静音；"
                      "裁掉 31ms 起播静音后 2.90s，接近 vanilla railgun_fire 的 1.93–2.08s。",
        },
        "fire_distance": {
            "file": "spth_gungnir_railgun_fire_distance_01.wav（pristine 0–5.5s；LPF 1200Hz；att 0.35s；tail exp τ=1.0s；-18.0 LUFS / TP -4.7 dBFS）",
            "reason": "对齐 vanilla distance_railgun_fire（-17.4~-18.1 LUFS / TP -4.6~-5.2）；5.5s 在要求 4–6s 内，0.35s 起音塑造出远距离钝起音。",
        },
        "charge_windup": {
            "primary": "spth_pw_rgs_nova_charge_01.wav（PW RAILGUNCHARGE，0.845s，-16.0 LUFS / TP -3.9 dBFS）",
            "fallback_archive_only": "spth_pw_rgs_nova_charge_01_alt_archive.wav（pristine 0.16–0.72s 上升滚动段，0.56s；非啸叫、效果弱）",
            "reason": "archive 四版都是单次爆炸/轰鸣，0.031s 即主爆，没有真正的充能啸叫；"
                      "0.16–0.72s 只是能量从约 -22 dBFS 缓慢升到 -14 dBFS 的低频滚动，可作为「蓄势」垫底但缺乏上扬音高。"
                      "PW RAILGUNCHARGE 时长 0.853s、频谱主峰 2.9k→8.7k 上扬、末尾能量最高，天然适合 0.8s windup。",
            "archive_only_alternative": "若必须只用 archive 且要「充能→开火」结构：0.16–0.72s 作 windup（0.56s），"
                                        "0.65–2.90s 作 fire（丢掉 0.03–0.20s 主爆，不推荐）；或直接以 3s1 前 0.72s 作短促蓄势。",
        },
        "timeline": {
            "onset_s": 0.0312, "peak_s": 0.0785, "main_blast": [0.0312, 0.20],
            "rumble": [0.20, 0.65], "second_surge": [0.65, 0.98],
            "source_splice_s": data["source_alignment"].get("splice_time_s"),
            "source_skip_ms": data["source_alignment"].get("source_skip_ms"),
            "audible_end_s": 9.958, "file_end_s": 10.463,
            "charge_candidate_excerpt": [0.16, 0.72],
        },
    }

    # 写 analysis.json
    (ANA / "analysis.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    # metrics.csv
    cols = ["variant", "duration_s", "sample_peak_dbfs", "true_peak_dbfs", "integrated_lufs", "lra_lu",
            "rms_dbfs", "crest_db", "clipping_samples", "first_gt_-60dBFS_s", "last_gt_-60dBFS_s",
            "last_gt_-40dBFS_s", "last_gt_-30dBFS_s", "global_peak_time_s", "leading_zeros", "trailing_zeros", "lr_corr"]
    with (ANA / "metrics.csv").open("w", newline="", encoding="utf-8-sig") as f:
        wr = csv.writer(f)
        wr.writerow(cols)
        for v in VARIANTS:
            m = data["variants"][v]["metrics"]
            sh = m["short"]
            wr.writerow([v, m["duration_s"], m["sample_peak_dbfs"], m.get("true_peak_dbfs"),
                         m.get("integrated_lufs"), m.get("lra_lu"), m["rms_dbfs"], m["crest_db"],
                         m["clipping_samples"], sh["first_gt_-60dBFS_s"], sh["last_gt_-60dBFS_s"],
                         sh["last_gt_-40dBFS_s"], sh["last_gt_-30dBFS_s"], sh["global_peak_time_s"],
                         sh["leading_zeros"], sh["trailing_zeros"], sh["lr_corr"]])

    # 图
    if not args.no_plots:
        plot_waveforms_all(data, ANA / "waveforms_all.png")
        for v in VARIANTS:
            plot_waveform_detail(v, data, ANA / f"waveform_detail_{v}.png")
        plot_envelopes_compare(data, ANA / "envelopes_compare.png")
        plot_spectrogram_pristine(pristine, ANA / "spectrogram_pristine.png", data["source_alignment"])
        plot_spectrograms_all(wavs, ANA / "spectrograms_all.png")
        plot_energy_timeline(data, ANA / "energy_timeline.png")
        plot_integration_compare(ANA / "integration_compare.png")

    # summary.md（摘要，供文档与集成引用）
    md = render_summary(data)
    (ANA / "summary.md").write_text(md, encoding="utf-8")

    # stdout 摘要
    print(f"分析输出: {ANA}")
    print(f"{'variant':11s} {'dur':>7s} {'peak':>7s} {'TP':>7s} {'LUFS':>7s} {'RMS':>7s} {'crest':>6s} {'first>-60':>9s} {'last>-60':>8s} {'last>-40':>8s} {'last>-30':>8s}")
    for v in VARIANTS:
        m = data["variants"][v]["metrics"]
        sh = m["short"]
        print(f"{v:11s} {m['duration_s']:7.3f} {m['sample_peak_dbfs']:7.2f} {m.get('true_peak_dbfs', 0):7.2f} "
              f"{m.get('integrated_lufs', 0):7.2f} {m['rms_dbfs']:7.2f} {m['crest_db']:6.2f} "
              f"{sh['first_gt_-60dBFS_s']:9.4f} {sh['last_gt_-60dBFS_s']:8.3f} {sh['last_gt_-40dBFS_s']:8.3f} {sh['last_gt_-30dBFS_s']:8.3f}")
    for v in ("1s", "3s1", "Ultrashort"):
        fa = data["fade"][v]
        print(f"fade {v:10s}: base={fa['baseline_gain']:.5f} ({fa['baseline_gain_db']:+.2f}dB) snr={fa['residual_snr_db_vs_scaled_pristine']}dB "
              f"exp={fa['fits'].get('exp')} power={fa['fits'].get('power_(1-u)^p')}")
    return 0


def render_summary(d: dict) -> str:
    L = []
    L.append("# PW RGS Nova 音频分析摘要（自动生成）\n")
    L.append("> 由 `utils/audio/analyze_pw_rgs_nova.py` 生成；完整数据见 `analysis.json`、`metrics.csv`；"
             "文档见 `.agent/HD2_AUDIO_EXTRACTION.md`。\n")
    L.append("## 1. 四版关键指标\n")
    L.append("| 版本 | 时长 | 峰值 (sample/true) | LUFS (I) | RMS | 削波 | 起音(>-60dBFS) | 末次>-60/-40/-30 dBFS | 起播/尾部数字静音 |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for v in VARIANTS:
        m = d["variants"][v]["metrics"]
        sh = m["short"]
        L.append(f"| {v} | {m['duration_s']:.4f}s | {m['sample_peak_dbfs']:.2f} / {m.get('true_peak_dbfs', 0):.2f} dBFS | "
                 f"{m.get('integrated_lufs', 0):.2f} | {m['rms_dbfs']:.2f} dBFS | {m['clipping_samples']} | "
                 f"{sh['first_gt_-60dBFS_s']:.4f}s | {sh['last_gt_-60dBFS_s']:.3f} / {sh['last_gt_-40dBFS_s']:.3f} / {sh['last_gt_-30dBFS_s']:.3f}s | "
                 f"{sh['leading_zeros']} / {sh['trailing_zeros']} samples |")
    L.append("")
    L.append("## 2. 四版编辑关系（相对 pristine）\n")
    for v in ("1s", "3s1", "Ultrashort"):
        fa = d["fade"][v]
        fits = fa["fits"]
        exp = fits.get("exp", {})
        pw = fits.get("power_(1-u)^p", {})
        L.append(f"- **{v}**：基准增益 {fa['baseline_gain']:.4f}（{fa['baseline_gain_db']:+.2f} dB，即 -3 dB），残差 SNR {fa['residual_snr_db_vs_scaled_pristine']} dB；"
                 f"最佳拟合：指数 t0={exp.get('t0_s')}s, τ={exp.get('tau_s')}s（{exp.get('slope_db_per_s')} dB/s, R²={exp.get('r2')}）；"
                 f"幂函数 (1-u)^p: t0={pw.get('t0_s')}s, t1={pw.get('t1_s')}s, p={pw.get('p')}（R²={pw.get('r2')}）；"
                 f"增益首次低于 0.9/0.5/0.1：{fa['gain_landmarks'].get('first_gain_lt_0.9')}s / {fa['gain_landmarks'].get('first_gain_lt_0.5')}s / {fa['gain_landmarks'].get('first_gain_lt_0.1')}s。")
    er = d["edit_relation"]
    L.append(f"- 三编辑版逐样本相同的公共前缀：1s vs 3s1 = {er['common_prefix_s']['1s_vs_3s1']}s；1s vs Ultrashort = {er['common_prefix_s']['1s_vs_Ultrashort']}s；3s1 vs Ultrashort = {er['common_prefix_s']['3s1_vs_Ultrashort']}s。")
    L.append("- 结论：三编辑版来自同一次 Wwise 编码（同母带、同一淡出前增益 0.7035）；pristine 是未加 fade 的原始版本，单独编码，电平高 3.05 dB。")
    L.append("")
    L.append("## 3. pristine 时间线与分段\n")
    L.append("| 段 | 起止 (s) | 说明 | RMS (dBFS) | 峰值 (dBFS) |")
    L.append("|---|---|---|---|---|")
    for s in d["pristine_sections"]:
        L.append(f"| {s['key']} | {s['start_s']:.4f}–{s['end_s']:.4f} | {s['desc']} | {s['rms_dbfs']} | {s['peak_dbfs']} |")
    L.append("")
    sa = d.get("source_alignment", {})
    if sa.get("available"):
        a, b = sa["segment_a"], sa["segment_b"]
        L.append(f"- 与 PW `WingmanExplosion-06.ogg` 两段对齐：段 A = pristine[0, 3.90s] ↔ 源 +{a['source_offset_s']}s（相关 {a['corr_seg']}）；"
                 f"段 B = pristine[3.93, 10.0s] ↔ 源 +{b['source_offset_s']}s（相关 {b['corr_seg']}）；"
                 f"接缝在 {sa['crossfade_window_s']}s 附近交叉淡化（约 20ms），源被跳过 {sa['source_skip_ms']}ms。")
        tf = sa.get("tail_fade_fit_linear")
        tf_s = f"（线性拟合 {tf['t0_s']}–{tf['t1_s']}s，R²={tf['r2']}）" if tf else ""
        L.append(f"- 因此 pristine 的 3.9s 后 tail 仍是 PW `WingmanExplosion-06` 的原声后段，不是另一层素材；约 8.9–9.9s 为 pristine 自身淡出{tf_s}，10.0s 后数字静音。")
    L.append("")
    L.append("## 4. 充能/开火边界与推荐\n")
    r = d["recommendations"]
    L.append(f"- **开火（近层）**：{r['fire_near']['primary']}；{r['fire_near']['alt_short']}；{r['fire_near']['alt_ultra']}；{r['fire_near']['alt_heavy']}。")
    L.append(f"- **远层**：{r['fire_distance']['file']}。")
    L.append(f"- **充能/windup**：{r['charge_windup']['primary']}；备选（仅 archive）：{r['charge_windup']['fallback_archive_only']}。")
    L.append(f"- 说明：{r['charge_windup']['reason']}")
    L.append("")
    if "integration" in d:
        L.append("## 5. 集成产物\n")
        L.append("| 文件 | 用途 | 时长 | Peak/TP | LUFS | RMS |")
        L.append("|---|---|---|---|---|---|")
        for k, v in d["integration"]["outputs"].items():
            m = v["measured"]
            L.append(f"| `{k}` | {v['purpose']} | {m['duration_s']:.3f}s | {m['sample_peak_dbfs']:.2f}/{m['true_peak_dbfs']:.2f} | {m['integrated_lufs']:.2f} | {m['rms_dbfs']:.2f} |")
        L.append("")
        L.append(f"校验：{d['integration']['verification']}")
        L.append("")
    L.append("## 6. 图\n")
    for nm, desc in [
        ("waveforms_all.png", "四版波形+50ms RMS，同一时间轴"),
        ("envelopes_compare.png", "四版能量包络 + 相对 pristine 增益/淡出曲线"),
        ("energy_timeline.png", "pristine 10ms RMS、频带占比、谱质心/最强频率时间线"),
        ("spectrogram_pristine.png", "pristine 对数频谱图（30Hz–16kHz）"),
        ("spectrograms_all.png", "四版频谱图对比"),
        ("waveform_detail_<variant>.png", "各版波形/RMS 细节（含 fade 曲线）"),
        ("integration_compare.png", "集成成品 vs vanilla 近/远层包络"),
    ]:
        L.append(f"- `{nm}`：{desc}")
    L.append("")
    return "\n".join(L)


if __name__ == "__main__":
    sys.exit(main())
