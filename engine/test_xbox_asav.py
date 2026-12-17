"""Tests for engine/xbox_asav.py using synthetic in-memory fixtures (no private data)."""

import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine import xbox_asav


def _make_asav(kind=1, flags=3, header_size=0x180, uncomp=1246304, ts=1796940290, title='(Autosave) Down to Earth', payload=b'\xaa' * 64):
    total = max(0x180, header_size) + len(payload)
    buf = bytearray(total)
    struct.pack_into('<4sIIIIIIIQ', buf, 0, b'ASAV', 2, kind, flags, header_size, 0x170, total - 40, uncomp, ts)
    tbytes = title.encode('utf-16-le')[:0x100]
    buf[0x28:0x28 + len(tbytes)] = tbytes
    off = header_size if header_size > 0 else 0x170
    buf[off:off + len(payload)] = payload
    return bytes(buf)


class XboxAsavTests(unittest.TestCase):
    def test_encrypted_sarc_header(self):
        raw = _make_asav(kind=1, flags=3, header_size=0x180, uncomp=1246304, ts=1796940290, title='(Autosave) Down to Earth')
        info = xbox_asav.inspect_asav(raw, declared_size=len(raw))
        self.assertEqual(info.magic, 'ASAV')
        self.assertEqual(info.version, 2)
        self.assertEqual(info.uncompressed_size, 1246304)
        self.assertEqual(info.timestamp_iso, '2026-12-10 22:04:50 UTC')
        self.assertEqual(info.title, '(Autosave) Down to Earth')
        self.assertTrue(info.is_encrypted)
        self.assertFalse(info.is_jsav)
        self.assertTrue(info.is_autosave)

    def test_unencrypted_settings_profile(self):
        raw = _make_asav(kind=2, flags=1, header_size=0, uncomp=7344, ts=1796000000, title='Profile Settings', payload=b'{"ok":true}')
        info = xbox_asav.inspect_asav(raw)
        self.assertFalse(info.is_encrypted)
        self.assertFalse(info.is_jsav)
        self.assertEqual(info.kind, 2)

    def test_scan_connected_storage(self):
        with tempfile.TemporaryDirectory() as tmp:
            slot_dir = Path(tmp) / xbox_asav.CONNECTED_STORAGE_SUBPATH / 'SARC0000~0000000000000000' / 'v1'
            slot_dir.mkdir(parents=True)
            raw = _make_asav(title='Gone Fishing')
            (slot_dir / '0').write_bytes(raw)
            (slot_dir / '1').write_bytes(struct.pack('<II', 6, len(raw)) + b'\x00' * 288)
            slots = xbox_asav.scan_connected_storage(tmp)
            self.assertEqual(len(slots), 1)
            self.assertEqual(slots[0]['title'], 'Gone Fishing')
            self.assertEqual(slots[0]['meta1_declared_size'], len(raw))


    def test_newest_numeric_version_and_bad_neighbor(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ['slot/v9', 'slot/v10', 'slot/vlatest', 'bad/v1']:
                path = Path(tmp) / name
                path.mkdir(parents=True)
                (path / '0').write_bytes(b'bad' if name.startswith('bad') else _make_asav(title=name))
            rows = xbox_asav.scan_connected_storage(tmp)
            self.assertEqual([r['title'] for r in rows], ['slot/v10'])
            self.assertEqual(rows[0]['file_size'], len(_make_asav()))

    def test_bounds_and_locked_flag(self):
        with self.assertRaises(ValueError):
            xbox_asav.inspect_asav(_make_asav()[:0x170])
        self.assertTrue(xbox_asav.inspect_asav(_make_asav(payload=b'JSAV')).is_encrypted)
        self.assertTrue(xbox_asav.inspect_asav(_make_asav(flags=1, payload=b'JSAV')).is_jsav)


if __name__ == '__main__':
    unittest.main()
