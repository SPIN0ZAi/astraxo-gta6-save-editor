# Copyright (C) 2026 Astra XO Contributors - GNU GPL v3
# Based on Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor)
"""Read-only Xbox GDK Connected Storage & ASAV v2 header inspector.

Supports inspecting Xbox Connected Storage directories (Title ID 7952987A):
  saves/0009000000000001/00000000-0000-0000-0000-00007952987a/
    SARC0000~<hash>/v<n>/{0, 1, manifest}
    Player~<hash>/v<n>/{0, 1, blobs, manifest}
    SettingsProfileSettings~<hash>/v<n>/{0, 1, manifest}

Encrypted ASAV payloads (flags == 3) are flagged as locked/read-only without
touching any keys or bypassing encryption.
"""

from __future__ import annotations

import datetime
import os
import re
import struct
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List, Optional

TITLE_ID = '7952987A'
CONNECTED_STORAGE_SUBPATH = os.path.join('0009000000000001', '00000000-0000-0000-0000-00007952987a')
EARLIEST_TS, LATEST_TS = 1577836800, 4102444800


@dataclass
class AsavInfo:
    magic: str
    version: int
    kind: int
    flags: int
    header_size: int
    meta_size: int
    body_size_field: int
    uncompressed_size: int
    timestamp: int
    timestamp_iso: str
    title: str
    slot_name: str
    is_autosave: bool
    is_encrypted: bool
    is_jsav: bool
    file_size: int
    meta1_declared_size: Optional[int]


def _read_utf16_z(buf: bytes) -> str:
    even = buf[:len(buf) - (len(buf) % 2)]
    end = len(even)
    for i in range(0, len(even), 2):
        if even[i] == 0 and even[i + 1] == 0:
            end = i
            break
    return even[:end].decode('utf-16-le', errors='replace').strip()


def _read_ascii_z(buf: bytes) -> str:
    return buf.split(b'\x00', 1)[0].decode('ascii', errors='replace').strip()


def inspect_asav(data: bytes, declared_size: Optional[int] = None) -> AsavInfo:
    """Parse an Xbox GDK ASAV v2 header or decrypted JSAV header."""
    size = len(data)
    if size < 4:
        raise ValueError('File is smaller than 4 bytes.')

    magic = data[:4].decode('ascii', errors='replace')
    if magic == 'JSAV':
        return AsavInfo(
            magic='JSAV',
            version=struct.unpack_from('<I', data, 4)[0] if size >= 8 else 0,
            kind=0,
            flags=0,
            header_size=0,
            meta_size=0,
            body_size_field=0,
            uncompressed_size=size,
            timestamp=0,
            timestamp_iso='',
            title='Decrypted JSAV Save',
            slot_name='',
            is_autosave=False,
            is_encrypted=False,
            is_jsav=True,
            file_size=size,
            meta1_declared_size=declared_size,
        )

    if magic != 'ASAV' or size < 0x170:
        raise ValueError(f'Unsupported save header: {magic!r}')

    version, kind, flags, header_size, meta_size, body_size_field, uncompressed_size, timestamp = struct.unpack_from(
        '<IIIIIIIQ', data, 4)
    payload_off = header_size or meta_size
    if version != 2 or not 0x170 <= payload_off <= size:
        raise ValueError('Unsupported ASAV version or invalid header size.')

    title = _read_utf16_z(data[0x28:0x128])
    slot_name = _read_ascii_z(data[0x128:0x150]) if size >= 0x150 else ''
    is_autosave = (size > 0x150 and bool(data[0x150])) or ('(Autosave)' in title)
    ts_iso = ''
    if EARLIEST_TS <= timestamp < LATEST_TS:
        ts_iso = datetime.datetime.fromtimestamp(timestamp, tz=datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')

    is_jsav_inner = size >= payload_off + 4 and data[payload_off:payload_off + 4] == b'JSAV'
    is_encrypted = flags == 3
    is_jsav_inner = is_jsav_inner and not is_encrypted

    return AsavInfo(
        magic='ASAV',
        version=version,
        kind=kind,
        flags=flags,
        header_size=header_size,
        meta_size=meta_size,
        body_size_field=body_size_field,
        uncompressed_size=uncompressed_size,
        timestamp=timestamp,
        timestamp_iso=ts_iso,
        title=title or slot_name or 'Untitled',
        slot_name=slot_name,
        is_autosave=is_autosave,
        is_encrypted=is_encrypted,
        is_jsav=is_jsav_inner,
        file_size=size,
        meta1_declared_size=declared_size,
    )


def scan_connected_storage(folder: str | Path) -> List[dict]:
    """Read-only scan of an Xbox GDK Connected Storage saves directory."""
    root = Path(folder)
    sub = root / CONNECTED_STORAGE_SUBPATH
    if sub.is_dir():
        root = sub

    slots: List[dict] = []
    if not root.is_dir() or not root.resolve().is_relative_to(Path(folder).resolve()):
        return slots

    def local(path):
        return not path.is_symlink() and not getattr(path, 'is_junction', lambda: False)() and path.resolve().is_relative_to(root.resolve())

    for entry in sorted(root.iterdir(), key=lambda p: p.name):
        try:
            if not local(entry) or not entry.is_dir():
                continue
            versions = [d for d in entry.iterdir() if re.fullmatch(r'v[0-9]{1,12}', d.name)
                        and local(d) and d.is_dir()]
            if not versions:
                continue
            latest = max(versions, key=lambda d: int(d.name[1:]))
            data_file, meta = latest / '0', latest / '1'
            if not local(data_file) or not data_file.is_file():
                continue
            declared = None
            if local(meta) and meta.is_file():
                with meta.open('rb') as f:
                    header = f.read(8)
                if len(header) == 8:
                    declared = struct.unpack_from('<I', header, 4)[0]
            with data_file.open('rb') as f:
                prefix = f.read(0x170)
                if prefix.startswith(b'ASAV') and len(prefix) == 0x170:
                    hdr, metadata = struct.unpack_from('<II', prefix, 16)
                    offset = hdr or metadata
                    if offset > 1048576:
                        continue
                    prefix += f.read(max(0, offset + 4 - len(prefix)))
                info = inspect_asav(prefix, declared_size=declared)
                info.file_size = os.fstat(f.fileno()).st_size
                if info.magic == 'JSAV':
                    info.uncompressed_size = info.file_size
        except (OSError, ValueError, RuntimeError):
            continue
        row = asdict(info)
        row.update(container=entry.name, version_dir=latest.name, file_path=str(data_file))
        slots.append(row)
    return slots
