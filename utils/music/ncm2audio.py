#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ncm2audio.py - NetEase Cloud Music .ncm -> MP3 / FLAC (and raw audio) converter.

This is a self-contained (standard library only) reimplementation of the NCM
decryption scheme recovered from the two binaries analysed in this workspace:

  * NCM_Tool_v1.0.0.exe       (PyInstaller / Python 3.10, ncmdump.core by Nzix,
                               "fix by kuon 2025-01-01", mutagen 1.47.0, PyQt6)
  * Ncm转mp3拖一拖.exe         (Go 1.10.3; byte-identical to Radium-bit/ncmdump
                               main.exe, source lineage yoki123/ncmdump @ f8f3da7a85)

The NCM container (all integers little-endian):

   0x000  8   magic "CTENFDAM"
   0x008  2   gap / version bytes (skipped)
   0x00a  4   key_len (typically 0x90, but 0x80 / 0xa0 are valid too)
   0x00e  N   key ciphertext       (XOR 0x64 -> AES-128-ECB -> PKCS#7 unpad)
   ...    4   meta_len (0 = no metadata)
   ...    M   metadata ciphertext  (XOR 0x63 -> strip 22B prefix -> base64 ->
                                    AES-128-ECB -> PKCS#7 unpad -> strip "music:")
   ...    4   CRC32 of everything from offset 0 up to the end of metadata
   ...    1   flag (observed 0x01; ignored by both reference tools)
   ...    4   image_space (cover slot size; >= image_size)
   ...    4   image_size  (actual cover length)
   ...    S   cover bytes, followed by (image_space - image_size) padding bytes
   ...    *   RC4-like encrypted audio stream (until EOF)

Crypto constants:
  * AES key for the key block:      "hzHRAmso5kInbaxW"  (hex 687a4852416d736f356b496e62617857)
  * AES key for the metadata block: "#14ljk_!\\]&0U<'(" (hex 2331346c6a6b5f215c5d2630553c2728)
  * After AES decryption / PKCS#7 unpad the key block is
        "neteasecloudmusic" (17 bytes) + RC4 key (actual length, e.g. 111..114 bytes)
    and the metadata block is
        "music:" (6 bytes) + UTF-8 JSON.
  * Audio keystream: standard RC4 KSA over the unpadded key, then a 256-byte
    periodic stream where for 0-based position p:
        j  = (p + 1) & 0xff
        ks = S[(S[j] + S[(S[j] + j) & 0xff]) & 0xff]
    and data[p] ^= ks[p & 0xff].

Default output (clean / reference-compatible):
  * MP3: strip leading ID3v2 tag(s) from the decrypted stream (the samples carry
    a 45-byte ID3v2.4 TSSE=Lavf58.76.100 tag), then write a compact ID3v2.3 tag
    with TIT2 / TPE1 / TALB (UTF-16LE + BOM) and APIC (enc=0, MIME from image
    magic, type=3 Front Cover, description byte 0x01 -- the exact layout of the
    5 reference MP3s in this workspace), followed by the untouched MPEG frames.
    For the 5 reference pairs the output is byte-for-byte identical to the
    supplied .mp3 files.
  * FLAC: keep STREAMINFO and all non-tag metadata blocks, replace
    VORBIS_COMMENT and PICTURE with NCM-derived TITLE / ARTIST[] / ALBUM and a
    Front Cover PICTURE block; FLAC audio frames are copied verbatim (lossless).
  * Audio streams whose metadata format is neither mp3 nor flac, and whose
    magic is neither FLAC nor MP3, are written raw unchanged as `.bin`.

Format detection: metadata `format` is honoured when it is `mp3` or `flac`;
when the audio magic clearly says otherwise (`fLaC`, or an ID3/MPEG frame
sync) the magic wins and a warning is emitted.  With no metadata (or an
empty metadata payload / missing `format`) the extension is chosen by magic;
anything unrecognised becomes `.bin` and is written without tags.  A leading
ID3v2 tag in front of a FLAC stream is tolerated and stripped.

Use --no-tag to get the raw decrypted audio stream (MP3 keeps its embedded
ID3v2.4 TSSE tag; FLAC metadata is left untouched).  Use --no-cover to keep
text tags but omit APIC / PICTURE.

See analysis/ and REPORT.md for the full reverse-engineering notes.

python3 ncm2audio.py [options] PATH [PATH ...]

  -o, --output-dir DIR   输出目录（默认：输入文件同目录）
  -r, --recursive        递归扫描输入目录中的 *.ncm
      --overwrite        覆盖已存在输出；默认自动改名 "name (2).ext"
      --no-tag           原样写出解密音频：不剥离内嵌 ID3、不写/不改任何标签或封面
      --no-cover         写文本标签但不写 APIC/PICTURE
      --format {auto,mp3,flac}  强制输出格式（默认 auto：meta.format + 音频魔数）
      --json             在 stdout 输出机器可读结果（ok/failed/results）
  -v, --verbose          打印标签/封面/key 信息与告警
      --version
"""

from __future__ import annotations

import argparse
import base64
import binascii
import json
import os
import re
import shutil
import struct
import sys
import tempfile
import zlib
from pathlib import Path

__version__ = "1.0"
VENDOR_STRING = "ncm2audio 1.0"

MAGIC = b"CTENFDAM"
CORE_KEY = bytes.fromhex("687a4852416d736f356b496e62617857")  # hzHRAmso5kInbaxW
META_KEY = bytes.fromhex("2331346c6a6b5f215c5d2630553c2728")  # #14ljk_!\]&0U<'(
KEY_PREFIX = b"neteasecloudmusic"
META_XOR_PREFIX = b"163 key(Don't modify):"
META_PREFIX = b"music:"

CHUNK_SIZE = 1 << 20  # 1 MiB, a multiple of 256 so the keystream stays aligned
COPY_CHUNK = 1 << 20

SAFE_EXT_RE = re.compile(r"^[a-z0-9]{1,8}$")


class NCMError(Exception):
    """Base error for NCM parsing / conversion failures."""


class NCMFormatError(NCMError):
    """Malformed container."""


class NCMDecryptError(NCMError):
    """Key / metadata / audio decryption failure."""


class NCMMetadataError(NCMError):
    """Metadata payload error."""


class NCMTagError(NCMError):
    """Output tagging error."""


# ---------------------------------------------------------------------------
# AES-128 (ECB decrypt only), pure Python
# ---------------------------------------------------------------------------

def _gf_mul(a: int, b: int) -> int:
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        hi = a & 0x80
        a = (a << 1) & 0xFF
        if hi:
            a ^= 0x1B
        b >>= 1
    return p


def _gf_inv(a: int) -> int:
    if a == 0:
        return 0
    result = 1
    base = a
    exp = 254
    while exp:
        if exp & 1:
            result = _gf_mul(result, base)
        base = _gf_mul(base, base)
        exp >>= 1
    return result


def _rotl8(x: int, n: int) -> int:
    return ((x << n) | (x >> (8 - n))) & 0xFF


def _make_sbox() -> bytes:
    out = bytearray(256)
    for i in range(256):
        x = _gf_inv(i)
        y = x ^ _rotl8(x, 1) ^ _rotl8(x, 2) ^ _rotl8(x, 3) ^ _rotl8(x, 4) ^ 0x63
        out[i] = y & 0xFF
    return bytes(out)


_SBOX = _make_sbox()
_INV_SBOX = bytearray(256)
for _i, _v in enumerate(_SBOX):
    _INV_SBOX[_v] = _i
_INV_SBOX = bytes(_INV_SBOX)


def _xtime(a: int) -> int:
    a <<= 1
    if a & 0x100:
        a ^= 0x11B
    return a & 0xFF


def _expand_key(key: bytes) -> list[bytes]:
    if len(key) != 16:
        raise ValueError("AES-128 key must be 16 bytes")
    words = [list(key[i:i + 4]) for i in range(0, 16, 4)]
    rcon = 0x01
    for i in range(4, 44):
        temp = words[i - 1][:]
        if i % 4 == 0:
            temp = temp[1:] + temp[:1]
            temp = [_SBOX[b] for b in temp]
            temp[0] ^= rcon
            rcon = _xtime(rcon)
        words.append([words[i - 4][j] ^ temp[j] for j in range(4)])
    return [bytes(b for w in words[4 * r:4 * r + 4] for b in w) for r in range(11)]


def _decrypt_block(block: bytes, round_keys: list[bytes]) -> bytes:
    s = [block[i] ^ round_keys[10][i] for i in range(16)]
    for rnd in range(9, 0, -1):
        # InvShiftRows
        t = [0] * 16
        for row in range(4):
            for col in range(4):
                t[col * 4 + row] = s[((col - row) % 4) * 4 + row]
        s = [_INV_SBOX[b] for b in t]
        rk = round_keys[rnd]
        s = [s[i] ^ rk[i] for i in range(16)]
        # InvMixColumns
        out = [0] * 16
        for c in range(4):
            a0, a1, a2, a3 = s[c * 4:c * 4 + 4]
            out[c * 4 + 0] = _gf_mul(a0, 14) ^ _gf_mul(a1, 11) ^ _gf_mul(a2, 13) ^ _gf_mul(a3, 9)
            out[c * 4 + 1] = _gf_mul(a0, 9) ^ _gf_mul(a1, 14) ^ _gf_mul(a2, 11) ^ _gf_mul(a3, 13)
            out[c * 4 + 2] = _gf_mul(a0, 13) ^ _gf_mul(a1, 9) ^ _gf_mul(a2, 14) ^ _gf_mul(a3, 11)
            out[c * 4 + 3] = _gf_mul(a0, 11) ^ _gf_mul(a1, 13) ^ _gf_mul(a2, 9) ^ _gf_mul(a3, 14)
        s = out
    # Final round
    t = [0] * 16
    for row in range(4):
        for col in range(4):
            t[col * 4 + row] = s[((col - row) % 4) * 4 + row]
    s = [_INV_SBOX[b] for b in t]
    rk = round_keys[0]
    return bytes(s[i] ^ rk[i] for i in range(16))


def aes128_ecb_decrypt(data: bytes, key: bytes) -> bytes:
    """AES-128-ECB decryption without padding handling."""
    if len(data) % 16:
        raise ValueError("AES-ECB data must be a multiple of 16 bytes")
    rks = _expand_key(key)
    return b"".join(_decrypt_block(data[i:i + 16], rks) for i in range(0, len(data), 16))


def pkcs7_unpad(data: bytes, block_size: int = 16) -> bytes:
    """Strict PKCS#7 unpadding (raises ValueError on malformed padding)."""
    if not data or len(data) % block_size:
        raise ValueError("data length is not a multiple of the block size")
    pad = data[-1]
    if pad < 1 or pad > block_size:
        raise ValueError("invalid PKCS#7 padding length")
    if data[-pad:] != bytes([pad]) * pad:
        raise ValueError("invalid PKCS#7 padding bytes")
    return data[:-pad]


# ---------------------------------------------------------------------------
# NCM crypto
# ---------------------------------------------------------------------------

def fix_block_size(data: bytes) -> bytes:
    """Truncate to a multiple of the AES block size (Go's fixBlockSize)."""
    return data[: (len(data) // 16) * 16]


def build_keystream(key: bytes) -> bytes:
    """Return the 256-byte repeating audio keystream for an NCM RC4 key."""
    if not key:
        raise NCMDecryptError("empty RC4 key")
    s = list(range(256))
    j = 0
    klen = len(key)
    for i in range(256):
        j = (j + s[i] + key[i % klen]) & 0xFF
        s[i], s[j] = s[j], s[i]
    out = bytearray(256)
    for p in range(256):
        j = (p + 1) & 0xFF
        out[p] = s[(s[j] + s[(s[j] + j) & 0xFF]) & 0xFF]
    return bytes(out)


def _xor_with_keystream(data: bytes, keystream: bytes, full_keystream: bytes | None = None) -> bytes:
    n = len(data)
    if not n:
        return b""
    if n == CHUNK_SIZE and full_keystream is not None:
        ks = full_keystream
    else:
        ks = (keystream * ((n + 255) // 256))[:n]
    return (int.from_bytes(data, "big") ^ int.from_bytes(ks, "big")).to_bytes(n, "big")


def decrypt_key_block(key_cipher: bytes) -> bytes:
    """XOR 0x64 -> AES-128-ECB -> PKCS#7 unpad -> strip prefix -> RC4 key."""
    if not key_cipher:
        raise NCMDecryptError("empty key block")
    xored = bytes(b ^ 0x64 for b in key_cipher)
    fixed = fix_block_size(xored)
    if not fixed:
        raise NCMDecryptError("key block is shorter than one AES block")
    try:
        plain = aes128_ecb_decrypt(fixed, CORE_KEY)
    except ValueError as exc:
        raise NCMDecryptError(f"failed to AES-decrypt key block: {exc}") from exc
    try:
        plain = pkcs7_unpad(plain, 16)
    except ValueError as exc:
        raise NCMDecryptError(f"invalid PKCS#7 padding in key block: {exc}") from exc
    if not plain.startswith(KEY_PREFIX):
        raise NCMDecryptError("decrypted key block does not start with 'neteasecloudmusic'")
    key = plain[len(KEY_PREFIX):]
    if not key:
        raise NCMDecryptError("empty RC4 key after prefix")
    return key


def decrypt_metadata_block(meta_cipher: bytes) -> dict:
    """XOR 0x63 -> strip 22B prefix -> base64 -> AES-ECB -> unpad -> JSON."""
    if len(meta_cipher) < len(META_XOR_PREFIX):
        raise NCMMetadataError("metadata block is too short")
    xored = bytes(b ^ 0x63 for b in meta_cipher)
    if not xored.startswith(META_XOR_PREFIX):
        raise NCMMetadataError("metadata block does not start with \"163 key(Don't modify):\"")
    b64_text = b"".join(xored[len(META_XOR_PREFIX):].split())
    try:
        cipher = base64.b64decode(b64_text, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise NCMMetadataError(f"invalid base64 metadata payload: {exc}") from exc
    if not cipher:
        raise NCMMetadataError("empty metadata ciphertext")
    if len(cipher) % 16:
        raise NCMMetadataError("metadata ciphertext is not a multiple of 16 bytes")
    try:
        plain = aes128_ecb_decrypt(cipher, META_KEY)
    except ValueError as exc:
        raise NCMMetadataError(f"failed to AES-decrypt metadata: {exc}") from exc
    try:
        plain = pkcs7_unpad(plain, 16)
    except ValueError as exc:
        raise NCMMetadataError(f"invalid PKCS#7 padding in metadata: {exc}") from exc
    if not plain.startswith(META_PREFIX):
        raise NCMMetadataError("decrypted metadata does not start with 'music:'")
    try:
        text = plain[len(META_PREFIX):].decode("utf-8")
    except UnicodeDecodeError as exc:
        raise NCMMetadataError(f"metadata JSON is not valid UTF-8: {exc}") from exc
    if not text.strip():
        # Some producers write a "music:" prefix with an empty payload; treat
        # it as "no metadata" instead of failing JSON parsing.
        return {}
    try:
        meta = json.loads(text)
    except json.JSONDecodeError as exc:
        raise NCMMetadataError(f"metadata JSON is invalid: {exc}") from exc
    if not isinstance(meta, dict):
        raise NCMMetadataError("metadata JSON root is not an object")
    return meta


def parse_ncm_header(f) -> dict:
    """Parse the unencrypted NCM header, leaving f positioned at the audio."""
    file_size = os.fstat(f.fileno()).st_size
    crc = 0

    def read_tracked(n: int, what: str) -> bytes:
        nonlocal crc
        if n < 0:
            raise NCMFormatError(f"negative size while reading {what}")
        data = f.read(n)
        if len(data) != n:
            raise NCMFormatError(f"truncated NCM file while reading {what}")
        crc = zlib.crc32(data, crc)
        return data

    def read_plain(n: int, what: str) -> bytes:
        data = f.read(n)
        if len(data) != n:
            raise NCMFormatError(f"truncated NCM file while reading {what}")
        return data

    magic = read_tracked(8, "magic")
    if magic != MAGIC:
        raise NCMFormatError("not a valid NCM file (bad magic; expected CTENFDAM)")
    gap = read_tracked(2, "header gap")
    key_len = struct.unpack("<I", read_tracked(4, "key length"))[0]
    if key_len == 0:
        raise NCMFormatError("key length is zero")
    if key_len > (1 << 20):
        raise NCMFormatError(f"unreasonable key length: {key_len}")
    key_cipher = read_tracked(key_len, "key block")
    key = decrypt_key_block(key_cipher)

    meta_len = struct.unpack("<I", read_tracked(4, "metadata length"))[0]
    if meta_len > (1 << 26):
        raise NCMFormatError(f"unreasonable metadata length: {meta_len}")
    meta_cipher = read_tracked(meta_len, "metadata block") if meta_len else b""
    meta = decrypt_metadata_block(meta_cipher) if meta_len else {}
    header_crc = crc & 0xFFFFFFFF

    expected_crc = struct.unpack("<I", read_plain(4, "CRC32"))[0]
    flag = read_plain(1, "flag byte")[0]
    image_space = struct.unpack("<I", read_plain(4, "image_space"))[0]
    image_size = struct.unpack("<I", read_plain(4, "image_size"))[0]
    if image_space > (1 << 30) or image_size > (1 << 30):
        raise NCMFormatError("unreasonable cover size")
    warnings = []
    if image_size > image_space:
        warnings.append(f"image_size ({image_size}) > image_space ({image_space}); using image_size")
    if image_size:
        cover = read_plain(image_size, "cover image")
    else:
        cover = None
    skip = image_space - image_size
    if skip > 0:
        pos = f.tell()
        if pos + skip > file_size:
            raise NCMFormatError("truncated cover slot padding")
        f.seek(pos + skip)
    audio_offset = f.tell()
    if audio_offset > file_size:
        raise NCMFormatError("audio offset is past end of file")
    audio_len = file_size - audio_offset
    if audio_len <= 0:
        raise NCMFormatError("NCM file contains no audio payload")
    if expected_crc != header_crc:
        warnings.append(
            f"CRC32 mismatch (stored 0x{expected_crc:08x}, computed 0x{header_crc:08x}); continuing anyway"
        )
    return {
        "file_size": file_size,
        "gap": gap,
        "key_len": key_len,
        "key": key,
        "meta_len": meta_len,
        "meta": meta,
        "crc_ok": expected_crc == header_crc,
        "flag": flag,
        "image_space": image_space,
        "image_size": image_size,
        "cover": cover,
        "audio_offset": audio_offset,
        "audio_len": audio_len,
        "warnings": warnings,
    }


def decrypt_audio_to_file(f, audio_offset: int, key: bytes, raw_path: str) -> bytes:
    """Decrypt the encrypted audio stream to raw_path; return first bytes."""
    f.seek(audio_offset)
    keystream = build_keystream(key)
    full_keystream = keystream * (CHUNK_SIZE // 256)
    head = bytearray()
    written = 0
    with open(raw_path, "wb") as out:
        while True:
            chunk = f.read(CHUNK_SIZE)
            if not chunk:
                break
            dec = _xor_with_keystream(chunk, keystream, full_keystream)
            if len(head) < 4096:
                head += dec[: 4096 - len(head)]
            out.write(dec)
            written += len(dec)
    if written != os.path.getsize(raw_path):
        raise NCMError("internal error: short audio write")
    return bytes(head)


# ---------------------------------------------------------------------------
# Metadata helpers
# ---------------------------------------------------------------------------

def safe_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        return str(value)
    return ""


def extract_text(meta: dict | None) -> tuple[str, list[str], str]:
    """Return (title, artists, album) from an NCM metadata object."""
    if not isinstance(meta, dict):
        return "", [], ""
    title = safe_text(meta.get("musicName") or meta.get("name") or "")
    album = safe_text(meta.get("album") or "")
    artists: list[str] = []
    raw = meta.get("artist")
    if raw is None:
        raw = meta.get("artists")
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, (list, tuple)):
                if item and isinstance(item[0], str) and item[0]:
                    artists.append(item[0])
            elif isinstance(item, dict):
                name = item.get("name")
                if isinstance(name, str) and name:
                    artists.append(name)
            elif isinstance(item, str) and item:
                artists.append(item)
    elif isinstance(raw, str) and raw:
        artists = [raw]
    return title, artists, album


def normalize_format(value) -> str | None:
    if not isinstance(value, str):
        return None
    fmt = value.strip().lower().lstrip(".")
    if SAFE_EXT_RE.match(fmt):
        return fmt
    return None


def image_mime(data: bytes) -> str:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8"):
        return "image/jpeg"
    return "image/jpeg"


def _jpeg_dimensions(data: bytes) -> tuple[int, int, int]:
    sof_markers = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
    i = 2
    n = len(data)
    while i + 1 < n:
        if data[i] != 0xFF:
            i += 1
            continue
        while i < n and data[i] == 0xFF:
            i += 1
        if i >= n:
            break
        marker = data[i]
        i += 1
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7 or marker == 0x01:
            continue
        if i + 2 > n:
            break
        seg_len = int.from_bytes(data[i:i + 2], "big")
        if seg_len < 2 or i + seg_len > n:
            break
        if marker in sof_markers:
            if i + 7 < n:
                precision = data[i + 2]
                height = int.from_bytes(data[i + 3:i + 5], "big")
                width = int.from_bytes(data[i + 5:i + 7], "big")
                components = data[i + 7]
                return width, height, precision * components
            break
        i += seg_len
    return 0, 0, 0


def _png_dimensions(data: bytes) -> tuple[int, int, int]:
    if len(data) < 26 or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return 0, 0, 0
    if data[12:16] != b"IHDR":
        return 0, 0, 0
    width = int.from_bytes(data[16:20], "big")
    height = int.from_bytes(data[20:24], "big")
    bit_depth = data[24]
    color_type = data[25]
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(color_type, 0)
    return width, height, (bit_depth * channels) if channels else 0


def image_dimensions(data: bytes) -> tuple[int, int, int]:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return _png_dimensions(data)
    if data.startswith(b"\xff\xd8"):
        return _jpeg_dimensions(data)
    return 0, 0, 0


# ---------------------------------------------------------------------------
# ID3v2.3 (MP3)
# ---------------------------------------------------------------------------

def _syncsafe(n: int) -> bytes:
    if n < 0 or n > 0x0FFFFFFF:
        raise NCMTagError("ID3v2 tag is too large")
    return bytes(((n >> 21) & 0x7F, (n >> 14) & 0x7F, (n >> 7) & 0x7F, n & 0x7F))


def _read_syncsafe(b: bytes) -> int:
    return ((b[0] & 0x7F) << 21) | ((b[1] & 0x7F) << 14) | ((b[2] & 0x7F) << 7) | (b[3] & 0x7F)


def _id3_frame(frame_id: str, payload: bytes) -> bytes:
    if len(payload) > 0xFFFFFFFF:
        raise NCMTagError(f"ID3 frame {frame_id} is too large")
    return frame_id.encode("ascii") + struct.pack(">I", len(payload)) + b"\x00\x00" + payload


def _id3_utf16(text: str) -> bytes:
    try:
        data = text.encode("utf-16-le")
    except UnicodeEncodeError:
        data = text.encode("utf-16-le", "replace")
    return b"\x01\xff\xfe" + data


def build_id3v23(meta: dict | None, cover: bytes | None, include_cover: bool = True) -> bytes:
    """Build a compact ID3v2.3 tag matching the reference MP3 layout."""
    title, artists, album = extract_text(meta)
    frames: list[bytes] = []
    if title:
        frames.append(_id3_frame("TIT2", _id3_utf16(title)))
    if artists:
        frames.append(_id3_frame("TPE1", _id3_utf16("/".join(artists))))
    if album:
        frames.append(_id3_frame("TALB", _id3_utf16(album)))
    if cover and include_cover:
        mime = image_mime(cover).encode("ascii")
        # Reference layout: encoding=0 (latin-1), mime NUL, type=3 (front cover),
        # description bytes 0x01 0x00, then raw image data.
        payload = b"\x00" + mime + b"\x00" + b"\x03" + b"\x01\x00" + cover
        frames.append(_id3_frame("APIC", payload))
    if not frames:
        return b""
    body = b"".join(frames)
    return b"ID3\x03\x00\x00" + _syncsafe(len(body)) + body


def strip_leading_id3v2(path: str) -> int:
    """Return byte offset after all leading ID3v2 tag(s) in path."""
    file_size = os.path.getsize(path)
    pos = 0
    count = 0
    with open(path, "rb") as f:
        while count < 16:
            f.seek(pos)
            header = f.read(10)
            if len(header) == 10 and header[:3] == b"ID3":
                size = _read_syncsafe(header[6:10])
                footer = 10 if (header[5] & 0x10) else 0
                total = 10 + size + footer
                if total <= 10 or pos + total > file_size:
                    raise NCMFormatError("invalid ID3v2 tag size in audio stream")
                pos += total
                count += 1
                continue
            break
    return pos


def write_mp3_output(raw_path: str, final_tmp: str, meta: dict | None, cover: bytes | None,
                     include_cover: bool) -> int:
    skip = strip_leading_id3v2(raw_path)
    tag = build_id3v23(meta, cover, include_cover=include_cover)
    written = 0
    with open(raw_path, "rb") as src, open(final_tmp, "wb") as dst:
        if tag:
            dst.write(tag)
            written += len(tag)
        src.seek(skip)
        while True:
            buf = src.read(COPY_CHUNK)
            if not buf:
                break
            dst.write(buf)
            written += len(buf)
    if written <= 0:
        raise NCMTagError("refusing to write an empty MP3 output")
    return written


# ---------------------------------------------------------------------------
# FLAC
# ---------------------------------------------------------------------------

def _flac_block_header(block_type: int, length: int, is_last: bool) -> bytes:
    if block_type < 0 or block_type > 126:
        raise NCMTagError(f"invalid FLAC metadata block type {block_type}")
    if length > 0xFFFFFF:
        raise NCMTagError("FLAC metadata block exceeds 16 MiB limit")
    return bytes([(0x80 if is_last else 0) | block_type]) + length.to_bytes(3, "big")


def _vorbis_comment_payload(meta: dict | None) -> bytes | None:
    title, artists, album = extract_text(meta)
    comments: list[bytes] = []
    if title:
        comments.append(b"TITLE=" + title.encode("utf-8", "replace"))
    for artist in artists:
        comments.append(b"ARTIST=" + artist.encode("utf-8", "replace"))
    if album:
        comments.append(b"ALBUM=" + album.encode("utf-8", "replace"))
    if not comments:
        return None
    vendor = VENDOR_STRING.encode("ascii")
    payload = bytearray()
    payload += struct.pack("<I", len(vendor)) + vendor
    payload += struct.pack("<I", len(comments))
    for comment in comments:
        payload += struct.pack("<I", len(comment)) + comment
    return bytes(payload)


def _flac_picture_payload(cover: bytes) -> bytes:
    mime = image_mime(cover).encode("ascii")
    width, height, depth = image_dimensions(cover)
    desc = b"Front cover"
    payload = bytearray()
    payload += struct.pack(">I", 3)  # picture type: front cover
    payload += struct.pack(">I", len(mime)) + mime
    payload += struct.pack(">I", len(desc)) + desc
    payload += struct.pack(">IIII", width, height, depth, 0)
    payload += struct.pack(">I", len(cover)) + cover
    return bytes(payload)


def locate_flac_stream(raw_path: str) -> int:
    """Return byte offset of the FLAC stream (tolerating a leading ID3v2 tag)."""
    file_size = os.path.getsize(raw_path)
    pos = 0
    with open(raw_path, "rb") as f:
        for _ in range(16):
            f.seek(pos)
            header = f.read(10)
            if len(header) == 10 and header[:3] == b"ID3":
                size = _read_syncsafe(header[6:10])
                footer = 10 if (header[5] & 0x10) else 0
                total = 10 + size + footer
                if total <= 10 or pos + total > file_size:
                    break
                pos += total
                continue
            break
        f.seek(pos)
        if f.read(4) != b"fLaC":
            raise NCMFormatError("audio stream is not a FLAC stream (missing fLaC magic)")
    return pos


def parse_flac_blocks(f) -> tuple[list[tuple[int, bytes]], int]:
    """Parse FLAC metadata blocks; return (blocks, audio_offset_in_f)."""
    if f.read(4) != b"fLaC":
        raise NCMFormatError("audio stream is not a FLAC stream (missing fLaC magic)")
    blocks: list[tuple[int, bytes]] = []
    while True:
        header = f.read(4)
        if len(header) != 4:
            raise NCMFormatError("truncated FLAC metadata block header")
        is_last = bool(header[0] & 0x80)
        block_type = header[0] & 0x7F
        length = int.from_bytes(header[1:4], "big")
        if block_type == 127:
            raise NCMFormatError("invalid FLAC metadata block type 127")
        payload = f.read(length)
        if len(payload) != length:
            raise NCMFormatError("truncated FLAC metadata block payload")
        blocks.append((block_type, payload))
        if is_last:
            break
        if len(blocks) > 1024:
            raise NCMFormatError("too many FLAC metadata blocks")
    if not blocks or blocks[0][0] != 0 or len(blocks[0][1]) != 34:
        raise NCMFormatError("invalid FLAC stream: missing STREAMINFO block")
    return blocks, f.tell()


def write_flac_output(raw_path: str, final_tmp: str, meta: dict | None, cover: bytes | None,
                      include_cover: bool) -> int:
    flac_off = locate_flac_stream(raw_path)
    with open(raw_path, "rb") as src:
        src.seek(flac_off)
        blocks, audio_off = parse_flac_blocks(src)
        file_size = os.path.getsize(raw_path)
        if file_size - audio_off <= 0:
            raise NCMFormatError("FLAC stream contains no audio frames")
        src.seek(audio_off)
        sync = src.read(2)
    if len(sync) < 2 or sync[0] != 0xFF or (sync[1] & 0xFE) != 0xF8:
        raise NCMFormatError("FLAC audio frames do not start with a valid frame sync code")

    kept = [(t, p) for (t, p) in blocks if t not in (4, 6)]
    new_blocks = list(kept)
    vorbis = _vorbis_comment_payload(meta)
    if vorbis is not None:
        new_blocks.append((4, vorbis))
    if cover and include_cover:
        new_blocks.append((6, _flac_picture_payload(cover)))

    written = 0
    with open(raw_path, "rb") as src, open(final_tmp, "wb") as dst:
        dst.write(b"fLaC")
        written += 4
        last_index = len(new_blocks) - 1
        for index, (block_type, payload) in enumerate(new_blocks):
            header = _flac_block_header(block_type, len(payload), index == last_index)
            dst.write(header)
            dst.write(payload)
            written += len(header) + len(payload)
        src.seek(audio_off)
        while True:
            buf = src.read(COPY_CHUNK)
            if not buf:
                break
            dst.write(buf)
            written += len(buf)
    if written <= 4:
        raise NCMTagError("refusing to write an empty FLAC output")
    return written


# ---------------------------------------------------------------------------
# Format detection / output naming
# ---------------------------------------------------------------------------

def _looks_like_mpeg_sync(head: bytes) -> bool:
    if len(head) < 4:
        return False
    b0, b1, b2 = head[0], head[1], head[2]
    if b0 != 0xFF or (b1 & 0xE0) != 0xE0:
        return False
    if (b1 & 0x06) == 0:          # reserved layer
        return False
    if (b2 & 0xF0) == 0xF0:       # bad bitrate index
        return False
    if (b2 & 0x0C) == 0x0C:       # reserved sample rate
        return False
    return True


def sniff_stream(raw_path: str, head: bytes) -> str | None:
    """Classify the decrypted audio stream as 'flac', 'mp3' or None."""
    if head.startswith(b"fLaC"):
        return "flac"
    if head.startswith(b"ID3"):
        # Look past leading ID3v2 tag(s) (possibly beyond the captured head).
        file_size = os.path.getsize(raw_path)
        pos = 0
        with open(raw_path, "rb") as f:
            for _ in range(16):
                f.seek(pos)
                header = f.read(10)
                if len(header) == 10 and header[:3] == b"ID3":
                    size = _read_syncsafe(header[6:10])
                    footer = 10 if (header[5] & 0x10) else 0
                    total = 10 + size + footer
                    if total <= 10 or pos + total > file_size:
                        break
                    pos += total
                    continue
                break
            f.seek(pos)
            if f.read(4) == b"fLaC":
                return "flac"
        return "mp3"
    if _looks_like_mpeg_sync(head):
        return "mp3"
    return None


def detect_format(raw_path: str, head: bytes, meta: dict | None, forced: str) -> tuple[str, list[str]]:
    """Return (format, warnings). forced is 'auto', 'mp3' or 'flac'."""
    warnings: list[str] = []
    sniffed = sniff_stream(raw_path, head)
    meta_fmt = normalize_format(meta.get("format") if isinstance(meta, dict) else None)
    if forced in ("mp3", "flac"):
        if forced == "flac" and sniffed != "flac":
            raise NCMFormatError("--format flac requested but the decrypted stream is not FLAC")
        if forced == "mp3" and sniffed != "mp3":
            raise NCMFormatError("--format mp3 requested but the decrypted stream is not MP3")
        return forced, warnings
    if meta_fmt in ("mp3", "flac"):
        if sniffed in ("mp3", "flac") and sniffed != meta_fmt:
            warnings.append(
                f"metadata format '{meta_fmt}' disagrees with audio magic ('{sniffed}'); using '{sniffed}'"
            )
            return sniffed, warnings
        return meta_fmt, warnings
    if sniffed:
        return sniffed, warnings
    return "bin", warnings


def output_base_name(input_path: Path) -> str:
    name = input_path.name
    if name.lower().endswith(".ncm"):
        base = name[:-4]
    else:
        base = input_path.stem
    return base or "converted"


def resolve_output_path(out_dir: Path, input_path: Path, ext: str, overwrite: bool) -> Path:
    base = output_base_name(input_path)
    candidate = out_dir / f"{base}.{ext}"
    try:
        input_resolved = input_path.resolve()
    except OSError:
        input_resolved = input_path.absolute()
    if overwrite:
        try:
            if candidate.resolve() == input_resolved:
                raise NCMError("refusing to overwrite the input file (output path equals input path)")
        except OSError:
            pass
        return candidate
    counter = 2
    while candidate.exists():
        candidate = out_dir / f"{base} ({counter}).{ext}"
        counter += 1
    return candidate


# ---------------------------------------------------------------------------
# Per-file conversion
# ---------------------------------------------------------------------------

def convert_file(input_path: Path, out_dir: Path, *, overwrite: bool, no_tag: bool,
                 no_cover: bool, forced_format: str, verbose: bool) -> dict:
    """Convert one NCM file. Returns a result dict; raises NCMError on failure."""
    result: dict = {
        "input": str(input_path),
        "output": None,
        "format": None,
        "bytes": None,
        "crc_ok": None,
        "warnings": [],
        "ok": False,
        "error": None,
    }
    raw_tmp: str | None = None
    final_tmp: str | None = None
    final_path: Path | None = None
    try:
        if not input_path.exists():
            raise NCMError("input file does not exist")
        if not input_path.is_file():
            raise NCMError("input path is not a regular file")
        if out_dir.exists() and not out_dir.is_dir():
            raise NCMError(f"output path is not a directory: {out_dir}")
        out_dir.mkdir(parents=True, exist_ok=True)

        with input_path.open("rb") as f:
            header = parse_ncm_header(f)
            warnings: list[str] = list(header["warnings"])
            result["crc_ok"] = header["crc_ok"]
            fd, raw_tmp = tempfile.mkstemp(prefix=".ncm2audio-raw-", suffix=".tmp", dir=str(out_dir))
            os.close(fd)
            head = decrypt_audio_to_file(f, header["audio_offset"], header["key"], raw_tmp)

        meta = header["meta"] or None
        cover = header["cover"]
        fmt, fmt_warnings = detect_format(raw_tmp, head, meta, forced_format)
        warnings.extend(fmt_warnings)
        ext = fmt if SAFE_EXT_RE.match(fmt) else "bin"
        result["format"] = ext
        result["warnings"] = warnings
        raw_size = os.path.getsize(raw_tmp)

        final_path = resolve_output_path(out_dir, input_path, ext, overwrite)
        result["output"] = str(final_path)

        # Raw output path: --no-tag, or a non-MP3/FLAC container type.
        if no_tag or fmt not in ("mp3", "flac"):
            os.chmod(raw_tmp, 0o644)
            os.replace(raw_tmp, final_path)
            raw_tmp = None
            result["bytes"] = raw_size
            result["ok"] = True
            if verbose:
                result["meta"] = meta
                result["cover_bytes"] = len(cover) if cover else 0
                result["key_bytes"] = len(header["key"])
            return result

        fd, final_tmp = tempfile.mkstemp(prefix=".ncm2audio-out-", suffix=".tmp", dir=str(out_dir))
        os.close(fd)
        if fmt == "mp3":
            written = write_mp3_output(raw_tmp, final_tmp, meta, cover, include_cover=not no_cover)
        else:
            written = write_flac_output(raw_tmp, final_tmp, meta, cover, include_cover=not no_cover)
        os.chmod(final_tmp, 0o644)
        os.replace(final_tmp, final_path)
        final_tmp = None
        result["bytes"] = written
        result["ok"] = True
        if verbose:
            result["meta"] = meta
            result["cover_bytes"] = len(cover) if cover else 0
            result["key_bytes"] = len(header["key"])
            title, artists, album = extract_text(meta)
            result["tags"] = {"title": title, "artists": artists, "album": album}
        return result
    finally:
        for tmp in (raw_tmp, final_tmp):
            if tmp:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def collect_inputs(paths: list[str], recursive: bool) -> list[Path]:
    inputs: list[Path] = []
    for raw in paths:
        path = Path(raw).expanduser()
        if path.is_dir():
            iterator = path.rglob("*") if recursive else path.glob("*")
            found = sorted(
                (p for p in iterator if p.is_file() and p.suffix.lower() == ".ncm"),
                key=lambda p: str(p).lower(),
            )
            inputs.extend(found)
        else:
            inputs.append(path)
    return inputs


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ncm2audio.py",
        description="Convert NetEase Cloud Music .ncm files to MP3/FLAC (reverse-engineered NCM decryption).",
        epilog=(
            "Examples:\n"
            "  python3 ncm2audio.py song.ncm\n"
            "  python3 ncm2audio.py -o out/ *.ncm\n"
            "  python3 ncm2audio.py -r --no-cover music_dir/\n"
            "  python3 ncm2audio.py --no-tag --format flac song.ncm\n\n"
            "Default output is MP3 ID3v2.3 (TIT2/TPE1/TALB/APIC) or FLAC with Vorbis "
            "comments + PICTURE; for the workspace reference pairs the MP3 output is "
            "byte-identical to the supplied .mp3 files."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("paths", nargs="+", metavar="PATH",
                        help=".ncm file(s) or directories (directories are scanned for *.ncm)")
    parser.add_argument("-o", "--output-dir", metavar="DIR",
                        help="output directory (default: alongside each input file)")
    parser.add_argument("-r", "--recursive", action="store_true",
                        help="recursively scan input directories for *.ncm")
    parser.add_argument("--overwrite", action="store_true",
                        help="overwrite existing outputs instead of creating 'name (2).ext'")
    parser.add_argument("--no-tag", action="store_true",
                        help="write the raw decrypted audio; do not strip embedded ID3 or add tags/cover")
    parser.add_argument("--no-cover", action="store_true",
                        help="write text tags but omit APIC/PICTURE cover art")
    parser.add_argument("--format", choices=("auto", "mp3", "flac"), default="auto",
                        help="force output format (default: auto from metadata / audio magic)")
    parser.add_argument("--json", action="store_true",
                        help="emit a machine-readable JSON summary on stdout")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="print metadata/tag details and warnings")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.output_dir is not None:
        out_dir = Path(args.output_dir).expanduser()
        if out_dir.exists() and not out_dir.is_dir():
            parser.error(f"--output-dir is not a directory: {out_dir}")
    else:
        out_dir = None

    inputs = collect_inputs(args.paths, args.recursive)
    results: list[dict] = []
    ok_count = 0
    fail_count = 0
    for input_path in inputs:
        target_dir = out_dir if out_dir is not None else input_path.expanduser().parent
        try:
            result = convert_file(
                input_path.expanduser(),
                target_dir,
                overwrite=args.overwrite,
                no_tag=args.no_tag,
                no_cover=args.no_cover,
                forced_format=args.format,
                verbose=args.verbose,
            )
            ok_count += 1
        except NCMError as exc:
            result = {
                "input": str(input_path),
                "output": None,
                "format": None,
                "bytes": None,
                "crc_ok": None,
                "warnings": [],
                "ok": False,
                "error": str(exc),
            }
            fail_count += 1
        except OSError as exc:
            result = {
                "input": str(input_path),
                "output": None,
                "format": None,
                "bytes": None,
                "crc_ok": None,
                "warnings": [],
                "ok": False,
                "error": f"I/O error: {exc}",
            }
            fail_count += 1
        results.append(result)
        if not args.json:
            if result["ok"]:
                print(f"[OK] {result['input']} -> {result['output']} ({result['format']}, {result['bytes']} bytes)")
                for warning in result["warnings"]:
                    print(f"[WARN] {result['input']}: {warning}", file=sys.stderr)
                if args.verbose and "tags" in result:
                    tags = result["tags"]
                    print(f"       title={tags['title']!r} artists={tags['artists']!r} album={tags['album']!r} "
                          f"cover={result['cover_bytes']}B key={result['key_bytes']}B crc_ok={result['crc_ok']}")
            else:
                print(f"[FAIL] {result['input']}: {result['error']}", file=sys.stderr)

    if args.json:
        print(json.dumps(
            {"ok": ok_count, "failed": fail_count, "results": results},
            ensure_ascii=False, indent=2,
        ))
    else:
        print(f"Done: {ok_count} succeeded, {fail_count} failed.")
    return 0 if fail_count == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
