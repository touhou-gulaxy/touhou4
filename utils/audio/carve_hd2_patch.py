#!/usr/bin/env python3
"""carve_hd2_patch.py — 从 Helldivers 2 音频 mod 的 patch_0 中拆出 Wwise WEM 音频。

背景
====
HD2 音频 mod 的 `*.patch_0` 是一份“HD2 资源信封 + 完整 Wwise bank”：

    [0x000..0x140)  HD2 资源头 (320 字节，含资源身份/长度/偏移等字段)
    [0x140..)       Wwise bank，chunk 依次为
                      BKHD  bank 头
                      DIDX  媒体索引：N × 12 字节 (media_id, offset_in_DATA, size)
                      DATA  所有 .wem 首尾相接的字节流（offset 相对 DATA payload 起点）
                      HIRC  事件/声音层级对象（决定哪个事件播哪个媒体；本脚本不解析）
    [16 字节对齐]   trailer：u32 id(0x78a3f4a5) + u32 len + "content/audio/<bank>" + NUL，
                    再补零到 16 字节对齐

本脚本按 BKHD / DIDX / DATA / HIRC 解析（不是盲扫 RIFF），校验 DIDX 能完整覆盖
DATA payload，然后把每个 WEM 导出为独立文件并生成 manifest.json。

用法
====
    # 单个 patch
    python3 utils/audio/carve_hd2_patch.py \
        --patch .local/pw_rgs_nova/pristine/9ba626afa44a3aa3.patch_0 \
        --out-dir .local/pw_rgs_nova/wem/pristine

    # 一次处理四个变体（<patches-root>/<variant>/9ba626afa44a3aa3.patch_0）
    python3 utils/audio/carve_hd2_patch.py \
        --patches-root .local/pw_rgs_nova \
        --out-root .local/pw_rgs_nova/wem

    # 只解析/校验、不写 WEM
    python3 utils/audio/carve_hd2_patch.py --patch <file> --info

退出码：0 成功；2 结构校验失败。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

HEADER_SIZE = 0x140
DEFAULT_PATCH_NAME = "9ba626afa44a3aa3.patch_0"
DEFAULT_VARIANTS = ("pristine", "1s", "3s1", "Ultrashort")

# HD2 资源头里随 payload 长度变化的字段（仅记录观察到的关系，不据此改写文件）
HD2_HEADER_FIELDS = {
    "magic_u32@0x000": 0xF0000011,
    "bank_len@0x134": "bank_size = HIRC_end - 0x140（不含 trailer）",
    "off@0x0c0": "bank_size + 0x10",
    "off@0x0e8": "trailer_identity_offset = HIRC_end + pad_len",
}


def u32(data: bytes, off: int) -> int:
    return struct.unpack_from("<I", data, off)[0]


def align16(n: int) -> int:
    return (n + 15) & ~15


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_patch(data: bytes) -> dict:
    """解析 HD2 patch，返回结构化描述；任何结构不一致都抛 ValueError。"""
    if len(data) < HEADER_SIZE + 8:
        raise ValueError(f"patch 过短: {len(data)}")

    header = data[:HEADER_SIZE]
    pos = HEADER_SIZE

    def read_chunk(expected: bytes) -> tuple[int, int, int]:
        nonlocal pos
        if data[pos:pos + 4] != expected:
            raise ValueError(
                f"期望 chunk {expected!r} @ 0x{pos:x}，实际 {data[pos:pos+4]!r}"
            )
        size = u32(data, pos + 4)
        payload_off = pos + 8
        if payload_off + size > len(data):
            raise ValueError(
                f"chunk {expected!r} 越界: payload {payload_off:#x}+{size} > {len(data)}"
            )
        pos = payload_off + size
        return payload_off, size, pos

    chunks = {}
    bkhd_off, bkhd_size, _ = read_chunk(b"BKHD")
    didx_off, didx_size, _ = read_chunk(b"DIDX")
    data_off, data_size, data_end = read_chunk(b"DATA")
    hirc_off, hirc_size, hirc_end = read_chunk(b"HIRC")
    chunks["BKHD"] = {"offset": bkhd_off - 8, "payload_offset": bkhd_off, "size": bkhd_size}
    chunks["DIDX"] = {"offset": didx_off - 8, "payload_offset": didx_off, "size": didx_size}
    chunks["DATA"] = {"offset": data_off - 8, "payload_offset": data_off, "size": data_size}
    chunks["HIRC"] = {"offset": hirc_off - 8, "payload_offset": hirc_off, "size": hirc_size}

    if didx_size % 12 != 0:
        raise ValueError(f"DIDX 大小 {didx_size} 不是 12 的倍数")
    n_media = didx_size // 12
    entries = []
    for i in range(n_media):
        mid, off, size = struct.unpack_from("<III", data, didx_off + i * 12)
        entries.append({"index": i, "media_id": mid, "offset": off, "size": size})

    # DIDX 必须首尾相接覆盖 DATA payload
    cursor = 0
    for e in entries:
        if e["offset"] != cursor:
            raise ValueError(
                f"DIDX[{e['index']}] offset={e['offset']} 与期望 {cursor} 不连续"
            )
        cursor += e["size"]
    if cursor != data_size:
        raise ValueError(f"DIDX 总大小 {cursor} != DATA size {data_size}")

    # HIRC：4 字节对象计数 + 对象流；只做基本一致性检查
    hirc_count = u32(data, hirc_off)
    hirc = {
        "payload_offset": hirc_off,
        "size": hirc_size,
        "object_count": hirc_count,
        "end": hirc_end,
    }

    # trailer：HIRC 结束后先补零到 16 字节对齐，再是 identity + 路径记录
    trailer_start = align16(hirc_end)
    pad = data[hirc_end:trailer_start]
    if any(pad):
        raise ValueError(f"HIRC 后的对齐填充含非零字节: {pad.hex()}")
    identity = u32(data, trailer_start)
    path_len = u32(data, trailer_start + 4)
    raw_path = data[trailer_start + 8:trailer_start + 8 + path_len]
    path = raw_path.split(b"\x00", 1)[0].decode("ascii", "replace")
    rest = data[trailer_start + 8 + path_len:]
    if any(rest):
        raise ValueError(f"trailer 尾部含非零字节: {rest.hex()}")
    trailer = {
        "hirc_end": hirc_end,
        "start": trailer_start,
        "pad_len": len(pad),
        "identity_u32": identity,
        "path_len": path_len,
        "path": path,
        "remaining_zero_bytes": len(rest),
        "file_size": len(data),
    }

    header_meta = {
        "size": HEADER_SIZE,
        "magic_u32": u32(header, 0),
        "u32@0x004": u32(header, 4),
        "u32@0x008": u32(header, 8),
        "u32@0x0c0": u32(header, 0xC0),
        "u32@0x0e8": u32(header, 0xE8),
        "u32@0x134": u32(header, 0x134),
        "bank_size": hirc_end - HEADER_SIZE,
    }
    if header_meta["u32@0x134"] != header_meta["bank_size"]:
        raise ValueError(
            f"header@0x134={header_meta['u32@0x134']} != bank_size={header_meta['bank_size']}"
        )

    return {
        "file_size": len(data),
        "header": header_meta,
        "chunks": chunks,
        "didx": {"count": n_media, "entries": entries},
        "hirc": hirc,
        "trailer": trailer,
        "data_payload": (data_off, data_size),
    }


def carve(data: bytes, out_dir: Path, prefix: str = "wem", write: bool = True) -> dict:
    info = parse_patch(data)
    data_off, data_size = info["data_payload"]
    out_dir.mkdir(parents=True, exist_ok=True)
    wems = []
    for e in info["didx"]["entries"]:
        start = data_off + e["offset"]
        blob = data[start:start + e["size"]]
        if blob[:4] != b"RIFF" or blob[8:12] != b"WAVE":
            raise ValueError(f"WEM[{e['index']}] 不是 RIFF/WAVE")
        riff_size = u32(blob, 4)
        if riff_size + 8 != e["size"]:
            raise ValueError(
                f"WEM[{e['index']}] RIFF size {riff_size}+8 != DIDX size {e['size']}"
            )
        name = f"{prefix}_{e['index']}.wem"
        if write:
            (out_dir / name).write_bytes(blob)
        wems.append({
            "index": e["index"],
            "file": name,
            "media_id": e["media_id"],
            "offset": e["offset"],
            "size": e["size"],
            "sha256": sha256(blob),
            "riff_size": riff_size,
        })

    manifest = {
        "tool": "utils/audio/carve_hd2_patch.py",
        "format": "HD2 patch_0 = 0x140B header + Wwise bank (BKHD/DIDX/DATA/HIRC) + 16B-aligned trailer",
        "file_size": info["file_size"],
        "header": info["header"],
        "chunks": info["chunks"],
        "hirc": {k: v for k, v in info["hirc"].items()},
        "trailer": info["trailer"],
        "media_count": len(wems),
        "wems": wems,
    }
    if write:
        (out_dir / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
    return manifest


def print_info(manifest: dict) -> None:
    h = manifest["header"]
    c = manifest["chunks"]
    t = manifest["trailer"]
    print(f"文件大小: {manifest['file_size']} bytes")
    print(f"HD2 资源头: 0x000..0x{h['size']:x}  magic=0x{h['magic_u32']:08x}  "
          f"bank_size@0x134={h['bank_size']}")
    print("Wwise bank chunks:")
    for name in ("BKHD", "DIDX", "DATA", "HIRC"):
        ch = c[name]
        print(f"  {name} @ 0x{ch['offset']:06x}  payload @ 0x{ch['payload_offset']:06x}  size={ch['size']}")
    print(f"  DIDX 条目: {manifest['media_count']} 条 × 12B")
    print(f"  HIRC 对象数: {manifest['hirc']['object_count']}")
    print(f"trailer @ 0x{t['start']:06x}: pad={t['pad_len']}B identity=0x{t['identity_u32']:08x} "
          f"path={t['path']!r} (+{t['remaining_zero_bytes']}B 零填充, 文件尾 0x{t['file_size']:06x})")
    sizes = [w["size"] for w in manifest["wems"]]
    print(f"WEM 数量: {len(sizes)}  总大小: {sum(sizes)}  最小/最大: {min(sizes)}/{max(sizes)}")
    print(f"首 5 个 WEM: " + ", ".join(f"#{w['index']}={w['size']}B" for w in manifest["wems"][:5]))
    print(f"#188..#191: " + ", ".join(
        f"#{w['index']}={w['size']}B/{w['sha256'][:12]}" for w in manifest["wems"][188:192]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Carve WEMs out of an HD2 patch_0")
    ap.add_argument("--patch", type=Path, help="单个 patch_0 文件")
    ap.add_argument("--out-dir", type=Path, help="单 patch 模式的输出目录")
    ap.add_argument("--patches-root", type=Path,
                    help="多版本根目录，内含 <variant>/%s" % DEFAULT_PATCH_NAME)
    ap.add_argument("--out-root", type=Path, help="多版本模式的输出根目录")
    ap.add_argument("--variants", nargs="+", default=list(DEFAULT_VARIANTS))
    ap.add_argument("--info", action="store_true", help="只解析/校验，不写 WEM")
    args = ap.parse_args(argv)

    if args.patch:
        data = args.patch.read_bytes()
        if args.info:
            m = carve(data, Path("."), write=False)
            print_info(m)
            return 0
        if not args.out_dir:
            ap.error("单 patch 模式需要 --out-dir（或使用 --info）")
        m = carve(data, args.out_dir)
        print_info(m)
        print(f"已写出 {m['media_count']} 个 WEM + manifest.json 到 {args.out_dir}")
        return 0

    if args.patches_root:
        if not args.out_root:
            ap.error("多版本模式需要 --out-root")
        summary = {"tool": "utils/audio/carve_hd2_patch.py", "variants": {}, "diffs": {}}
        manifests = {}
        for v in args.variants:
            patch = args.patches_root / v / DEFAULT_PATCH_NAME
            if not patch.is_file():
                print(f"跳过 {v}: 未找到 {patch}", file=sys.stderr)
                continue
            print(f"===== {v}: {patch}")
            m = carve(patch.read_bytes(), args.out_root / v)
            print_info(m)
            manifests[v] = m
            summary["variants"][v] = {
                "patch": str(patch),
                "patch_size": m["file_size"],
                "trailer_path": m["trailer"]["path"],
                "media_count": m["media_count"],
                "wems": [{k: w[k] for k in ("index", "size", "sha256", "media_id")}
                         for w in m["wems"]],
            }
        # 跨版本比较：哪些 WEM 字节完全相同 / 不同
        if len(manifests) >= 2:
            names = list(manifests)
            n = min(m["media_count"] for m in manifests.values())
            same, diff = [], []
            for i in range(n):
                shas = {manifests[v]["wems"][i]["sha256"] for v in names}
                (same if len(shas) == 1 else diff).append(i)
            summary["diffs"] = {
                "compared_variants": names,
                "media_count": n,
                "identical_indices": same,
                "different_indices": diff,
                "group_sizes": {
                    v: sorted({manifests[v]["wems"][i]["size"] for i in diff}) for v in names
                },
            }
            print(f"\n跨版本: {n} 个 WEM 中 {len(same)} 个完全相同，{len(diff)} 个不同: {diff}")
            if args.out_root:
                (args.out_root / "_cross_variant.json").write_text(
                    json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
                )
                print(f"已写出 {args.out_root / '_cross_variant.json'}")
        return 0

    ap.error("需要 --patch 或 --patches-root")
    return 2


if __name__ == "__main__":
    sys.exit(main())
