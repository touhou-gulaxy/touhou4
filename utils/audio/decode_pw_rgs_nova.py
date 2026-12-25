#!/usr/bin/env python3
"""decode_pw_rgs_nova.py — 把 PW_RGS_Nova 四个 patch 中的目标 WEM 解码为 WAV/OGG。

流程（可复现）
==============
1. carve_hd2_patch.py 从 4 个 patch_0 拆出 219 个 WEM（若 wem/ 已存在可 --skip-carve）。
2. 校验每个变体内 WEM #188..#191 字节完全相同（同一音频的 4 个副本）。
3. 用 vgmstream-cli (r2168) 解码 WEM #188 → WAV（PCM s16le / 44100 Hz / 2ch）。
4. 产物：
     converted/raw/<variant>.vgmstream.wav   vgmstream 原始输出（保留作对照）
     converted/pw_rgs_nova_<variant>.wav     最终 WAV（16-bit PCM stereo 44100Hz，直接复用原始输出）
     converted/pw_rgs_nova_<variant>.ogg     ffmpeg libvorbis (-q:a 6) 编码
     converted/convert_manifest.json         尺寸/哈希/时长/校验结果
5. 校验：WAV 头、帧数、WEM fmt 中声明的 dwTotalPCMFrames、OGG 时长、哈希。

用法
====
    python3 utils/audio/decode_pw_rgs_nova.py
    python3 utils/audio/decode_pw_rgs_nova.py --force --ogg-quality 6

依赖：python3（仅标准库）、vgmstream-cli r2168、ffmpeg（含 libvorbis）。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import carve_hd2_patch as carve_mod  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_WORK = ROOT / ".local" / "pw_rgs_nova"
DEFAULT_VARIANTS = ("pristine", "1s", "3s1", "Ultrashort")
TARGET_WEM_INDEX = 188
TARGET_COPY_INDICES = (188, 189, 190, 191)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def find_tool(explicit: str | None, candidates: list[Path], name: str) -> Path:
    if explicit:
        p = Path(explicit).expanduser()
        if not p.is_file():
            raise SystemExit(f"{name} 不存在: {p}")
        return p
    for c in candidates:
        if c.is_file():
            return c
    raise SystemExit(f"找不到 {name}；请用参数显式指定。候选: {[str(c) for c in candidates]}")


def read_wem_fmt(wem: bytes) -> dict:
    """从 WEM 的 fmt 块读出 Wwise Vorbis '新格式' 扩展字段与 data 布局。"""
    if wem[:4] != b"RIFF" or wem[8:12] != b"WAVE":
        raise ValueError("不是 RIFF/WAVE")
    pos = 12
    fmt = data = None
    while pos + 8 <= len(wem):
        cid = wem[pos:pos + 4]
        size = struct.unpack_from("<I", wem, pos + 4)[0]
        payload = wem[pos + 8:pos + 8 + size]
        if cid == b"fmt ":
            fmt = payload
        elif cid == b"data":
            data = (pos + 8, size)
        pos += 8 + size
    if fmt is None or data is None:
        raise ValueError("缺 fmt/data")
    tag, ch, rate, avg, align, bits, cb = struct.unpack_from("<HHIIHHH", fmt, 0)
    out = {
        "format_tag": tag,
        "channels": ch,
        "sample_rate": rate,
        "avg_bytes_per_sec": avg,
        "block_align": align,
        "bits_per_sample": bits,
        "cb_size": cb,
        "fmt_size": len(fmt),
        "data_offset": data[0],
        "data_size": data[1],
    }
    if tag == 0xFFFF and len(fmt) >= 0x42:
        (total_frames, loop_start, loop_end, loop_begin_extra, loop_end_extra,
         seek_size, audio_offset, max_packet, last_granule,
         alloc1, alloc2, hash_codebook) = struct.unpack_from("<IIIHHIIHHIII", fmt, 0x18)
        blocksize_1_exp, blocksize_0_exp = fmt[0x40], fmt[0x41]
        out.update({
            "codec": "Wwise Vorbis (custom Vorbis, fmt tag 0xFFFF)",
            "wem_extra_version": "v62/v56 new format (fmt size 0x42, extra 0x30)",
            "total_pcm_frames": total_frames,
            "loop_start_packet_offset": loop_start,
            "loop_end_packet_offset": loop_end,
            "seek_table_size": seek_size,
            "audio_data_offset": audio_offset,
            "max_packet_size": max_packet,
            "last_granule_extra": last_granule,
            "decode_alloc_size": alloc1,
            "decode_x64_alloc_size": alloc2,
            "hash_codebook": hash_codebook,
            "blocksize_1_exp": blocksize_1_exp,
            "blocksize_0_exp": blocksize_0_exp,
            "duration_s": total_frames / rate,
        })
    return out


def read_wav_header(path: Path) -> dict:
    with path.open("rb") as f:
        hdr = f.read(44)
    if hdr[:4] != b"RIFF" or hdr[8:12] != b"WAVE" or hdr[12:16] != b"fmt ":
        raise ValueError(f"{path} 不是标准 WAV")
    fmt_size = struct.unpack_from("<I", hdr, 16)[0]
    tag, ch, rate, avg, align, bits = struct.unpack_from("<HHIIHH", hdr, 20)
    data_off = 20 + fmt_size
    if hdr[data_off:data_off + 4] != b"data":
        raise ValueError(f"{path} 缺 data 块")
    data_size = struct.unpack_from("<I", hdr, data_off + 4)[0]
    return {
        "format_tag": tag,
        "channels": ch,
        "sample_rate": rate,
        "bits_per_sample": bits,
        "block_align": align,
        "data_size": data_size,
        "frames": data_size // align if align else 0,
        "duration_s": (data_size // align) / rate if align and rate else 0.0,
        "file_size": path.stat().st_size,
    }


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, **kw)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", type=Path, default=DEFAULT_WORK, help="工作目录（默认 .local/pw_rgs_nova）")
    ap.add_argument("--variants", nargs="+", default=list(DEFAULT_VARIANTS))
    ap.add_argument("--wem-index", type=int, default=TARGET_WEM_INDEX)
    ap.add_argument("--vgmstream", default=None, help="vgmstream-cli 路径")
    ap.add_argument("--ffmpeg", default="ffmpeg")
    ap.add_argument("--ogg-quality", default="6", help="libvorbis VBR 质量（默认 6）")
    ap.add_argument("--skip-carve", action="store_true", help="不重新拆 WEM（要求 wem/ 已存在）")
    ap.add_argument("--force", action="store_true", help="覆盖已有产物")
    ap.add_argument("--no-ogg", action="store_true", help="只出 WAV，不编码 OGG")
    args = ap.parse_args(argv)

    root: Path = args.root.resolve()
    wem_root = root / "wem"
    conv = root / "converted"
    raw_dir = conv / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    vgm = find_tool(
        args.vgmstream,
        [
            root.parent / "tools" / "vgmstream" / "bin" / "vgmstream-cli",
            root.parent / "tools" / "srcres" / "vgm" / "vgmstream-cli",
            ROOT / ".local" / "tools" / "vgmstream" / "bin" / "vgmstream-cli",
            ROOT / ".local" / "tools" / "srcres" / "vgm" / "vgmstream-cli",
        ],
        "vgmstream-cli",
    )
    ffmpeg = shutil.which(args.ffmpeg) or args.ffmpeg
    if not args.no_ogg and not shutil.which(ffmpeg):
        raise SystemExit(f"找不到 ffmpeg: {ffmpeg}")

    vgm_ver = run([str(vgm), "-h"]).stdout.splitlines()
    vgm_ver = vgm_ver[0] if vgm_ver else "vgmstream-cli"
    ff_ver = run([ffmpeg, "-version"]).stdout.splitlines()[0] if shutil.which(ffmpeg) else ""

    # 1) carve
    if not args.skip_carve:
        for v in args.variants:
            patch = root / v / carve_mod.DEFAULT_PATCH_NAME
            if not patch.is_file():
                raise SystemExit(f"缺 patch: {patch}")
            carve_mod.carve(patch.read_bytes(), wem_root / v)
        print(f"[carve] 已从 {len(args.variants)} 个 patch 拆出 WEM → {wem_root}")

    manifest = {
        "tool": "utils/audio/decode_pw_rgs_nova.py",
        "work_root": str(root),
        "target_wem_index": args.wem_index,
        "copies_checked": list(TARGET_COPY_INDICES),
        "vgmstream": {"path": str(vgm), "version": vgm_ver},
        "ffmpeg": {"path": ffmpeg if shutil.which(ffmpeg) else None, "version": ff_ver},
        "ogg": None if args.no_ogg else {"codec": "libvorbis", "quality": args.ogg_quality},
        "variants": {},
    }

    for v in args.variants:
        vdir = wem_root / v
        wem_path = vdir / f"wem_{args.wem_index}.wem"
        if not wem_path.is_file():
            raise SystemExit(f"缺 WEM: {wem_path}（去掉 --skip-carve 重跑）")
        wem_bytes = wem_path.read_bytes()
        fmt = read_wem_fmt(wem_bytes)
        copies = {i: sha256_file(vdir / f"wem_{i}.wem") for i in TARGET_COPY_INDICES
                  if (vdir / f"wem_{i}.wem").is_file()}
        copies_identical = len(set(copies.values())) == 1

        raw = raw_dir / f"{v}.vgmstream.wav"
        final_wav = conv / f"pw_rgs_nova_{v}.wav"
        final_ogg = conv / f"pw_rgs_nova_{v}.ogg"
        need_decode = args.force or not (raw.is_file() and final_wav.is_file()
                                         and raw.read_bytes() == final_wav.read_bytes())
        if need_decode:
            r = run([str(vgm), "-o", str(raw), str(wem_path)])
            if r.returncode != 0:
                raise SystemExit(f"vgmstream 解码失败 {v}: {r.stderr[-800:]}")
            shutil.copyfile(raw, final_wav)
        wav_hdr = read_wav_header(final_wav)
        if wav_hdr["sample_rate"] != fmt["sample_rate"] or wav_hdr["channels"] != fmt["channels"]:
            raise SystemExit(f"{v}: 解码后采样率/声道与 WEM fmt 不一致: {wav_hdr} vs {fmt}")
        if wav_hdr["frames"] != fmt.get("total_pcm_frames"):
            raise SystemExit(
                f"{v}: 解码帧数 {wav_hdr['frames']} != WEM dwTotalPCMFrames {fmt.get('total_pcm_frames')}"
            )
        if wav_hdr["format_tag"] != 1 or wav_hdr["bits_per_sample"] != 16:
            raise SystemExit(f"{v}: 输出不是 16-bit PCM: {wav_hdr}")

        entry = {
            "wem": {"file": str(wem_path), "size": len(wem_bytes), "sha256": sha256_file(wem_path)},
            "wem_fmt": fmt,
            "copies_sha256": copies,
            "copies_identical": copies_identical,
            "wav": {
                "file": str(final_wav),
                "relative": "converted/" + final_wav.name,
                "header": wav_hdr,
                "sha256": sha256_file(final_wav),
            },
            "_vgmstream_log": [ln for ln in r.stdout.splitlines() if ln.strip()] if need_decode else [],
        }

        if not args.no_ogg:
            need_ogg = args.force or not final_ogg.is_file()
            if need_ogg or final_wav.stat().st_mtime > final_ogg.stat().st_mtime:
                r = run([
                    ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                    "-i", str(final_wav),
                    "-c:a", "libvorbis", "-q:a", str(args.ogg_quality),
                    "-ar", "44100", "-ac", "2",
                    "-metadata", f"title=PW RGS Nova ({v})",
                    "-metadata", "comment=Decoded from HD2 audio mod archive.7z (PW_RGS_Nova); see .agent/HD2_AUDIO_EXTRACTION.md",
                    str(final_ogg),
                ])
                if r.returncode != 0:
                    raise SystemExit(f"ffmpeg 编码 OGG 失败 {v}: {r.stderr[-800:]}")
            pr = run([
                "ffprobe", "-v", "error", "-show_entries",
                "format=duration,size,bit_rate:stream=codec_name,sample_rate,channels",
                "-of", "json", str(final_ogg),
            ])
            ogg_info = json.loads(pr.stdout) if pr.returncode == 0 else {}
            dur = float(ogg_info.get("format", {}).get("duration", 0))
            if dur and abs(dur - wav_hdr["duration_s"]) > 0.05:
                raise SystemExit(f"{v}: OGG 时长 {dur} 与 WAV {wav_hdr['duration_s']:.3f} 偏差过大")
            entry["ogg"] = {
                "file": str(final_ogg),
                "relative": "converted/" + final_ogg.name,
                "sha256": sha256_file(final_ogg),
                "size": final_ogg.stat().st_size,
                "duration_s": dur,
                "probe": ogg_info,
            }

        manifest["variants"][v] = entry
        status = "OK" if copies_identical else "WARN(副本不一致)"
        print(f"[{v:10s}] {status} frames={wav_hdr['frames']:6d} "
              f"dur={wav_hdr['duration_s']:.4f}s wav={final_wav.name} "
              f"({final_wav.stat().st_size}B) ogg={final_ogg.name if not args.no_ogg else '-'}")

    (conv / "convert_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print(f"\n清单: {conv / 'convert_manifest.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
