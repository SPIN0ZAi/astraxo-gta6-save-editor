# Copyright (C) 2026 Astra XO Contributors - GNU GPL v3
# Based on Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor)
"""Playtime (hours played) reader and editor for decrypted GTA VI JSAV saves.

Reads and updates `totalplayingtimems` and `totalplayinggametimesec` in the
Stats section (`0x0635cbd9`) per owner (`0` = Total, `1` = Lucia, `2` = Jason),
keeping seconds synchronized with milliseconds and reading back the saved bytes
to verify every edit.
"""

from __future__ import annotations

from sgx import money, savedit

SEC_STAT = 0x0635CBD9
BASE_TIME_MS = money.joaat('totalplayingtimems')
BASE_TIME_SEC = money.joaat('totalplayinggametimesec')
OWNERS = ((0, 'total', 'Total'), (1, 'lucia', 'Lucia'), (2, 'jason', 'Jason'))
MS_PER_HOUR = 3_600_000


class PlaytimeError(savedit.SaveError):
    def __init__(self, code='', detail=None):
        super().__init__(code)
        if detail is not None:
            self.detail = detail


def _find_rows(sec_txt: bytes):
    groups, tables = savedit.stat_rows(sec_txt)
    bases = tables['base']
    base_ms = bases.index(BASE_TIME_MS) if BASE_TIME_MS in bases else None
    base_sec = bases.index(BASE_TIME_SEC) if BASE_TIME_SEC in bases else None
    found = {'ms': {}, 'sec': {}}
    for g, G in groups.items():
        for r in range(len(G['value'])):
            b_idx = G['base'][r]
            own = G['owner'][r]
            if own not in (0, 1, 2):
                continue
            entry = {
                'group': g,
                'type': G['type'],
                'row': r,
                'base': b_idx,
                'qual': G['qual'][r],
                'owner': own,
                'value': G['value'][r],
            }
            if base_ms is not None and b_idx == base_ms and own not in found['ms']:
                found['ms'][own] = entry
            elif base_sec is not None and b_idx == base_sec and own not in found['sec']:
                found['sec'][own] = entry
    return found


def read(b: bytes) -> dict:
    """Return playtime in ms/sec/hours for Total (0), Lucia (1), and Jason (2)."""
    sec_txt = savedit.section(b, SEC_STAT)
    found = _find_rows(sec_txt)
    owners = []
    for own_idx, key, label in OWNERS:
        ms_row = found['ms'].get(own_idx)
        sec_row = found['sec'].get(own_idx)
        ms_val = int(ms_row['value']) if ms_row else (int(sec_row['value']) * 1000 if sec_row else None)
        sec_val = int(sec_row['value']) if sec_row else (ms_val // 1000 if ms_val is not None else None)
        owners.append({
            'owner': own_idx,
            'key': key,
            'label': label,
            'available': ms_row is not None or sec_row is not None,
            'ms': ms_val,
            'seconds': sec_val,
            'hours': round(ms_val / MS_PER_HOUR, 3) if ms_val is not None else None,
        })
    return {'owners': owners}


def apply(b: bytes, edits: dict) -> tuple[bytes, list[dict]]:
    """Apply playtime edits: `{ 'lucia': {'hours': 18.5}, 'total': {'hours': 23.0} }` or `{'0': {'ms': ...}}`."""
    if not isinstance(edits, dict) or not edits:
        raise PlaytimeError('bad_value', 'Expected non-empty playtime edits.')

    sec_txt = savedit.section(b, SEC_STAT)
    found = _find_rows(sec_txt)
    key_to_owner = {'0': 0, 'total': 0, '1': 1, 'lucia': 1, '2': 2, 'jason': 2}

    stat_changes = []
    expected_ms = {}
    log_entries = []

    for raw_k, spec in edits.items():
        k = str(raw_k).strip().lower()
        if k not in key_to_owner:
            raise PlaytimeError('bad_value', f'Unknown owner key: {raw_k!r}')
        own = key_to_owner[k]
        if not isinstance(spec, dict):
            raise PlaytimeError('bad_value', f'Expected dict for {raw_k!r}')

        if 'ms' in spec and spec['ms'] is not None:
            new_ms = int(spec['ms'])
        elif 'hours' in spec and spec['hours'] is not None:
            hrs = float(spec['hours'])
            if hrs < 0 or hrs > 1_000_000:
                raise PlaytimeError('out_of_range', f'Hours out of range: {hrs}')
            new_ms = int(round(hrs * MS_PER_HOUR))
        else:
            raise PlaytimeError('bad_value', f'Provide hours or ms for {raw_k!r}')

        if new_ms < 0:
            raise PlaytimeError('out_of_range', 'Playtime cannot be negative.')

        ms_row = found['ms'].get(own)
        sec_row = found['sec'].get(own)
        if not ms_row and not sec_row:
            raise PlaytimeError('not_found', f'No playtime stat row found for owner {own}.')

        if ms_row:
            lo, hi = savedit.TYPE_RANGE[ms_row['type']]
            if not lo <= new_ms <= hi:
                raise PlaytimeError('out_of_range', f'ms {new_ms} out of range for {ms_row["type"]}')
            if int(ms_row['value']) != new_ms:
                stat_changes.append({
                    'group': ms_row['group'],
                    'row': ms_row['row'],
                    'base': ms_row['base'],
                    'qual': ms_row['qual'],
                    'owner': own,
                    'value': ms_row['value'],
                    'newValue': new_ms,
                })
        if sec_row:
            new_sec = new_ms // 1000
            lo, hi = savedit.TYPE_RANGE[sec_row['type']]
            if not lo <= new_sec <= hi:
                raise PlaytimeError('out_of_range', f'seconds {new_sec} out of range for {sec_row["type"]}')
            if int(sec_row['value']) != new_sec:
                stat_changes.append({
                    'group': sec_row['group'],
                    'row': sec_row['row'],
                    'base': sec_row['base'],
                    'qual': sec_row['qual'],
                    'owner': own,
                    'value': sec_row['value'],
                    'newValue': new_sec,
                })

        expected_ms[own] = new_ms
        log_entries.append({
            'owner': own,
            'from_ms': ms_row['value'] if ms_row else (sec_row['value'] * 1000),
            'to_ms': new_ms,
        })

    if not stat_changes:
        return b, []

    out, _ = savedit.apply(b, {'stats': stat_changes})
    # Rule 3: read back what was written and verify every edited owner matches.
    after = read(out)
    by_own = {row['owner']: row for row in after['owners']}
    for own, exp_ms in expected_ms.items():
        got = by_own.get(own, {}).get('ms')
        if got != exp_ms and (by_own.get(own, {}).get('seconds') != exp_ms // 1000):
            raise PlaytimeError('verify_failed', f'Owner {own}: expected {exp_ms} ms, got {got}')

    return out, log_entries
