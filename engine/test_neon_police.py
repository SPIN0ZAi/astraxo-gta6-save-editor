r"""Offline test of the 0.4.0 police versions and the Tempesta in engine/neon_vehicles.py (plan M4, "police looks and
conversions"): '19 Bravado Buffalo (police), Pegassi Tempesta (police) and the plain Pegassi Tempesta with its 27 Neon Tide
MOD_ROWS. A plain script: PASS/FAIL counts, exit 0 only when every check passed. No PS5, no GarlicSaves, no network, no
ports, and it writes nothing (every edit is made in memory and thrown away).

Inputs, read only:
  copies of decrypted saves: engine\testdata\vehicles (save01.dat ... with MANIFEST.json and their sha256), else
  <tree>\testdata\vehicles; --all also every distinct copy in the other testdata folders beside them (page, weapons,
  outfits). Never the editor's live data folder.
  engine\neon\vehicles.json (the JSON the catalog reads), engine\tested.json (the owner's switch file), engine\neon_catalog
  (which pictures the page may show), and Neon Tide 0.5.18's builds.rs / save.rs when the folder is beside the tree
  (Desktop\neon-tide-0.5.18): the data cross-check, SKIPPED without it.

  python engine\test_neon_police.py [--all]

What is checked, against the bytes, with this test's own reader and record builder (not the module's):
  A json      vehicles.json reads; the police builds and MOD_ROWS have the shape the writer needs; they are Neon Tide's
  B catalog   the 3 items: ids, names, maker, class, their model's picture with its credit label (no picture of their own,
              no SixStarMods text), trial badges police / police / shared; engine\tested.json releases nothing; a
              tested.json entry lifts one badge only
  C add       each item on save copies: the bytes are the old file plus exactly the expected inserted text (the vehicle
              row, the record, and for the Tempesta its 26 main-list rows (27 less the tracker row), its ParentGuids entry and its registry entries);
              every section reads as JSON; the file ends as the game writes it; no other section, gap or header field
              changes; it round-trips through _load/_rebuild; money.scan reads it; vehicles() names it
  D tempesta  the 26 MOD_ROWS in order under the new row and nothing else; its serial unique in the save; its record
              number (Neon Tide's rule from the key), unique among the save's records
  E police    the police parts in the record's section 1 (the paint job, the roof bar and the shared police parts, the
              omitted part left out), the spec in the header, the item in the row
  F limits    the 40 (rule rows and rule cars), one of each model (owned, in one basket, a police spec item, Garage
              copies), the Items ceiling (+27 for a Tempesta)
  G undo      the original bytes back: each item, two at once, one by one in both orders, after another edit appended
              rows and ParentGuids entries; refused once a guard sees a change
  H gates     trials refused without trials (engine, patch_phone and money.patch under a user policy) and allowed for the
              owner; money.patch gives the same bytes as the engine's direct way; no policy: phone_not_enabled
The review of 0.4.0-police (2026-12-02) added one case per finding:
  I guards    six branches no case above reached, each failing on its mutant: a key with equal halves gets record number 1;
              a serial drawn equal to a build's configuration is drawn again; two of the 26 rows swapped, or the vehicle's
              guid twice in ParentGuids, is refused (vehicle_changed); undo shifts a weapons-list row under a later
              ParentGuids entry too; a Tempesta at 5,806 Items is itemsOver (5,833), at 5,805 not (5,832)
  J items     the catalog's itemsAdd (27 for a Tempesta, else 1) is what the add writes; the users' ceiling of 5,832 takes a
              Tempesta up to 5,805 Items and refuses it at 5,806
  K steps     the numbers the PS5 steps quote, on these copies (rows, cars, Lucia's Items; Jason's unchanged); the key comes
              back from the save (added_keys); the file size moves with the random draw, so the steps give none
  L credits   NOTICE.md names what neon_vehicles.py now takes from Neon Tide (MOD_ROWS rows, police builds and looks, the
              record number) and no longer calls the Tempesta withheld; docs\API.md says 196 cars; page040_mock's comment
UNPROVEN here (only the owner's PS5 test can tell): that the game lists, delivers and keeps any of the three.
"""
import glob, hashlib, json, os, random, re, struct, sys, time, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import money                      # noqa: E402
import neon_vehicles as nv        # noqa: E402

sys.stdout.reconfigure(errors='replace')
PASSED, FAILED, SKIPPED = [], [], []
T0 = time.monotonic()
CODE, INVS, TABLE, REG, MAIN, PARENTS = '$0x7a47cb05', '$0x789bdd41', '$0x6ebbccb1', '$0xabb1e011', '$0xfc8f2620', '$0xd558e4da'
GUID, PARENT, ITEM, SLOT, QTY, FLAG = '$0xb4bfeab1', '$0xc5730137', '$0xbe8e255c', '$0x12ae4287', '$0xe3fead7a', '$0x63b44f39'
MAIN_COLS = (GUID, PARENT, ITEM, SLOT, QTY, FLAG)
VEH_COLS = (GUID, PARENT, ITEM, SLOT, QTY, FLAG, '$0x3ac987de', '$0xc63eb2eb', '$0x851442d9', '$0xb3d46c50', '$0xa5a2cfed',
            '$0xd65b1f97', '$0x28ce0fff', '$0xfb1eff6a', '$0xb4ca9f4d', '$0xa0481ea1', '$0xcba9e511', '$0x953769aa',
            '$0x6a775761')
SERIAL, KEYS, PRESET, RADIO = '$0x851442d9', '$0xd65b1f97', '$0xcba9e511', '$0x6a775761'
OMITTED, ROOF_BAR = 0xbcd8a25f, 0xb7ec0dd7
# 2026-12-05 (Save Garage 1.50.0, PS5-tested there): no tracker goes into an added car, neither the part word
# (advanced_tracker = OMITTED, integrated_tracker) nor the main-list row (vehiclemod_advanced/integrated_tracker)
TRACKERS = {0xbcd8a25f, 0x3a402c7e}


def _plate_words():
    # 0.8.3 (car audit, Save Garage PLATE WORD): the game's plate_text words, read from the vendored data file itself
    import importlib.util
    sp = importlib.util.spec_from_file_location('gp_data', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sgx', 'garageplates.py'))
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    return frozenset(mod.PLATE_TEXT_WORDS)


PLATE_WORDS = _plate_words()
TRACKER_ROWS = {0x2650b00f, 0x24532939}
TEM_ROWS = 26          # the Tempesta's 27 Neon Tide MOD_ROWS less its vehiclemod_advanced_tracker row
SHARED_POLICE = (0xbae6a806, 0xe98f6ca0, 0x454727a6, ROOF_BAR, 0x5603ac09)       # Neon Tide builds.rs POLICE_SHARED
OWNER = {'phone': True, 'phone_rule': 'cars', 'phone_trials': True, 'items_max': None}
USER = {'phone': True}            # the user build's defaults: rule rows, no trials, Items refused above 5,832
IDS = ('buffalo6_police', 'tempesta_police', 'tempesta')
LEARNED = {'aleutian': 148, 'apc': 54, 'bison1800': 150}     # police builds learned 2026-12-02: their part counts
NAMES = {'buffalo6_police': "'19 Buffalo (police)", 'tempesta_police': 'Tempesta (police)',
         'tempesta': 'Gold Rush Tempesta'}     # 0.8.9: the plain tempesta's build is the game's Gold Rush Tempesta (its preset and parts): one car, that name
BADGE = {'buffalo6_police': 'police', 'tempesta_police': 'police', 'tempesta': 'shared'}
NT_SRC = os.path.join(os.path.dirname(W), 'neon-tide-0.5.18', 'neon-save-editor', 'src')
J = money.joaat
REAL_SWITCHES = nv._switches      # engine\tested.json; pinned to none for the run, so badges never depend on the file


def check(ok, name, detail=''):
    (PASSED if ok else FAILED).append(name)
    if not ok:
        print('    FAIL', name, ('-- ' + str(detail)[:400]) if detail != '' else '', flush=True)
    return ok


def raises(code, fn, *a, **k):
    try:
        fn(*a, **k)
    except money.SaveError as e:
        return str(e) == code
    return False


def seed(n):
    money._RNG = random.Random(n)


class Scripted:
    """money._RNG whose first randint answers are given (to force a collision), then a seeded Random."""
    def __init__(self, first, n):
        self.first, self.rng = list(first), random.Random(n)

    def randint(self, a, b):
        return self.first.pop(0) if self.first else self.rng.randint(a, b)

    def choice(self, seq):
        return self.rng.choice(seq)


def s32(v):
    v &= 0xffffffff
    return v - (1 << 32) if v >= 1 << 31 else v


def roundtrip(b):
    ents, secs, gaps, head, tail = money._load(b)
    return money._rebuild(head, ents, secs, gaps, tail)


# ---------------- inputs ----------------
def data_dir():
    for d in (os.path.join(HERE, 'testdata', 'vehicles'), os.path.join(W, 'testdata', 'vehicles')):
        if os.path.isfile(os.path.join(d, 'MANIFEST.json')):
            return d
    return None


def load_copies(d):
    man = json.load(open(os.path.join(d, 'MANIFEST.json'), encoding='utf-8'))
    out = {}
    for s in man['saves']:
        p = os.path.join(d, s['file'])
        b = open(p, 'rb').read() if os.path.isfile(p) else b''
        if check(hashlib.sha256(b).hexdigest() == s['sha256'], 'input: %s is the copy MANIFEST.json names' % s['file']):
            out[s['file']] = b
    return out


def other_copies(d):
    """Every distinct save copy in the testdata folders beside d (page, weapons, outfits ...), for --all."""
    seen = {}
    for f in sorted(glob.glob(os.path.join(os.path.dirname(d), '*', '*.dat'))):
        b = open(f, 'rb').read()
        seen.setdefault(hashlib.sha256(b).hexdigest(), (os.path.relpath(f, os.path.dirname(d)), b))
    return list(seen.values())


RAW = json.load(open(os.path.join(HERE, 'neon', 'vehicles.json'), encoding='utf-8'))     # the JSON the catalog reads
MODELS = {m['id']: m for m in RAW['models']}


def expected(i):
    """expected0(i), and since 1.2.7 (Save Garage TRUNKS OF ADDED CARS / POLICE TRUNKS 1.59.1) a model without MOD_ROWS
    gets one trunk row: vehicle_trunk_storage_<n> at slotid_trunk, not equipped, n from Save Garage's own MODELS table
    (read here from engine/sgx, not from the writer), none for a trunkless model."""
    e = expected0(i)
    if not e['rows']:
        from sgx import garage as SG
        n = (SG.MODELS.get(e['model']) or {}).get('trunk') or 0
        if n in (2, 4, 6, 10):
            e['rows'] = [(J('vehicle_trunk_storage_%d' % n) & 0xffffffff, J('slotid_trunk') & 0xffffffff, False)]
    return e


def expected0(i):
    """What the writer must write for offered id i (no aircraft), from vehicles.json alone: model, spec, row item, serial
    (None: one of its own), preset, the record's section-1 parts, the rows under it."""
    base = MODELS[i[:-len('_police')]] if i in ('buffalo6_police', 'tempesta_police') else MODELS[i]
    b, pb = base['build'], base.get('police_build') or {}
    rows = [tuple(r) for r in base.get('mod_rows') or [] if r[0] not in TRACKER_ROWS]
    if i == 'buffalo6_police':          # 0.6.5 (Save Garage 1.51.0's police look, PS5-tested there; before: the police spec,
        # which the game took off the owner's car list for 6 of 7 such cars): normal spec and item, the patrol parts as
        # read less the tracker word, OriginalPresets 0, no rows under it (as its plain phone-list add)
        return {'model': base['hash'], 'spec': b['spec'], 'item': b['item'], 'serial': None, 'preset': 0,
                'parts': [p for p in pb['parts'] if p not in TRACKERS and p not in PLATE_WORDS], 'rows': rows}
    if i == 'tempesta_police':          # the police look: normal spec and item, patrol parts, MOD_ROWS; 0.6.5: OriginalPresets 0
        # and without the roof siren mount, both added from community info on 2026-12-02 (Save Garage writes neither)
        return {'model': base['hash'], 'spec': b['spec'], 'item': b['item'], 'serial': None, 'preset': 0,
                'parts': [p for p in pb['parts'] if p not in TRACKERS and p not in PLATE_WORDS and p != J('tempesta_siren_roof_mount_01')], 'rows': rows}
    # 0.8.3 (car audit): every add has a serial of its own and its build's plate_text words left out
    return {'model': base['hash'], 'spec': b['spec'], 'item': b['item'], 'serial': None,
            'preset': b['preset'] or 0, 'parts': [p for p in b['parts'] if p not in TRACKERS and p not in PLATE_WORDS], 'rows': rows}


def name_badge(i):
    """The name and trial badge vehicles() must give an added row of offered id i (tested.json pinned to none)."""
    return NAMES.get(i) or MODELS[i]['name'], BADGE.get(i, nv.trial(nv.catalog_data()['offer'][i], set()))


# ---------------- the test's own reader ----------------
def json_end(b):
    n = sum(struct.unpack_from('<II', b, 8))
    e = struct.unpack_from('<IIIII', b, 16 + 20 * (n - 1))
    return e[3] + e[4] + 4


def game_end(b):
    """The file ends as the game writes it: ']\\r\\n}', then 2..17 zero bytes up to a multiple of 16."""
    e = json_end(b)
    return b[e - 4:e] == b']\r\n}' and len(b) == (e + 2 + 15) // 16 * 16 and not b[e:].strip(b'\0') and 2 <= len(b) - e <= 17


def file_parts(b):
    n = sum(struct.unpack_from('<II', b, 8))
    ents = [struct.unpack_from('<IIIII', b, 16 + 20 * i) for i in range(n)]
    secs = {e[0]: b[e[3]:e[3] + e[4]] for e in ents}
    gaps = [b[ents[i][3] + ents[i][4]:ents[i + 1][3]] for i in range(n - 1)]
    return ents, secs, gaps, b[16 + 20 * n:ents[0][3]], b[:16]


def only_changed(old, new, changed):
    eo, so, go, ho, h0 = file_parts(old)
    en, sn, gn, hn, h1 = file_parts(new)
    return (h0 == h1 and ho == hn and go == gn and [e[:3] for e in eo] == [e[:3] for e in en]
            and all(so[k] == sn[k] for k in so if k not in changed) and set(so) == set(sn))


def sections_read(b):
    try:
        ents, secs, *_ = money._load(b)
        for s in secs:
            json.loads(s)
        return True
    except (ValueError, money.SaveError):
        return False


def flat(v):
    return (v.get('$data') or []) if isinstance(v, dict) else v


def inv0(b):
    ents, secs, *_ = money._load(b)
    return json.loads(secs[money._sec(ents, money.SEC_INV)])[CODE]['$0xd3f59a5e'][INVS][0]


def recs_of(b):
    ents, secs, *_ = money._load(b)
    return json.loads(secs[money._sec(ents, money.SEC_VEH)])[CODE]['$0x7e56d644']['$0x74b31be3']


def view(b):
    """Inventory 0 as this test reads it: table {col: values}, main {col: values}, registry, parents, records."""
    inv = inv0(b)
    return ({k: flat(v) for k, v in inv[TABLE].items()}, {k: flat(v) for k, v in inv[MAIN].items()}, flat(inv[REG]),
            flat(inv[PARENTS]), recs_of(b))


S = J
PERSONAL, POOL, VEH_STORAGE = S('vehicle_storage_personal'), 0xd74179c5, S('vehicle_storage')


def street(b):
    """(row, parent, radio) of the street car: the first row with a record and Properties 0 whose container is
    vehicle_storage_personal or the pool, directly under vehicle_storage."""
    t, m, reg, par, recs = view(b)
    keys = {r['$0x1b60404d'] & 0xffffffff for r in recs}
    node = {g: (p, i & 0xffffffff) for g, p, i in zip(m[GUID], m[PARENT], m[ITEM])}
    for r, k in enumerate(t[KEYS]):
        if not (k and (k & 0xffffffff) in keys and t['$0xb4ca9f4d'][r] == 0):
            continue
        p = t[PARENT][r]
        c = node.get(par[p]) if 0 <= p < len(par) else None
        up = node.get(par[c[0]]) if c and 0 <= c[0] < len(par) else None
        if c and c[1] in (PERSONAL, POOL) and up and up[1] == VEH_STORAGE:
            return r, p, (t[RADIO][r] & 0xffffffff) or 0xe3d4f136
    return None


def new_parent(b):
    """(parent index new phone rows get, the guid ParentGuids gains first or None), read here: beside a personal street car
    its parent; with the street car in the pool (2026-12-03, the owner's PS5: pool cars are not in Scooter Bros) the one
    vehicle_storage_personal row under vehicle_storage, given its ParentGuids entry when it has none."""
    t, m, reg, par, recs = view(b)
    node = {g: (p, i & 0xffffffff) for g, p, i in zip(m[GUID], m[PARENT], m[ITEM])}
    _, p, _ = street(b)
    if node[par[p]][1] != POOL:
        return p, None
    hits = [g for g, (q, i) in node.items() if i == PERSONAL and 0 <= q < len(par) and node.get(par[q], (0, 0))[1] == VEH_STORAGE]
    if len(hits) != 1 or par.count(hits[0]) > 1:
        return p, None
    return (par.index(hits[0]), None) if hits[0] in par else (len(par), hits[0])


def walk(blob):
    """[(id, length, flag, offset of the bytes)] of a record's sections after the 26-byte header, and the end mark's
    footer; None when the walk does not end exactly at the end mark."""
    at, out = 26, []
    while at + 12 <= len(blob):
        sid, ln, fl = struct.unpack_from('<III', blob, at)
        if sid == 0xffffffff:
            return (out, struct.unpack_from('<I', blob, at + 4)[0]) if at + 12 == len(blob) else None
        out.append((sid, ln, fl, at + 12))
        at += 12 + ln
    return None


def last_parked_footer(b):
    foot = 2
    for r in recs_of(b):
        blob = bytes(r['$0x08ccb621']['$data'])
        w = walk(blob)
        if w and w[0] and w[0][-1][:3] == (7, 8, 0) and zlib.crc32(blob) == r['$0x5405a4f4']:
            text = blob[w[0][-1][3]:w[0][-1][3] + 8].split(b'\0')[0]
            if re.fullmatch(rb'[A-Z0-9 ]*', text) and not blob[w[0][-1][3] + len(text):w[0][-1][3] + 8].strip(b'\0'):
                foot = w[1]
    return foot


def my_record(spec, model, parts, plate, footer, number):
    """The record as the plan and Neon Tide build_record write it out, built here on its own: header with the u16 number
    at bytes 24-25, section 1 (parts), section 5 (a full tank), section 7 (the plate), end mark, footer, 0."""
    body = struct.pack('<IIIIII', 0, 0, 10, 1, spec, model) + struct.pack('<H', number)
    body += struct.pack('<IIII', 1, 4 * (len(parts) + 1), 0, len(parts)) + struct.pack('<%dI' % len(parts), *parts)
    body += bytes.fromhex('05000000' '0c000000' '01000000' '0000803f' '00000000' '00000000')
    body += bytes.fromhex('07000000' '08000000' '00000000') + plate.encode()
    body += b'\xff\xff\xff\xff' + struct.pack('<II', footer, 0)
    return struct.pack('<I', len(body)) + body[4:]


def rec_text(key, blob):
    return ('{"$0x1b60404d":%d,"$0x68c27e33":1,"$0x5405a4f4":%d,"$0x08ccb621":{"$content":"char_array","$data":[%s]}}'
            % (key, zlib.crc32(blob) & 0xffffffff, ','.join(map(str, blob)))).encode()


def insert_expected(old, adds):
    """The bytes the edit must give, built here by inserting the expected text into the old file's inventory and vehicle
    sections at places found here: the 19 table columns, the 6 main-list columns, the registry (each vehicle's entry, then
    its rows' entries: Neon Tide with_edits' order), ParentGuids and the record list. adds: one dict per vehicle with
    exp (expected()), key, guid, plate, serial, number and kids (the guids of the rows under it)."""
    ents, secs, gaps, head, tail = money._load(old)
    i_inv, i_veh = money._sec(ents, money.SEC_INV), money._sec(ents, money.SEC_VEH)
    inv, veh = secs[i_inv], secs[i_veh]
    i0 = inv.index(b'"%s":[' % INVS.encode())
    t0, m0 = inv.index(b'"%s":{' % TABLE.encode(), i0), inv.index(b'"%s":{' % MAIN.encode(), i0)
    t, m, reg, par, _ = view(old)
    n, main_n, n_par = len(t[GUID]), len(m[GUID]), len(par)
    _, _, radio = street(old)
    parent, first = new_parent(old)
    footer = last_parked_footer(old)
    tv, mv, rv, pv, recs = {c: [] for c in VEH_COLS}, {c: [] for c in MAIN_COLS}, [], [] if first is None else [first], []
    for j, a in enumerate(adds):
        e = a['exp']
        cells = [a['guid'], parent, e['item'] & 0xffffffff, 576059957, 1, 'true', 0, 0, s32(a['serial']), 0, 0, s32(a['key']),
                 32, 0, 0, 0, s32(e['preset']), 'true', s32(radio)]
        for c, v in zip(VEH_COLS, cells):
            tv[c].append(str(v))
        rv.append(((n + j) << 4) | 2)
        if e['rows']:
            pv.append(a['guid'])
            for (it, sl, fl), g in zip(e['rows'], a['kids']):
                for c, v in zip(MAIN_COLS, (g, n_par + len(pv) - 1, it, sl, 1, 'true' if fl else 'false')):
                    mv[c].append(str(v))
                rv.append(((main_n + len(mv[GUID]) - 1) << 4) | 1)
        recs.append(rec_text(a['key'], my_record(e['spec'], e['model'], e['parts'], a['plate'], footer, a['number'])))
    ins = []
    for c in VEH_COLS:
        ins.append((inv.index(b']', inv.index(b'"%s":' % c.encode(), t0)), (',' + ','.join(tv[c])).encode()))
    if mv[GUID]:
        for c in MAIN_COLS:
            ins.append((inv.index(b']', inv.index(b'"%s":' % c.encode(), m0)), (',' + ','.join(mv[c])).encode()))
    ins.append((inv.index(b']', inv.index(b'"%s":' % REG.encode(), t0)), (',' + ','.join(map(str, rv))).encode()))
    if pv:
        ins.append((inv.index(b']', inv.index(b'"%s":' % PARENTS.encode(), t0)), (',' + ','.join(map(str, pv))).encode()))
    for pos, text in sorted(ins, reverse=True):
        inv = inv[:pos] + text + inv[pos:]
    e = veh.rindex(b']')
    veh = veh[:e] + (b',' if veh[e - 1:e] != b'[' else b'') + b','.join(recs) + veh[e:]
    secs[i_inv], secs[i_veh] = inv, veh
    return money._rebuild(head, ents, secs, gaps, tail)


def adds_from(old, new, log):
    """The random parts of an add (guids, keys, plates, serials, numbers), read from the new file and the log."""
    t0, m0 = view(old)[:2]
    t1, m1, _, _, recs = view(new)
    n, main_n = len(t0[GUID]), len(m0[GUID])
    out, k = [], 0
    for j, v in enumerate(log['vehicles']):
        e = expected(v['id'])
        kids = m1[GUID][main_n + k:main_n + k + len(e['rows'])]
        k += len(e['rows'])
        out.append({'id': v['id'], 'exp': e, 'key': v['key'], 'guid': t1[GUID][n + j], 'plate': v['plate'],
                    'serial': t1[SERIAL][n + j] & 0xffffffff, 'number': v['number'], 'kids': kids})
    return out


def full_check(name, old, new, log, rule='rows'):
    """Everything an add of these items must hold, from this test's own reading of the bytes."""
    adds = adds_from(old, new, log)
    check(new == insert_expected(old, adds), name + ': bytes = the old file + exactly the expected inserted text '
                                                    '(row, record, rows under it, ParentGuids, registry)')
    check(only_changed(old, new, {money.SEC_INV, money.SEC_VEH}), name + ': no other section, gap or header field changed')
    check(sections_read(new), name + ': every section reads as JSON')
    check(game_end(new), name + ': the file ends ]\\r\\n} + the game\'s 2..17 zero bytes, to a multiple of 16')
    check(roundtrip(new) == new, name + ': the edited file round-trips through _load/_rebuild')
    try:
        money.scan(new)
        money.scan(new, OWNER)
        scanned = True
    except Exception:
        scanned = False
    check(scanned, name + ': money.scan reads the edited file (with and without a policy)')
    t0, m0, reg0, par0, recs0 = view(old)
    t1, m1, reg1, par1, recs1 = view(new)
    used = money._used_guids(money._invs(money._load(old)[1][money._sec(money._load(old)[0], money.SEC_INV)]))
    guids = [a['guid'] for a in adds] + [g for a in adds for g in a['kids']]
    check(len(set(guids)) == len(guids) and not set(guids) & used and all(1 <= g < 2 ** 63 for g in guids),
          name + ': new guids unique in every list of every inventory, positive int64')
    numbers = [r_['b24'] for r_ in nv._records(recs1)] if nv._records(recs1) is not None else []
    for j, a in enumerate(adds):
        e, r = a['exp'], len(t0[GUID]) + j
        rec = next(x for x in recs1 if x['$0x1b60404d'] == a['key'])
        blob = bytes(rec['$0x08ccb621']['$data'])
        w = walk(blob)
        sec = {x[0]: x for x in (w[0] if w else [])}
        got_parts = list(struct.unpack_from('<%dI' % struct.unpack_from('<I', blob, sec[1][3])[0], blob, sec[1][3] + 4)) if 1 in sec else None
        check(w and [x[0] for x in w[0]] == [1, 5, 7] and struct.unpack_from('<I', blob, 0)[0] == len(blob)
              and struct.unpack_from('<III', blob, 4) == (0, 10, 1) and zlib.crc32(blob) == rec['$0x5405a4f4'],
              name + ' %s: record laid out 1,5,7, length and CRC right' % a['id'])
        check(got_parts is not None and not TRACKERS & set(got_parts),
              name + ' %s: no tracker word (advanced_tracker / integrated_tracker) in the written parts' % a['id'])
        check(struct.unpack_from('<II', blob, 16) == (e['spec'], e['model']) and got_parts == e['parts'],
              name + ' %s: spec %08x, model %08x, section 1 = the expected %d parts' % (a['id'], e['spec'], e['model'], len(e['parts'])))
        num = struct.unpack_from('<H', blob, 24)[0]
        # 0.8.3 (car audit): every add, not only a model with MOD_ROWS, gets a number from the key and a serial of its own
        check(num == a['number'] == (((a['key'] >> 16) ^ a['key']) & 0xffff or 1) and num != 0 and numbers.count(num) == 1,
              name + ' %s: record number %d = Neon Tide\'s rule from the key, non-zero, no other record has it' % (a['id'], num))
        serials = [x & 0xffffffff for x in t1[SERIAL]]
        configs = {m['build']['config'] & 0xffffffff for m in RAW['models'] if m.get('build')}
        check(serials.count(a['serial']) == 1 and (t1[SERIAL][r] & 0xffffffff) == a['serial']
              and a['serial'] not in {x & 0xffffffff for x in t0[SERIAL]}
              and a['serial'] not in configs and a['serial'] != 0,
              name + ' %s: serial %08x of its own: unique in the save, no build\'s configuration' % (a['id'], a['serial']))
        if e['rows']:
            under = [x for x, p in enumerate(m1[PARENT]) if 0 <= p < len(par1) and par1[p] == a['guid']]
            check(par1.count(a['guid']) == 1 and par1[len(par0):].count(a['guid']) == 1
                  and [(m1[ITEM][x] & 0xffffffff, m1[SLOT][x] & 0xffffffff, m1[QTY][x], m1[FLAG][x]) for x in under]
                  == [(it, sl, 1, fl) for it, sl, fl in e['rows']] and len(under) in (TEM_ROWS, 1)
                  and all(t1[PARENT][x] != par1.index(a['guid']) for x in range(len(t1[GUID])))
                  and not any(m1[GUID][x] in par1 for x in under),
                  name + ' %s: the 26 MOD_ROWS (27 less the tracker row), or (1.2.7) its one trunk row, under the new row in order (quantity 1), its guid in ParentGuids once, '
                         'nothing else under it, nothing under them' % a['id'])
            check(not TRACKER_ROWS & {m1[ITEM][x] & 0xffffffff for x in under},
                  name + ' %s: no vehiclemod_*_tracker row under the new car' % a['id'])
        else:
            check(not any(par1[p] == a['guid'] for p in range(len(par1))),
                  name + ' %s: nothing under it' % a['id'])
        check((t1[ITEM][r] & 0xffffffff) == e['item'] and t1[PRESET][r] == s32(e['preset'])
              and re.fullmatch(r'AXO[A-Z0-9]{5}', a['plate']) is not None,
              name + ' %s: row item %08x, OriginalPresets %d, plate AXO+5' % (a['id'], e['item'], e['preset']))
    k = len(adds)
    kids = sum(len(a['exp']['rows']) for a in adds)
    np_ = sum(1 for a in adds if a['exp']['rows']) + (new_parent(old)[1] is not None)    # + personal storage's own entry
    check(reg1[:len(reg0)] == reg0 and len(reg1) == len(reg0) + k + kids and par1[:len(par0)] == par0
          and len(par1) == len(par0) + np_,
          name + ': registry +%d entries, ParentGuids +%d, the old ones unchanged' % (k + kids, np_))
    ps0, ps1 = nv.phone_state(old, rule), nv.phone_state(new, rule)
    check(ps1['rows'] == ps0['rows'] + k and ps1['cars'] == ps0['cars'] + k and ps1['itemsNow'] == ps0['itemsNow'] + k + kids,
          name + ': rows and cars +%d, Items +%d' % (k, k + kids))
    rows = nv.vehicles(new)['rows'][len(t0[GUID]):]
    check([(x['id'], x['name'], x['added'], x['record'], x['trial']) for x in rows]
          == [(a['id'],) + name_badge(a['id'])[:1] + (True, 'new') + name_badge(a['id'])[1:] for a in adds],
          name + ': vehicles() names each as offered, added by us, record new, its trial badge',
          [(x['id'], x['name'], x['added']) for x in rows])
    back, ulog = nv.remove_phone_cars(new, [a['key'] for a in adds])
    check(back == roundtrip(old) and ulog['removed'] == [a['id'] for a in adds],
          name + ': undo gives the original bytes back', ulog.get('removed'))
    return adds


# ---------------- in-memory edits of a save (test inputs) ----------------
def edit_inv(b, fn):
    ents, secs, gaps, head, tail = money._load(b)
    i = money._sec(ents, money.SEC_INV)
    secs[i] = fn(secs[i])
    return money._rebuild(head, ents, secs, gaps, tail)


def set_main_cell(b, col, row, val):
    def fn(s):
        t0, t1 = money._list_bounds(s, 0, money.K_MAIN)
        k = s.index(b'"%s":' % col.encode(), t0, t1)
        q = s.index(b']', k)
        a = s.rindex(b'[', k, q) + 1
        toks = s[a:q].split(b',')
        toks[row] = val
        return s[:a] + b','.join(toks) + s[q:]
    return edit_inv(b, fn)


def set_table_cell(b, col, row, val):
    def fn(s):
        t0, t1 = money._list_bounds(s, 0, TABLE)
        k = s.index(b'"%s":' % col.encode(), t0, t1)
        q = s.index(b']', k)
        a = s.rindex(b'[', k, q) + 1
        toks = s[a:q].split(b',')
        toks[row] = val
        return s[:a] + b','.join(toks) + s[q:]
    return edit_inv(b, fn)


def append_other(b, parent_guid, row_guid, under_index=None):
    """Another edit that only appends, as another writer of the same pass would (a gun kit, a Garage copy): a ParentGuids
    entry `parent_guid` (unless under_index names an existing entry) and one main-list row `row_guid` under it,
    registered (row << 4) | 1."""
    def fn(s):
        inv = money._invs(s)[0]
        n_par, n_main = len(money._data(inv[money.K_PARENTS])), len(money._data(inv[money.K_MAIN][money.K_GUID]))
        p = under_index
        if p is None:
            s = money._append(s, 0, money.K_PARENTS, b'%d' % parent_guid)
            p = n_par
        s = money._append_rows(s, 0, money.K_MAIN, {money.K_GUID: [b'%d' % row_guid], money.K_PARENT: [b'%d' % p],
                                                    money.K_ITEM: [b'%d' % J('test_other_writer')], money.K_SLOT: [b'0'],
                                                    money.K_QTY: [b'1'], money.K_FLAG: [b'false']})
        return money._append(s, 0, money.K_ITEMS, b'%d' % ((n_main << 4) | 1))
    return edit_inv(b, fn)


def set_number(b, key, number):
    """Record `key`'s bytes 24-25 set to number, its CRC written again."""
    ents, secs, gaps, head, tail = money._load(b)
    i = money._sec(ents, money.SEC_VEH)
    s = secs[i]
    start = s.index(b'{"$0x1b60404d":%d,' % key)
    end = s.index(b']}}', start) + 3
    blob = bytearray(json.loads(s[start:end])['$0x08ccb621']['$data'])
    struct.pack_into('<H', blob, 24, number)
    secs[i] = s[:start] + rec_text(key, bytes(blob)) + s[end:]
    return money._rebuild(head, ents, secs, gaps, tail)


def free_cars(b, n, rule_owned=True):
    """n offered, sure, non-aircraft models the save does not have (no trial among them), in id order."""
    off = nv.catalog_data()['offer']
    owned = set(nv.owned_ids(b)) if rule_owned else set()
    return [i for i in sorted(off) if off[i]['build'].get('sure') and not off[i]['build'].get('air')
            and not nv.trial(off[i], set()) and i not in owned][:n]


def attempt(fn, *a, **k):
    """(result, None), or (None, the SaveError's code): a refusal becomes a failed check, not a crash of the case."""
    try:
        return fn(*a, **k), None
    except money.SaveError as e:
        return None, str(e)


def append_other_list(b, lk, parent_guid, row_guid):
    """Another edit that only appends, in list lk of inventory 0 (list number money.LISTS.index(lk) + 1): a ParentGuids
    entry `parent_guid` and one row `row_guid` under it (the list's other values copied from its last row), registered
    (row << 4) | list."""
    def fn(s):
        inv = money._invs(s)[0]
        lst = inv[lk]
        cols = [c for c, v in lst.items() if isinstance(v, (dict, list))]
        n_par, n = len(money._data(inv[money.K_PARENTS])), len(money._data(lst[money.K_GUID]))
        vals = {c: money._data(lst[c])[-1] for c in cols}
        vals.update({money.K_GUID: row_guid, money.K_PARENT: n_par})
        s = money._append(s, 0, money.K_PARENTS, b'%d' % parent_guid)
        s = money._append_rows(s, 0, lk, {c: [money._text(vals[c])] for c in cols})
        return money._append(s, 0, money.K_ITEMS, b'%d' % ((n << 4) | (money.LISTS.index(lk) + 1)))
    return edit_inv(b, fn)


def pad_items(b, total):
    """b with filler main-list rows (under the parent of main row 0, each registered (row << 4) | 1) until Lucia's Items
    count is `total`: the Items of a bigger save, every other value of b unchanged."""
    def fn(s):
        inv = money._invs(s)[0]
        n, need = len(money._data(inv[money.K_MAIN][money.K_GUID])), total - len(money._data(inv[money.K_ITEMS]))
        p = money._data(inv[money.K_MAIN][money.K_PARENT])[0]
        used, rng, guids = money._used_guids(money._invs(s)), random.Random(total), []
        while len(guids) < need:
            g = rng.randint(1, 2 ** 63 - 1)
            if g not in used:
                used.add(g)
                guids.append(g)
        s = money._append_rows(s, 0, money.K_MAIN, {money.K_GUID: [b'%d' % g for g in guids], money.K_PARENT: [b'%d' % p] * need,
                                                    money.K_ITEM: [b'%d' % J('test_filler')] * need, money.K_SLOT: [b'0'] * need,
                                                    money.K_QTY: [b'1'] * need, money.K_FLAG: [b'false'] * need})
        return money._append(s, 0, money.K_ITEMS, b','.join(b'%d' % (((n + x) << 4) | 1) for x in range(need)))
    return edit_inv(b, fn)


def inv_items(b, nth):
    """The Items count of inventory nth (0 Lucia, 1 Jason), as app._log_items counts them for Show details."""
    ents, secs = money._load(b)[:2]
    return len(flat(money._invs(secs[money._sec(ents, money.SEC_INV)])[nth][REG]))


# ---------------- the cases ----------------
def case_json():
    print('-- A json: vehicles.json and Neon Tide', flush=True)
    t, b6 = MODELS['tempesta'], MODELS['buffalo6']
    check(RAW['_meta']['neon_tide']['version'] == '0.5.18' and len(RAW['models']) == 328, 'json: vehicles.json reads (Neon Tide 0.5.18, 328 models)')
    pb6, pbt = b6['police_build'], t['police_build']
    check(pb6['spec'] == J('buffalo6_police_spec') == b6['service'][0]['spec'] and b6['service'][0]['kind'] == 'police'
          and b6['build']['item'] == J('vehiclespec_buffalo6_base_spec_item') and b6['service'][0]['item'] == J('vehiclespec_buffalo6_police_spec_item')
          and not b6['police_look_only'] and not b6['build']['air'],
          'json: buffalo6 police build: spec = joaat(buffalo6_police_spec) = its police service spec; base and police items by name')
    mk = pb6['markings']
    check(len(mk) == 9 and pb6['parts'].count(mk[0]['paint']) == 1 and mk[0]['paint'] == 0x05945925 and not mk[0]['bare_roof']
          and ROOF_BAR in pb6['parts'] and all(p in pb6['parts'] for p in SHARED_POLICE) and len(pb6['parts']) == 157
          and len(set(pb6['parts'])) == 157 and OMITTED not in pb6['parts'],
          'json: buffalo6 patrol parts: 157, the first markings\' paint 05945925 once, roof bar and the 5 shared police parts')
    check(t['police_look_only'] and t['build']['spec'] == J('tempesta_base_spec') and t['build']['item'] == J('vehiclespec_tempesta_base_spec_item')
          and len(pbt['parts']) == 129 and len(set(pbt['parts'])) == 129 and OMITTED in pbt['parts'] and pbt['markings'] == []
          and t['build']['preset'] == 0x6a3806d9 and {0xbae6a806, 0xe98f6ca0} <= set(pbt['parts']) and ROOF_BAR not in pbt['parts']
          and pbt['parts'][-1] == J('tempesta_siren_roof_mount_01') == 0x3a17e4da
          and pbt['preset'] == J(pbt['preset_name']) == 0x1a685b97 and pbt['preset_name'] == 'vehiclepreset_tempesta_excon_police_oceanbeach_preset1',
          'json: tempesta: police look only, base spec and item by name, 129 patrol parts (the omitted part among them; the last the '
          'roof siren mount, 2026-12-02), the plain build\'s preset 6a3806d9, the police build\'s Law & Order preset 1a685b97 by name')
    rows = t['mod_rows']
    check(isinstance(rows, list) and len(rows) == 27 and all(len(r) == 3 and isinstance(r[2], bool) and r[2] is False for r in rows)
          and len({r[1] for r in rows}) == 27 and rows[0] == [0x37055c7c, 0x23c538be, False] and rows[-1] == [0x4b8259f1, 0x4d149c1b, False],
          'json: tempesta MOD_ROWS: 27 (item, slot, false), 27 different slots')
    check([m['id'] for m in RAW['models'] if m.get('police_build')] == ['aleutian', 'apc', 'bison1800', 'buffalo6', 'tempesta']
          and [m['id'] for m in RAW['models'] if m.get('mod_rows')] == ['tempesta'],
          'json: police builds for aleutian, apc, bison1800 (learned 2026-12-02), buffalo6 and tempesta; MOD_ROWS only for tempesta')
    for mid, n in LEARNED.items():          # the 3 learned from the owner's save SARC0003-edited (1), 2026-12-02
        m = next(x for x in RAW['models'] if x['id'] == mid)
        pb, svc = m['police_build'], [s for s in m['service'] if s['kind'] == 'police']
        check(pb['spec_name'] == '%s_police_spec' % mid and pb['spec'] == J(pb['spec_name']) and len(pb['parts']) == n
              and len(set(pb['parts'])) == n and all(type(p) is int and 0 <= p < 2 ** 32 for p in pb['parts'])
              and pb['src'] == 'save' and pb['markings'] == [] and 'learned 2026-12-02' in pb['note']
              and len(svc) == 1 and svc[0]['spec'] == pb['spec'] and pb['spec'] != m['build']['spec'],
              'json: %s police build: its police spec by name (= its service build), %d distinct parts, learned from a save' % (mid, n))
    br = os.path.join(NT_SRC, 'builds.rs')
    if not os.path.isfile(br):
        SKIPPED.append('Neon Tide builds.rs cross-check (no %s)' % br)
        print('   SKIP: Neon Tide 0.5.18 is not beside the tree')
        return
    src = open(br, encoding='utf-8').read()
    hexes = lambda s: [int(x.replace('_', ''), 16) for x in re.findall(r'0x([0-9a-fA-F_]+)', s)]
    pol = {int(a, 16): hexes(b) for a, b in re.findall(r'\(0x([0-9a-f]{8}), &\[([^\]]*)\]\)', src[src.index('pub const POLICE: '):src.index('pub fn police(')])}
    seg = src[src.index('pub const MOD_ROWS'):src.index('pub fn mod_rows')]
    mods = {int(a, 16): [[int(x, 16), int(y, 16), z == 'true'] for x, y, z in re.findall(r'\(0x([0-9a-f]{8}), 0x([0-9a-f]{8}), (true|false)\)', b)]
            for a, b in re.findall(r'\(0x([0-9a-f]{8}), &\[(.*?)\]\)', seg)}
    seg = src[src.index('pub const POLICE_MARKINGS'):src.index('pub fn markings(')]
    paints = [int(x.replace('_', ''), 16) for x in re.findall(r'paint: 0x([0-9a-f_]+)', seg)]
    check(pol == {b6['hash']: pb6['parts'], t['hash']: pbt['parts'][:-1]} and pbt['parts'][-1] not in pol[t['hash']] and mods == {t['hash']: rows}
          and paints == [x['paint'] for x in mk] and int(re.search(r'ROOF_BAR: u32 = 0x([0-9a-f_]+)', src).group(1).replace('_', ''), 16) == ROOF_BAR,
          'json: = Neon Tide builds.rs: POLICE (both; the tempesta\'s plus only the roof siren mount), MOD_ROWS (tempesta), POLICE_MARKINGS paints, ROOF_BAR')
    save_rs = open(os.path.join(NT_SRC, 'save.rs'), encoding='utf-8').read()
    check('POLICE_LOOK_ONLY: [&str; 1] = ["tempesta"]' in save_rs and 'POLICE_ITEM_SEEN: [&str; 3] = ["stanierg2", "buffalo", "bison1800"]' in save_rs
          and tuple(nv.POLICE_ITEM_SEEN) == ('stanierg2', 'buffalo', 'bison1800')
          and '((key >> 16) as u16 ^ key as u16).max(1)' in save_rs,
          'json: Neon Tide save.rs: POLICE_LOOK_ONLY = tempesta, POLICE_ITEM_SEEN as here, the record number rule')


def case_catalog():
    print('-- B catalog: the 3 items on the phone list', flush=True)
    cat = nv.catalog_data()
    off = cat['offer']
    # 0.6.5: + Save Garage's 20 police and emergency configurations (test_police_variants.py); the Pumper's configuration 0
    # is withheld as our plain Pumper part for part
    # 0.6.5: a police build (the record naming <model>_police_spec) is no longer offered: the 3 learned police versions and
    # the 3 models whose own build names a police spec are withheld 'police_spec' (neon_vehicles.POLICE_LOOKS)
    NO_WHEELS = ('taco', 'boxville', 'boxville_u_cherry_popper_boxville',
                 'airtug', 'forklift', 'furrowtc2350', 'telehandler', 'tractor2')   # allcars: stock lists with no wheel    # 0.8.9: a part list with no wheel
    spec_held = {'aleutian_police', 'apc_police', 'bison1800_police', 'montagne_police', 'riot', 'ambulance2'}
    check(cat['ok'] and all(i in off for i in IDS) and not any(i + '_police' in off for i in LEARNED)
          and {k: v for k, v in cat['withheld'].items() if '_so_' not in k} == dict({'firetruk2_pv0': 'same_as_plain'}, **{i: 'police_spec' for i in spec_held}, **{i: 'no_wheels' for i in NO_WHEELS}) and sum('_so_' in k for k in cat['withheld']) == 161 and {v for k, v in cat['withheld'].items() if '_so_' in k} == {'offered_already', 'standout'}
          and not spec_held & set(off) and sum(1 for k, m in off.items() if not m.get('variant') and '_so_' not in k) == 382 and sum('_so_' in k for k in off) == 92 and sum(1 for k in off if '_u_' in k) == 149
          and sum(1 for k, m in off.items() if m.get('variant') and '_pv' in k) == 18     # 0.8.9: 4 twins merged, 6 models with their wheel, 2 Boxvilles out
          and not [k for k, m in off.items() if (m.get('build') or {}).get('spec') in {J(x['id'] + '_police_spec') for x in RAW['models']}],
          'catalog: the 3 offered (352 in all with the 152 unique cars and the 7 cars learned from saves, + 20 police configurations, + 20 standouts (0.8.4); 0.8.9: + 8 models and 72 looks); '
          'no offered car names a police spec; the 6 police builds and the Pumper copy withheld')
    c = {x['id']: x for x in nv.catalog()['items']}
    want = {'buffalo6_police': ('Bravado', 'police', 'Police', 'Police', 'buffalo6_police'),
            'tempesta_police': ('Pegassi', 'police', 'Police', 'Police', 'tempesta_police'),
            'tempesta': ('Pegassi', 'super', 'Super', 'Cars', 'tempesta')}
    for i in IDS:
        x = c[i]
        check((x['name'], x['maker'], x['cls'], x['class'], x['group'], x['pic'], x['credit']) == (NAMES[i],) + want[i] + ('via GTA Wiki',),
              'catalog %s: "%s", %s, class %s, picture %s.webp with the credit label "via GTA Wiki"' % (i, NAMES[i], want[i][0], want[i][2], want[i][4]),
              (x['name'], x['maker'], x['cls'], x['pic'], x['credit']))
        check(x['trial'] == BADGE[i] and nv.trial(off[i]) == BADGE[i], 'catalog %s: a TRIAL, badge %s' % (i, BADGE[i]))
    check(c['tempesta_police']['flags'] == ['police', 'untried'] and c['buffalo6_police']['flags'] == ['police']
          and c['tempesta']['flags'] == ['shared', 'untried'],
          'catalog: flags tempesta_police police+untried (its tuning rows), buffalo6_police police, tempesta shared+untried')
    check(c['tempesta']['garage'] == c['tempesta_police']['garage'] == next(k for k, g in enumerate(money.unlocks()['cars']) if g['model'] == 'tempesta')
          and c['buffalo6_police']['garage'] is None, 'catalog: the Tempestas link to the Garage copies Tempesta (the page greys out the other way)')
    pics = os.path.join(HERE, 'neon', 'pictures', 'vehicles')
    # 2026-12-02: a police version shows its police service build's own credited picture when it has one, else its model's.
    # 0.6.5: the 3 learned police versions are withheld (police_spec), so the page lists none of them
    lw = ('bison1800_police', 'apc_police', 'aleutian_police')
    check(not any(i in c for i in lw) and all(cat['withheld'].get(i) == 'police_spec' for i in lw),
          'catalog: the learned police versions (Bison 1800, APC, Aleutian) are not listed: withheld police_spec')
    check(all(os.path.isfile(os.path.join(pics, c[i]['pic'] + '.webp')) for i in IDS)
          and {x['id'] for x in c.values() if x['pic'] and x['pic'].endswith('_police') and not x['police']}
          == {'buffalo6_police', 'tempesta_police'}
          and all(c[i]['pic'] == i for i in ('buffalo6_police', 'tempesta_police')),
          'catalog: the police versions with a credited police picture show it; the others their model\'s file')
    try:
        import neon_catalog
        allowed = neon_catalog.allowed()
        check(all(allowed.get('vehicles/%s.webp' % c[i]['pic']) == c[i]['credit'] for i in IDS),
              'catalog: the picture route serves each picture with exactly that label (app._pic shows it)')
    except Exception as e:                  # noqa: BLE001  (the catalog module is optional here)
        check(False, 'catalog: neon_catalog reads (%r)' % e)
    six = {v.get(f) for m in RAW['models'] for v in m.get('special_versions') or [] for f in ('name', 'description')
           if v.get(f + '_src') == 'sixstarmods' and v.get(f)}
    strings = json.dumps([c[i] for i in IDS] + [off[i] for i in IDS])
    check(not any(s in strings for s in six) and all(not off[i].get('special_versions') for i in IDS)
          and 'sixstarmods' not in json.dumps([off[i].get('name_src') for i in IDS] + [off[i]['build'].get('src') for i in IDS]),
          'catalog: no SixStarMods text or source in the 3 entries (%d SixStarMods strings in vehicles.json)' % len(six))
    saved = nv._switches
    nv._switches = REAL_SWITCHES                    # engine\tested.json itself, read only
    try:
        doc = nv._switches()
        rel = (doc.get('release') or {}).get('phonecars') is True
        listed = set(doc.get('vehicles') or {}) & set(IDS)
        print('   engine\\tested.json today: release.phonecars %s, vehicles tested %s, trials_for_users %s'
              % (rel, sorted(doc.get('vehicles') or {}), doc.get('trials_for_users')))
        check((nv.build_policy(False) is None) == (not rel or not nv.tested()) and nv.build_policy(True) == nv.OWNER_POLICY
              and all((nv.trial(off[i]) is None) == (i in listed) for i in IDS)
              and (nv.build_policy(False) is None or nv.build_policy(False)['phone_trials'] is (doc.get('trials_for_users') is True)),
              'catalog: engine\\tested.json decides: no phone list for users until it releases one, the 3 stay trials until '
              'it lists them (today: %s)' % ('releases nothing' if not rel and not listed else 'see the line above'))
    finally:
        nv._switches = saved
    try:
        nv._switches = lambda: {'release': {'phonecars': True}, 'vehicles': {'tempesta_police': '2026-12-02 owner PS5'}}
        check(nv.trial(off['tempesta_police']) is None and nv.trial(off['tempesta']) == 'shared' and nv.trial(off['buffalo6_police']) == 'police'
              and nv.build_policy(False)['phone_trials'] is False,
              'catalog: a tested.json entry lifts that one badge only; trials stay closed for users')
    finally:
        nv._switches = saved


def case_add(saves):
    print('-- C, D, E add: each item, byte for byte', flush=True)
    b8, b2, b5, b9 = saves['save08.dat'], saves['save02.dat'], saves['save05.dat'], saves['save09.dat']
    for sd, (name, b, picks) in enumerate((('save08+buffalo6_police', b8, ['buffalo6_police']),
                                           ('save08+tempesta_police', b8, ['tempesta_police']),
                                           ('save08+tempesta', b8, ['tempesta']),
                                           ('save02+buffalo6_police', b2, ['buffalo6_police']),
                                           ('save09+buffalo6_police', b9, ['buffalo6_police']),
                                           ('save05 (pool)+tempesta_police', b5, ['tempesta_police']),
                                           ('save08+buffalo6_police+tempesta_police', b8, ['buffalo6_police', 'tempesta_police']),
                                           ('save05 (pool)+tempesta+buffalo6_police', b5, ['tempesta', 'buffalo6_police']))):
        seed(200 + sd)
        new, log = nv.add_phone_cars(b, picks, rule='cars')
        full_check(name, b, new, log, 'cars')
    seed(250)
    new, log = nv.add_phone_cars(b5, ['tempesta_police'])
    check(log['placement'] == 'personal_empty' and log['vehicles'][0]['flags'] == ['police', 'untried', 'personal_empty'],
          'add: a pool street car: personal storage, and the flags say so too (a trial placement)')
    # D: a key whose record number another record already has, or a serial another row already has, is drawn again
    taken = [struct.unpack_from('<H', bytes(r['$0x08ccb621']['$data']), 24)[0] for r in recs_of(b8)]
    taken = [x for x in taken if x]
    serials = [x & 0xffffffff for x in view(b8)[0][SERIAL]]
    if check(taken and serials, 'tempesta: save08 has a record number and a serial to collide with'):
        free = next(x for x in range(1, 65536) if x not in taken)
        money._RNG = Scripted([taken[0] << 16], 700)                 # its number would be taken[0]
        new, log = nv.add_phone_cars(b8, ['tempesta'])
        v = log['vehicles'][0]
        check(v['key'] != taken[0] << 16 and v['number'] not in taken and v['number'] == (((v['key'] >> 16) ^ v['key']) & 0xffff or 1),
              'tempesta: a key whose record number another record has (%d) is drawn again' % taken[0])
        money._RNG = Scripted([free << 16, serials[0]], 701)          # its serial would be the street car's
        new, log = nv.add_phone_cars(b8, ['tempesta_police'])
        v = log['vehicles'][0]
        check(v['key'] == free << 16 and v['number'] == free and v['serial'] != serials[0]
              and [x & 0xffffffff for x in view(new)[0][SERIAL]].count(v['serial']) == 1,
              'tempesta: a serial another row of the save has is drawn again')
    # E: the police parts in section 1, read here from the bytes
    seed(260)
    new, log = nv.add_phone_cars(b8, ['buffalo6_police'])
    blob = bytes(recs_of(new)[-1]['$0x08ccb621']['$data'])
    n = struct.unpack_from('<I', blob, 38)[0]
    p = list(struct.unpack_from('<%dI' % n, blob, 42))
    check(struct.unpack_from('<I', blob, 16)[0] == J('buffalo6_base_spec') != J('buffalo6_police_spec') and n == 156 and p.count(0x05945925) == 1
          and ROOF_BAR in p and all(x in p for x in SHARED_POLICE) and not TRACKERS & set(p)
          and 0x3a402c7e in MODELS['buffalo6']['police_build']['parts']
          and p == [x for x in MODELS['buffalo6']['police_build']['parts'] if x != 0x3a402c7e],
          'police buffalo6 (0.6.5 police look): spec buffalo6_base_spec, not the police spec; section 1 = the 157 patrol parts '
          'less integrated_tracker (156): paint 05945925 once (Vice Beach, as the game built it), roof bar, the 5 shared police parts, no tracker')
    t = view(new)[0]
    check((t[ITEM][-1] & 0xffffffff) == J('vehiclespec_buffalo6_base_spec_item') != J('vehiclespec_buffalo6_police_spec_item')
          and t[PRESET][-1] == 0,
          'police buffalo6: the row names the civilian car\'s item, OriginalPresets 0')
    seed(261)
    new, log = nv.add_phone_cars(b8, ['tempesta_police'])
    blob = bytes(recs_of(new)[-1]['$0x08ccb621']['$data'])
    n = struct.unpack_from('<I', blob, 38)[0]
    p = list(struct.unpack_from('<%dI' % n, blob, 42))
    pt = view(new)[0]
    check(struct.unpack_from('<I', blob, 16)[0] == J('tempesta_base_spec') and n == 127 and OMITTED not in p and J('tempesta_siren_roof_mount_01') not in p
          and p == [x for x in MODELS['tempesta']['police_build']['parts'] if x not in (OMITTED, J('tempesta_siren_roof_mount_01'))]
          and p == [x for x in MODELS['tempesta']['police_build']['parts'][:128] if x != OMITTED] and {0xbae6a806, 0xe98f6ca0} <= set(p)
          and p != [x for x in MODELS['tempesta']['build']['parts'] if x != OMITTED] and pt[PRESET][-1] == 0,
          'police tempesta (0.6.5, as Save Garage writes it): the base spec (police look); section 1 = the 128 parts the patrol '
          'car was read with less the omitted part (127), no roof siren mount; OriginalPresets 0 (no Law & Order preset on a base spec); not the plain build\'s')
    m = nv.catalog_data()['offer']
    bad = sorted(k for k, o in m.items() if TRACKERS & {x & 0xffffffff for x in (o.get('build') or {}).get('parts') or [] if type(x) is int}
                 or TRACKER_ROWS & {r[0] & 0xffffffff for r in o.get('mod_rows') or [] if r and type(r[0]) is int})
    raw_with = sorted(x['id'] for x in RAW['models'] if any(TRACKERS & set((x.get(b) or {}).get('parts') or [])
                                                           for b in ('build', 'police_build')))
    check(not bad and len(raw_with) >= 30,
          'trackers: no car on offer carries a tracker word or row (vehicles.json has %d models with one)' % len(raw_with), bad)
    check(nv.police_marked(MODELS['buffalo6']['police_build'], 0) == MODELS['buffalo6']['police_build']['parts']
          and nv.police_marked(MODELS['buffalo6']['police_build'], 2) == [0x99b774ca if x == 0x05945925 else x for x in MODELS['buffalo6']['police_build']['parts'] if x != ROOF_BAR]
          and nv.police_marked(MODELS['buffalo6']['police_build'], 9) is None and m['buffalo6_police']['build']['parts'] == [x for x in MODELS['buffalo6']['police_build']['parts'] if x not in TRACKERS],
          'police: markings 0 = the build as read (what is offered); markings 2 = Highway Patrol paint, no roof bar; no 10th')


def case_limits(saves):
    print('-- F limits: the 40, one of each model, Items', flush=True)
    b8, b2, b3 = saves['save08.dat'], saves['save02.dat'], saves['save03.dat']
    fill = free_cars(b8, 40)
    seed(300)
    ok, log = nv.add_phone_cars(b8, ['tempesta_police'] + fill[:38], rule='cars')
    check(nv.phone_state(ok, 'cars')['cars'] == 40 and nv.phone_state(ok, 'cars')['room'] == 0,
          'limit: save08 (1 car) + tempesta_police + 38 = 40 cars (rule cars)')
    full_check('limit save08 + tempesta_police + 38', b8, ok, log, 'cars')
    check(raises('phone_full', nv.add_phone_cars, ok, ['buffalo6_police'], rule='cars'), 'limit: the 41st (buffalo6_police) refused, rule cars')
    check(raises('phone_full', nv.add_phone_cars, b8, ['tempesta_police'] + fill[:39], rule='cars'),
          'limit: a basket of 40 into room 39 refused whole')
    seed(301)
    ok2, _ = nv.add_phone_cars(b8, ['buffalo6_police', 'tempesta'] + fill[:36])
    check(nv.phone_state(ok2)['rows'] == 40 and raises('phone_full', nv.add_phone_cars, b8, ['buffalo6_police', 'tempesta'] + fill[:37]),
          'limit: save08 (2 rows) + 38 = 40 rows (rule rows); one more refused')
    # 0.7.7: with trials on the police Tempesta is a second car of an owned model (so the full list refuses it); off, a duplicate
    check(all(raises('phone_full', nv.add_phone_cars, b3, [i]) for i in ('buffalo6_police', 'tempesta_police'))
          and raises('phone_duplicate', nv.add_phone_cars, b3, ['tempesta_police'], allow_trials=False)
          and raises('phone_duplicate', nv.add_phone_cars, b3, ['tempesta']),
          'limit: save03 (40 rows): full under rule rows; its game Tempesta: the plain one is a duplicate, the police one (trials off) too')
    seed(302)
    n3, _ = nv.add_phone_cars(b3, ['buffalo6_police'], rule='cars')
    check(nv.phone_state(n3, 'cars')['cars'] == 20, 'limit: save03 under rule cars (19 cars) takes buffalo6_police')
    # one of each VERSION. 0.8.9: up to 0.8.8 two versions of one model in one basket were refused, though the game's own saves
    # hold them (save01 / save02: 3 Emerus and 2 Tempestas) and a police one beside an owned plain one was already taken.
    # With trials off it is still one of each model
    check(raises('phone_duplicate', nv.add_phone_cars, b8, ['tempesta_police', 'tempesta_police']), 'one each: one version twice refused')
    for basket in (['tempesta', 'tempesta_police'], ['buffalo6', 'buffalo6_police'], ['buffalo6_police', 'akane', 'buffalo6']):
        check(raises('trial_not_allowed', nv.add_phone_cars, b8, basket, allow_trials=False), 'one each: basket %s refused with trials off' % basket)
        seed(310)
        two, tlog = nv.add_phone_cars(b8, basket)
        check(tlog['added'] == basket and set(basket) <= set(nv.owned_versions(two)), 'one each: basket %s: every version goes in and reads back as itself' % basket)
        full_check('two versions %s' % basket, b8, two, tlog)
    check(raises('phone_duplicate', nv.add_phone_cars, b2, ['tempesta']) and raises('phone_duplicate', nv.add_phone_cars, b2, ['tempesta_police'], allow_trials=False)
          and {'tempesta', 'tempesta_police'} <= set(nv.owned_ids(b2)) and not {'buffalo6', 'buffalo6_police'} & set(nv.owned_ids(b2)),
          'one each: save02: its game Tempesta makes the model owned (the plain one refused; the police one with trials off), not the Buffalo')
    # 0.7.7 (owner: "shows owned but where?! i see the normal one not the police one"): the page's Owned is the version itself
    check('tempesta' in nv.owned_versions(b2) and 'tempesta_police' not in nv.owned_versions(b2),
          '0.7.7: save02 has the normal Tempesta, not the police one (owned_versions)')
    n2, l2 = nv.add_phone_cars(b2, ['tempesta_police'])
    check(l2['added'] == ['tempesta_police'] and 'tempesta_police' in nv.owned_versions(n2) and raises('phone_duplicate', nv.add_phone_cars, n2, ['tempesta_police']),
          '0.7.7: trials on: the police Tempesta goes in as a second Tempesta, reads back as itself, and is then a duplicate')
    seed(303)
    same, log = nv.add_phone_cars(b2, ['tempesta', 'tempesta_police'][:1], skip_owned=True)
    check(same == roundtrip(b2) and log['skipped'] == ['tempesta'] and log['added'] == [], 'one each: skip_owned skips it and writes nothing')
    seed(304)
    nb, _ = nv.add_phone_cars(b8, ['buffalo6_police'])
    check(raises('phone_duplicate', nv.add_phone_cars, nb, ['buffalo6'], allow_trials=False) and raises('phone_duplicate', nv.add_phone_cars, nb, ['buffalo6_police'])
          and {'buffalo6', 'buffalo6_police'} <= set(nv.owned_ids(nb)), 'one each: after buffalo6_police, the Buffalo is owned both ways')
    seed(305)
    nt, _ = nv.add_phone_cars(b8, ['tempesta_police'])
    check(raises('phone_duplicate', nv.add_phone_cars, nt, ['tempesta'], allow_trials=False), 'one each: after tempesta_police, the plain one is refused with trials off (0.8.9)')
    t = view(b3)[0]
    pend = next(r for r, k in enumerate(t[KEYS]) if k == 0)
    b3p = set_table_cell(b3, ITEM, pend, b'%d' % J('vehiclespec_buffalo6_police_spec_item'))
    check(raises('phone_duplicate', nv.add_phone_cars, b3p, ['buffalo6_police'], rule='cars')
          and raises('phone_duplicate', nv.add_phone_cars, b3p, ['buffalo6'], rule='cars'),
          'one each: a pending row naming vehiclespec_buffalo6_police_spec_item is a Buffalo already')
    # 0.8.9: on save05: the only garage of save08 is a safehouse's own (story) parking, which takes no Garage copy any more
    bg = saves['save05.dat']
    gch8 = next(i for i in money.scan(b8, OWNER)['items'] if i['kind'] == 'car' and i.get('model') == 'tempesta')
    check(raises('garage_full', money.patch, b8, [{'src': gch8['src'], 'inv': gch8['inv'], 'idx': gch8['idx'], 'value': gch8['value'], 'newValue': 1}], OWNER),
          '0.8.9: save08 has only story parking: a Garage copy is refused (garage_full)')
    items = money.scan(bg, OWNER)['items']
    g = next(i for i in items if i['kind'] == 'car' and i.get('model') == 'tempesta')
    ph = next(i for i in items if i['kind'] == 'phonecars')
    gch = {'src': g['src'], 'inv': g['inv'], 'idx': g['idx'], 'value': g['value'], 'newValue': 1}
    pch = lambda ids: {'src': 'phone', 'inv': 0, 'idx': 0, 'value': ph['value'], 'newValue': ph['value'] + len(ids), 'pick': ids}
    # 0.6.2 (owner: "fix and continue"): no longer refused: the Garage copy is left out and named, the phone one goes in
    def _one_each(pick):
        seed(305)
        o, lg = money.patch(bg, [gch, pch(pick)], OWNER)
        sk = [x for x in lg if x.get('what') == 'cars_skipped']
        return (len(sk) == 1 and sk[0]['skipped'][0]['list'] == 'garage' and 'Tempesta' in sk[0]['cars'][0]
                and [x.get('what') for x in lg] == ['cars_skipped', 'phonecars'] and nv.phone_state(o, 'cars')['cars'] == nv.phone_state(bg, 'cars')['cars'] + 1)
    check(_one_each(['tempesta_police']) and _one_each(['tempesta']),
          'one each: a Garage copies Tempesta and a phone Tempesta (either) in one basket: one Tempesta, the Garage copy named')
    seed(306)
    both, blog = money.patch(bg, [gch, pch(['buffalo6_police'])], OWNER)
    check([x.get('what') for x in blog] == ['cars', 'phonecars'] and nv.phone_state(both, 'cars')['cars'] == nv.phone_state(bg, 'cars')['cars'] + 2,
          'one each: a Garage copies Tempesta and the phone Buffalo go together (money._verify_unlocks passed)')
    # Items
    i8 = nv.phone_state(b8)['itemsNow']
    check(raises('items_limit', nv.add_phone_cars, b8, ['tempesta_police'], items_max=i8 + 26)
          and nv.add_phone_cars(b8, ['tempesta_police'], items_max=i8 + 27)[1]['items'] == [i8, i8 + 27]
          and raises('items_limit', nv.add_phone_cars, b8, ['buffalo6_police'], items_max=i8 + 1)
          and nv.add_phone_cars(b8, ['buffalo6_police'], items_max=i8 + 2)[1]['items'] == [i8, i8 + 2],
          'items: a Tempesta needs 27 Items (1 row + 26 under it): refused at +26, fits at +27; the Buffalo 2 (1.2.7: its trunk row)')
    seed(307)
    l = nv.add_phone_cars(saves['save01.dat'], ['buffalo6_police'], rule='cars')[1]
    check(l['itemsOver'] and raises('items_limit', nv.add_phone_cars, saves['save01.dat'], ['buffalo6_police'], items_max=5832),
          'items: the donor save (5,832): the owner gets itemsOver, a ceiling of 5,832 refuses')


def case_undo(saves):
    print('-- G undo', flush=True)
    b8, b5 = saves['save08.dat'], saves['save05.dat']
    seed(400)
    new, log = nv.add_phone_cars(b8, ['buffalo6_police', 'tempesta_police'])
    k1, k2 = [v['key'] for v in log['vehicles']]
    a, _ = nv.remove_phone_cars(new, [k2])
    check(nv.remove_phone_cars(a, [k1])[0] == roundtrip(b8), 'undo: the Tempesta first, then the Buffalo: the original bytes')
    a, _ = nv.remove_phone_cars(new, [k1])
    check(nv.remove_phone_cars(a, [k2])[0] == roundtrip(b8), 'undo: the Buffalo first, then the Tempesta: the original bytes')
    seed(401)
    only_b, _ = nv.add_phone_cars(b8, ['buffalo6_police'])
    seed(400)
    check(nv.remove_phone_cars(new, [k2])[0] != only_b and len(view(nv.remove_phone_cars(new, [k2])[0])[1][GUID]) == len(view(b8)[1][GUID]) + 1,
          'undo: taking the Tempesta away takes its 26 rows too (1.2.7: the Buffalo\'s one trunk row stays)')
    # another edit appended after ours (a ParentGuids entry and a row under it): undo leaves exactly that edit
    other_p, other_r = 0x1234567890abc, 0x0fedcba987654
    seed(402)
    x, xl = nv.add_phone_cars(b8, ['tempesta'])
    y = append_other(x, other_p, other_r)
    z = append_other(b8, other_p, other_r)
    back, ul = nv.remove_phone_cars(y, [xl['vehicles'][0]['key']])
    check(back == z and ul['parents'] == [len(view(b8)[3])],
          'undo after another edit appended a ParentGuids entry and a row: exactly the other edit stays (its parent index '
          'and registry entry shifted down)')
    y2 = append_other(x, 0, other_r, under_index=view(x)[1][PARENT][0])
    z2 = append_other(b8, 0, other_r, under_index=view(b8)[1][PARENT][0])
    check(nv.remove_phone_cars(y2, [xl['vehicles'][0]['key']])[0] == z2,
          'undo after another edit appended a row under an older entry: that row stays, renumbered in the registry')
    seed(403)
    bg = b5                                       # 0.8.9: save08 has only story parking (case_limits)
    gx, gl = money.patch(bg, [{'src': 'phone', 'inv': 0, 'idx': 0, 'value': 5, 'newValue': 6, 'pick': ['tempesta_police']}], OWNER)
    items = money.scan(gx, OWNER)['items']
    car = next(i for i in items if i['kind'] == 'car' and i['value'] == 0 and (money.unlocks()['cars'][i['idx']].get('children') or []))
    gy, _ = money.patch(gx, [{'src': car['src'], 'inv': car['inv'], 'idx': car['idx'], 'value': 0, 'newValue': 1}], OWNER)
    gz, _ = nv.remove_phone_cars(gy, [gl[0]['vehicles'][0]['key']])
    t, m, reg, par, _ = view(gz)
    ok = sections_read(gz) and game_end(gz) and money.scan(gz) is not None
    ok = ok and sorted(v >> 4 for v in reg if v & 15 == 1) == list(range(len(m[GUID]))) and sorted(v >> 4 for v in reg if v & 15 == 2) == list(range(len(t[GUID])))
    ok = ok and all(0 <= p < len(par) for p in m[PARENT] + t[PARENT]) and len(t[GUID]) == len(view(bg)[0][GUID]) + 1
    gcar = t[GUID][-1]
    ok = ok and par.count(gcar) == 1 and sum(1 for p in m[PARENT] if par[p] == gcar) == len(money.unlocks()['cars'][car['idx']]['children'])
    check(ok, 'undo after a later money.patch added a Garage copy with rows under it: the copy keeps its rows and its '
              'ParentGuids entry, every index in range, registry 0..n-1')
    # the guards: a change is refused, and vehicles() no longer calls it ours
    seed(404)
    t0 = view(x)
    vr = len(t0[0][GUID]) - 1
    kids = [i for i, p in enumerate(t0[1][PARENT]) if t0[3][p] == t0[0][GUID][vr]]
    key = xl['vehicles'][0]['key']
    bad = {'an item of its rows changed': set_main_cell(x, ITEM, kids[3], b'%d' % J('test_other_part')),
           'a flag of its rows changed': set_main_cell(x, FLAG, kids[0], b'true'),
           'a quantity of its rows changed': set_main_cell(x, QTY, kids[TEM_ROWS - 1], b'2'),
           'another row under it': append_other(x, 0, other_r, under_index=t0[3].index(t0[0][GUID][vr])),
           'a row under one of its rows': append_other(x, t0[1][GUID][kids[5]], other_r),
           'its record number changed': set_number(x, key, (xl['vehicles'][0]['number'] % 65535) + 1),
           'its record number 0': set_number(x, key, 0)}
    for what, b in bad.items():
        rows = nv.vehicles(b)['rows']
        check(raises('vehicle_changed', nv.remove_phone_cars, b, [key]) and not rows[vr]['added'],
              'undo guard: %s -> refused (vehicle_changed), no longer ours' % what)
    check(raises('vehicle_not_found', nv.remove_phone_cars, x, [key ^ 0x5a5a]) and raises('vehicle_not_found', nv.remove_phone_cars, x, [key, key]),
          'undo: an unknown key or a key twice refused')


def case_gates(saves):
    print('-- H gates: trials, policies, the editor path', flush=True)
    b8 = saves['save08.dat']
    ents, secs = money._load(b8)[:2]
    inv, veh = secs[money._sec(ents, money.SEC_INV)], secs[money._sec(ents, money.SEC_VEH)]
    for i in IDS:
        check(raises('trial_not_allowed', nv.add_phone_cars, b8, [i], allow_trials=False)
              and raises('trial_not_allowed', nv.patch_phone, inv, veh, [i], None, USER)
              and raises('phone_not_enabled', nv.patch_phone, inv, veh, [i], None, None),
              'gate %s: refused without trials (trial_not_allowed) and without a policy (phone_not_enabled)' % i)
    ph = next(i for i in money.scan(b8, OWNER)['items'] if i['kind'] == 'phonecars')
    for sd, picks in enumerate((['buffalo6_police'], ['tempesta_police'], ['tempesta', 'buffalo6_police'])):
        ch = {'src': 'phone', 'inv': 0, 'idx': 0, 'value': ph['value'], 'newValue': ph['value'] + len(picks), 'pick': picks}
        seed(500 + sd)
        p1, plog = money.patch(b8, [ch], OWNER)
        seed(500 + sd)
        p2, _ = nv.add_phone_cars(b8, picks, rule='cars')
        check(p1 == p2 and plog[-1]['what'] == 'phonecars', 'gate %s: money.patch under the owner policy = the engine\'s add, byte for byte' % picks)
        check(raises('trial_not_allowed', money.patch, b8, [ch], USER) and raises('phone_not_enabled', money.patch, b8, [ch], None),
              'gate %s: money.patch refuses it for users (trials closed) and with no policy' % picks)
    off = nv.catalog_data()['offer']
    check(all(nv.trial(off[i]) for i in IDS), 'gate: app._trial_picks reads neon_vehicles.trial: all 3 are trial picks')


def case_guards(saves):
    print('-- I guards: the six branches the cases above did not reach', flush=True)
    b8, b5 = saves['save08.dat'], saves['save05.dat']
    taken = {struct.unpack_from('<H', bytes(r['$0x08ccb621']['$data']), 24)[0] for r in recs_of(b8)}
    # 1. _number: a key whose halves are equal gives (key >> 16) ^ key = 0; the record number is then 1 (Neon Tide .max(1))
    key = 0x12341234
    money._RNG = Scripted([key], 710)
    got, err = attempt(nv.add_phone_cars, b8, ['tempesta'])
    v = got[1]['vehicles'][0] if got else {}
    rec = next((r for r in recs_of(got[0]) if r['$0x1b60404d'] == key), None) if got else None
    check(1 not in taken and v.get('key') == key and v.get('number') == 1 and rec is not None
          and struct.unpack_from('<H', bytes(rec['$0x08ccb621']['$data']), 24)[0] == 1
          and nv.remove_phone_cars(got[0], [key])[0] == roundtrip(b8),
          'guard number: key %08x (equal halves: (key >> 16) ^ key = 0) gets record number 1, never 0; undo gives the bytes '
          'back' % key, err or v)
    # 2. the serial pool holds every build's configuration: a draw equal to the Tempesta's own one is drawn again
    serials = {x & 0xffffffff for x in view(b8)[0][SERIAL]}
    cfg = MODELS['tempesta']['build']['config'] & 0xffffffff
    configs = {m['build']['config'] & 0xffffffff for m in RAW['models'] if m.get('build')}
    free = next(x for x in range(1, 65536) if x not in taken)
    money._RNG = Scripted([free << 16, cfg], 711)
    got, err = attempt(nv.add_phone_cars, b8, ['tempesta'])
    v = got[1]['vehicles'][0] if got else {}
    check(cfg not in serials and v.get('key') == free << 16 and v.get('serial') not in (None, cfg) and v['serial'] not in configs
          and [x & 0xffffffff for x in view(got[0])[0][SERIAL]].count(v['serial']) == 1,
          'guard serial: a draw equal to the Tempesta\'s own configuration %08x (what Neon Tide\'s Config column holds) is '
          'drawn again; the serial written is unique and no build\'s' % cfg, err or v)
    # 3. and 4. _ours wants the 26 rows in Neon Tide's order; _rows_under wants the vehicle's guid in ParentGuids once
    seed(712)
    x, xl = nv.add_phone_cars(b8, ['tempesta'])
    key = xl['vehicles'][0]['key']
    t, m, _, par, _ = view(x)
    vr = len(t[GUID]) - 1
    kids = [i for i, p in enumerate(m[PARENT]) if par[p] == t[GUID][vr]]
    a, z = kids[0], kids[1]
    sw = set_main_cell(x, ITEM, a, b'%d' % m[ITEM][z])
    sw = set_main_cell(sw, ITEM, z, b'%d' % m[ITEM][a])
    sw = set_main_cell(sw, SLOT, a, b'%d' % m[SLOT][z])
    sw = set_main_cell(sw, SLOT, z, b'%d' % m[SLOT][a])
    ms = view(sw)[1]
    same_rows = sorted(zip(ms[ITEM], ms[SLOT], ms[QTY], ms[FLAG])) == sorted(zip(m[ITEM], m[SLOT], m[QTY], m[FLAG]))
    check(len(kids) == TEM_ROWS and same_rows and (ms[ITEM][a], ms[SLOT][a]) == (m[ITEM][z], m[SLOT][z])
          and raises('vehicle_changed', nv.remove_phone_cars, sw, [key]) and not nv.vehicles(sw)['rows'][vr]['added'],
          'guard order: two of its 26 rows swapped (the same rows in another order) -> refused (vehicle_changed), no longer ours')
    dup = edit_inv(x, lambda s: money._append(s, 0, money.K_PARENTS, b'%d' % t[GUID][vr]))
    check(view(dup)[3].count(t[GUID][vr]) == 2 and raises('vehicle_changed', nv.remove_phone_cars, dup, [key])
          and not nv.vehicles(dup)['rows'][vr]['added'],
          'guard ParentGuids: the vehicle\'s guid there twice -> refused (vehicle_changed), no longer ours')
    # 5. undo shifts the parent index of every list: a weapons-list (list 3) row under a later ParentGuids entry
    weapons = money.LISTS[2]
    other_p, other_r = 0x2468ace013579, 0x13579bdf02468
    y = append_other_list(x, weapons, other_p, other_r)
    w = append_other_list(b8, weapons, other_p, other_r)
    got, err = attempt(nv.remove_phone_cars, y, [key])
    n_par = len(view(b8)[3])
    check(flat(inv0(y)[weapons][PARENT])[-1] == n_par + 1 and got is not None and got[0] == w and got[1]['parents'] == [n_par]
          and flat(inv0(got[0])[weapons][PARENT])[-1] == n_par,
          'undo after another edit appended a weapons-list row under a later ParentGuids entry: exactly that edit stays (its '
          'list-3 parent index shifted down too)', err)
    # 6. the log's itemsOver counts the 26 rows too: a Tempesta at 5,806 Items ends at 5,833, above the 5,832 known to load
    padded = {n: pad_items(b5, n) for n in (5805, 5806)}
    logs = {}
    for n, b in padded.items():
        seed(713 + n)
        got, err = attempt(nv.add_phone_cars, b, ['tempesta'])
        logs[n] = got[1] if got else {'error': err}
    check(nv.phone_state(padded[5806])['itemsNow'] == 5806 and nv.phone_state(padded[5805])['itemsNow'] == 5805
          and logs[5806].get('items') == [5806, 5833] and logs[5806].get('itemsOver') is True
          and logs[5805].get('items') == [5805, 5832] and logs[5805].get('itemsOver') is False,
          'items: a Tempesta at 5,806 Items ends at 5,833 (itemsOver: 1 row + 26, above 5,832); at 5,805 it ends at 5,832 '
          '(not over)', logs)
    return padded


def case_items(saves, padded):
    print('-- J items per pick: what the catalog says one pick adds is what the save gets', flush=True)
    c = {x['id']: x for x in nv.catalog()['items']}
    tem = {'tempesta', 'tempesta_police'} | {k for k in c if k.startswith('tempesta_u_')}      # + its unique versions (2026-12-02)
    tem |= {'tempesta_pv22'}                     # 0.6.5: the slicktop configuration (0.8.9: configuration 3 is the Valiant Tempesta, Gold Rush the plain one)
    from sgx import garage as SG                 # 1.2.7: + 1 for the trunk row of a model Save Garage's table gives one
    trunk = lambda x: 1 if ((SG.MODELS.get(nv.catalog_data()['offer'][x['id']]['hash']) or {}).get('trunk') in (2, 4, 6, 10)
                            or nv.catalog_data()['offer'][x['id']]['hash'] in SG.STANDOUT_TRUNK_6) else 0
    check(len(c) == 492 and sum('_so_' in k for k in c) == 92 and len(tem) == 6 and all(x['itemsAdd'] == (27 if x['id'] in tem else 1 + trunk(x)) for x in c.values())
          and sum(1 for x in c.values() if x['id'] not in tem and trunk(x)) > 300,
          'catalog: itemsAdd 27 for the 6 Tempestas (1 row + 26 MOD_ROWS, the tracker row left out), 2 for a car with a trunk (1.2.7), 1 for a bike, boat or aircraft (allcars: 492 items, + 20)')
    b8, out = saves['save08.dat'], []
    i8 = nv.phone_state(b8)['itemsNow']
    for sd, picks in enumerate((['buffalo6_police'], ['tempesta_police'], ['tempesta'], ['akane'], ['tempesta', 'buffalo6_police'])):
        seed(720 + sd)
        new, log = nv.add_phone_cars(b8, picks)
        out.append((picks, log['items'], nv.phone_state(new)['itemsNow'], sum(c[i]['itemsAdd'] for i in picks)))
    check(all(it == [i8, i8 + add] and now == i8 + add for _, it, now, add in out),
          'catalog itemsAdd = the Items the add writes (log and registry): buffalo6_police 2, either Tempesta 27, akane 2, '
          'a Tempesta and the Buffalo 29 (1.2.7: trunk rows)', out)
    seed(726)
    ok, err = attempt(nv.add_phone_cars, padded[5805], ['tempesta'], items_max=nv.ITEMS_TESTED)
    check(ok is not None and ok[1]['items'] == [5805, 5832]
          and raises('items_limit', nv.add_phone_cars, padded[5806], ['tempesta'], items_max=nv.ITEMS_TESTED),
          'items: under the users\' ceiling (5,832) a Tempesta fits at 5,805 Items and is refused at 5,806, so a Tempesta '
          'test save stays at or below 5,805', err)


def case_steps(saves):
    print('-- K the PS5 steps: what they ask to check, on these copies', flush=True)
    for sd, (f, i, (r0, c0, i0), add) in enumerate((('save02.dat', 'buffalo6_police', (20, 19, 5786), 2),   # SARC0005 (1.2.7: + its trunk row)
                                                     ('save08.dat', 'tempesta_police', (2, 1, 182), 27),    # SARC0000, 11-25
                                                     ('save08.dat', 'tempesta', (2, 1, 182), 27),
                                                     ('save05.dat', 'tempesta', (5, 4, 4511), 27))):       # memory.dat, 11-27
        b = saves[f]
        seed(730 + sd)
        new, log = nv.add_phone_cars(b, [i], rule='cars')
        p0, p1 = nv.phone_state(b, 'cars'), nv.phone_state(new, 'cars')
        check((p0['rows'], p0['cars'], inv_items(b, 0)) == (r0, c0, i0)
              and (p1['rows'], p1['cars'], inv_items(new, 0)) == (r0 + 1, c0 + 1, i0 + add)
              and inv_items(new, 1) == inv_items(b, 1) and nv.added_keys(new) == [log['vehicles'][0]['key']],
              'steps %s + %s: rows %d -> %d, cars %d -> %d, Lucia\'s Items %d -> %d, Jason\'s unchanged; the key comes back '
              'from the save (added_keys), nothing to note' % (f, i, r0, r0 + 1, c0, c0 + 1, i0, i0 + add))
    ends, sizes = set(), set()
    for s in range(8):
        seed(800 + s)
        new = nv.add_phone_cars(saves['save08.dat'], ['tempesta_police'])[0]
        ends.add(json_end(new))
        sizes.add(len(new))
    check(len(ends) > 1 and all(x % 16 == 0 for x in sizes) and max(sizes) - min(sizes) <= 32,
          'steps: no fixed file size: the text grows by a different length with each random draw (%d lengths in 8 draws), '
          'the file is padded to 16 (sizes %s)' % (len(ends), sorted(sizes)))


NT_TAKEN = ('added_rows', 'add_main_row', 'MOD_ROWS', 'POLICE', 'POLICE_MARKINGS', 'police_marked', 'ROOF_BAR', 'Look::Police',
            'Look::PoliceParts', 'Save::looks', 'police_spec', 'police_row_item', 'POLICE_ITEM_SEEN', 'POLICE_LOOK_ONLY')


def case_credits():
    print('-- L credits: NOTICE.md and the docs say what the code takes from Neon Tide now', flush=True)
    p = os.path.join(W, 'NOTICE.md')
    if not os.path.isfile(p):
        SKIPPED.append('credits: no NOTICE.md in %s' % W)
        print('   SKIP: no NOTICE.md beside engine\\')
        return
    notice = open(p, encoding='utf-8').read()
    src = open(os.path.join(HERE, 'neon_vehicles.py'), encoding='utf-8').read()
    veh = notice[notice.index('Vehicles for the phone list'):notice.index('Weapons, parts and finishes')]
    gone = notice[notice.index('### Not taken from Neon Tide'):notice.index('## Names, classes and builds')]
    check(all(re.search(r'\b%s\b' % re.escape(n), src) for n in NT_TAKEN)
          and not [n for n in NT_TAKEN if '`%s`' % n not in veh] and 'record number' in veh,
          'NOTICE.md vehicles table names every Neon Tide piece neon_vehicles.py now cites (MOD_ROWS rows, police builds and '
          'looks) and the record number rule', [n for n in NT_TAKEN if '`%s`' % n not in veh])
    stale = ('withheld Tempesta', 'Tempesta is left out', 'its Tempesta tuning rows', 'or the Tempesta.')
    check(not [s for s in stale if s in notice] and 'tuning rows' not in gone and 'Tempesta' in veh,
          'NOTICE.md: the Tempesta and its tuning rows are taken and offered (a trial), no longer "withheld" or "not taken"',
          [s for s in stale if s in notice])
    api = os.path.join(W, 'docs', 'API.md')
    line = next((ln for ln in open(api, encoding='utf-8') if ln.startswith('- items 是手机列表的')), '') if os.path.isfile(api) else None
    if line is None:
        SKIPPED.append('credits: no docs\\API.md in %s' % W)
    else:
        check('352' in line and '358' not in line and all(x in line for x in ('buffalo6_police', 'tempesta_police', 'police_spec')),
              'docs\\API.md: the phone list has 352 cars, the 2 police looks and 152 unique cars among them; police builds withheld', line[:80])
    mock = open(os.path.join(HERE, 'page040_mock.py'), encoding='utf-8').read()
    check('the tempesta is withheld' not in mock, 'page040_mock.py: its comment no longer says the tempesta is withheld')


def case_all(d):
    print('-- --all: every distinct save copy beside the test data', flush=True)
    done = skipped = 0
    for sd, (name, b) in enumerate(other_copies(d)):
        try:
            st = nv.phone_state(b, 'cars')
        except money.SaveError:
            continue
        if st['why'] is not None:
            skipped += 1
            continue
        owned = set(nv.owned_ids(b))
        for j, i in enumerate(IDS):
            if i in owned:
                continue
            seed(1000 + 10 * sd + j)
            new, log = nv.add_phone_cars(b, [i], rule='cars')
            adds = adds_from(b, new, log)
            ok = new == insert_expected(b, adds) and only_changed(b, new, {money.SEC_INV, money.SEC_VEH}) and sections_read(new) \
                and game_end(new) and roundtrip(new) == new and nv.remove_phone_cars(new, [log['vehicles'][0]['key']])[0] == roundtrip(b)
            check(ok, 'all: %s + %s: the expected bytes, nothing else, JSON, the game\'s end, undo' % (name, i))
            done += 1
    print('   %d adds checked, %d copies without a street car' % (done, skipped))


def main():
    d = data_dir()
    if not d:
        check(False, 'input: copies of decrypted saves in engine\\testdata\\vehicles (or <tree>\\testdata\\vehicles)')
    else:
        print('save copies:', d)
    nv.catalog_data()
    nv._switches = lambda: {}           # tested.json pinned to none (case_catalog reads the real one, read only)
    saves = load_copies(d) if d else {}
    cases = [(case_json, ()), (case_catalog, ())]
    if all(f in saves for f in ('save01.dat', 'save02.dat', 'save03.dat', 'save05.dat', 'save08.dat', 'save09.dat')):
        cases += [(case_add, (saves,)), (case_limits, (saves,)), (case_undo, (saves,)), (case_gates, (saves,)),
                  (case_guards, (saves,)), (case_items, (saves, None)), (case_steps, (saves,))]
        if '--all' in sys.argv[1:]:
            cases.append((case_all, (d,)))
    else:
        check(False, 'input: save01, 02, 03, 05, 08 and 09 are there')
    cases.append((case_credits, ()))
    padded = None
    for fn, args in cases:
        try:
            if fn is case_items:
                args = (saves, padded or {n: pad_items(saves['save05.dat'], n) for n in (5805, 5806)})
            out = fn(*args)
            if fn is case_guards:
                padded = out
        except Exception as e:                   # a crash in a case is a failure of that case, the others still run
            import traceback
            traceback.print_exc()
            check(False, '%s raised %r' % (fn.__name__, e))
    print('\nPASS %d  FAIL %d  SKIPPED %d  (%.1f s)' % (len(PASSED), len(FAILED), len(SKIPPED), time.monotonic() - T0))
    for f in FAILED:
        print('  FAILED:', f)
    for s in SKIPPED:
        print('  SKIPPED:', s)
    sys.exit(0 if not FAILED and PASSED else 1)


if __name__ == '__main__':
    main()
