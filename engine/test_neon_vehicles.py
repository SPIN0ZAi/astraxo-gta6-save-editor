"""Offline test of engine/neon_vehicles.py (0.4.0 phone-list vehicles) on copies of real saves. No PS5, no GarlicSaves, no
network, no ports: it reads the copies in testdata\\vehicles (save01.dat ..., listed in MANIFEST.json with their sha256),
the tested.json fixtures there (switches-*\\tested.json) and the patches in notes\\vehicles.md, and writes nothing anywhere.

  python engine/test_neon_vehicles.py            the copies in testdata\\vehicles
  python engine/test_neon_vehicles.py --all      also one car added and taken back on every distinct decrypted save on this
                                                 PC (read-only: the editor's session folders and Documents\\GTA VI Saves;
                                                 config.json, account files and .secrets folders are never opened), the
                                                 survey behind the evidence table, and the ui selftest (node) run on the
                                                 patched ui\\app.js with a 'phonecars' row in every demo save

Prints the PASS and FAIL counts; exits 0 only if every check passed. money._RNG is seeded per case, so it repeats.
engine\\tested.json is pinned to "none" (testdata\\vehicles has none) so the badges do not depend on the owner's file.
What is checked (each against the bytes, with the test's own reader and record builder, not the module's):
  catalog      196 offered: the 194 buildable models (the tempesta with its MOD_ROWS since 0.4.0-police) and 2 police
               versions (buffalo6_police, tempesta_police); no boat, constants = vehicles.json builder, trial flags and
               badges (the police versions and the tempesta in detail: engine\\test_neon_police.py)
  read         the counts of every copy (rows, cars, pending, street car), where each vehicle is, names from the catalog
  round trip   _load + _rebuild of every copy gives its bytes back; an edited file round-trips too
  add          the research's byte vectors TV1 / TV2 ('07 Bravado Buffalo), every column's value and sign, the record bytes
               rebuilt here independently, the inventory and vehicle sections rebuilt here by inserting the expected text
               (so everything else is byte for byte the same), JSON reads, the file end as the game writes it, no other
               section, gap or header field changes, money.scan reads the result
  limits       40 under both rules (every row / rows with a record), the 41st refused, a basket over the room refused
               whole, the Items ceiling
  again        the same model again: refused (or skipped with skip_owned) and nothing written; a basket with a model
               twice; models the save owns, pending rows (the old garage catalog) included
  undo         remove_phone_cars gives back the original bytes; removing one of three renumbers the registry; game
               vehicles, unknown keys and rows the game has saved since are refused
  refusals     not_in_catalog, no_street_vehicle, layout_changed (column order, extra column, registry), catalog_missing,
               trial_not_allowed
  aircraft     the borrowed item (Neon Tide's order), "Flying" words in turn, the borrowed car then reads as owned
The review's findings, one case each:
  1 policy     fail closed: no scan row and phone_not_enabled without a policy; build_policy (owner / user from the
               tested.json fixtures); trials and the Items ceiling from the policy; the money.py and app.py patches of
               notes\\vehicles.md applied in memory to W's files and run (money.py) or compiled (app.py)
  2 pool       a save whose car out of a garage is in the pool: a trial (placement 'pool'), refused pool_untested without
               trials, lifted by tested.json placements
  3 impound    an impounded car is never the street car (no_street, or the next personal / pool car); 'impound' in vehicles()
  4 undo       one refusal per undo guard: NT plate, record 1,7, bytes 24-25, every fixed cell, a row hanging under ours
  5 evidence   the game-written saves holding another tool's rows (save09 / save10), RHINO 01 in the world (save03); the
               record layout switch REC_LAYOUT (1,7) end to end
  6 flying     "Flying" names never repeat; a 17th aircraft refused
  7 page       the ui\\app.js patch of notes\\vehicles.md: the phonecars row hidden from the money rows, named, no Max
  8 tempesta   offered since 0.4.0-police (Neon Tide MOD_ROWS ported); a game Tempesta makes it and its police version
               owned; one add and its undo (the full checks: engine\\test_neon_police.py)
  9 items      room = min(40 - used, items_max - Items); users refused above 5,832, the owner warned
  10 rules     no credit no picture; tested() through a patched _base(); signed OriginalPresets >= 2^31; layout refusals
               (list-1 registry, InventoryId); the _base_spec pending spelling; forced verify_failed
"""
import ast, copy, glob, hashlib, json, os, random, re, shutil, struct, subprocess, sys, time, types, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import money                      # noqa: E402
import neon_vehicles as nv        # noqa: E402

sys.stdout.reconfigure(errors='replace')
TESTDATA = os.path.join(W, 'testdata', 'vehicles')
NOTES = os.path.join(W, 'notes', 'vehicles.md')
E = os.path.join(os.path.dirname(W), 'gta6-save-editor-main')         # the real tree: only read, for information
PASSED, FAILED = [], []
T0 = time.monotonic()
CODE, INVS, TABLE, REG = '$0x7a47cb05', '$0x789bdd41', '$0x6ebbccb1', '$0xabb1e011'
MAIN, PARENTS = '$0xfc8f2620', '$0xd558e4da'
NO_WHEELS = ('taco', 'boxville', 'boxville_u_cherry_popper_boxville',
                 'airtug', 'forklift', 'furrowtc2350', 'telehandler', 'tractor2')   # allcars: stock lists with no wheel   # 0.8.9: a part list with no wheel
OWNER = {'phone': True, 'phone_rule': 'rows', 'phone_trials': True, 'items_max': None}   # 0.8.5: rows (PS5_ROWS_PROOF)
OWNER_CARS = dict(OWNER, phone_rule='cars')   # a policy still saying Neon Tide's rule 'cars': ignored since 0.8.5
USER = {'phone': True}            # the defaults: rule rows, no trials, Items refused above 5,832
REAL_BASE = nv._base


def check(ok, name):
    (PASSED if ok else FAILED).append(name)
    if not ok:
        print('    FAIL', name, flush=True)
    return ok


def raises(code, fn, *a, **k):
    try:
        fn(*a, **k)
    except Exception as e:              # money.SaveError, or the in-memory patched money module's own SaveError
        return type(e).__name__ == 'SaveError' and str(e) == code
    return False


def seed(n):
    money._RNG = random.Random(n)


def roundtrip(b):
    """money._load, no change, money._rebuild: as the editor writes a save."""
    ents, secs, gaps, head, tail = money._load(b)
    return money._rebuild(head, ents, secs, gaps, tail)


class switches:
    """engine\\tested.json read from a fixture folder (testdata\\vehicles\\<name>\\tested.json; None: testdata\\vehicles,
    which has none) through a patched _base(). The catalog is already loaded, so only tested.json comes from there."""
    def __init__(self, name):
        self.path = os.path.join(TESTDATA, name) if name else TESTDATA

    def __enter__(self):
        nv.catalog_data()
        self.saved = nv._base
        nv._base = lambda: self.path
        return self

    def __exit__(self, *a):
        nv._base = self.saved


# ---------------- the test's own readers (independent of neon_vehicles) ----------------
def json_end(b):
    n = sum(struct.unpack_from('<II', b, 8))
    e = struct.unpack_from('<IIIII', b, 16 + 20 * (n - 1))
    return e[3] + e[4] + 4


def game_end(b):
    """The file ends as the game writes it: ']\\r\\n}', then 2..17 zero bytes up to a multiple of 16 (money._padding)."""
    e = json_end(b)
    return b[e - 4:e] == b']\r\n}' and len(b) == (e + 2 + 15) // 16 * 16 and not b[e:].strip(b'\0') and 2 <= len(b) - e <= 17


def parts(b):
    n = sum(struct.unpack_from('<II', b, 8))
    ents = [struct.unpack_from('<IIIII', b, 16 + 20 * i) for i in range(n)]
    secs = {e[0]: b[e[3]:e[3] + e[4]] for e in ents}
    gaps = [b[ents[i][3] + ents[i][4]:ents[i + 1][3]] for i in range(n - 1)]
    return ents, secs, gaps, b[16 + 20 * n:ents[0][3]], b[:16]


def only_changed(old, new, changed):
    """Every section not in `changed`, every gap, the header and every entry's id fields are byte for byte the same."""
    eo, so, go, ho, h0 = parts(old)
    en, sn, gn, hn, h1 = parts(new)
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


def inv0(b):
    ents, secs, *_ = money._load(b)
    return json.loads(secs[money._sec(ents, money.SEC_INV)])[CODE]['$0xd3f59a5e'][INVS][0]


def flat(v):
    return (v.get('$data') or []) if isinstance(v, dict) else v


def table(b):
    """{column key: values} of inventory 0's vehicle table, the registry and the record list, by the test's own path."""
    ents, secs, *_ = money._load(b)
    inv = json.loads(secs[money._sec(ents, money.SEC_INV)])[CODE]['$0xd3f59a5e'][INVS][0]
    t = {k: flat(v) for k, v in inv[TABLE].items()}          # an empty column may have no $data
    reg = flat(inv[REG])
    recs = json.loads(secs[money._sec(ents, money.SEC_VEH)])[CODE]['$0x7e56d644']['$0x74b31be3']
    return t, reg, recs


def main_rows(b):
    """Inventory 0's main list as {guid: (parent index, item, slot)} and the Parents list, by the test's own path."""
    inv = inv0(b)
    m = {k: flat(v) for k, v in inv[MAIN].items()}
    rows = {g: (p, i & 0xffffffff, s & 0xffffffff) for g, p, i, s in zip(m['$0xb4bfeab1'], m['$0xc5730137'],
                                                                         m['$0xbe8e255c'], m['$0x12ae4287'])}
    return rows, flat(inv[PARENTS])


def number_of(key):
    """0.8.3: the record number an add writes, for every model (Neon Tide's rule from the key, 1 for 0)."""
    return ((key >> 16) ^ key) & 0xffff or 1


def my_record(build, model, plate, footer, layout=(1, 5, 7), key=None):
    """The record as the draft plan writes it out (Neon Tide build_record), built here on its own; layout (1, 7) leaves the
    fuel section out. key given (0.8.3, an add): numbered from the key, and without the build's plate_text words (Save
    Garage garageplates, read here from the vendored data file, not through the module under test)."""
    p = [x for x in build['parts'] if x != 0xbcd8a25f]
    if key is not None:
        p = [x for x in p if x not in PLATE_WORDS]
    body = struct.pack('<IIIIII', 0, 0, 10, 1, build['spec'], model) + struct.pack('<H', number_of(key) if key is not None else 0)
    body += struct.pack('<III', 1, 4 * (len(p) + 1), 0) + struct.pack('<I', len(p)) + struct.pack('<%dI' % len(p), *p)
    if layout == (1, 5, 7):
        body += bytes.fromhex('05000000' '0c000000' '01000000' '0000803f' '00000000' '00000000')
    body += bytes.fromhex('07000000' '08000000' '00000000') + plate.encode()
    body += b'\xff\xff\xff\xff' + struct.pack('<II', footer, 0)
    return struct.pack('<I', len(body)) + body[4:]


def _plate_words():
    import importlib.util
    sp = importlib.util.spec_from_file_location('gp_data', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sgx', 'garageplates.py'))
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    return frozenset(mod.PLATE_TEXT_WORDS)


PLATE_WORDS = _plate_words()


def rec_text(key, blob):
    return ('{"$0x1b60404d":%d,"$0x68c27e33":1,"$0x5405a4f4":%d,"$0x08ccb621":{"$content":"char_array","$data":[%s]}}'
            % (key, zlib.crc32(blob) & 0xffffffff, ','.join(map(str, blob)))).encode()


def s32(v):
    v &= 0xffffffff
    return v - (1 << 32) if v >= 1 << 31 else v


S = lambda name: money.joaat(name)
PERSONAL, POOL, VEH_STORAGE = S('vehicle_storage_personal'), 0xd74179c5, S('vehicle_storage')
IMPOUND = {S('garage_container_impound'), S('garage_container_impound_ambient')}


TRUNK_SLOT = money.joaat('slotid_trunk') & 0xffffffff


def exp_kids(m):
    """1.2.7 (trunk rows): the main-list rows (item, slot, flag) this test expects under a new car of offered entry m:
    the catalog's MOD_ROWS (the Tempesta), else one trunk row vehicle_trunk_storage_<n> at slotid_trunk, not equipped, with
    n from Save Garage's own table (sgx garage.MODELS 'trunk'; 6 for the standouts' Kamacho and Caracara), else none
    (bikes, boats, aircraft, emergency and military vehicles)."""
    from sgx import garage as SG
    mr = nv.catalog_data()['mod_rows'].get(m['hash'])
    if mr is not None:
        return [(i & 0xffffffff, sl & 0xffffffff, f) for i, sl, f in mr]
    n = (SG.MODELS.get(m['hash']) or {}).get('trunk') or (6 if m['hash'] in SG.STANDOUT_TRUNK_6 else 0)
    return [(money.joaat('vehicle_trunk_storage_%d' % n) & 0xffffffff, TRUNK_SLOT, False)] if n in (2, 4, 6, 10) else []


def insert_expected(old, cars, street_parent, radio, footer, guids, layout=(1, 5, 7), par_first=None, kid_guids=()):
    """The bytes the edit must give, built here by inserting the expected text into the old file's two sections at the
    places found here (column ends, the registry end, the record list end): nothing else may differ. 1.2.7: each car's
    exp_kids rows at the end of the main list (guids kid_guids, in order), under the car's new ParentGuids entry,
    registered (row << 4) | 1 right after the car's own entry."""
    ents, secs, gaps, head, tail = money._load(old)
    i_inv, i_veh = money._sec(ents, money.SEC_INV), money._sec(ents, money.SEC_VEH)
    inv, veh = secs[i_inv], secs[i_veh]
    t0 = inv.index(b'"%s":{' % TABLE.encode(), inv.index(b'"%s":[' % INVS.encode()))
    n = len(table(old)[0]['$0xb4bfeab1'])
    cols = ['$0xb4bfeab1', '$0xc5730137', '$0xbe8e255c', '$0x12ae4287', '$0xe3fead7a', '$0x63b44f39', '$0x3ac987de',
            '$0xc63eb2eb', '$0x851442d9', '$0xb3d46c50', '$0xa5a2cfed', '$0xd65b1f97', '$0x28ce0fff', '$0xfb1eff6a',
            '$0xb4ca9f4d', '$0xa0481ea1', '$0xcba9e511', '$0x953769aa', '$0x6a775761']
    vals = {c: [] for c in cols}
    for j, (m, key, item, nick, _, serial) in enumerate(cars):
        b = m['build']
        # 0.8.3 (car audit, Save Garage RED TAG): bitset 32, the game's value, and a serial of its own (checked in full_check)
        row = [str(guids[j]), str(street_parent), str(item & 0xffffffff), '576059957', '1', 'true', '0', '0',
               str(s32(serial)), str(s32(nick[0])), str(s32(nick[1])), str(s32(key)), '32', '0', '0', '0',
               str(s32(b['preset'] or 0)), 'true', str(s32(radio))]
        for c, v in zip(cols, row):
            vals[c].append(v)
    ins = []
    for c in cols:
        k = inv.index(b'"%s":' % c.encode(), t0)
        ins.append((inv.index(b']', k), (',' + ','.join(vals[c])).encode()))
    m0 = inv.index(b'"%s":{' % MAIN.encode(), inv.index(b'"%s":[' % INVS.encode()))
    n_main = len(money._data(money._invs(inv)[0][MAIN]['$0xb4bfeab1']))
    k = inv.index(b'"%s":' % PARENTS.encode(), inv.index(b'"%s":[' % INVS.encode()))
    n_par = len(money._data(money._invs(inv)[0][PARENTS]))
    reg, mains, pars, kg = [], {c: [] for c in cols[:6]}, [], list(kid_guids)
    if par_first is not None:                    # personal storage's ParentGuids entry, appended to inventory 0's list
        pars.append(par_first)
    for j, c in enumerate(cars):
        reg.append(((n + j) << 4) | 2)
        kids = exp_kids(c[0])
        if kids:
            pars.append(guids[j])
            pidx = n_par + len(pars) - 1
            for it, sl, fl in kids:
                row = n_main + len(mains[cols[0]])
                for col, v in zip(cols[:6], (kg.pop(0), pidx, it, sl, 1, fl)):
                    mains[col].append('true' if v is True else 'false' if v is False else str(v))
                reg.append((row << 4) | 1)
    if pars:
        ins.append((inv.index(b']', k), (',' + ','.join(str(g) for g in pars)).encode()))
    if mains[cols[0]]:
        for c in cols[:6]:
            q = inv.index(b'"%s":' % c.encode(), m0)
            ins.append((inv.index(b']', q), (',' + ','.join(mains[c])).encode()))
    k = inv.index(b'"%s":' % REG.encode(), t0)
    ins.append((inv.index(b']', k), (',' + ','.join(str(x) for x in reg)).encode()))
    for pos, text in sorted(ins, reverse=True):
        inv = inv[:pos] + text + inv[pos:]
    recs = [rec_text(key, my_record(m['build'], m['hash'], plate, footer, layout, key)) for m, key, item, nick, plate, _ in cars]
    e = veh.rindex(b']')
    veh = veh[:e] + (b',' if veh[e - 1:e] != b'[' else b'') + b','.join(recs) + veh[e:]
    secs[i_inv], secs[i_veh] = inv, veh
    return money._rebuild(head, ents, secs, gaps, tail)


def street(b):
    """(row, parent, radio) of the street car, found here: the first row with a record and Properties 0 (Neon Tide
    parse_pool) whose container is vehicle_storage_personal or the pool, directly under vehicle_storage."""
    t, reg, recs = table(b)
    keys = {r['$0x1b60404d'] & 0xffffffff for r in recs}
    rows, parents = main_rows(b)
    for r, k in enumerate(t['$0xd65b1f97']):
        if not (k and (k & 0xffffffff) in keys and t['$0xb4ca9f4d'][r] == 0):
            continue
        p = t['$0xc5730137'][r]
        c = rows.get(parents[p]) if 0 <= p < len(parents) else None
        up = rows.get(parents[c[0]]) if c and 0 <= c[0] < len(parents) else None
        if c and c[1] in (PERSONAL, POOL) and up and up[1] == VEH_STORAGE:
            return r, p, (t['$0x6a775761'][r] & 0xffffffff) or 0xe3d4f136
    return None


def personal_home(b):
    """(ParentGuids index or None, guid) of the one vehicle_storage_personal row directly under vehicle_storage, read
    here; None when there is not exactly one."""
    rows, parents = main_rows(b)
    hits = [g for g, (p, i, s_) in rows.items() if i == PERSONAL and 0 <= p < len(parents)
            and rows.get(parents[p], (0, 0, 0))[1] == VEH_STORAGE]
    if len(hits) != 1:
        return None
    at = [k for k, g in enumerate(parents) if g == hits[0]]
    return None if len(at) > 1 else (at[0] if at else None, hits[0])


def new_parent(b):
    """(parent index new phone rows get, the guid ParentGuids gains first or None): beside a personal street car its
    parent; with the street car in the pool (2026-12-03, the owner's PS5: pool cars are not in Scooter Bros) personal
    storage, given its ParentGuids entry when it has none."""
    st = street(b)
    rows, parents = main_rows(b)
    if rows[parents[st[1]]][1] == POOL and personal_home(b) is not None:
        idx, g = personal_home(b)
        return (len(parents), g) if idx is None else (idx, None)
    return st[1], None


def last_parked_footer(b):
    _, _, recs = table(b)
    foot = 2
    for r in recs:
        blob = bytes(r['$0x08ccb621']['$data'])
        at, last = 26, None
        while at + 12 <= len(blob):
            sid, ln, fl = struct.unpack_from('<III', blob, at)
            if sid == 0xffffffff:
                if last == (7, 8, 0) and at + 12 == len(blob) and zlib.crc32(blob) == r['$0x5405a4f4']:
                    text = blob[at - 8:at].split(b'\0')[0]
                    if re.fullmatch(rb'[A-Z0-9 ]*', text) and not blob[at - 8 + len(text):at].strip(b'\0'):
                        foot = struct.unpack_from('<I', blob, at + 4)[0]
                break
            last = (sid, ln, fl)
            at += 12 + ln
    return foot


def layout_of(blob):
    at, ids = 26, []
    while at + 12 <= len(blob):
        sid, ln, fl = struct.unpack_from('<III', blob, at)
        if sid == 0xffffffff:
            return tuple(ids)
        ids.append(sid)
        at += 12 + ln
    return None


def full_check(name, old, new, log, rule='rows', layout=(1, 5, 7)):
    """Everything an add must hold, from the test's own reading of the bytes."""
    cat = nv.catalog_data()
    st = street(old)
    added = log['vehicles']
    t1, reg1, recs1 = table(new)
    n = len(table(old)[0]['$0xb4bfeab1'])
    k = len(added)
    guids = t1['$0xb4bfeab1'][n:]
    cars = [(cat['offer'][a['id']], a['key'], a['item'], (t1['$0xb3d46c50'][n + j] & 0xffffffff, t1['$0xa5a2cfed'][n + j] & 0xffffffff),
             a['plate'], a['serial']) for j, a in enumerate(added)]
    # 0.8.3: each serial is its own: non-zero, never a build's configuration, used by no other row of the save
    sers = [x & 0xffffffff for x in t1['$0x851442d9']]
    check(all(a['serial'] and a['serial'] not in cat['configs'] and sers.count(a['serial'] & 0xffffffff) == 1 for a in added),
          name + ': every new car has a serial of its own (not a configuration, unique in the save)')
    par, par_first = new_parent(old)
    n_kids = sum(len(exp_kids(c[0])) for c in cars)
    main_new = money._data(money._invs(money._load(new)[1][money._sec(money._load(new)[0], money.SEC_INV)])[0][MAIN]['$0xb4bfeab1'])
    want = insert_expected(old, cars, par, st[2], last_parked_footer(old), guids, layout, par_first,
                           main_new[len(main_new) - n_kids:] if n_kids else ())
    check(new == want, name + ': bytes = the old file + exactly the expected inserted text')
    check(only_changed(old, new, {money.SEC_INV, money.SEC_VEH}), name + ': no other section, gap or header field changed')
    check(sections_read(new), name + ': every section reads as JSON')
    check(game_end(new), name + ': the file ends ]\\r\\n} + the game\'s zero bytes')
    check(roundtrip(new) == new, name + ': the edited file round-trips through _load/_rebuild')
    ok = True
    try:
        money.scan(new)
    except Exception:
        ok = False
    check(ok, name + ': money.scan reads the edited file')
    others = set(money._used_guids(money._invs(money._load(old)[1][money._sec(money._load(old)[0], money.SEC_INV)])))
    check(len(set(guids)) == k and not set(guids) & others and all(1 <= g < 2 ** 63 for g in guids),
          name + ': new guids unique in every list of every inventory, positive int64')
    check(all(len(v) == n + k for v in t1.values()) and [x for x in reg1[len(reg1) - k - n_kids:] if x & 15 == 2] == [((n + j) << 4) | 2 for j in range(k)],
          name + ': 19 columns of n+k values, registry +(row<<4)|2')
    # 1.2.7: the trunk rows the game writes under its own cars (TRUNKS OF ADDED CARS), one per car of a model that has one
    ns = nv._state(*[money._load(new)[1][money._sec(money._load(new)[0], x)] for x in (money.SEC_INV, money.SEC_VEH)])
    check(all([x[:4] for x in (nv._rows_under(ns, n + j)[1] or [])] == [(i, sl, 1, f) for i, sl, f in exp_kids(c[0])]
              for j, c in enumerate(cars)), name + ': under each new car exactly its trunk row (or MOD_ROWS), none on a bike, boat or aircraft')
    keys = [r['$0x1b60404d'] for r in recs1]
    plates = []
    for r in recs1:
        blob = bytes(r['$0x08ccb621']['$data'])
        i = blob.find(struct.pack('<III', 7, 8, 0), 26)
        if i >= 0:
            plates.append(blob[i + 12:i + 20].split(b'\0')[0].strip())
    check(all(keys.count(a['key']) == 1 and [s32(x) for x in t1['$0xd65b1f97']].count(s32(a['key'])) == 1 for a in added),
          name + ': each new SaveKey joins exactly one new record')
    check(all(plates.count(a['plate'].encode()) == 1 and re.fullmatch(r'AXO[A-Z0-9]{5}', a['plate']) for a in added),
          name + ': plates AXO+5, unique in the save')
    check(all(r['$0x1b60404d'] >= 0 and r['$0x5405a4f4'] >= 0 for r in recs1[len(recs1) - k:]), name + ': record key and CRC unsigned')
    ps = nv.phone_state(new, rule)
    ps0 = nv.phone_state(old, rule)
    check(ps['rows'] == ps0['rows'] + k and ps['cars'] == ps0['cars'] + k and ps['itemsNow'] == ps0['itemsNow'] + k + n_kids,
          name + ': rows and cars each +%d, Items +%d (1.2.7: each trunk row is one Item)' % (k, k + n_kids))
    back, _ = nv.remove_phone_cars(new, [a['key'] for a in added])
    check(back == roundtrip(old), name + ': undo gives the original bytes back')
    return want


# ---------------- in-memory edits of a save (test inputs) ----------------
def edit_sec(b, sec, fn):
    ents, secs, gaps, head, tail = money._load(b)
    i = money._sec(ents, sec)
    secs[i] = fn(secs[i])
    return money._rebuild(head, ents, secs, gaps, tail)


def set_cells(b, edits):
    """edits {(column key, row): value}: cells of inventory 0's vehicle table set to the value's text."""
    def fn(s):
        for (col, row), val in edits.items():
            t0, t1 = money._list_bounds(s, 0, TABLE)
            k = s.index(b'"%s":' % col.encode(), t0, t1)
            q = s.index(b']', k)
            a = s.rindex(b'[', k, q) + 1
            toks = s[a:q].split(b',')
            toks[row] = val if isinstance(val, bytes) else (b'true' if val is True else b'false' if val is False else b'%d' % val)
            s = s[:a] + b','.join(toks) + s[q:]
        return s
    return edit_sec(b, money.SEC_INV, fn)


def set_record(b, key, fn):
    """Record `key`'s bytes replaced by fn(bytearray) -> bytearray, its length (u32 at 0) and CRC written again."""
    def f(s):
        start = s.index(b'{"$0x1b60404d":%d,' % key)
        end = s.index(b']}}', start) + 3
        blob = bytearray(json.loads(s[start:end])['$0x08ccb621']['$data'])
        blob = fn(blob)
        struct.pack_into('<I', blob, 0, len(blob))
        return s[:start] + rec_text(key, bytes(blob)) + s[end:]
    return edit_sec(b, money.SEC_VEH, f)


def drop_fuel(blob):
    """The record laid out 1,7 as the game keeps a tool's record: section 5 (24 bytes) taken out."""
    at = 26
    while True:
        sid, ln, fl = struct.unpack_from('<III', blob, at)
        if sid == 5:
            return blob[:at] + blob[at + 12 + ln:]
        at += 12 + ln


def set_plate(blob, text):
    i = blob.find(struct.pack('<III', 7, 8, 0), 26)
    blob[i + 12:i + 20] = text.encode().ljust(8, b'\0')
    return blob


def add_child(b, row):
    """A main-list row hanging under vehicle row `row`: its guid added to Parents, the new row registered (n << 4) | 1."""
    guid = table(b)[0]['$0xb4bfeab1'][row]

    def fn(s):
        inv = money._invs(s)[0]
        n_par, n_main = len(money._data(inv[money.K_PARENTS])), len(money._data(inv[money.K_MAIN][money.K_GUID]))
        s = money._append(s, 0, money.K_PARENTS, b'%d' % guid)
        s = money._append_rows(s, 0, money.K_MAIN, {money.K_GUID: [b'%d' % (guid ^ 0x5a5a5a5a5a)], money.K_PARENT: [b'%d' % n_par],
                                                    money.K_ITEM: [b'%d' % S('test_child_part')], money.K_SLOT: [b'0'],
                                                    money.K_QTY: [b'1'], money.K_FLAG: [b'false']})
        return money._append(s, 0, money.K_ITEMS, b'%d' % ((n_main << 4) | 1))
    return edit_sec(b, money.SEC_INV, fn)


def set_main_parent(b, guid, parent_idx):
    """The ParentGuidIndices cell of inventory 0's main-list row `guid` set to parent_idx."""
    def fn(s):
        guids = money._data(money._invs(s)[0][money.K_MAIN][money.K_GUID])
        row = guids.index(guid)
        t0, t1 = money._list_bounds(s, 0, money.K_MAIN)
        k = s.index(b'"%s":' % money.K_PARENT.encode(), t0, t1)
        q = s.index(b']', k)
        a = s.rindex(b'[', k, q) + 1
        toks = s[a:q].split(b',')
        toks[row] = b'%d' % parent_idx
        return s[:a] + b','.join(toks) + s[q:]
    return edit_sec(b, money.SEC_INV, fn)


def add_parent(b, guid):
    """guid appended to inventory 0's Parents; -> (new save, its index)."""
    n = len(main_rows(b)[1])
    return edit_sec(b, money.SEC_INV, lambda s: money._append(s, 0, money.K_PARENTS, b'%d' % guid)), n


def set_inventory_id(b, value):
    def fn(s):
        k = s.index(b'"$0x3e226822":', s.index(b'"%s":[' % INVS.encode()))
        e = re.compile(rb'-?\d+').match(s, k + 14)
        return s[:k + 14] + b'%d' % value + s[e.end():]
    return edit_sec(b, money.SEC_INV, fn)


def drop_list1(b):
    """One list-1 (main list) registry entry taken out of inventory 0's Items."""
    def fn(s):
        q = money._array_end(s, 0, money.K_ITEMS)
        a = s.rindex(b'[', 0, q) + 1
        toks = s[a:q].split(b',')
        j = next(i for i, x in enumerate(toks) if int(x) & 15 == 1)
        return s[:a] + b','.join(t for i, t in enumerate(toks) if i != j) + s[q:]
    return edit_sec(b, money.SEC_INV, fn)


# ---------------- the patches in notes\vehicles.md ----------------
def notes_patch(rel):
    """The unified diff for `rel` (the ```diff block after '<!-- patch:rel -->' in notes\\vehicles.md), or None."""
    try:
        text = open(NOTES, encoding='utf-8').read()
    except OSError:
        return None
    m = re.search(r'<!-- patch:%s -->\s*```diff\n(.*?)\n```' % re.escape(rel), text, re.S)
    return m.group(1) if m else None


def apply_diff(src, diff):
    """src with a unified diff applied by its context (line numbers ignored): every hunk's old lines must occur exactly
    once. A CRLF file is matched as LF and given back as CRLF. None when a hunk does not apply."""
    if not diff:
        return None
    crlf = '\r\n' in src
    text = src.replace('\r\n', '\n')
    for h in re.split(r'(?m)^@@ [^\n]*@@[^\n]*\n', diff)[1:]:
        old, new = [], []
        lines = h.split('\n')
        while lines and lines[-1] == '':
            lines.pop()
        for line in lines:
            tag, body = (line[:1], line[1:]) if line else (' ', '')
            if tag in ' -':
                old.append(body)
            if tag in ' +':
                new.append(body)
            if tag not in ' -+\\':
                return None
        o, n = '\n'.join(old) + '\n', '\n'.join(new) + '\n'
        if text.count(o) != 1:
            return None
        text = text.replace(o, n)
    return text.replace('\n', '\r\n') if crlf else text


def merged(src, diff):
    """True when `src` already carries `diff` (the 0.4.0 merge put it in, with the other topics' hooks beside it): every
    line the diff adds occurs in src in the diff's order, and no line it takes out is still there."""
    if not diff:
        return False
    lines = src.replace('\r\n', '\n').split('\n')
    added, gone = [], []
    for h in re.split(r'(?m)^@@ [^\n]*@@[^\n]*\n', diff)[1:]:
        for line in h.split('\n'):
            if line[:1] == '+':
                added.append(line[1:])
            elif line[:1] == '-':
                gone.append(line[1:])
    at = 0
    for a in added:
        if a not in lines[at:]:
            return False
        at = lines.index(a, at) + 1
    return not any(g.strip() and g not in added and g in lines for g in gone)


def patched_money():
    """W's engine\\money.py with the notes' money.py patch applied, run in memory as its own module (nothing written).
    neon_vehicles keeps using the unpatched money module for its helpers, which the patch does not change. Once the
    0.4.0 merge has put the patch into W's money.py (merged), the real money module is the one the checks run."""
    src = open(os.path.join(HERE, 'money.py'), encoding='utf-8', newline='').read()
    new = apply_diff(src, notes_patch('engine/money.py'))
    if new is None:
        return money if merged(src, notes_patch('engine/money.py')) else None
    mod = types.ModuleType('money_patched')
    mod.__file__ = os.path.join(HERE, 'money.py')
    exec(compile(new, mod.__file__, 'exec'), mod.__dict__)
    return mod


def app_merged(src):
    """W's app.py after the 0.4.0 merge: it compiles, defines money_policy, and read_slot and _use_base read the save only
    through scan_save, _patch_one writes it only through patch_save, each given a policy made by money_policy() (the policy
    itself, or a name the function sets from it; for _patch_one also through the functions it hands that policy to, which
    pass it on unchanged); scan_save and patch_save hand their policy on to money.scan and money.patch (app_save_calls
    checks when)."""
    try:
        compile(src, 'app.py', 'exec')
        tree = ast.parse(src)
    except SyntaxError:
        return False
    fns = {f.name: f for f in tree.body if isinstance(f, ast.FunctionDef)}
    is_policy = lambda x: isinstance(x, ast.Call) and getattr(x.func, 'id', None) == 'money_policy'
    money_calls = lambda fn, method: [c for c in ast.walk(fn) if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                                      and getattr(c.func.value, 'id', None) == 'money' and c.func.attr == method]

    def from_policy(fn, arg):
        return is_policy(arg) or (isinstance(arg, ast.Name) and any(
            isinstance(n, ast.Assign) and is_policy(n.value) and any(getattr(t, 'id', None) == arg.id for t in n.targets)
            for n in ast.walk(fn)))

    def passes(name, callee, method, nargs):
        fn = fns.get(name)
        if fn is None or money_calls(fn, method):
            return False
        calls = [c for c in ast.walk(fn) if isinstance(c, ast.Call) and getattr(c.func, 'id', None) == callee]
        return bool(calls) and all(len(c.args) == nargs and from_policy(fn, c.args[-1]) for c in calls)

    def hands_on(name, method):
        fn = fns.get(name)
        param = fn.args.args[-1].arg if fn is not None and fn.args.args else None
        return param is not None and any(c.args and getattr(c.args[-1], 'id', None) == param for c in money_calls(fn, method))

    # 2026-12-12 (final join of 0.9.4): since 23afe34 _patch_one writes through _list_and_editor (the Outfit editor's order),
    # which hands the policy on to patch_save: the list then the editor (_list_then_editor) and, when that order is refused,
    # the editor first (_editor_first_try). The rule is the same, followed into each function the policy is handed to:
    # - _patch_one makes the policy only as money_policy(pol) of its own pol (set only by "pol = pol or policy_now()"),
    #   and has none (None) only in the else of "if changes:", when there is nothing else to write;
    # - every patch_save there gets exactly that policy; every call on the way to a patch_save hands it on (by position,
    #   no *args or **kw, never round in a circle); the parameter that takes it is never set to anything else or changed
    #   in place;
    # - each write stays a patch_save: two are reached when _patch_one hands the policy on (one when it writes itself);
    # - nothing _patch_one runs writes the save another way (.patch of anything, the text 'patch' or 'patch_save', the
    #   name patch_save bound), and a function it runs without the policy calls no way to patch_save;
    # - in all of app.py, patch_save and the functions on the way to it are one plain def each (no decorator, never set,
    #   redefined, captured, or named as text or as an attribute). They are only ever called by name (never stored, handed
    #   on or aliased), and patch_save and the ones below _patch_one only from the functions the policy is handed to.
    #   money_policy and policy_now are plain defs too, and .patch is used only in patch_save.
    # It pins the shape of the code; it is not a sandbox: code run from text (eval, exec), frame tricks and a change to
    # the policy dict through another name are not followed. (Three reviews fed it 74 edits of app.py or of the old inline
    # shape: every harmful one fails, but for those kinds. The real code passes.)
    calls_in = {k: {getattr(c.func, 'id', None) for c in ast.walk(f) if isinstance(c, ast.Call)} for k, f in fns.items()}
    reach = set()                        # the functions from which a patch_save call can be reached
    while True:
        more = {k for k, v in calls_in.items() if k != 'patch_save' and ('patch_save' in v or v & reach)} - reach
        if not more:
            break
        reach |= more
    mutate = ('update', 'setdefault', 'pop', 'popitem', 'clear', '__setitem__', '__delitem__', '__ior__')

    def bindings(g, p):
        """The places where function g sets its name p to anything else or changes it in place: assignment, for, with,
        del, except ... as, a def or class or import of that name, a lambda or inner function with that parameter, global
        or nonlocal, a match capture, an item or attribute set on it, or one of its changing methods."""
        own = g.args.posonlyargs + g.args.args + g.args.kwonlyargs + [a for a in (g.args.vararg, g.args.kwarg) if a]
        return [x for x in ast.walk(g)
                if isinstance(x, ast.Name) and x.id == p and not isinstance(x.ctx, ast.Load)
                or isinstance(x, ast.ExceptHandler) and x.name == p
                or isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and x is not g and x.name == p
                or isinstance(x, ast.alias) and (x.asname or x.name.split('.')[0]) == p
                or isinstance(x, ast.arg) and x.arg == p and not any(x is a for a in own)
                or isinstance(x, (ast.Global, ast.Nonlocal)) and p in x.names
                or isinstance(x, (ast.MatchAs, ast.MatchStar)) and x.name == p
                or isinstance(x, ast.MatchMapping) and x.rest == p
                or isinstance(x, (ast.Subscript, ast.Attribute)) and getattr(x.value, 'id', None) == p
                and (not isinstance(x.ctx, ast.Load) or isinstance(x, ast.Attribute) and x.attr in mutate)]

    def sly(f):
        """Whether function f has a way to the save these rules can not follow: money.patch in any form (.patch of
        anything, the text 'patch' or 'patch_save', a patch_save= keyword) or the name patch_save bound in it."""
        return bool(bindings(f, 'patch_save')) or any(
            isinstance(x, ast.Attribute) and x.attr == 'patch' or isinstance(x, ast.Constant) and x.value in ('patch', 'patch_save')
            or isinstance(x, ast.keyword) and x.arg == 'patch_save' for x in ast.walk(f))

    def alone(names):
        """Each of names is one plain top-level def of app.py (no decorator), set or named nowhere else in the file (not
        as text, an attribute, an argument, an import, a capture or a global either)."""
        defs = [x for x in ast.walk(tree) if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and x.name in names]
        return len(defs) == len(names) and all(x is fns.get(x.name) and not x.decorator_list for x in defs) and not any(
            isinstance(x, ast.Name) and x.id in names and not isinstance(x.ctx, ast.Load)
            or isinstance(x, ast.alias) and (x.asname or x.name.split('.')[0]) in names
            or isinstance(x, (ast.arg, ast.keyword)) and x.arg in names
            or isinstance(x, ast.Constant) and isinstance(x.value, str) and x.value in names
            or isinstance(x, ast.Attribute) and x.attr in names
            or isinstance(x, (ast.Global, ast.Nonlocal)) and set(x.names) & names
            or isinstance(x, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)) and x.name in names
            or isinstance(x, ast.MatchMapping) and x.rest in names for x in ast.walk(tree))

    def runs(name):
        """The functions of app.py that `name` runs (by name, itself included; patch_save is where they end)."""
        out, todo = set(), [name]
        while todo:
            k = todo.pop()
            if k not in out and k in fns and k != 'patch_save':
                out.add(k)
                todo += [c for c in calls_in[k] if c]
        return out

    def carried(fn, is_pol, seen, sites, handed_to):
        """Whether every patch_save that fn reaches gets the policy (is_pol(fn, arg): whether arg is the policy in fn).
        The patch_save calls reached go into sites, the functions the policy is handed to into handed_to."""
        handed_to.add(fn.name)
        called = {id(c.func) for c in ast.walk(fn) if isinstance(c, ast.Call)}
        if money_calls(fn, 'patch') or any(isinstance(x, ast.Name) and x.id == 'patch_save' and id(x) not in called
                                           for x in ast.walk(fn)):
            return False                 # patch_save under another name (or handed somewhere) is not followed
        for c in ast.walk(fn):
            callee = getattr(c.func, 'id', None) if isinstance(c, ast.Call) else None
            if callee == 'patch_save':
                if (len(c.args) != 3 or c.keywords or any(isinstance(a, ast.Starred) for a in c.args)
                        or not is_pol(fn, c.args[-1])):
                    return False
                sites.add(id(c))
            elif callee in fns:
                handed = [i for i, a in enumerate(c.args) if isinstance(a, ast.Name) and is_pol(fn, a)]
                if (callee in reach or handed) and (any(isinstance(a, ast.Starred) for a in c.args)
                                                    or any(k.arg is None for k in c.keywords)):
                    return False         # *args or **kw: which parameter takes the policy can not be told
                if callee in reach and (not handed or callee in seen):
                    return False         # a way to patch_save that does not carry the policy (or goes round)
                if callee in seen:
                    continue
                g = fns[callee]
                params = g.args.posonlyargs + g.args.args
                for i in handed:
                    if i >= len(params):
                        return False
                    p = params[i].arg
                    if bindings(g, p):
                        return False     # the parameter set to something else inside: not the policy any more
                    if not carried(g, lambda f, x, p=p: isinstance(x, ast.Name) and x.id == p, seen | {callee}, sites, handed_to):
                        return False
        return True

    def writes(name):
        fn = fns.get(name)
        if fn is None or not alone(reach | {'patch_save', 'money_policy', 'policy_now'}):
            return False
        own = [a.arg for a in fn.args.args]
        good = lambda x: (is_policy(x) and not x.keywords and all(isinstance(a, ast.Name) for a in x.args)   # noqa: E731
                          and [a.id for a in x.args] == (['pol'] if 'pol' in own else []))
        made = {t.id for a in ast.walk(fn) if isinstance(a, ast.Assign) and is_policy(a.value) for t in a.targets
                if isinstance(t, ast.Name)}
        pol_set = {id(t) for a in ast.walk(fn) if isinstance(a, ast.Assign) and ast.unparse(a) == 'pol = pol or policy_now()'
                   for t in a.targets}
        if any(id(x) not in pol_set for x in bindings(fn, 'pol')):
            return False                 # pol set to something else than itself or policy_now()
        no_changes = {id(st) for s in ast.walk(fn) if isinstance(s, ast.If) and isinstance(s.test, ast.Name)
                      and s.test.id == 'changes' for st in s.orelse}
        allowed = set()                  # p = money_policy(pol), and p set to None in a tuple assignment when no changes
        for a in ast.walk(fn):
            if isinstance(a, ast.Assign) and len(a.targets) == 1:
                t, v = a.targets[0], a.value
                if isinstance(t, ast.Name) and t.id in made and good(v):
                    allowed.add(id(t))
                elif isinstance(t, ast.Tuple) and isinstance(v, ast.Tuple) and len(t.elts) == len(v.elts) and id(a) in no_changes:
                    allowed |= {id(te) for te, ve in zip(t.elts, v.elts) if isinstance(te, ast.Name) and te.id in made
                                and isinstance(ve, ast.Constant) and ve.value is None}
        if any(id(x) not in allowed for p in made for x in bindings(fn, p)):
            return False                 # the policy made otherwise, or set to something else
        is_pol = lambda f, x: good(x) or isinstance(x, ast.Name) and x.id in made     # noqa: E731
        sites, handed_to = set(), set()
        if not carried(fn, is_pol, {name}, sites, handed_to):
            return False
        ran, watched = runs(name), reach | {'patch_save'}
        if any(sly(fns[k]) for k in ran) or any(calls_in[k] & watched for k in ran - handed_to):
            return False
        # in all of app.py: the ways to patch_save only ever called by name, patch_save and the functions below name only
        # from the functions the policy is handed to, and .patch only in patch_save
        called = {id(c.func) for c in ast.walk(tree) if isinstance(c, ast.Call)}
        inside = {id(x) for k in handed_to for x in ast.walk(fns[k])}
        in_ps = {id(x) for x in ast.walk(fns['patch_save'])}
        below = ((handed_to & reach) - {name}) | {'patch_save'}   # not the ones that only read the policy
        if any(isinstance(x, ast.Name) and x.id in watched and id(x) not in called
               or isinstance(x, ast.Call) and getattr(x.func, 'id', None) in below and id(x) not in inside
               or isinstance(x, ast.Attribute) and x.attr == 'patch' and id(x) not in in_ps for x in ast.walk(tree)):
            return False
        on = any(isinstance(c, ast.Call) and getattr(c.func, 'id', None) in reach
                 and any(isinstance(a, ast.Name) and is_pol(fn, a) for a in c.args) for c in ast.walk(fn))
        return len(sites) >= (2 if on else 1)
    return ('money_policy' in fns and passes('read_slot', 'scan_save', 'scan', 2) and passes('_use_base', 'scan_save', 'scan', 2)
            and writes('_patch_one') and hands_on('scan_save', 'scan') and hands_on('patch_save', 'patch'))


def app_save_calls(b, ch):
    """app.scan_save / app.patch_save on save b: with a policy that turns the phone list on, money.scan's rows with the
    phonecars row and money.patch's bytes for the phone change ch; with the phone list off, money.scan's rows of 0.3.3's
    call; an edit of an old kind is 0.3.3's call itself (a money.patch that takes two arguments is enough)."""
    import app
    on = dict(OWNER, gunkits=False, presets=False, outfitwear=False, garments=False, gunrows=False)
    off = dict(on, phone=False)
    with_on = app.scan_save(b, on)['items']
    ok = with_on == money.scan(b, on)['items'] and any(i['kind'] == 'phonecars' for i in with_on)
    ok = ok and app.scan_save(b, off)['items'] == money.scan(b)['items']
    seed(61)
    mine = app.patch_save(b, [ch], on)
    seed(61)
    ok = ok and mine[0] == money.patch(b, [ch], on)[0]
    real = app.money.patch
    try:
        app.money.patch = lambda data, changes: (b'0.3.3 call', ['old'])
        ok = ok and app.patch_save(b, [{'inv': 0, 'idx': 1, 'value': 5, 'newValue': 6}], on) == (b'0.3.3 call', ['old'])
    finally:
        app.money.patch = real
    return ok


def app_policy_matches():
    """app.money_policy()'s phone keys against neon_vehicles.build_policy, on the switch fixtures (tested.json read by both
    from the same file): off the same way; when on, the same rule, trials and Items ceiling."""
    import app
    from pathlib import Path
    keys = ('phone', 'phone_rule', 'phone_trials', 'items_max')
    same = lambda got, want: got['phone'] == want['phone'] and (not want['phone'] or all(got[k] == want[k] for k in keys))
    saved = (app.tested_path, app.test_mode_on, app.OWNER_BUILD)
    out = []
    try:
        for name in (None, 'switches-base', 'switches-bad', 'switches-noveh', 'switches-off', 'switches-pool'):
            with switches(name) as s:
                want = nv.phone_policy(nv.build_policy(False))
                app.tested_path = lambda p=os.path.join(s.path, 'tested.json'): Path(p)
                app._TESTED['key'] = None
                app.test_mode_on = lambda: False
                for owner in (False, True):
                    app.OWNER_BUILD = owner
                    out.append(same(app.money_policy(), want))
        app.tested_path = lambda: Path(os.path.join(TESTDATA, 'tested.json'))      # none: the owner's own user in Test mode
        app._TESTED['key'] = None
        app.OWNER_BUILD, app.test_mode_on = True, lambda: True
        got, want = app.money_policy(), nv.phone_policy(nv.build_policy(True))
        out.append(all(got[k] == want[k] for k in keys) and want['phone'])
    finally:
        app.tested_path, app.test_mode_on, app.OWNER_BUILD = saved
        app._TESTED['key'] = None
    return len(out) == 13 and all(out)


def node():
    return shutil.which('node')


# ---------------- the cases ----------------
def load_copies():
    man = json.load(open(os.path.join(TESTDATA, 'MANIFEST.json'), encoding='utf-8'))
    out = {}
    for s in man['saves']:
        p = os.path.join(TESTDATA, s['file'])
        b = open(p, 'rb').read() if os.path.exists(p) else b''
        if check(hashlib.sha256(b).hexdigest() == s['sha256'], 'copy %s is the manifest file' % s['file']):
            out[s['file']] = b
    return out, len(man['saves'])


def case_catalog():
    print('-- catalog', flush=True)
    cat = nv.catalog_data()
    raw = json.load(open(os.path.join(HERE, 'neon', 'vehicles.json'), encoding='utf-8'))
    bl = raw['builder']
    # 0.6.5: + Save Garage's 20 police and emergency configurations ('<model>_pv<n>'; test_police_variants.py), the
    # Pumper's configuration 0 withheld as our plain Pumper part for part
    pv = {i for i, m in cat['offer'].items() if m.get('variant')}
    # 0.6.5 (Save Garage's way, and the owner's saves: the game took 6 of 7 police-spec cars off his list): no police build
    # is offered; the 3 learned police versions and the 3 models whose own build names a police spec are withheld
    so = {i for i in cat['offer'] if nv.SO_SEP in i}      # 0.8.4: Save Garage's standouts (test_standouts.py)
    check(cat['ok'] and len(cat['offer']) == 492 and len(so) == 92 and len(pv) == 18 and all('_pv' in i for i in pv)
          and sum('_u_' not in i for i in cat['offer'] if i not in pv | so) == 233 and len(cat['models']) == 328
          and {k: v for k, v in cat['withheld'].items() if '_so_' not in k} == dict({'firetruk2_pv0': 'same_as_plain'}, **{i: 'police_spec' for i in ('aleutian_police', 'apc_police', 'bison1800_police', 'montagne_police', 'riot', 'ambulance2')}, **{i: 'no_wheels' for i in NO_WHEELS})
          and sum('_so_' in k for k in cat['withheld']) == 161 and {v for k, v in cat['withheld'].items() if '_so_' in k} == {'offered_already', 'standout'}
          and sorted(i for i, m in cat['offer'].items() if m.get('base') and '_u_' not in i and i not in pv | so) == ['buffalo6_police', 'tempesta_police']
          and all(m.get('base') for i, m in cat['offer'].items() if '_u_' in i),
          'catalog: 328 models, 352 offered (191 of the 194 buildable, the tempesta and 2 police looks; since 2026-12-02: + 7 learned, 152 unique versions) + 20 police configurations (0.6.5) + 20 standouts (0.8.4); 0.8.9: + 14 models and 72 looks with their real parts, - the Boxville, 4 twins as one car each; withheld: the Pumper copy, the 6 police builds (police_spec), 3 with no wheel, the looks offered already')
    check(not any(m['class'] == 'Boat' for m in cat['offer'].values()), 'catalog: no boat offered')
    check(bl['vehicle_limit'] == nv.LIMIT and bl['omitted_part'] == nv.OMITTED_PART and bl['nick_flying'] == nv.NICK_FLYING
          and bl['plate_len'] == nv.PLATE_LEN and [c['key'] for c in bl['vehicle_columns']] == nv.COL_KEYS,
          'catalog: limit, omitted part, the Flying word, plate length and the 19 columns = vehicles.json builder (Neon Tide)')
    # 0.8.5: an app name word must be one of the game's VEH_NAME words (Save Garage's vehiclenames, the game's text):
    # 9 of Neon Tide's 16 have no text in the game (its "Shark" stayed in 37 rows of the owner's saves, showing nothing),
    # so NICK_WORDS keeps its 7 good words in their order and takes 9 of the game's own in their place
    from sgx import vehiclenames
    good = [w['hash'] for w in bl['nick_words'] if vehiclenames.word(w['hash'])]
    check(len(nv.NICK_WORDS) == len(set(nv.NICK_WORDS)) == len(nv.NICK_NAMES) == len(bl['nick_words']) == 16
          and [vehiclenames.word(h) for h in nv.NICK_WORDS] == list(nv.NICK_NAMES) and vehiclenames.word(nv.NICK_FLYING) == 'Flying'
          and len(good) == 7 and [h for h in nv.NICK_WORDS if h in good] == good == list(nv.NICK_WORDS[:2]) + [h for h in nv.NICK_WORDS[2:] if h in good]
          and not any(vehiclenames.word(w['hash']) for w in bl['nick_words'] if w['hash'] not in nv.NICK_WORDS)
          and 0x82928465 in {w['hash'] & 0xffffffff for w in bl['nick_words'] if not vehiclenames.word(w['hash'])},
          'catalog 0.8.5: 16 app name words, each one the game shows (Flying + word); Neon Tide\'s 7 good ones kept in their '
          'order, its 9 the game has no text for (Shark among them) left out')
    fixed = {c['key']: c['value'] for c in bl['vehicle_columns'] if c['cell'] == 'Text'}
    mine = {k: nv._cell(nv.ROW_FIXED[name], enc).decode() for k, name, enc in nv.VEH_COLS if name in nv.ROW_FIXED and k in fixed}
    bits = next(k for k, name, _ in nv.VEH_COLS if name == 'bits')
    check({k: v for k, v in mine.items() if k != bits} == {k: v for k, v in fixed.items() if k != bits}
          and fixed.get(bits) == '48' and mine.get(bits) == '32' and nv.OLD_BITS == 48
          and money.joaat('slotid_vehicle_0') == nv.ROW_FIXED['slot'] == 576059957,
          'catalog: the fixed row values = Neon Tide VEHICLE_COLUMNS Text cells but the bitset: 32, the game’s (0.8.3), not 48; slot = slotid_vehicle_0')
    off = cat['offer']
    t = {i: nv.trial(m, set()) for i, m in off.items() if '_u_' not in i and nv.SO_SEP not in i and not m.get('variant')}   # 0.8.4 standouts: test_standouts.py   # 0.6.5 configurations: test_police_variants.py
    check(all(t[i] for i, m in off.items() if '_u_' not in i and nv.SO_SEP not in i and not m.get('variant') and not m['build']['sure'])
          and all(nv.trial(m, set()) == 'police' for m in off.values() if m.get('variant')),
          'trials: every build Neon Tide does not mark sure has a badge (and every police configuration a police one)')
    check(t['buffalo'] is None and t['thrax'] == 'shared' and t['lazer'] == 'aircraft' and t['tempesta_police'] == 'police'
          and t['buffalo6_police'] == 'police' and t['rhino'] == 'untried' and nv.trial_flags(off['polmav']) == ['aircraft', 'police']
          and 'riot' not in t and 'montagne_police' not in t,
          'trials: buffalo none, thrax shared, lazer aircraft, the 2 police looks police, rhino untried, polmav aircraft+police; riot / montagne_police not offered (0.6.5)')
    count = lambda x: sum(1 for v in t.values() if v == x)
    check((count('aircraft'), count('police'), count('shared'), count('untried'), count(None)) == (20, 2, 51, 48, 112),          # allcars: + the jet (aircraft), + 19 trucks and buses (untried); 0.8.9: + the Mallard, + 13 new models (all untried), - the Boxville (no wheel)
          'trials (unique versions aside; + 7 learned from saves): badges 19 aircraft, 2 police (the 2 police looks; 0.6.5 the police builds '
          'riot, montagne_police and the 3 learned ones withheld), 51 shared, 29 untried (ambulance2 withheld); 112 without')
    check(nv.trial(off['thrax'], {'thrax'}) is None, 'trials: a model in tested.json loses its badge')
    c = nv.catalog()
    check(len(c['items']) == 492 and sum(x[1] for x in c['classes']) == 492 and all(i['cls'] in nv.CLASS_ORDER for i in c['items'])
          and sum(1 for i in c['items'] if i['police']) == 18 and dict(c['classes']).get('police') == 20 and dict(c['classes']).get('emergency') == 3,
          'catalog(): 492 items (allcars: + 20 trucks, buses and the jet; 0.6.5: + 20 police configurations, - the 6 police builds; 0.8.4: + 20 standouts; 0.8.9: + 80, 2 configurations are their unique car), class counts add up, every class mapped; Police 20, Fire & EMS 3')
    # 0.8.9: only the 20 standouts of standouts.json have their own photo; the other one-off looks show their model's
    own_photo = {i['id'] for i in c['items'] if i['standout'] and i['pic'] in nv.standout_pics()}
    check(len(own_photo) == 20 and all((i['pic'] is None) == (i['credit'] is None) for i in c['items'])
          and [i['id'] for i in c['items'] if not i['pic']] == ['bison4', 'pulsebike']     # allcars: no picture of the '95 Bison (no new pictures)
          and all(os.path.isfile(os.path.join(HERE, 'standouts', i['pic'] + '.webp') if i['pk'] == 's' else os.path.join(HERE, 'neon', 'pictures', 'vehicles', i['pic'] + '.webp')) for i in c['items'] if i['pic'])
          and all((i['pk'] == 's') == (i['id'] in own_photo) for i in c['items']),
          'catalog(): a picture only with its credit label, the file exists (standout photos in engine/standouts); pulsebike has none')
    check({i['credit'] for i in c['items']} == {'via GTA Wiki', 'via XenoKing', nv.SO_CREDIT, None}
          and all((i['credit'] == nv.SO_CREDIT) == (i['id'] in own_photo) for i in c['items']), 'catalog(): credit labels from the data (0.8.4: + the standout label)')
    g = {i['id']: i['garage'] for i in c['items']}
    check(g['thrax'] == 19 and g['lazer'] == 40 and g['buffalo'] is None, 'catalog(): Garage copies index for the two ways')


EXPECT = {'save01.dat': (21, 20, 1, 5832), 'save02.dat': (20, 19, 1, 5786), 'save03.dat': (40, 19, 21, 4439),
          'save04.dat': (41, 19, 22, 4438), 'save05.dat': (5, 4, 1, 4511), 'save06.dat': (0, 0, 0, 120),
          'save07.dat': (3, 1, 2, 1354), 'save08.dat': (2, 1, 1, 182), 'save09.dat': (25, 25, 0, 2395),
          'save10.dat': (25, 25, 0, 2395)}


def case_read(saves):
    print('-- read and round trip', flush=True)
    for f, b in saves.items():
        check(roundtrip(b) == b and game_end(b), f + ': game-written, _load/_rebuild gives it back')
        ps = nv.phone_state(b)
        e = EXPECT[f]
        check((ps['rows'], ps['cars'], ps['pending'], ps['itemsNow']) == e, f + ': rows/cars/pending/Items = %r' % (e,))
        t, reg, recs = table(b)
        keys = {r['$0x1b60404d'] for r in recs}
        n = len(t['$0xb4bfeab1'])
        check(ps['rows'] == n and ps['cars'] == sum(1 for k in t['$0xd65b1f97'] if k and k & 0xffffffff in keys),
              f + ': counts agree with the test\'s own reading')
        st = street(b)
        home = None if st is None else {PERSONAL: 'personal', POOL: 'pool'}[main_rows(b)[0][main_rows(b)[1][st[1]]][1]]
        check((ps['street'], ps['placement']) == ((st is not None),
                                                  'personal_empty' if home == 'pool' and personal_home(b) is not None else home),
              f + ': the street car and its placement agree with the test\'s own reading')
        if f == 'save06.dat':
            check(ps['why'] == 'no_street' and not ps['street'] and ps['room'] == 0, f + ': no street vehicle, no room')
            continue
        v = nv.vehicles(b)
        s = v['summary']
        check(len(v['rows']) == n and sum(s[w] for w in ('garage', 'personal', 'exclusive', 'pool', 'impound', 'other')) == n,
              f + ': vehicles() lists every row once, each in one place')
        check(all(r['name'] and not r['name'].startswith('Unknown') for r in v['rows'] if r['id']), f + ': rows named from vehicles.json')
        check(s['unlisted'] == len(recs) - sum(1 for r in recs if r['$0x1b60404d'] in {k & 0xffffffff for k in t['$0xd65b1f97']}),
              f + ': records no row names are listed apart')
    v = nv.vehicles(saves['save02.dat'])['rows']
    check(v[0]['id'] == 'tempesta' and v[0]['where'] == 'personal' and v[19]['pending'] and v[19]['where'] == 'garage'
          and v[19]['garage'] == 1 and v[2]['where'] == 'pool' and v[3]['where'] == 'exclusive',
          'save02.dat: row 0 Tempesta personal, row 2 pool, row 3 exclusive, row 19 pending in garage_01')
    v3 = nv.vehicles(saves['save03.dat'])
    check(v3['summary']['garage'] == 35 and sum(1 for r in v3['rows'] if r['pending']) == 21
          and {'lazer', 'jet2', 'riot', 'paragon'} <= {r['id'] for r in v3['rows'] if r['pending']},
          'save03.dat: 35 in garages, the 21 rows without a vehicle named (LAZER, 015A, Riot, Paragon ...)')
    check(nv.phone_state(saves['save03.dat'])['why'] == 'full' and nv.phone_state(saves['save03.dat'], 'cars')['room'] == 21
          and nv.phone_state(saves['save04.dat'])['why'] == 'full' and nv.phone_state(saves['save04.dat'], 'cars')['room'] == 21,
          'save03/04: full when every row counts, room 21 when only cars count')
    on = dict(OWNER)                                   # the scan row exists only with a policy that turns it on
    row = nv.phone_items(*money._load(saves['save02.dat'])[:2], on)
    check(len(row) == 1 and row[0]['kind'] == 'phonecars' and row[0]['value'] == 20 and row[0]['max'] == 40 and row[0]['room'] == 20
          and (row[0]['roomRows'], row[0]['roomCars'], row[0]['why']) == (20, 21, None),
          'phone_items: save02 row 20 / max 40 (0.8.5: room by rows, 20), rooms 20 and 21')
    check(row == nv.phone_items(*money._load(saves['save02.dat'])[:2], OWNER_CARS),
          'phone_items 0.8.5: a policy saying rule cars gets the same row (the game keeps only the first 40 rows)')
    row = nv.phone_items(*money._load(saves['save03.dat'])[:2], on)
    check(row[0]['value'] == 40 and row[0]['max'] == 40 and row[0]['room'] == row[0]['roomRows'] == 0 and row[0]['why'] == 'full'
          and row[0]['roomCars'] == 21 and row == nv.phone_items(*money._load(saves['save03.dat'])[:2], OWNER_CARS),
          'phone_items: save03 row 40 / max 40, full (0.8.5: no room by rows, also under a policy saying rule cars)')
    row = nv.phone_items(*money._load(saves['save06.dat'])[:2], on)
    check(row[0]['why'] == 'no_street' and row[0]['max'] == 0, 'phone_items: save06 says no_street')


def case_vectors(saves):
    print('-- add: byte vectors', flush=True)
    off = nv.catalog_data()['offer']
    b = saves['save02.dat']
    seed(1)
    new, log = nv.add_phone_cars(b, ['buffalo'])
    a = log['vehicles'][0]
    full_check('TV2 save02+buffalo', b, new, log)
    # 0.8.3: the buffalo build's one plate_text word is left out (141 parts, not 142) and the record is numbered
    # 1.2.7: + the Buffalo's trunk row (vehicle_trunk_storage_4): 80 bytes more, one Item more than up to 1.2.6
    check(len(b) == 2309712 and len(new) == 2312288 and log['rows'] == [20, 21] and log['items'] == [5786, 5788],
          'TV2: file 2,309,712 -> 2,312,288 bytes, rows 20 -> 21, Items 5,786 -> 5,788 (the car and its trunk row)')
    t, reg, recs = table(new)
    blob = bytes(recs[-1]['$0x08ccb621']['$data'])
    check(blob[:42].hex() == '96020000' '00000000' '0a000000' '01000000' '41d8c58f' 'c616d5ed' + struct.pack('<H', number_of(a['key'])).hex()
          + '01000000' '38020000' '00000000' '8d000000' and number_of(a['key']) == 37779,
          'TV2: record header bytes as the research vector (0.8.3: number 37779 from the key, 141 parts)')
    check(blob[-44:].hex() == '0000803f' '00000000' '00000000' '07000000' '08000000' '00000000' + a['plate'].encode().hex()
          + 'ffffffff' + struct.pack('<I', 1975288721).hex() + '00000000' and len(blob) == 662,
          'TV2: 662 bytes, tail: full tank, plate, end mark, footer 1975288721 (last parked record)')
    check(t['$0xc5730137'][20] == 120 and t['$0x6a775761'][20] == -1478142047 and t['$0xbe8e255c'][20] == 1983035842
          and t['$0x851442d9'][20] == s32(a['serial']) != s32(204184840) and t['$0x12ae4287'][20] == 576059957 and t['$0x28ce0fff'][20] == 32
          and t['$0x63b44f39'][20] is True and t['$0x953769aa'][20] is True and t['$0xd65b1f97'][20] == s32(a['key']),
          'TV2: row under parent 120 (personal), radio -1478142047, item, its own serial (not config 204184840), slot, bitset 32, flags, signed key')
    b3 = saves['save03.dat']
    check(raises('phone_full', nv.add_phone_cars, b3, ['buffalo']), 'TV1: memory.dat (40 rows) refused under rule rows')
    seed(2)
    new3, log3 = nv.add_phone_cars(b3, ['buffalo'], rule='cars')
    full_check('TV1 save03+buffalo (cars)', b3, new3, log3, 'cars')
    t3, _, recs3 = table(new3)
    blob3 = bytes(recs3[-1]['$0x08ccb621']['$data'])
    check(len(new3) == 2116208 and log3['rows'] == [40, 41] and log3['cars'] == [19, 20] and t3['$0xc5730137'][40] == 182
          and t3['$0x6a775761'][40] == -472583882 and blob3[-8:-4] == struct.pack('<I', 1644438779),
          'TV1: 2,116,208 bytes (1.2.7: with its trunk row), rows 40 -> 41, cars 19 -> 20, parent 182, radio -472583882, footer 1644438779')
    # signs: keys, items and configs on both sides of 2^31
    for sd in range(1, 400):                     # 0.8.3: a key and a serial both >= 2^31
        seed(sd)
        n2, l2 = nv.add_phone_cars(b, ['avarus'])
        if l2['vehicles'][0]['key'] >= 1 << 31 and l2['vehicles'][0]['serial'] >= 1 << 31:
            break
    t2, _, r2 = table(n2)
    k2 = l2['vehicles'][0]['key']
    check(k2 >= 1 << 31 and t2['$0xd65b1f97'][20] == k2 - (1 << 32) and r2[-1]['$0x1b60404d'] == k2
          and t2['$0xbe8e255c'][20] == off['avarus']['build']['item'] >= 1 << 31
          and l2['vehicles'][0]['serial'] >= 1 << 31 and t2['$0x851442d9'][20] == l2['vehicles'][0]['serial'] - (1 << 32),
          'signs: a key >= 2^31 is negative in SaveKeys and unsigned in the record; ItemIds unsigned; SerialNumbers signed')
    full_check('signs save02+avarus', b, n2, l2)
    seed(3)
    n5, l5 = nv.add_phone_cars(saves['save05.dat'], ['akane', 'dubsta', 'baller2'])
    full_check('pool save05+3', saves['save05.dat'], n5, l5)
    t5, _, r5 = table(n5)
    p5, g5 = new_parent(saves['save05.dat'])
    rows5, pars5 = main_rows(n5)
    check(p5 != t5['$0xc5730137'][0] and all(p == p5 for p in t5['$0xc5730137'][5:]) and rows5[pars5[p5]][1] == PERSONAL,
          'pool street car: new rows under personal storage, never under the pool (2026-12-03: pool cars are not in Scooter Bros)')
    blob5 = bytes(r5[-2]['$0x08ccb621']['$data'])
    raw_dubsta = next(m for m in json.load(open(os.path.join(HERE, 'neon', 'vehicles.json'), encoding='utf-8'))['models'] if m['id'] == 'dubsta')
    check(0xbcd8a25f in raw_dubsta['build']['parts'] and 0xbcd8a25f not in off['dubsta']['build']['parts']
          and all(struct.pack('<I', t) not in blob5[42:-44] for t in nv.TRACKER_PARTS)
          and len(raw_dubsta['build']['parts']) - 1 == len(off['dubsta']['build']['parts'])
          and struct.unpack_from('<I', blob5, 38)[0] == len([p for p in off['dubsta']['build']['parts'] if p not in PLATE_WORDS])
          and set(off['dubsta']['build']['parts']) & PLATE_WORDS
          and not any(struct.pack('<I', w) in blob5[42:42 + 4 * struct.unpack_from('<I', blob5, 38)[0]] for w in set(off['dubsta']['build']['parts']) & PLATE_WORDS),
          'parts: the tracker 0xbcd8a25f left out (Neon Tide OMITTED_PART; 2026-12-05 every tracker word) and (0.8.3) its plate_text word, the stock parts otherwise as the build')
    seed(4)
    n8, l8 = nv.add_phone_cars(saves['save08.dat'], ['akane'])
    full_check('footer save08+akane', saves['save08.dat'], n8, l8)
    check(bytes(table(n8)[2][-1]['$0x08ccb621']['$data'])[-8:-4] == struct.pack('<I', 2),
          'footer: 2 when the save has no parked record (Neon Tide with_edits)')
    seed(5)
    nb, lb = nv.add_phone_cars(b, ['blista2'])
    full_check('preset save02+blista2', b, nb, lb)
    check(table(nb)[0]['$0xcba9e511'][20] == s32(off['blista2']['build']['preset']), 'preset: OriginalPresets = the build\'s preset')
    v = [r for r in nv.vehicles(new)['rows'] if r['added']]
    check(len(v) == 1 and v[0]['id'] == 'buffalo' and v[0]['record'] == 'new' and v[0]['where'] == 'personal'
          and v[0]['plate'] == a['plate'] and nv.added_keys(new) == [a['key']], 'vehicles(): the added Buffalo, new record, personal')
    # Neon Tide parse_pool: a street car whose radio is 0 gives 0xe3d4f136. No save here has that, so radio 0 is put on
    # save02's street car (row 0) in memory first.
    ents, secs, gaps, head, tail = money._load(b)
    i = money._sec(ents, money.SEC_INV)
    s = secs[i]
    k = s.index(b'"$0x6a775761":', s.index(b'"%s":{' % TABLE.encode()))
    a0 = s.index(b'[', k) + 1
    first = s[a0:s.index(b',', a0)]
    secs[i] = s[:a0] + b'0' + s[a0 + len(first):]
    b0 = money._rebuild(head, ents, secs, gaps, tail)
    seed(6)
    nr, lr = nv.add_phone_cars(b0, ['akane'])
    full_check('radio 0 save02+akane', b0, nr, lr)
    check(first == b'-1478142047' and table(nr)[0]['$0x6a775761'][20] == s32(0xe3d4f136),
          'radio: 0 on the street car gives 0xe3d4f136 (-472583882) on the new row')


def case_limits(saves):
    print('-- limits', flush=True)
    off = nv.catalog_data()['offer']
    b = saves['save02.dat']
    free = [i for i in sorted(off) if off[i]['build']['sure'] and not off[i]['build']['air'] and i not in nv.owned_ids(b)]
    seed(10)
    new, log = nv.add_phone_cars(b, free[:20])
    full_check('fill save02 to 40 rows', b, new, log)
    ps = nv.phone_state(new)
    check(ps['rows'] == 40 and ps['room'] == 0 and ps['why'] == 'full', 'limit: save02 + 20 = 40 rows, full')
    check(raises('phone_full', nv.add_phone_cars, new, [free[20]]), 'limit: the 41st row refused (rule rows)')
    check(raises('phone_full', nv.add_phone_cars, b, free[:21]), 'limit: a basket of 21 into room 20 refused whole')
    seed(11)
    n2, l2 = nv.add_phone_cars(new, [free[20]], rule='cars')
    check(nv.phone_state(n2, 'cars')['cars'] == 40 and l2['rows'] == [40, 41],
          'limit: add_phone_cars rule cars (tools only) takes the 40th car as row 41; 0.8.5: the game drops it (PS5_ROWS_PROOF)')
    e40, s40 = money._load(new)[:2]
    inv40, veh40 = s40[money._sec(e40, money.SEC_INV)], s40[money._sec(e40, money.SEC_VEH)]
    check(raises('phone_full', nv.patch_phone, inv40, veh40, [free[20]], None, OWNER_CARS)
          and raises('phone_full', nv.patch_phone, inv40, veh40, [free[20]], None, OWNER)
          and nv.phone_items(e40, s40, OWNER_CARS)[0]['why'] == 'full',
          'limit 0.8.5: the app\'s writer (patch_phone) refuses a 41st row, also under a policy saying rule cars')
    check(raises('phone_full', nv.add_phone_cars, n2, [free[21]], rule='cars'), 'limit: the 41st car refused (rule cars)')
    b3 = saves['save03.dat']
    f3 = [i for i in sorted(off) if off[i]['build']['sure'] and not off[i]['build']['air'] and i not in nv.owned_ids(b3)]
    seed(12)
    n3, l3 = nv.add_phone_cars(b3, f3[:21], rule='cars')
    full_check('fill save03 to 40 cars', b3, n3, l3, 'cars')
    check(l3['cars'] == [19, 40] and raises('phone_full', nv.add_phone_cars, n3, [f3[21]], rule='cars'),
          'limit: memory.dat takes exactly 21 more cars, then full')
    check(raises('phone_full', nv.add_phone_cars, saves['save04.dat'], ['akane']), 'limit: SARC0004 (41 rows) full under rule rows')
    check(raises('items_limit', nv.add_phone_cars, b, ['akane'], items_max=5787)
          and nv.add_phone_cars(b, ['akane'], items_max=5788)[1]['items'] == [5786, 5788]
          and raises('items_limit', nv.add_phone_cars, b, ['akane', 'aleutian'], items_max=5789)
          and nv.add_phone_cars(b, ['akane', 'aleutian'], items_max=5790)[1]['items'] == [5786, 5790]
          and nv.phone_state(b, items_max=5786)['why'] == 'items',
          'limit: the Items ceiling (items_max) counts the car and its trunk row (1.2.7: 2 Items for an Akane)')


def case_again(saves):
    print('-- adding again', flush=True)
    b = saves['save02.dat']
    seed(20)
    new, log = nv.add_phone_cars(b, ['buffalo'])
    check(raises('phone_duplicate', nv.add_phone_cars, new, ['buffalo']), 'again: the Buffalo a second time refused')
    same, l2 = nv.add_phone_cars(new, ['buffalo'], skip_owned=True)
    check(same == new and l2['skipped'] == ['buffalo'] and l2['added'] == [], 'again: skip_owned writes nothing, the save stays')
    check(raises('phone_duplicate', nv.add_phone_cars, b, ['akane', 'akane']), 'again: one model twice in a basket refused')
    check(raises('phone_duplicate', nv.add_phone_cars, b, ['thrax_so_9f91b4b6']) and raises('phone_duplicate', nv.add_phone_cars, b, ['thrax'], allow_trials=False)
          and raises('phone_duplicate', nv.add_phone_cars, b, ['gauntlet5'])
          # 0.8.9: the same VERSION twice is refused; save01 itself holds 3 Emerus (2 of one version, 1 other),
          # so another one may come; save02's Thrax is a one-off (thrax_so_9f91b4b6)
          and raises('phone_duplicate', nv.add_phone_cars, saves['save01.dat'], ['emerus_u_royal_ruby_emerus'])
          and raises('phone_duplicate', nv.add_phone_cars, saves['save01.dat'], ['emerus'], allow_trials=False),
          'again: owned cars refused (a car with a record, a pending row, the Royal Ruby Emerus; a second Emerus with trials off)')
    b3 = saves['save03.dat']
    check(all(raises('phone_duplicate', nv.add_phone_cars, b3, [i], rule='cars') for i in ('lazer', 'jet2', 'schutzen'))
          and raises('not_in_catalog', nv.add_phone_cars, b3, ['riot'], rule='cars'),
          'again: models the old garage catalog put on the list as rows without a vehicle refused (the Police Riot, a police build, is not offered at all since 0.6.5)')
    t1 = table(new)[0]
    check(len(t1['$0xb4bfeab1']) == 21, 'again: still one Buffalo row')
    # one owned test for both ways: Garage copies picks (unlocks.json 'cars' names) against the same rule
    ents, secs, *_ = money._load(b)
    inv, veh = secs[money._sec(ents, money.SEC_INV)], secs[money._sec(ents, money.SEC_VEH)]
    check(raises('phone_duplicate', nv.check_garage_picks, inv, veh, ['thrax'])
          and raises('phone_duplicate', nv.check_garage_picks, inv, veh, ['comet7'], ['comet7'])
          and nv.check_garage_picks(inv, veh, ['comet7', 'car_97f01789']) is None, 'two ways: a Garage copies pick the save owns, or '
          'the phone basket also picks, is refused; others pass')
    seed(21)
    nl, _ = nv.add_phone_cars(b, ['lazer'])
    ents, secs, *_ = money._load(nl)
    check(raises('phone_duplicate', nv.check_garage_picks, secs[money._sec(ents, money.SEC_INV)], secs[money._sec(ents, money.SEC_VEH)],
                 ['car_97f01789']), 'two ways: a phone LAZER (borrowed item) blocks the Garage copies LAZER (car_97f01789)')


def case_undo(saves):
    print('-- undo', flush=True)
    b = saves['save02.dat']
    seed(30)
    new, log = nv.add_phone_cars(b, ['akane', 'aleutian', 'buffalo'])
    keys = [a['key'] for a in log['vehicles']]
    back, _ = nv.remove_phone_cars(new, keys)
    check(back == b, 'undo: three cars taken back, the original bytes')
    mid, l2 = nv.remove_phone_cars(new, [keys[1]])
    t, reg, recs = table(mid)
    check(len(t['$0xb4bfeab1']) == 22 and sorted(x >> 4 for x in reg if x & 15 == 2) == list(range(22))
          and [r['$0x1b60404d'] for r in recs[-2:]] == [keys[0], keys[2]] and nv.added_keys(mid) == [keys[0], keys[2]]
          and only_changed(new, mid, {money.SEC_INV, money.SEC_VEH}) and game_end(mid) and sections_read(mid),
          'undo: the middle one of three, registry renumbered, the other two kept')
    check(nv.remove_phone_cars(mid, [keys[0], keys[2]])[0] == b, 'undo: then the other two, the original bytes')
    t0, _, r0 = table(b)
    game_key = t0['$0xd65b1f97'][0] & 0xffffffff
    check(raises('vehicle_changed', nv.remove_phone_cars, new, [game_key]), 'undo: a game vehicle is never removed')
    check(raises('vehicle_not_found', nv.remove_phone_cars, new, [12345]) and raises('vehicle_not_found', nv.remove_phone_cars, new, []),
          'undo: an unknown key refused')
    ents, secs, gaps, head, tail = money._load(new)
    i = money._sec(ents, money.SEC_INV)
    s = secs[i]
    k = s.index(b'"$0x28ce0fff":', s.index(b'"%s":{' % TABLE.encode()))
    q = s.index(b']', k)
    assert s[q - 3:q] == b',32'
    secs[i] = s[:q - 2] + b'2080' + s[q:]        # 0.8.3: we write the game's 32; the game adds 0x800 once the car is out
    saved = money._rebuild(head, ents, secs, gaps, tail)
    check(raises('vehicle_changed', nv.remove_phone_cars, saved, [keys[2]]) and nv.added_keys(saved) == keys[:2],
          'undo: a vehicle the game has saved since is refused')


def case_refusals(saves):
    print('-- refusals', flush=True)
    b = saves['save02.dat']
    check(all(raises('not_in_catalog', nv.add_phone_cars, b, [i]) for i in ('nosuchcar', 'airgator', 'dump', '', None, 7)),     # allcars: the Airbus is offered now; the Dump has no build
          'refuse: unknown id, a boat, a model with no build, junk')
    check(raises('no_street_vehicle', nv.add_phone_cars, saves['save06.dat'], ['akane']), 'refuse: no vehicle out of a garage')
    ents, secs, gaps, head, tail = money._load(b)
    i = money._sec(ents, money.SEC_INV)
    s = secs[i]
    t0 = s.index(b'"%s":{' % TABLE.encode())

    def mutate(new_inv):
        e2, s2 = [list(x) for x in ents], list(secs)
        s2[i] = new_inv
        return money._rebuild(head, e2, s2, gaps, tail)

    a1 = s.index(b'"$0x3ac987de":', t0)            # ModShops, then ParkingSpots right after it: swap the two members
    e1 = s.index(b']}', a1) + 2
    a2 = e1 + 1
    e2 = s.index(b']}', a2) + 2
    swapped = s[:a1] + s[a2:e2] + b',' + s[a1:e1] + s[e2:]
    check(s[e1:a2] == b',' and s[a2:a2 + 14] == b'"$0xc63eb2eb":' and json.loads(swapped) is not None
          and nv.phone_state(mutate(swapped))['why'] == 'layout'
          and raises('layout_changed', nv.add_phone_cars, mutate(swapped), ['akane']), 'refuse: two columns swapped (layout_changed)')
    extra = s[:t0 + len(TABLE) + 4] + b'"$0x12345678":{"$content":"int_array","$data":[%s]},' % b','.join([b'0'] * 20) + s[t0 + len(TABLE) + 4:]
    check(raises('layout_changed', nv.add_phone_cars, mutate(extra), ['akane']), 'refuse: a 20th column (layout_changed)')
    r0 = s.index(b'"%s":' % REG.encode(), t0)
    rq = s.index(b']', r0)
    toks = s[s.rindex(b'[', r0, rq) + 1:rq].split(b',')
    drop = next(j for j, x in enumerate(toks) if int(x) & 15 == 2)
    noreg = s[:s.rindex(b'[', r0, rq) + 1] + b','.join(t for j, t in enumerate(toks) if j != drop) + s[rq:]
    check(raises('layout_changed', nv.add_phone_cars, mutate(noreg), ['akane']), 'refuse: a vehicle row not registered (layout_changed)')
    check(raises('trial_not_allowed', nv.add_phone_cars, b, ['coquette'], allow_trials=False)
          and raises('trial_not_allowed', nv.add_phone_cars, b, ['lazer'], allow_trials=False)
          and nv.add_phone_cars(b, ['akane'], allow_trials=False)[1]['added'] == ['akane'], 'refuse: trials when they are not allowed')
    saved_cat, saved_base = dict(nv._CAT), nv._base
    try:
        nv._CAT.clear()
        nv._base = lambda: os.path.join(HERE, 'no-such-folder')
        check(not nv.catalog_data()['ok'] and raises('catalog_missing', nv.add_phone_cars, b, ['akane'])
              and nv.phone_state(b)['why'] == 'catalog' and nv.catalog()['items'] == [], 'refuse: catalog missing (fails closed)')
        check(nv.phone_items(*money._load(b)[:2], OWNER) == [] and raises('catalog_missing', nv.patch_phone,
              secs[i], secs[money._sec(ents, money.SEC_VEH)], ['akane'], None, OWNER), 'refuse: catalog missing on the editor path too')
    finally:
        nv._base = saved_base
        nv._CAT.clear()
        nv._CAT.update(saved_cat)
    check(raises('layout_changed', money._load, b[:-30]), 'refuse: a save cut short (money._load)')


def case_aircraft(saves):
    print('-- aircraft (trial path)', flush=True)
    cat = nv.catalog_data()
    b = saves['save02.dat']
    items = set(x & 0xffffffff for x in table(b)[0]['$0xbe8e255c'])
    spares = [(h, it) for h, it in sorted((m['hash'], m['build']['item']) for m in cat['offer'].values()
                                         if m['build']['sure'] and not m['build']['air']) if it not in items]
    seed(40)
    new, log = nv.add_phone_cars(b, ['lazer'])
    full_check('air save02+lazer', b, new, log)
    t, _, recs = table(new)
    check(log['vehicles'][0]['item'] == spares[0][1] and t['$0xbe8e255c'][20] == spares[0][1]
          and t['$0xb3d46c50'][20] == 85553288 and t['$0xa5a2cfed'][20] == s32(nv.NICK_WORDS[0])
          and struct.unpack_from('<I', bytes(recs[-1]['$0x08ccb621']['$data']), 20)[0] == cat['offer']['lazer']['hash']
          and log['vehicles'][0]['phoneName'] == 'Flying Machine',
          'air: borrows the first spare sure build (model-hash order), Flying Machine, the record is the LAZER')
    spare_id = cat['by_hash'][spares[0][0]]['id']
    check(spare_id in nv.owned_ids(new) and raises('phone_duplicate', nv.add_phone_cars, new, [spare_id]),
          'air: the borrowed car then reads as owned')
    seed(41)
    n2, l2 = nv.add_phone_cars(new, ['maverick'])
    check(l2['vehicles'][0]['phoneName'] == 'Flying Beast' and l2['vehicles'][0]['item'] == spares[1][1],
          'air: the next aircraft gets the next word and the next spare')
    seed(42)
    n3, l3 = nv.add_phone_cars(b, ['lazer', spare_id, 'maverick'])
    full_check('air basket save02', b, n3, l3)
    v = l3['vehicles']
    check(v[0]['item'] == spares[1][1] and v[2]['item'] == spares[2][1] and v[1]['item'] == spares[0][1]
          and [x['phoneName'] for x in v] == ['Flying Machine', None, 'Flying Beast'],
          'air: a car in the basket is never borrowed; words in turn within one basket')
    rows = [r for r in nv.vehicles(n3)['rows'] if r['added']]
    check([r['id'] for r in rows] == ['lazer', spare_id, 'maverick'] and rows[0]['phoneName'] == 'Flying Machine'
          and rows[0]['trial'] == 'aircraft' and rows[1]['trial'] is None, 'air: vehicles() names the aircraft by its record')


# ---------------- the review's findings ----------------
def case_policy(saves):
    print('-- 1 policy: the phone list only where the build turns it on', flush=True)
    P = nv.phone_policy
    check(P() == P(None) == P('on') == nv.POLICY_OFF == {'phone': False, 'phone_rule': 'rows', 'phone_trials': False, 'items_max': 5832}
          and P({'phone': 'yes', 'phone_trials': 1})['phone'] is False and P({'phone_trials': 1})['phone_trials'] is False
          and P({'phone': True, 'phone_rule': 'every', 'items_max': '9'}) == dict(nv.POLICY_OFF, phone=True)
          and P({'phone': True, 'items_max': True})['items_max'] == 5832 and P({'items_max': None})['items_max'] is None,
          'policy: fail closed (off, rows, no trials, Items 5,832) unless a valid value turns each on')
    check(nv.build_policy(True) == nv.OWNER_POLICY == OWNER and nv.build_policy(True) is not nv.OWNER_POLICY,
          'policy: the owner build gets the list, rule rows (0.8.5, PS5_ROWS_PROOF), trials, no Items refusal')
    check(P(OWNER_CARS) == P(OWNER) == dict(OWNER) and P({'phone': True, 'phone_rule': 'cars'}) == dict(nv.POLICY_OFF, phone=True)
          and nv.PS5_ROWS_PROOF == '2026-12-09',
          'policy 0.8.5: a policy saying rule cars is read as rows (the owner\'s PS5, 2026-12-09: rows past the 40th are dropped)')
    with switches(None):
        check(nv.build_policy(False) is None and nv.build_policy(None) is None and nv.build_policy(1) is None
              and nv.build_policy('owner') is None, 'policy: a user build is off without tested.json (only True is the owner)')
    with switches('switches-off'):
        check(nv.build_policy(False) is None, 'policy: off while tested.json release.phonecars is false')
    with switches('switches-noveh'):
        check(nv.build_policy(False) is None, 'policy: off while tested.json lists no tested vehicle (base test not recorded)')
    with switches('switches-bad'):
        check(nv.build_policy(False) is None and nv.tested() == set(), 'policy: off when tested.json does not read')
    with switches('switches-base'):
        check(nv.build_policy(False) == {'phone': True, 'phone_rule': 'rows', 'phone_trials': False, 'items_max': 5832},
              'policy: base test recorded -> users on, rule rows, no trials, Items refused above 5,832')
    with switches('switches-pool'):
        check(nv.build_policy(False) == {'phone': True, 'phone_rule': 'rows', 'phone_trials': True, 'items_max': 5832},
              'policy: tested.json trials_for_users true carries over; 0.8.5: its phone_rule cars does not (rows); the Items ceiling stays')
    b = saves['save02.dat']
    ents, secs = money._load(b)[:2]
    inv, veh = secs[money._sec(ents, money.SEC_INV)], secs[money._sec(ents, money.SEC_VEH)]
    check(nv.phone_items(ents, secs) == [] and nv.phone_items(ents, secs, {}) == [] and nv.phone_items(ents, secs, {'phone': 1}) == []
          and nv.phone_items(ents, secs, {'phone_rule': 'cars', 'phone_trials': True}) == [] and len(nv.phone_items(ents, secs, USER)) == 1,
          'phone_items: no scan row unless the policy says phone: true')
    check(raises('phone_not_enabled', nv.patch_phone, inv, veh, ['buffalo']) and raises('phone_not_enabled', nv.patch_phone, inv, veh,
          ['buffalo'], None, {'phone_rule': 'cars', 'phone_trials': True}), 'patch_phone: refused without a policy that turns it on')
    check(raises('trial_not_allowed', nv.patch_phone, inv, veh, ['coquette'], None, USER)
          and raises('trial_not_allowed', nv.patch_phone, inv, veh, ['lazer'], None, USER)
          and raises('trial_not_allowed', nv.patch_phone, inv, veh, ['buffalo6_police'], None, USER), 'patch_phone: trials refused unless the policy allows them')
    seed(50)
    a = nv.patch_phone(inv, veh, ['buffalo'], None, USER)
    seed(50)
    d = nv._add_phone_cars(inv, veh, ['buffalo'], None, 'rows', False, False, 5832)
    check(a == d and a[2]['rule'] == 'rows', 'patch_phone: = _add_phone_cars with the policy\'s rule, trials and Items ceiling')
    seed(51)
    check(nv.patch_phone(inv, veh, ['lazer'], None, OWNER)[2]['added'] == ['lazer'], 'patch_phone: the owner policy takes trials')
    # the money.py patch in notes\vehicles.md, applied in memory to W's money.py and run
    mp = patched_money()
    if not check(mp is not None, 'money.py patch (notes section 8) applies to W\'s engine\\money.py by its context, or W\'s '
                 'money.py carries it (0.4.0 merge: every added line in order, every removed line gone)'):
        return
    check(not any(i['kind'] == 'phonecars' for i in mp.scan(b)['items']) and not any(i['kind'] == 'phonecars' for i in mp.scan(b, None)['items'])
          and [i['value'] for i in mp.scan(b, OWNER)['items'] if i['kind'] == 'phonecars'] == [20],
          'patched scan: no phonecars row without a policy; one (value 20) with the owner policy')
    with switches(None):
        user = nv.build_policy(False)
    ch = {'src': 'phone', 'inv': 0, 'idx': 0, 'value': 20, 'newValue': 21, 'pick': ['buffalo']}
    check(raises('phone_not_enabled', mp.patch, b, [ch]) and raises('phone_not_enabled', mp.patch, b, [ch], user)
          and raises('phone_not_enabled', mp.patch, b, [dict(ch, src='inv', kind='phonecars')], None),
          'patched patch: a phone change is refused phone_not_enabled without the policy (user build today)')
    seed(52)
    out, plog = mp.patch(b, [ch], OWNER)
    seed(52)
    want, wlog = nv.add_phone_cars(b, ['buffalo'], rule='cars', allow_trials=True, items_max=None)
    check(out == want and [x['what'] for x in plog] == ['phonecars'] and plog[0]['vehicles'][0]['key'] == wlog['vehicles'][0]['key'],
          'patched patch: the owner policy writes exactly what add_phone_cars writes, byte for byte')
    check(raises('stale_item', mp.patch, b, [dict(ch, newValue=22)], OWNER) and raises('stale_item', mp.patch, b, [dict(ch, pick=[])], OWNER)
          and raises('stale_item', mp.patch, b, [dict(ch, value=19)], OWNER) and raises('stale_item', mp.patch, b, [dict(ch, pick=[7], newValue=21)], OWNER),
          'patched patch: stale_item on a wrong newValue, an empty pick, a wrong value, a pick that is not ids')
    with switches('switches-base'):
        base = nv.build_policy(False)
        check(raises('trial_not_allowed', mp.patch, b, [dict(ch, pick=['coquette'])], base)
              and raises('items_limit', mp.patch, saves['save01.dat'], [dict(ch, value=21, newValue=22, pick=['akane'])], base),
              'patched patch: a user policy refuses trials and Items above 5,832 (save01 is at 5,832)')
    seed(53)
    o1, l1 = mp.patch(saves['save01.dat'], [dict(ch, value=21, newValue=22, pick=['akane'])], OWNER)
    check(l1[0]['itemsOver'] and l1[0]['items'] == [5832, 5834], 'patched patch: the owner policy goes above 5,832 with itemsOver set')
    items = mp.scan(b, OWNER)['items']
    car = next((i for i in items if i['kind'] == 'car' and i.get('model') == 'comet7' and not i['value']), None)
    ward = next((i for i in items if i['kind'] == 'wardrobe' and i['inv'] == 0), None)
    if check(car is not None and ward is not None, 'patched scan: the Garage copies comet7 and Lucia\'s wardrobe rows are there'):
        gc = {'src': car.get('src', 'inv'), 'inv': car['inv'], 'idx': car['idx'], 'value': 0, 'newValue': 1}
        seed(54)
        o2, l2 = mp.patch(b, [gc, dict(ch, pick=['akane'])], OWNER)
        t2 = table(o2)[0]
        rec = 1 if {c['model']: c for c in money.unlocks()['cars']}['comet7'].get('record') else 0   # a stock copy adds no record
        check([x['what'] for x in l2] == ['cars', 'phonecars'] and len(t2['$0xb4bfeab1']) == 22 and nv.phone_state(o2)['cars'] == 20 + rec
              and 'akane' in nv.owned_ids(o2) and 'comet7' in nv.owned_ids(o2),
              'patched patch: a Garage copy and a phone car in one pass (both on the list, verified)')
        o3, l3 = mp.patch(b, [gc, dict(ch, pick=['comet7'])], OWNER)      # 0.6.2: the Garage copy left out and named
        check([x['what'] for x in l3] == ['cars_skipped', 'phonecars'] and l3[0]['skipped'][0]['list'] == 'garage'
              and 'comet7' in nv.owned_ids(o3) and nv.phone_state(o3)['cars'] == nv.phone_state(b)['cars'] + 1,
              'patched patch: the same model by both ways in one pass: once on the list, the Garage copy named')
        wc = {'src': ward.get('src', 'inv'), 'inv': 0, 'idx': ward['idx'], 'value': ward['value'], 'newValue': ward['value'] + 50}
        with switches('switches-base'):
            base = nv.build_policy(False)
            check(raises('items_limit', mp.patch, b, [wc, ch], base) and mp.patch(b, [wc], base)[1][0]['what'] == 'wardrobe',
                  'patched patch: 50 wardrobe items + a phone car in one pass pass 5,832 -> items_limit (the wardrobe alone '
                  'stays allowed: old kinds are never refused)')
    # the app.py patch: applies to W's app.py, compiles, and passes the build's policy at every scan and patch
    src = open(os.path.join(HERE, 'app.py'), encoding='utf-8', newline='').read()
    new = apply_diff(src, notes_patch('engine/app.py'))
    if new is not None or 'def money_policy(' not in src:      # before the 0.4.0 merge: the notes' recipe as written
        ok = new is not None
        if ok:
            try:
                compile(new, 'app.py', 'exec')
            except SyntaxError:
                ok = False
        check(ok and new.count('money.scan(data, phone_policy())') == 1 and new.count('money.scan(f.read_bytes(), phone_policy())') == 1
              and new.count('money.patch(src.read_bytes(), changes, phone_policy())') == 1
              and 'return neon_vehicles.build_policy(OWNER_BUILD)' in new
              and new.index('def phone_policy():') > new.index("OWNER_BUILD = getattr(build_kind, 'OWNER_BUILD', False) is True"),
              'app.py patch (notes section 8) applies to W\'s engine\\app.py, compiles, and passes phone_policy() to read_slot, '
              '_use_base and _patch_one')
    else:                                                        # after it: the plan's policy_now() / money_policy()
        check(app_merged(src), 'app.py after the 0.4.0 merge: compiles, and read_slot and _use_base read through scan_save, '
              '_patch_one writes through patch_save (itself or through the functions it hands the policy to), each with '
              'money_policy() (the plan\'s one policy in place of the notes\' phone_policy), and both hand it to money.scan / '
              'money.patch')
        check(app_save_calls(b, ch), 'app.scan_save / patch_save: the phonecars row and the phone car with a policy that turns '
              'the phone list on (as money.scan / money.patch with it); 0.3.3\'s calls otherwise')
        check(app_policy_matches(), 'app.money_policy() gives the phone switches of neon_vehicles.build_policy: users, and the '
              'owner build outside Test mode, exactly tested.json\'s (5 fixtures and none); the owner\'s own PS5 user in Test '
              'mode OWNER_POLICY (owner\'s choice 1: the owner build gets untested things in Test mode only)')
    for rel in ('engine/money.py', 'engine/app.py', 'ui/app.js'):          # information only: the real tree moves on
        try:
            e_src = open(os.path.join(E, *rel.split('/')), encoding='utf-8', newline='').read()
            print('   info: the %s patch %s to the real tree\'s current file' % (rel, 'applies' if apply_diff(e_src, notes_patch(rel)) else 'does NOT apply'))
        except OSError:
            pass


def case_pool(saves):
    print('-- 2 pool street car: the new cars go into personal storage, a trial placement until tested', flush=True)
    b5, b2 = saves['save05.dat'], saves['save02.dat']
    with switches(None):
        ps, pt = nv.phone_state(b5, allow_trials=False), nv.phone_state(b5)
        check(ps['why'] == 'pool_untested' and ps['room'] == 0 and ps['placement'] == 'personal_empty' and ps['placementTrial']
              and pt['why'] is None and pt['room'] == 35 and pt['placementTrial'],
              'pool: save05 (street car in the pool, personal storage empty) is a trial placement personal_empty: pool_untested '
              'without trials, room 35 with them')
        check(raises('pool_untested', nv.add_phone_cars, b5, ['akane'], allow_trials=False), 'pool: refused pool_untested without trials')
        seed(60)
        n, l = nv.add_phone_cars(b5, ['akane'])
        check(l['placement'] == 'personal_empty' and l['placementTrial'] and l['vehicles'][0]['flags'] == ['personal_empty']
              and nv.vehicles(n)['rows'][-1]['where'] == 'personal',
              'pool: allowed as a trial with trials (log placement personal_empty, flag personal_empty, the car in personal storage)')
        ents, secs = money._load(b5)[:2]
        row = nv.phone_items(ents, secs, USER)[0]
        check(row['why'] == 'pool_untested' and row['max'] == row['value'] == 5 and row['roomRows'] == row['roomCars'] == 0
              and nv.phone_items(ents, secs, OWNER)[0]['placementTrial'] and nv.phone_items(ents, secs, OWNER)[0]['room'] == 35
              and nv.phone_items(ents, secs, OWNER_CARS)[0]['room'] == 35,
              'pool: the scan row of a user build offers no room; the owner build (0.8.5: by rows, 5 rows) sees room 35 and the trial')
        inv, veh = secs[money._sec(ents, money.SEC_INV)], secs[money._sec(ents, money.SEC_VEH)]
        check(raises('pool_untested', nv.patch_phone, inv, veh, ['akane'], None, USER)
              and nv.patch_phone(inv, veh, ['akane'], None, OWNER)[2]['placementTrial'], 'pool: users refused, the owner tests it')
        p2 = nv.phone_state(b2, allow_trials=False)
        check(p2['why'] is None and p2['placement'] == 'personal' and not p2['placementTrial']
              and nv.add_phone_cars(b2, ['akane'], allow_trials=False)[1]['placementTrial'] is False,
              'pool: a personal placement (save02) is no trial')
        check(all(raises('pool_untested', nv.add_phone_cars, saves[f], ['akane'], allow_trials=False) for f in ('save04.dat', 'save07.dat')
                  if nv.phone_state(saves[f], 'cars')['why'] is None) and nv.phone_state(saves['save07.dat'])['placement'] == 'personal_empty',
              'pool: the other pool copies (save07; save04 when room) refused the same way')
    with switches('switches-pool'):
        check(nv.placements() == {'pool'} and nv.phone_state(b5, allow_trials=False)['why'] == 'pool_untested'
              and raises('pool_untested', nv.add_phone_cars, b5, ['akane'], allow_trials=False),
              'pool: tested.json placements pool does not lift personal_empty (another placement)')
    with switches('switches-personal'):
        check(nv.placements() == {'personal_empty'} and nv.phone_state(b5, allow_trials=False)['why'] is None
              and not nv.add_phone_cars(b5, ['akane'], allow_trials=False)[1]['placementTrial'],
              'pool: tested.json placements personal_empty lifts the trial (no refusal, no flag)')
    with switches('switches-off'):
        check(nv.placements() == {'pool'}, 'pool: placements also read as a list')


def case_impound(saves):
    print('-- 3 impound: never the street car', flush=True)
    b5, b2 = saves['save05.dat'], saves['save02.dat']
    v = nv.vehicles(b5)
    rows, parents = main_rows(b5)
    t5 = table(b5)[0]
    c4 = rows[parents[t5['$0xc5730137'][4]]]
    check(c4[2] == S('slotid_garage') and rows[parents[c4[0]]][1] in IMPOUND and v['rows'][4]['where'] == 'impound'
          and v['summary']['impound'] == 1 and v['summary']['other'] == 0,
          'impound: save05 row 4 (a slotid_garage row under garage_container_impound) reads impound, not other')
    # row 0 (the pool car) impounded the way row 4 is: the first row with a record and Properties 0 is now in the impound
    m5 = set_cells(b5, {('$0xc5730137', 0): t5['$0xc5730137'][4]})
    tm = table(m5)[0]
    keys = {r['$0x1b60404d'] for r in table(m5)[2]}
    first = next(r for r, k in enumerate(tm['$0xd65b1f97']) if k and k & 0xffffffff in keys and tm['$0xb4ca9f4d'][r] == 0)
    check(first == 0 and nv.phone_state(m5)['why'] == 'no_street' and raises('no_street_vehicle', nv.add_phone_cars, m5, ['akane'])
          and street(m5) is None and nv.vehicles(m5)['rows'][0]['where'] == 'impound',
          'impound: save05 with its pool car impounded: no_street (the exclusive and impounded cars are never used)')
    # save02: rows 0 and 1 (personal) impounded under an impound garage of the save: the next street car is row 2 (pool)
    g = next(g for g, (p, item, slot) in sorted(main_rows(b2)[0].items()) if item == 0x46e1135f and slot == S('slotid_garage')
             and rows_up(b2, g) in IMPOUND)
    m2, idx = add_parent(b2, g)
    m2 = set_cells(m2, {('$0xc5730137', 0): idx, ('$0xc5730137', 1): idx})
    ps = nv.phone_state(m2)
    seed(61)
    n, l = nv.add_phone_cars(m2, ['akane'])
    t = table(n)[0]
    ph2 = personal_home(m2)
    check(ps['why'] is None and ps['placement'] == 'personal_empty' and street(m2)[0] == 2 and table(b2)[0]['$0xc5730137'][2] == 179
          and ph2 is not None and ph2[0] is not None and t['$0xc5730137'][20] == ph2[0] not in (idx, 179)
          and [r['where'] for r in nv.vehicles(n)['rows']][:3] == ['impound', 'impound', 'pool']
          and nv.vehicles(n)['rows'][20]['where'] == 'personal',
          'impound: save02 with rows 0 and 1 impounded (street car now row 2, in the pool): the new row goes into personal '
          'storage (its own ParentGuids entry), never into the impound or the pool')
    full_check('impound save02 (rows 0-1 impounded) + akane', m2, n, l)
    # Neon Tide parse_pool's Properties 0 still holds: a personal car with Properties set (as the old Garage copies wrote
    # them) is skipped; the next personal car (row 1, another radio) is the street car
    t2 = table(b2)[0]
    garage_prop = next(p for p in t2['$0xb4ca9f4d'] if p)
    p2 = set_cells(b2, {('$0xb4ca9f4d', 0): garage_prop})
    ents, secs = money._load(p2)[:2]
    st = nv._state(secs[money._sec(ents, money.SEC_INV)], secs[money._sec(ents, money.SEC_VEH)])
    seed(62)
    n, l = nv.add_phone_cars(p2, ['akane'])
    check(st['street'] == 1 and t2['$0x6a775761'][1] != t2['$0x6a775761'][0]
          and table(n)[0]['$0x6a775761'][20] == t2['$0x6a775761'][1], 'impound: a personal car with Properties set is not the '
          'street car (Neon Tide parse_pool); the next one is (its radio on the new row)')
    full_check('street save02 (row 0 Properties set) + akane', p2, n, l)
    # the container must hang directly under vehicle_storage: save05's pool container moved under the impound container
    pool_guid = parents[t5['$0xc5730137'][0]]
    m6 = set_main_parent(b5, pool_guid, c4[0])
    rows6, parents6 = main_rows(m6)
    check(rows6[pool_guid][1] == POOL and rows6[parents6[rows6[pool_guid][0]]][1] in IMPOUND and nv.phone_state(m6)['why'] == 'no_street'
          and street(m6) is None and raises('no_street_vehicle', nv.add_phone_cars, m6, ['akane']),
          'impound: a pool container that does not hang directly under vehicle_storage gives no street car')


def rows_up(b, guid):
    rows, parents = main_rows(b)
    p = rows[guid][0]
    return rows[parents[p]][1] if 0 <= p < len(parents) and parents[p] in rows else None


def case_undo_guards(saves):
    print('-- 4 undo: one refusal per guard', flush=True)
    b = saves['save02.dat']
    seed(70)
    new, log = nv.add_phone_cars(b, ['akane'])
    key, r = log['vehicles'][0]['key'], 20
    check(nv.remove_phone_cars(new, [key])[0] == b and nv.added_keys(new) == [key], 'guards: the unchanged row is ours and goes back exactly')

    def refused(save, what):
        check(raises('vehicle_changed', nv.remove_phone_cars, save, [key]) and key not in nv.added_keys(save),
              'guards: refused, not ours: ' + what)
    refused(set_record(new, key, lambda x: set_plate(x, 'NT4K2Q9Z')), 'our row values and layout with a Neon Tide plate (NT...)')
    refused(set_record(new, key, drop_fuel), 'our record laid out 1,7 as the game keeps a tool\'s record')
    refused(set_record(new, key, lambda x: x[:24] + b'\x2a\x00' + x[26:]), 'record bytes 24-25 set')
    changed = {'out': False, 'slot': 0, 'qty': 2, 'modshop': 1, 'spot': 1, 'bits': 2080, 'owner': 1, 'prop': 1, 'repair': 1, 'b953': False}
    col = {name: k for k, name, _ in nv.VEH_COLS}
    for name in ['out'] + sorted(set(changed) - {'out'}):
        refused(set_cells(new, {(col[name], r): changed[name]}), 'fixed cell %s changed (%r)' % (name, changed[name]))
    check(set(changed) == set(nv.ROW_FIXED), 'guards: every fixed cell of ROW_FIXED is tried')
    refused(add_child(new, r), 'a main-list row hangs under our row')


def case_evidence(saves):
    print('-- 5 evidence: what the game kept, and the layout switch', flush=True)
    b9, b10, b3 = saves['save09.dat'], saves['save10.dat'], saves['save03.dat']
    t9, _, recs9 = table(b9)
    col = {name: k for k, name, _ in nv.VEH_COLS}
    fixed = lambda t, r: {name: t[col[name]][r] for name in nv.ROW_FIXED}
    want = dict(nv.ROW_FIXED, bits=nv.OLD_BITS)   # that tool wrote 48, as this module did up to 0.8.2 (ROW_FIXED 32 since 0.8.3)
    by_key = {r['$0x1b60404d']: bytes(r['$0x08ccb621']['$data']) for r in recs9}
    nv_rows = {}
    for r in range(len(t9['$0xb4bfeab1'])):
        blob = by_key.get(t9['$0xd65b1f97'][r] & 0xffffffff)
        plate = blob[blob.find(struct.pack('<III', 7, 8, 0), 26) + 12:][:8].rstrip(b'\0').decode() if blob else ''
        if plate.startswith('NV'):
            nv_rows[nv.catalog_data()['by_hash'][struct.unpack_from('<I', blob, 20)[0]]['id']] = (r, blob, plate)
    check(sorted(nv_rows) == ['buzzard', 'lazer', 'nimbus'] and fixed(t9, nv_rows['nimbus'][0]) == want
          and all(fixed(t9, nv_rows[i][0]) == dict(want, out=False) for i in ('buzzard', 'lazer')),
          'evidence: save09 (game-written) holds 3 tool rows: nimbus = ROW_FIXED exactly, buzzard and lazer differ only in out=false')
    check(all(layout_of(blob) == (1, 7) and blob[24:26] == b'\0\0' for _, blob, _ in nv_rows.values())
          and sorted(p for _, _, p in nv_rows.values()) == ['NVFO3SJJ', 'NVJFVA2X', 'NVOMMBGZ'],
          'evidence: their records are laid out 1,7 (no fuel section) with bytes 24-25 = 0 and the tool\'s plates')
    eo, so, *_ = parts(b9)
    en, sn, *_ = parts(b10)
    diff = [k for k in so if so[k] != sn.get(k)]
    t10, _, recs10 = table(b10)
    by10 = {r['$0x1b60404d']: bytes(r['$0x08ccb621']['$data']) for r in recs10}
    check(len(diff) >= 20 and 0xe528fe31 in diff and all(by10.get(t9['$0xd65b1f97'][r] & 0xffffffff) == blob for r, blob, _ in nv_rows.values())
          and all([t10[k][r] for k in nv.COL_KEYS] == [t9[k][r] for k in nv.COL_KEYS] for r, _, _ in nv_rows.values()),
          'evidence: save10, the same slot after more play (%d sections differ, PlayerPed among them): the 3 rows and records '
          'unchanged' % len(diff))
    v9 = nv.vehicles(b9)['rows']
    # 0.8.5: the app names as the game shows them (sgx/vehiclenames): Neon Tide's "Shark" is no VEH_NAME word, so "Flying"
    check([v9[nv_rows[i][0]]['phoneName'] for i in ('buzzard', 'lazer', 'nimbus')] == ['Flying Machine', 'Flying Beast', 'Flying']
          and not any(v9[nv_rows[i][0]]['added'] for i in nv_rows) and all(raises('vehicle_changed', nv.remove_phone_cars, b9,
          [t9['$0xd65b1f97'][nv_rows[i][0]] & 0xffffffff]) for i in nv_rows), 'evidence: another tool\'s rows are never ours to remove')
    t3, _, recs3 = table(b3)
    rh = [bytes(r['$0x08ccb621']['$data']) for r in recs3 if b'RHINO 01' in bytes(r['$0x08ccb621']['$data'])]
    check(len(rh) == 1 and layout_of(rh[0]) == tuple(range(1, 10)) and rh[0][24:26] == b'\0\0',
          'evidence: save03 (game-written) holds RHINO 01, a tool record with bytes 24-25 = 0, out in the world (1..9)')
    # the layout switch: REC_LAYOUT (1, 7) end to end, each record built here on its own
    m = nv.catalog_data()['offer']['akane']
    plate, foot = 'AXOTEST1', 1975288721
    check(nv.build_record(m['build']['spec'], m['hash'], [p for p in m['build']['parts'] if p != nv.OMITTED_PART], plate.encode(), foot,
                          layout=(1, 7)) == my_record(m['build'], m['hash'], plate, foot, (1, 7))
          and raises_value(nv.build_record, 1, 2, [], plate.encode(), 2, layout=(1, 2)),
          'layout: build_record (1, 7) = the record built here without the fuel section; other layouts refused')
    saved = nv.REC_LAYOUT
    try:
        nv.REC_LAYOUT = (1, 7)
        b = saves['save02.dat']
        seed(80)
        new, log = nv.add_phone_cars(b, ['akane', 'buffalo'])
        full_check('layout (1,7) save02+2', b, new, log, layout=(1, 7))
        v = [r for r in nv.vehicles(new)['rows'] if r['added']]
        check(len(v) == 2 and all(r['record'] == 'new' for r in v) and nv.vehicles(new)['rows'][2]['record'] == 'parked'
              and all(layout_of(bytes(r['$0x08ccb621']['$data'])) == (1, 7) for r in table(new)[2][-2:]),
              'layout: with REC_LAYOUT (1, 7) our records are 1,7, read as new (ours), a game record 1,7 still parked')
    finally:
        nv.REC_LAYOUT = saved
    check(nv.REC_LAYOUT == (1, 5, 7), 'layout: the shipped switch is Neon Tide\'s 1,5,7 until the PS5 test says otherwise')


def raises_value(fn, *a, **k):
    try:
        fn(*a, **k)
    except ValueError:
        return True
    return False


def case_flying(saves):
    print('-- 6 flying: names never repeat', flush=True)
    off = nv.catalog_data()['offer']
    b9 = saves['save09.dat']
    air = sorted(i for i, m in off.items() if '_u_' not in i and m['build']['air'] and i not in nv.owned_ids(b9))
    seed(90)
    new, log = nv.add_phone_cars(b9, air[:9])
    names = [r['phoneName'] for r in nv.vehicles(new)['rows'] if r['phoneName']]
    check([v['phoneName'] for v in log['vehicles']] == ['Flying ' + w for w in ('Monster', 'Wagon', 'Chopper', 'Cruiser', 'Rider',
                                                                               'Dream', 'Rocket', 'Racer', 'Raider')]
          and len(names) == len(set(names)) == 12 and all(nv.app_name(nv.NICK_FLYING, h) == 'Flying ' + w for h, w in zip(nv.NICK_WORDS, nv.NICK_NAMES)),
          'flying: save09 has Machine, Beast and Neon Tide\'s Shark (the game shows "Flying"); 9 more take the next unused '
          'words (0.8.5: words the game shows), no name twice')
    full_check('flying save09+9 aircraft', b9, new, log)
    b5 = saves['save05.dat']
    air5 = sorted(i for i, m in off.items() if '_u_' not in i and m['build']['air'] and i not in nv.owned_ids(b5))
    seed(91)
    n16, l16 = nv.add_phone_cars(b5, air5[:16])
    nm = [v['phoneName'] for v in l16['vehicles']]
    check(len(air5) >= 17 and len(set(nm)) == 16 and nm == ['Flying ' + w for w in nv.NICK_NAMES],
          'flying: 16 aircraft get the 16 words once each')
    check(raises('no_flying_name', nv.add_phone_cars, b5, air5[:17]) and raises('no_flying_name', nv.add_phone_cars, n16, [air5[16]]),
          'flying: a 17th aircraft is refused (no_flying_name), in one basket or later')


def case_page(saves):
    print('-- 7 page: the ui\\app.js patch keeps the phonecars row out of the money rows', flush=True)
    src = open(os.path.join(W, 'ui', 'app.js'), encoding='utf-8', newline='').read()
    new = apply_diff(src, notes_patch('ui/app.js'))
    # 0.6.4: the patch went into ui\app.js long ago, so it no longer applies by its context; then the page as it is must
    # behave as the patched one (run below): the finding no longer reproduces
    already = new is None
    if not check(notes_patch('ui/app.js') is not None, 'app.js patch (notes section 8) is in notes\\vehicles.md'):
        return
    print('   the patch %s' % ('is in ui\\app.js already: the page as it is is checked as the patched one' if already else 'applies by its context'))
    exe = node()
    if not exe:
        print('   SKIP: node is not on PATH, the page functions are not run')
        return
    script = r'''
const fs = require('node:fs'), vm = require('node:vm');
const src = fs.readFileSync(0, 'utf8');
const grab = re => { const m = src.match(re); if (!m) throw new Error('not found: ' + re); return m; };
const pred = grab(/const common = slot\.items\.filter\((.*?)\), advanced = slot\.items\.filter\((.*?)\), accs/);
const code = [grab(/function itemName\(item\) \{[\s\S]*?\n  \}/)[0], grab(/function kindLabel\(kind\) \{[^\n]*\}/)[0],
  grab(/function rowMaxValue\(item\) \{[^\n]*\}/)[0], grab(/const HIDDEN_KINDS = new Set\(\[[^\]]*\]\);/)[0],
  (src.match(/const NEW_KIND_LABEL = \{[^}]*\};/) || [''])[0]].join('\n');     // 0.4.0: translated labels of the new kinds
const ctx = {t: k => ({other: 'Other item', bank: 'Bank', cash: 'Cash', savings: 'Savings', kindPhone: process.env.KIND_PHONE || 'kindPhone'})[k] || k, WHO: ['Lucia', 'Jason'], outfitName: () => ''};
vm.runInNewContext(code + `
const row = {src:'phone',inv:0,idx:0,kind:'phonecars',name:'Vehicles for the phone list',value:20,max:41};
const items = [row, {inv:0,idx:303,kind:'cash',value:5}, {inv:0,idx:332,kind:'other',value:5}];
out = {hidden: HIDDEN_KINDS.has('phonecars'), name: itemName(row), label: kindLabel('phonecars'), max: rowMaxValue(row),
       common: items.filter(${pred[1]}).map(i => i.kind), advanced: items.filter(${pred[2]}).map(i => i.kind)};`, ctx);
process.stdout.write(JSON.stringify(ctx.out));
'''
    res = {}
    # the page's English label of the phone-list row (ui\locales.js, the first block is English)
    m = re.search(r"kindPhone:'([^']*)'", open(os.path.join(W, 'ui', 'locales.js'), encoding='utf-8').read())
    kind_phone = m.group(1) if m else ''
    for tag, text in ((('today', src),) if already else (('today', src), ('patched', new))):
        p = subprocess.run([exe, '-e', script], input=text.replace('\r\n', '\n'), capture_output=True, text=True, encoding='utf-8',
                           timeout=60, env=dict(os.environ, KIND_PHONE=kind_phone))
        try:
            res[tag] = json.loads(p.stdout)
        except ValueError:
            res[tag] = {'error': p.stderr[-300:]}
    t, p = res['today'], res['today' if already else 'patched']
    if already:
        # the page names it with its translated label since 0.4.0 (English: kindPhone), not the notes' first wording
        check(kind_phone and p.get('hidden') is True and p.get('common') == ['cash'] and p.get('advanced') == ['other']
              and p.get('name') == '%s · Lucia' % kind_phone and p.get('label') == kind_phone,
              'page today (the patch in it): the phonecars row is hidden from the money rows (no Max), named and labelled '
              '\'%s\' (the page\'s English label) (%s)' % (kind_phone, p))
        return
    check(t.get('hidden') is False and t.get('name') == 'Other item' and 'phonecars' in t.get('common', []) and t.get('max') == 41,
          'page today: the row would show among the money rows as \'Other item\' with Max 41 (the finding, reproduced)')
    check(p.get('hidden') is True and p.get('common') == ['cash'] and p.get('advanced') == ['other']
          and p.get('name') == 'Vehicles for the phone list' and p.get('label') == 'Phone list cars',
          'page patched: the phonecars row is hidden from the money rows (no Max), named, labelled \'Phone list cars\'')


def case_tempesta(saves):
    print('-- 8 tempesta: offered with its MOD_ROWS (0.4.0-police; full checks in test_neon_police.py)', flush=True)
    cat = nv.catalog_data()
    c = nv.catalog()
    ids = {i['id'] for i in c['items']}
    check('tempesta' in cat['offer'] and 'tempesta_police' in cat['offer'] and {k: v for k, v in cat['withheld'].items() if '_so_' not in k} == dict({'firetruk2_pv0': 'same_as_plain'}, **{i: 'police_spec' for i in ('aleutian_police', 'apc_police', 'bison1800_police', 'montagne_police', 'riot', 'ambulance2')}, **{i: 'no_wheels' for i in NO_WHEELS})
          and sum('_so_' in k for k in cat['withheld']) == 161 and {v for k, v in cat['withheld'].items() if '_so_' in k} == {'offered_already', 'standout'}
          and c['withheld'] == [{'id': i, 'why': w} for i, w in sorted(cat['withheld'].items())]
          and {'tempesta', 'tempesta_police'} <= ids and len(cat['mod_rows'][cat['offer']['tempesta']['hash']]) == 26
          and len(cat['mod_rows_before'][cat['offer']['tempesta']['hash']]) == 27
          and not any(r[0] in nv.TRACKER_ROWS for r in cat['mod_rows'][cat['offer']['tempesta']['hash']]),
          'tempesta: offered, plain and police; withheld only the Pumper copy and the 6 police builds (0.6.5); its 27 MOD_ROWS read, 26 written (2026-12-05: no tracker row)')
    b2, b5 = saves['save02.dat'], saves['save05.dat']
    check(nv.vehicles(b2)['rows'][0]['id'] == 'tempesta' and {'tempesta', 'tempesta_police'} <= set(nv.owned_ids(b2))
          and raises('phone_duplicate', nv.add_phone_cars, b2, ['tempesta'])
          and raises('phone_duplicate', nv.add_phone_cars, b2, ['tempesta_police'], allow_trials=False)
          and 'tempesta_police' not in nv.owned_versions(b2),
          'tempesta: a game Tempesta reads by name and makes the model owned: plain one phone_duplicate; police one too with trials off, and not shown as owned (0.7.7)')
    check(raises('trial_not_allowed', nv.patch_phone, *[money._load(b5)[1][money._sec(money._load(b5)[0], s)]
                                                       for s in (money.SEC_INV, money.SEC_VEH)], ['tempesta'], None, USER),
          'tempesta: a trial, refused under a user policy')
    seed(80)
    new, log = nv.add_phone_cars(b5, ['tempesta'])
    v = log['vehicles'][0]
    check(log['items'] == [4511, 4538] and v['number'] and len(v['mainRows']) == 26 and v['parentIndex'] is not None
          and nv.vehicles(new)['rows'][-1]['added'] and nv.remove_phone_cars(new, [v['key']])[0] == roundtrip(b5),
          'tempesta: save05 + tempesta: 1 row, 26 rows under it (no tracker row), Items +27, a record number; undo gives the bytes back')


def case_items(saves):
    print('-- 9 items: the ceiling on the room and the editor path', flush=True)
    b1, b2 = saves['save01.dat'], saves['save02.dat']
    ps = nv.phone_state(b1, items_max=5832)
    check(ps['why'] == 'items' and ps['room'] == 0 and ps['itemsOver'] and ps['itemsTested'] == 5832,
          'items: save01 (Lucia at 5,832) has no room under the 5,832 ceiling')
    check(raises('items_limit', nv.add_phone_cars, b1, ['akane'], items_max=5832), 'items: save01 + 1 refused (items_limit)')
    p2 = nv.phone_state(b2, items_max=5790)
    check(p2['why'] is None and p2['room'] == 4 and nv.phone_state(b2)['room'] == 20 and not p2['itemsOver'],
          'items: save02 (5,786) under a 5,790 ceiling: room = min(40 - 20, 5,790 - 5,786) = 4, not 20')
    free = [i for i in sorted(nv.catalog_data()['offer']) if not nv.trial(nv.catalog_data()['offer'][i], set())
            and i not in nv.owned_ids(b2)]
    seed(95)
    need = [nv.items_add(nv.catalog_data()['offer'][i]) for i in free]
    fit = max(j for j in range(len(free) + 1) if sum(need[:j]) <= 4)
    check(1 <= fit < 4 and raises('items_limit', nv.add_phone_cars, b2, free[:fit + 1], items_max=5790)
          and nv.add_phone_cars(b2, free[:fit], items_max=5790)[1]['items'] == [5786, 5786 + sum(need[:fit])],
          'items: the ceiling counts every Item a car brings (1.2.7: its trunk row too): %d cars (%d Items) fit under 5,790, one more is refused' % (fit, sum(need[:fit])))
    ents, secs = money._load(b2)[:2]
    row = nv.phone_items(ents, secs, {'phone': True, 'items_max': 5790})[0]
    check(row['room'] == row['roomRows'] == row['roomCars'] == 4 and row['max'] == 24, 'items: the scan row\'s room and max follow')
    e1, s1 = money._load(b1)[:2]
    r1 = nv.phone_items(e1, s1, USER)[0]
    r2 = nv.phone_items(e1, s1, OWNER)[0]
    check(r1['why'] == 'items' and r1['max'] == r1['value'] and r2['why'] is None and r2['room'] == 19 == 40 - r2['value'] and r2['itemsOver'],
          'items: save01 for users: no room (items); for the owner: room 19 (0.8.5: by rows, 21 rows) with the warning itemsOver')


def case_more(saves):
    print('-- 10 rules no test checked', flush=True)
    cat = nv.catalog_data()
    m = cat['offer']['buffalo']
    saved = copy.deepcopy(m)
    try:
        m.pop('picture_credit', None)
        it = next(i for i in nv.catalog()['items'] if i['id'] == 'buffalo')
        check(saved.get('picture') and it['pic'] is None and it['credit'] is None, 'rule: no credit, no picture (buffalo without its label)')
    finally:
        m.clear()
        m.update(saved)
    check(next(i for i in nv.catalog()['items'] if i['id'] == 'buffalo')['pic'], 'rule: the label back, the picture back')
    check(os.path.join(REAL_BASE(), 'tested.json') == os.path.join(HERE, 'tested.json'), 'tested(): reads engine\\tested.json')
    with switches('switches-base'):
        check(nv.tested() == {'buffalo'} and nv.placements() == set(), 'tested(): the names under "vehicles" (an object)')
    with switches('switches-pool'):
        c = {i['id']: i for i in nv.catalog()['items']}
        check(nv.tested() == {'buffalo', 'thrax'} and c['thrax']['trial'] is None and c['thrax']['flags'] == ['shared']
              and c['lazer']['trial'] == 'aircraft', 'tested(): a list works too; thrax loses its badge, keeps its flag')
    with switches('switches-bad'):
        check(nv.tested() == set() and nv.placements() == set(), 'tested(): a file that does not read gives none')
    with switches(None):
        check(nv.tested() == set(), 'tested(): no file gives none')
    off = cat['offer']
    for sd, pick in ((100, 'chino'), (101, 'hustler')):          # toros is owned in save02
        seed(sd)
        new, log = nv.add_phone_cars(saves['save02.dat'], [pick])
        full_check('preset >= 2^31 save02+' + pick, saves['save02.dat'], new, log)
        check(off[pick]['build']['preset'] >= 1 << 31 and table(new)[0]['$0xcba9e511'][20] == off[pick]['build']['preset'] - (1 << 32),
              'rule: OriginalPresets %d written signed (%s)' % (off[pick]['build']['preset'], pick))
    b = saves['save02.dat']
    nl = drop_list1(b)
    check(nv.phone_state(nl)['why'] == 'layout' and raises('layout_changed', nv.add_phone_cars, nl, ['akane']),
          'rule: a list-1 registry entry missing (registry != main rows): layout_changed')
    jb = set_inventory_id(b, 0xC0000003)
    check(nv.phone_state(jb)['why'] == 'layout' and raises('layout_changed', nv.add_phone_cars, jb, ['akane'])
          and nv.phone_state(set_inventory_id(b, 0xC0000002))['why'] is None, 'rule: inventory 0 with Jason\'s InventoryId: layout_changed')
    t = table(b)[0]
    check(t['$0xd65b1f97'][19] == 0 and 'akane' not in nv.owned_ids(b), 'rule: save02 row 19 is pending, akane not owned')
    pb = set_cells(b, {('$0xbe8e255c', 19): S('vehiclespec_akane_base_spec')})
    check('akane' in nv.owned_ids(pb) and raises('phone_duplicate', nv.add_phone_cars, pb, ['akane']),
          'rule: a pending row named vehiclespec_akane_base_spec makes akane owned (Neon Tide Save::pending)')
    real = money._append
    try:                                          # the registry write corrupted: money._verify_unlocks inside _verify_add
        money._append = lambda txt, nth, key, value: real(txt, nth, key, value + b'0' if key == money.K_ITEMS else value)
        check(raises('verify_failed', nv.add_phone_cars, b, ['akane']), 'rule: a wrong registry write is caught (verify_failed)')
    finally:
        money._append = real
    real2 = nv._append_records
    try:                                          # a record written with another footer but a right CRC: only the read-back
        def other(veh, recs):
            out = []
            for r in recs:
                d = json.loads(r)
                blob = bytearray(d['$0x08ccb621']['$data'])
                blob[-8] ^= 1
                out.append(rec_text(d['$0x1b60404d'], bytes(blob)))
            return real2(veh, out)
        nv._append_records = other
        check(raises('verify_failed', nv.add_phone_cars, b, ['akane']), 'rule: a record that differs from the one built is caught '
                                                                         '(the read-back, verify_failed)')
    finally:
        nv._append_records = real2


# ---------------- --all: every save on this PC ----------------
def editor_outputs():
    """sha256 of every save file our editor wrote (each session's folders other than dec: mod, swap), read-only."""
    home = os.path.expanduser('~')
    out = set()
    for sess in sorted(glob.glob(os.path.join(home, 'GTA6SaveEditor', 'consoles', '*', 'sessions', '*'))):
        for sub in sorted(os.listdir(sess)):
            p = os.path.join(sess, sub)
            if sub.lower() in ('dec', '.secrets') or not os.path.isdir(p):
                continue
            for root, ds, fs in os.walk(p):
                ds[:] = sorted(d for d in ds if d.lower() != '.secrets')
                for f in fs:
                    if f.lower() in ('config.json', 'account.json', 'accounts.json'):
                        continue
                    try:
                        with open(os.path.join(root, f), 'rb') as fh:
                            if fh.read(4) != b'JSAV':
                                continue
                            out.add(hashlib.sha256(b'JSAV' + fh.read()).hexdigest())
                    except OSError:
                        continue
    return out


def walk_pc():
    """Every distinct decrypted save on this PC, read-only (session dec folders, Documents exports)."""
    home = os.path.expanduser('~')
    bases = sorted(glob.glob(os.path.join(home, 'GTA6SaveEditor', 'consoles', '*', 'sessions', '*', 'dec')))
    bases.append(os.path.join(home, 'Documents', 'GTA VI Saves'))
    seen = {}
    for base in bases:
        for root, ds, fs in os.walk(base):
            ds[:] = sorted(d for d in ds if d.lower() != '.secrets')
            for f in sorted(fs):
                if f.lower() in ('config.json', 'account.json', 'accounts.json'):
                    continue
                p = os.path.join(root, f)
                try:
                    with open(p, 'rb') as fh:
                        if fh.read(4) != b'JSAV':
                            continue
                        b = b'JSAV' + fh.read()
                except OSError:
                    continue
                seen.setdefault(hashlib.sha256(b).hexdigest(), b)
    return seen


def case_all():
    print('-- every distinct save on this PC (read-only)', flush=True)
    off = nv.catalog_data()['offer']
    saves = walk_pc()
    done = refused = 0
    why = {}
    for h, b in sorted(saves.items()):
        try:
            ps = nv.phone_state(b, 'cars')
        except money.SaveError as e:
            ps = {'why': str(e)}
        if ps['why']:
            why[ps['why']] = why.get(ps['why'], 0) + 1
            refused += 1
            continue
        owned = set(nv.owned_ids(b))
        pick = next(i for i in sorted(off) if off[i]['build']['sure'] and not off[i]['build']['air'] and i not in owned)
        seed(int(h[:8], 16))
        new, log = nv.add_phone_cars(b, [pick], rule='cars')
        n0 = len(FAILED)
        st = street(b)
        t1 = table(new)[0]
        n = len(table(b)[0]['$0xb4bfeab1'])
        cars = [(off[pick], log['vehicles'][0]['key'], off[pick]['build']['item'], (0, 0), log['vehicles'][0]['plate'], log['vehicles'][0]['serial'])]
        want = insert_expected(b, cars, st[1], st[2], last_parked_footer(b), t1['$0xb4bfeab1'][n:])
        check(new == want, 'all %s: bytes = old + expected text' % h[:8])
        check(only_changed(b, new, {money.SEC_INV, money.SEC_VEH}) and game_end(new) and sections_read(new),
              'all %s: other sections same, game end, JSON reads' % h[:8])
        back = nv.remove_phone_cars(new, [log['vehicles'][0]['key']])[0]
        check(back == roundtrip(b), 'all %s: undo = the save as _rebuild writes it' % h[:8])
        done += len(FAILED) == n0
    print('   %d distinct saves: %d took a car and gave it back, %d refused %r' % (len(saves), done, refused, why), flush=True)
    check(done + refused == len(saves) and set(why) <= {'no_street', 'full', 'layout_changed'},
          'all: every save takes a car and gives it back, or is refused with its reason')
    survey(saves)
    ui_selftest()


def survey(saves):
    """The format facts neon_vehicles relies on, counted on every distinct save (the evidence table of notes/vehicles.md).
    Game-written = the file ends as the game writes it AND it is not byte for byte a file our editor wrote (each
    session's mod and swap folders): the padding alone also fits our editor's output (and Neon Tide's 15 times in 16)."""
    editor = editor_outputs()
    signs = {k: [0, 0] for k in nv.COL_KEYS}          # saves with a negative value / with a value >= 2^31, game-written
    f = dict(saves=len(saves), pad=0, game=0, editor_pad=0, tables=0, order=0, reg=0, recs=0, members=0, one=0, unsigned=0,
             crc=0, length=0, header=0, b24=0, lay17=0, lay19=0, lay157=0, street=0, personal=0, pool=0, maxrows=0, maxcars=0,
             noparked=0, neg_item_editor=0, pool_rows_game=0, pool_one_out_false=0, impound_first=0)
    b24_zero, tool_rows = [], 0
    for h, b in saves.items():
        pad = game_end(b)
        game = pad and h not in editor
        f['pad'] += pad
        f['game'] += game
        f['editor_pad'] += pad and h in editor
        t, reg, recs = table(b)
        n = len(t['$0xb4bfeab1'])
        if n:
            f['tables'] += 1
            f['order'] += list(t) == nv.COL_KEYS
            f['reg'] += sorted(x >> 4 for x in reg if x & 15 == 2) == list(range(n))
            for k in nv.COL_KEYS:
                if k in ('$0x63b44f39', '$0x953769aa'):
                    continue
                if game:
                    signs[k][0] += any(x < 0 for x in t[k])
                    signs[k][1] += any(x >= 1 << 31 for x in t[k])
                elif k == '$0xbe8e255c' and any(x < 0 for x in t[k]):
                    f['neg_item_editor'] += 1
        for r in recs:
            blob = bytes(r['$0x08ccb621']['$data'])
            f['recs'] += 1
            f['members'] += list(r) == nv.REC_MEMBERS
            f['one'] += r['$0x68c27e33'] == 1
            f['unsigned'] += r['$0x1b60404d'] >= 0 and r['$0x5405a4f4'] >= 0
            f['crc'] += zlib.crc32(blob) == r['$0x5405a4f4']
            f['length'] += struct.unpack_from('<I', blob)[0] == len(blob)
            f['header'] += struct.unpack_from('<III', blob, 4) == (0, 10, 1)
            f['b24'] += struct.unpack_from('<H', blob, 24)[0] != 0
            lay = nv._walk(blob)[0]
            f['lay17'] += lay == [1, 7]
            f['lay19'] += lay == list(range(1, 10))
            f['lay157'] += lay == [1, 5, 7]
            if struct.unpack_from('<H', blob, 24)[0] == 0:
                b24_zero.append((nv._raw_plate(blob) or '', game))
        if n:
            ps = nv.phone_state(b, 'cars')
            f['maxrows'], f['maxcars'] = max(f['maxrows'], ps['rows']), max(f['maxcars'], ps['cars'])
            st = street(b)
            rows, parents = main_rows(b)
            if st:
                f['street'] += 1
                item = rows.get(parents[st[1]])[1]
                f['personal'] += item == PERSONAL
                f['pool'] += item == POOL
            f['noparked'] += last_parked_footer(b) == 2
            keys = {r['$0x1b60404d'] for r in recs}
            cont = [rows.get(parents[p]) if 0 <= p < len(parents) else None for p in t['$0xc5730137']]
            first = next((r for r in range(n) if t['$0xd65b1f97'][r] and t['$0xd65b1f97'][r] & 0xffffffff in keys
                          and t['$0xb4ca9f4d'][r] == 0), None)
            if first is not None and cont[first] and rows.get(parents[cont[first][0]], (0, 0))[1] in IMPOUND:
                f['impound_first'] += 1
            if game:
                pool = [r for r in range(n) if cont[r] and cont[r][1] == POOL]
                f['pool_rows_game'] += bool(pool)
                f['pool_one_out_false'] += len(pool) == 1 and t['$0x63b44f39'][pool[0]] is False
                fx = {name: k for k, name, _ in nv.VEH_COLS}
                tool_rows += sum(1 for r in range(n) if all(nv._norm(t[fx[name]][r], 'b' if name in ('out', 'b953') else 'u')
                                                             == nv._norm(v, 'b' if name in ('out', 'b953') else 'u')
                                                             for name, v in nv.ROW_FIXED.items() if name != 'out'))
    print('   survey: %r' % f)
    print('   records with bytes 24-25 = 0: %d, plates %r (in game-written saves: %d, plates %r); rows in game-written saves '
          'holding the tool row values (out aside): %d' % (len(b24_zero), sorted({p for p, _ in b24_zero}),
                                                           sum(1 for _, g in b24_zero if g), sorted({p for p, g in b24_zero if g}), tool_rows))
    print('   signs (game-written saves with a negative value / a value >= 2^31): %s'
          % ', '.join('%s %d/%d' % (name, *signs[k]) for k, name, enc in nv.VEH_COLS if k in signs and enc != 'b'))
    check(f['order'] == f['tables'] == f['reg'] == f['street'], 'survey: every table with rows has the 19 columns in order, '
          'its rows registered 0..n-1 and a street car (in personal storage or the pool)')
    check(f['members'] == f['one'] == f['unsigned'] == f['crc'] == f['length'] == f['header'] == f['recs']
          and f['lay17'] + f['lay19'] == f['recs'] and f['lay157'] == 0,
          'survey: every record is the 4-member object, key and CRC unsigned, CRC and length right, header 0/10/1, laid out '
          '1,7 or 1..9; none 1,5,7')
    check(all(signs[k][0] == 0 for k, _, e in nv.VEH_COLS if e == 'u' and k in signs)
          and all(signs[k][1] == 0 for k, _, e in nv.VEH_COLS if e == 's' and k in signs)
          and signs['$0xbe8e255c'][1] and signs['$0xd65b1f97'][0] and signs['$0x851442d9'][0] and signs['$0x6a775761'][0],
          'survey: in game-written saves u columns are never negative and s columns never >= 2^31; ItemIds above 2^31, '
          'SaveKeys / SerialNumbers / LastRadio below 0 occur')
    check(f['editor_pad'] > 0 and f['game'] == f['pad'] - f['editor_pad'], 'survey: %d saves end as the game writes them but are '
          'byte for byte our editor\'s output; %d game-written remain' % (f['editor_pad'], f['game']))
    check(all(p == 'RHINO 01' or p.startswith('NV') for p, g in b24_zero if g) and any(g for _, g in b24_zero),
          'survey: in game-written saves every record with bytes 24-25 = 0 is a tool\'s (RHINO 01, NV...), kept by the game')
    check(f['pool_rows_game'] == f['pool_one_out_false'], 'survey: in game-written saves the pool holds exactly one row, out false')


def ui_selftest():
    """ui\\selftest.cjs (node, no network) run on the patched ui\\app.js with a phonecars row in every demo save that has a
    carfix row, both given to it in memory (fs.readFileSync answers them; nothing written)."""
    exe = node()
    if not exe:
        print('   SKIP: node is not on PATH, the ui selftest is not run')
        return
    app = apply_diff(open(os.path.join(W, 'ui', 'app.js'), encoding='utf-8', newline='').read(), notes_patch('ui/app.js'))
    mock = open(os.path.join(W, 'ui', 'mock.js'), encoding='utf-8', newline='').read()
    row = ("{src:'phone',inv:0,idx:0,kind:'phonecars',name:'Vehicles for the phone list',value:20,max:41,rows:20,cars:19,"
           "pending:1,roomRows:20,roomCars:21,rule:'cars',room:21,why:null},")
    anchor = "{src:'carfix',inv:0,idx:0,kind:'carfix',"
    if not check(app is not None and anchor in mock, 'ui selftest: the patched app.js and a demo carfix row to put the row beside'):
        return
    mock = mock.replace(anchor, row + anchor)
    runner = r'''
const fs = require('node:fs'), path = require('node:path'), Module = require('node:module');
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const real = fs.readFileSync;
const over = new Map(Object.entries(input.files).map(([k, v]) => [path.resolve(k).toLowerCase(), v]));
fs.readFileSync = function (p, ...a) {
  if (typeof p === 'string') { const r = path.resolve(p).toLowerCase(); if (over.has(r)) { const t = over.get(r);
    const enc = typeof a[0] === 'string' ? a[0] : a[0] && a[0].encoding; return enc ? t : Buffer.from(t, 'utf8'); } }
  return real.call(fs, p, ...a);
};
const file = input.selftest, m = new Module(file, null);
m.filename = file; m.paths = Module._nodeModulePaths(path.dirname(file));
m._compile(real.call(fs, file, 'utf8'), file);
'''
    data = json.dumps({'selftest': os.path.join(W, 'ui', 'selftest.cjs'),
                       'files': {os.path.join(W, 'ui', 'app.js'): app, os.path.join(W, 'ui', 'mock.js'): mock}})
    p = subprocess.run([exe, '-e', runner], input=data, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=600)
    tail = [l for l in p.stdout.splitlines() if l.startswith(('PASS', 'FAIL', 'NOT CHECKED'))]
    print('   ui selftest (patched app.js, phonecars row in the demo saves): exit %d, %s' % (p.returncode, (tail[-2:] if tail else p.stderr[-300:])))
    check(p.returncode == 0 and any('scenarios' in l for l in tail), 'ui selftest passes on the patched app.js with the phonecars row present')


def main():
    nv.catalog_data()                     # loaded from engine\neon; then engine\tested.json is pinned to none
    nv._base = lambda: TESTDATA
    saves, want = load_copies()
    if len(saves) != want:
        print('missing test copies in', TESTDATA)
    cases = [(case_catalog, ()), (case_read, (saves,)), (case_vectors, (saves,)), (case_limits, (saves,)),
             (case_again, (saves,)), (case_undo, (saves,)), (case_refusals, (saves,)), (case_aircraft, (saves,)),
             (case_policy, (saves,)), (case_pool, (saves,)), (case_impound, (saves,)), (case_undo_guards, (saves,)),
             (case_evidence, (saves,)), (case_flying, (saves,)), (case_page, (saves,)), (case_tempesta, (saves,)),
             (case_items, (saves,)), (case_more, (saves,))]
    if '--all' in sys.argv[1:]:
        cases.append((case_all, ()))
    for fn, args in cases:
        try:
            fn(*args)
        except Exception as e:                   # a crash in a case is a failure of that case, the others still run
            import traceback
            traceback.print_exc()
            check(False, '%s raised %r' % (fn.__name__, e))
    print('\nPASS %d  FAIL %d  (%.1f s)' % (len(PASSED), len(FAILED), time.monotonic() - T0))
    for f in FAILED:
        print('  FAILED:', f)
    sys.exit(0 if not FAILED and PASSED else 1)


if __name__ == '__main__':
    main()
