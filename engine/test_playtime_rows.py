"""Playtime (Trial) selector tests. No saves, accounts or network needed."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import money
from sgx import savedit as stats


def section(total=180009, owners=(0, 1, 2), group='$0x97232209'):
    # Include an activity-specific total before the true total, plus a second clock.
    rows = {stats.K_BASE: [0, 1, 0, 0, 0], stats.K_QUAL: [3, 0, 0, 0, 0],
            stats.K_OWNER: [0, 0, *owners], stats.K_VAL: [42, 1564038047, total, 60007, 120002]}
    names = [money.joaat('totalplayingtimems'), money.joaat('totalplayinggametimesec')]
    return json.dumps({stats.STAT_PATH[0]: {stats.STAT_PATH[1]: {stats.T_BASE: names, group: rows}}}).encode()


class ClockTests(unittest.TestCase):
    def test_only_real_playtime(self):
        items = money.playtime_items(section())
        self.assertEqual([(x['inv'], x['value'], x['remainder']) for x in items], [(0, 1, 7), (1, 2, 2)])

    def test_refuse_ambiguous_or_inconsistent_records(self):
        for text in [section(10), section(owners=(0, 1, 1)), section(group='$0x085ee24c'), b'{}']:
            self.assertEqual(money.playtime_items(text), [])


if __name__ == '__main__':
    unittest.main()
