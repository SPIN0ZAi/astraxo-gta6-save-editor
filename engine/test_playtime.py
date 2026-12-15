"""Tests for engine/playtime.py using synthetic in-memory JSAV saves."""

import json
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENGINE = ROOT / 'engine'
for p in (str(ROOT), str(ENGINE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import playtime
from sgx import money, savedit


def _make_stat_jsav(ms_vals=(3600000, 1800000, 1800000), sec_vals=(3600, 1800, 1800)) -> bytes:
    stat_hash = 0x0635CBD9
    grp = '$0x97232209'  # int64
    sec_obj = {
        savedit.STAT_PATH[0]: {
            savedit.STAT_PATH[1]: {
                savedit.T_BASE: [money.joaat('totalplayingtimems'), money.joaat('totalplayinggametimesec')],
                savedit.T_QUAL: [0],
                savedit.T_OWNER: [0, 1, 2],
                grp: {
                    savedit.K_BASE: [0, 0, 0, 1, 1, 1],
                    savedit.K_QUAL: [0, 0, 0, 0, 0, 0],
                    savedit.K_OWNER: [0, 1, 2, 0, 1, 2],
                    savedit.K_VAL: list(ms_vals) + list(sec_vals),
                },
            }
        }
    }
    sec_bytes = json.dumps(sec_obj, separators=(',', ':')).encode('utf-8')
    head_sz = 16 + 20
    tail = b'\x00\x00\x00\x00'
    end = head_sz + len(sec_bytes) + len(tail)
    pad = money.jsav_padding(end)
    buf = bytearray(head_sz)
    struct.pack_into('<4sIII', buf, 0, b'JSAV', 1, 1, 0)
    struct.pack_into('<IIIII', buf, 16, stat_hash, 0, 0, head_sz, len(sec_bytes))
    return bytes(buf) + sec_bytes + tail + pad


class PlaytimeTests(unittest.TestCase):
    def test_read_and_edit_hours_verified(self):
        raw = _make_stat_jsav()
        before = playtime.read(raw)
        self.assertEqual(before['owners'][0]['hours'], 1.0)
        self.assertEqual(before['owners'][1]['hours'], 0.5)

        out, log = playtime.apply(raw, {'lucia': {'hours': 18.5}, 'total': {'hours': 23.0}})
        self.assertEqual(len(log), 2)
        after = playtime.read(out)
        by_key = {o['key']: o for o in after['owners']}
        self.assertEqual(by_key['lucia']['ms'], 18_500 * 3600)
        self.assertEqual(by_key['lucia']['seconds'], 18_500 * 3600 // 1000)
        self.assertEqual(by_key['total']['hours'], 23.0)
        self.assertEqual(by_key['jason']['hours'], 0.5)

    def test_negative_hours_rejected(self):
        raw = _make_stat_jsav()
        with self.assertRaises(playtime.PlaytimeError):
            playtime.apply(raw, {'jason': {'hours': -1}})


if __name__ == '__main__':
    unittest.main()
