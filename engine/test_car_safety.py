# -*- coding: utf-8 -*-
# Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
"""Car Editor safety test (1.2.7; from the crash study of 2026-12-16, notes safety: 5,004 builds on 12 real saves).

Every build goes through the page's real path: the tune or pick text app.js studioPick() makes ('<key>|r=|l=|m=|p=|f=|d=|t=|b='
for a car of the save, '<id>|f=..' for a new car), sent as the 'phonecars' change to money.patch(b, changes, policy) under the
owner-build policy. Each written save is read back three ways:
  ours  neon_vehicles._state: the same records in the same order, the tuned record sound (length + CRC), its parts as asked
        (rules below), every other record byte for byte, rows <= 40, the row guids as they were;
  SG    Save Garage's reader (engine/sgx/garage.py, 1.57.0 copy): read(b) has no problem and the same vehicles; its own
        record check (_record_raw: CRC; record_tlvs: layout; record_words: the words) gives our parts; _slot_words shows no
        slot with two parts that had one; partswap_grade of every part of another car (what SG would say or refuse);
  save  money._load (header, tail), every section JSON, every section but inventory and vehicles byte for byte, the size rule
        (16 * ceil((end + 2) / 16)), save_doctor: no new problem (structure, wheels, aircraft ...).
Rules of a tuned car's parts (written independently of car_editor.plan): every f word on exactly once; no d word left; no place
gets two parts; every word outside the places touched stays, in order; no new word but those asked (f, m, r, l), the factory's
(d puts it back), the paint layers (t), armour (b) or a plate design/frame (p); a car with a wheel keeps one; an aircraft gets
no word of another vehicle; a boat or bicycle no part of another model; a bike no car part, a car no bike part.

  python -I -B -X utf8 engine/test_car_safety.py                 small default: the test data saves (engine/testdata), --n 200 --cars 3
  python -I -X utf8 engine/test_car_safety.py [engine dir] [saves dir] [--n 2000] [--seed 1216] [--only NN] [--files 3] [--out results]
A saves dir holds files named NN_<name> (the study's copies stay outside the repo: never copies of users' saves here).
Nothing is written but the result files under --out (none without it); the saves are read, changed in memory only.
Exit 1 when any build is bad: an exception of ours, a build written that must be refused (written_but_must_be_refused),
a Save Garage slot with two words (sg_slot_two_words), or any other broken rule."""
import argparse, collections, json, os, random, re, struct, sys, time, traceback, zlib

ap = argparse.ArgumentParser()
ap.add_argument('engine', nargs='?', default=os.path.dirname(os.path.abspath(__file__)))
ap.add_argument('saves', nargs='?', default='')
ap.add_argument('--n', type=int, default=200)
ap.add_argument('--seed', type=int, default=1216)
ap.add_argument('--only', default='')
ap.add_argument('--out', default='')
ap.add_argument('--fixed', type=int, default=1)
ap.add_argument('--cars', type=int, default=3)
ap.add_argument('--files', type=int, default=3)
ap.add_argument('--picks', type=int, default=1)
ap.add_argument('--kinds', default='')
A = ap.parse_args()
sys.path.insert(0, A.engine)
import car_armour, car_editor as ce, money as M, neon_vehicles as nv, save_doctor as sd      # noqa: E402
from sgx import garage as sg, garagepartswap as gps                                          # noqa: E402

POL = {'phone': True, 'phone_rule': 'rows', 'phone_trials': True, 'items_max': None, 'allow_trial': True}
CAT = nv.catalog_data()
CARS = ce.load()['cars']
HOME = ce.load()['home']
RD = nv.rims_data()
CP = nv.car_parts.load(nv._base())
PLATES = CP['plates']
PLATE_WORDS = (PLATES['design'] | PLATES['frame'] | PLATES['more'])
LAYER_WORDS = set().union(*ce.LAYERS)
BIKE_WORDS, BIKES = ce._bike_words()
SG_SLOT_OF = sg._swap_slot_of()
FOREIGN_PLACES = sorted({s for o in CARS.values() for s in o if not ce.NOT_FOREIGN.match(s) and not ce.NEVER.match(s)})
WORDS_BY_PLACE = collections.defaultdict(list)
for _h, _o in sorted(CARS.items()):
    for _s, _ws in _o.items():
        WORDS_BY_PLACE[_s].extend(_ws)
OWNERS = collections.defaultdict(set)
for _h, _o in CARS.items():
    for _ws in _o.values():
        for _w in _ws:
            OWNERS[_w].add(_h)
U = 0xffffffff


def place(w):
    return HOME.get(w & U)


def hx(ws):
    return ','.join('%08x' % (w & U) for w in ws)


# ---------------------------------------------------------------- reading
def sections(b):
    ents, secs, gaps, head, tail, ii, iv = nv._sections(b)
    return ents, secs, ii, iv


def state(b):
    _, secs, ii, iv = sections(b)
    return nv._state(secs[ii], secs[iv])


def parts_of(rec):
    return [p & U for p in nv._parts_of(rec['blob']) or ()]


def phone_item(b):
    return next(x for x in M.scan(b, POL)['items'] if x['kind'] == 'phonecars')


def send(b, item, tunes=(), picks=()):
    ch = {'src': item.get('src', 'inv'), 'inv': item['inv'], 'idx': item['idx'], 'value': item['value'],
          'newValue': item['value'] + len(picks), 'kind': 'phonecars', 'pick': list(picks)}
    if tunes:
        ch['tune'] = list(tunes)
    return M.patch(b, [ch], POL)


def send_fast(b, tunes):
    """What money.patch does for a change that holds only tunes, without its scan (the scan only checks the change is not
    stale): _load, neon_vehicles.patch_tune under the policy, _untrack_gone with no serials (a no-op), _rebuild. Every
    SAMPLE-th build is also sent through money.patch itself and the bytes compared (counted as 'same_as_money_patch')."""
    ents, secs, gaps, head, tail = M._load(b)
    ii, iv = M._sec(ents, M.SEC_INV), M._sec(ents, nv.SEC_VEH)
    secs[ii], secs[iv], tlog = nv.patch_tune(secs[ii], secs[iv], list(tunes), POL, [])
    return M._rebuild(head, ents, secs, gaps, tail), [tlog]


SAMPLE = 8
COUNT = collections.Counter()


def send_tunes(R, b, item, tunes):
    COUNT['n'] += 1
    if COUNT['n'] % SAMPLE == 1:
        try:
            full = send(b, item, tunes=tunes)
        except M.SaveError as e:
            full = e
        try:
            fast = send_fast(b, tunes)
        except M.SaveError as e:
            fast = e
        if isinstance(full, M.SaveError) or isinstance(fast, M.SaveError):
            if str(full) != str(fast) or type(full) is not type(fast):
                R.bad.append({'save': R.name, 'what': 'money_patch_differs_from_fast_path', 'full': str(full)[:80], 'fast': str(fast)[:80]})
            else:
                R.n['same_as_money_patch'] += 1
            raise full if isinstance(full, M.SaveError) else fast
        if full[0] != fast[0]:
            R.bad.append({'save': R.name, 'what': 'money_patch_bytes_differ_from_fast_path'})
        else:
            R.n['same_as_money_patch'] += 1
        return full
    return send_fast(b, tunes)


def sg_view(b):
    """Save Garage's reader: (read(), {record key: raw bytes or None}, vehicle projection)."""
    r = sg.read(b)
    s = sg.fl.Save(b)
    recs = sg.fl.payload(s.text(sg.SEC_VEH), sg.SEC_VEH)[sg.K_RECORDS]
    raws = {}
    for rec in recs:
        raws[rec[sg.K_REC_ID] & U] = sg._record_raw(rec)
    proj = [tuple(v.get(k) for k in ('guid', 'model', 'item', 'where', 'storage', 'key', 'plate', 'spotId', 'owner', 'tracked', 'policeLook'))
            for v in r.get('vehicles') or ()]
    return r, raws, proj


def doctor_ids(b):
    x = sd.scan(b)
    # 1.2.7: problems only. A tip is no fault of a build: 'miltrack' (a7cc8f6) is a tip on every aircraft or military
    # vehicle whose own game build holds its tracker word (a new Rhino of the catalog has it)
    return x.get('ok'), sorted(p['id'] for p in x.get('problems') or () if p.get('level') != 'tip')


# ---------------------------------------------------------------- the cars of a save
def cars_of(b):
    st = state(b)
    keys = set(st['row_keys'])
    out = []
    for rec in st['recs']:
        if not nv._tunable(rec, keys):
            continue
        rs = [x for x in range(st['rows']) if st['row_keys'][x] == rec['key']]
        mid = nv._model_id(rec['model'])
        e, factory = nv._factory_of(rec, nv._row_preset(st, rs[0])) if len(rs) == 1 else (None, ())
        kind = nv.car_kind(e, rec['model'])
        out.append({'key': rec['key'], 'model': rec['model'], 'mid': mid, 'kind': kind, 'e': e, 'rows': len(rs),
                    'factory': [p & U for p in factory or ()], 'parts': parts_of(rec)})
    return st, out


# ---------------------------------------------------------------- building a tune the way the page does
def allowed(c, w, used, now):
    s = place(w)
    if s is None or s in used or any(ce._clash(s, x) for x in used):
        return False
    return ce.may(c['model'], c['kind'], w, [p for p in now if place(p) not in used], c['factory']) is None


def tune_text(key_or_id, o):
    t = [key_or_id]
    for k in ('r', 'l'):
        if o.get(k):
            t.append('%s=%s' % (k, o[k]))
    if o.get('m'):
        t.append('m=' + hx(o['m']))
    if o.get('p'):
        t.append('p=' + o['p'])
    for k in ('f', 'd'):
        if o.get(k):
            t.append('%s=%s' % (k, hx(o[k])))
    if o.get('t'):
        t.append('t=' + o['t'])
    if o.get('b'):
        t.append('b=' + o['b'])
    return '|'.join(t)


def own_words(c):
    return [w for ws in CARS.get(c['model'], {}).values() for w in ws]


def build(rnd, c, how):
    """An options dict {f, d, t, m, r, l, b, p} of kind `how` for car c, and whether it must be refused."""
    o, used, now = {}, [], list(c['parts'])

    def add(w):
        if allowed(c, w, used, now):
            o.setdefault('f', []).append(w)
            used.append(place(w))
            return True
        return False
    mine = own_words(c)
    if how == 'own':
        for w in rnd.sample(mine, min(len(mine), rnd.randint(1, 14))):
            add(w)
    elif how == 'foreign':
        for _ in range(rnd.randint(1, 24)):
            s = rnd.choice(FOREIGN_PLACES)
            ws = [w for w in WORDS_BY_PLACE[s] if c['model'] not in OWNERS[w]]
            if ws:
                add(rnd.choice(ws))
    elif how == 'mixed':
        for w in rnd.sample(mine, min(len(mine), rnd.randint(0, 6))):
            add(w)
        for _ in range(rnd.randint(1, 12)):
            s = rnd.choice(FOREIGN_PLACES)
            ws = WORDS_BY_PLACE[s]
            add(rnd.choice(ws))
        extras(rnd, c, o, used)
    elif how in ('max64', 'allplaces'):
        order = FOREIGN_PLACES[:]
        rnd.shuffle(order)
        for s in order:
            if len(o.get('f', ())) >= (64 if how == 'max64' else 60):
                break
            ws = WORDS_BY_PLACE[s][:]
            rnd.shuffle(ws)
            for w in ws[:6]:
                if add(w):
                    break
    elif how == 'body':                                  # the visible body places of the Save Garage slots, from other cars
        for s in gps.SLOTS:
            ws = [w for w in WORDS_BY_PLACE.get(s, ()) if c['model'] not in OWNERS[w]]
            if ws and rnd.random() < .7:
                add(rnd.choice(ws))
    elif how == 'wheels':                                # tyres, sizes, camber, spacing, suspension from other cars
        for s in [x for x in FOREIGN_PLACES if ce.AXLE.match(x) or x.startswith('suspension') or x.startswith('tyres')]:
            ws = WORDS_BY_PLACE[s]
            if rnd.random() < .5:
                add(rnd.choice(ws))
    elif how == 'finish':
        extras(rnd, c, o, used, only_t=True)
    if how in ('own', 'foreign', 'body', 'wheels') and rnd.random() < .25:
        extras(rnd, c, o, used)
    return o


def extras(rnd, c, o, used, only_t=False):
    if c['kind'] not in ce.AIR and ce.layers(c['parts']) and rnd.random() < (1 if only_t else .4):
        o['t'] = '%08x' % rnd.choice(sorted(ce.garagepaint.FINISHES))
    if only_t:
        return
    mid = c['mid']
    slots = RD['mods'].get(mid, {})
    if slots and rnd.random() < .4:
        for s in rnd.sample(sorted(slots), min(2, len(slots))):
            w = rnd.choice(sorted(slots[s]))
            if ce.place_of(w) not in used and not any(ce.place_of(w) and ce._clash(ce.place_of(w), x) for x in used if x):
                o.setdefault('m', []).append(w)
                used.append(ce.place_of(w))
    if nv._wheel(c['parts']) is not None and rnd.random() < .3:
        o['r'] = '%08x' % rnd.choice(sorted(h for h, r in RD['rims'].items() if not nv._is_cover(r)))
    lv = RD['liveries'].get(mid)
    if lv and 'livery' not in used and rnd.random() < .3:
        o['l'] = '%08x' % rnd.choice(sorted(lv))
        used.append('livery')
    if c['e'] is not None and nv.armour_can(c['e']) and rnd.random() < .3:
        o['b'] = rnd.choice('012')


BAD = ('unknown', 'tracker', 'chassis', 'rims_in_f', 'paint_word', 'same_place', 'too_many', 'dup', 'off_not_on', 'off_factory',
       'bad_hex', 'boat_foreign', 'air_foreign', 'bike_car')


def bad_build(rnd, c, why):
    """A build the engine must refuse (None when the car can not have this one)."""
    mine = own_words(c)
    other = [w for w in HOME if c['model'] not in OWNERS.get(w, ())]
    if why == 'unknown':
        return {'f': [0x12345678]}
    if why == 'tracker':
        return {'f': [sorted(nv.TRACKER_PARTS)[rnd.randrange(2)]]}
    if why == 'chassis':
        ws = [w for w in WORDS_BY_PLACE['chassis'] if c['model'] not in OWNERS[w]]
        return {'f': [rnd.choice(ws)]} if ws else None
    if why == 'rims_in_f':
        return {'f': [rnd.choice(sorted(RD['rims']))]} if place(sorted(RD['rims'])[0]) == 'rims' else None
    if why == 'paint_word':
        # join 2026-12-16 (cars-wraps, Trial): a body colour of the game's common colours (wraps.known_colour, every paint1_colour
        # word here) may go on with f=; the paint type and shine words (paint1_type, paint1_specular: only t= writes them) never
        import wraps
        ws = [w for p in ('paint1_colour', 'paint1_type', 'paint1_specular') for w in WORDS_BY_PLACE.get(p) or [] if not wraps.known_colour(c['model'], w)]
        return {'f': [rnd.choice(ws)]} if ws else None
    if why == 'same_place':
        ws = [w for w in WORDS_BY_PLACE['spoiler']]
        a, b2 = rnd.sample(ws, 2)
        return {'f': [a, b2]}
    if why == 'too_many':
        return {'f': rnd.sample(sorted({WORDS_BY_PLACE[s][0] for s in FOREIGN_PLACES}), 65)}
    if why == 'dup':
        w = rnd.choice(mine) if mine else rnd.choice(other)
        return {'f': [w, w]}
    if why == 'off_not_on':
        ws = [w for w in other if w not in c['parts'] and place(w) and not ce.NEVER.match(place(w))]
        return {'d': [rnd.choice(ws)]}
    if why == 'off_factory':
        ws = [w for w in c['factory'] if w in c['parts'] and place(w) and not ce.NEVER.match(place(w))]
        return {'d': [rnd.choice(ws)]} if ws else None
    if why == 'bad_hex':
        return {'raw': 'f=1234567g'}
    if why == 'boat_foreign':
        if c['kind'] not in ce.OWN_ONLY:
            return None
        ws = [w for w in WORDS_BY_PLACE['spoiler'] if c['model'] not in OWNERS[w]]
        return {'f': [rnd.choice(ws)]}
    if why == 'air_foreign':
        if c['kind'] not in ce.AIR:
            return None
        ws = [w for w in WORDS_BY_PLACE['spoiler'] if c['model'] not in OWNERS[w]]
        return {'f': [rnd.choice(ws)]}
    if why == 'bike_car':
        if c['model'] in BIKES:
            ws = [w for w in WORDS_BY_PLACE['exhaust'] if w not in BIKE_WORDS]
        else:
            ws = [w for w in BIKE_WORDS if w not in ce._not_bikes() and place(w) and not ce.NOT_FOREIGN.match(place(w))]
        return {'f': [rnd.choice(ws)]} if ws else None
    return None


# ---------------------------------------------------------------- the rules of a tuned car
def car_rules(c, before, after, o, model=None, kind=None):
    model = model or c['model']
    kind = kind or c['kind']
    f, d, m = o.get('f') or [], o.get('d') or [], o.get('m') or []
    bad = []
    for w in f:
        if after.count(w) != 1:
            bad.append('f_word_count:%08x:%d' % (w, after.count(w)))
    for w in d:
        if w in after:
            bad.append('d_word_left:%08x' % w)
    two = ce.doubled(after) - ce.doubled(before)
    if two:
        bad.append('two_in_place:' + ','.join(sorted(two)))
    touched = {place(w) for w in f + d + m} - {None}
    if o.get('l'):
        touched.add('livery')
    for p in list(touched):
        touched |= {q for q in {place(x) for x in before + after} - {None} if ce._clash(p, q)}
    special = set()
    if o.get('t'):
        special |= LAYER_WORDS
    if o.get('b'):
        special |= car_armour.WORDS
    if o.get('r'):
        special |= set(RD['rims'])
    if o.get('p'):
        special |= PLATE_WORDS | set(nv.PLATE_TEXT_WORDS) if hasattr(nv, 'PLATE_TEXT_WORDS') else PLATE_WORDS
    if m:
        for w in m:
            s, ws = nv._slot_of(c['mid'], w)
            special |= set(ws or ())
    keep = lambda ps: [p for p in ps if place(p) not in touched and p not in special]      # noqa: E731
    if keep(before) != keep(after):
        bad.append('other_parts_changed:%d->%d' % (len(keep(before)), len(keep(after))))
    new = set(after) - set(before)
    ok_new = set(f) | set(m) | set(c['factory']) | ({int(o['r'], 16)} if o.get('r') else set()) | ({int(o['l'], 16)} if o.get('l') else set())
    ok_new |= special
    if new - ok_new:
        bad.append('unasked_words:' + hx(sorted(new - ok_new)[:6]))
    if nv._wheel(before) is not None and nv._wheel(after) is None:
        bad.append('lost_wheel')
    if any(place(p) == 'tyres' for p in before) and not any(place(p) == 'tyres' for p in after):
        bad.append('lost_tyres')
    if nv.is_air(model):
        extra = set(nv.air_foreign(model, after)) - set(nv.air_foreign(model, before))
        if extra:
            bad.append('aircraft_foreign:' + hx(sorted(extra)[:4]))
    for w in new & set(f):
        own_ = model in OWNERS.get(w, ()) or w in c['factory']
        if kind in ce.OWN_ONLY + ce.AIR and not own_:
            bad.append('own_only_kind_got_other:%08x' % w)
        if model in BIKES and not own_ and w not in BIKE_WORDS:
            bad.append('bike_got_car_part:%08x' % w)
        if model not in BIKES and not own_ and w in BIKE_WORDS and w not in ce._not_bikes() and place(w) and \
                any(place(w) in CARS.get(h, {}) for h in BIKES):
            pass                                          # a bike-only word on a car: car_editor refuses only some (see notes)
    return bad


def sg_rules(model, before, after, raw, raw0):
    """Save Garage's view of the tuned record."""
    bad, info = [], collections.Counter()
    if raw is None:
        return ['sg_record_unreadable(crc/shape)'], info
    if sg.record_tlvs(raw) is None:
        bad.append('sg_tlv_layout')
    w = sg.record_words(raw)
    if w is None or [x & U for x in w] != after:
        bad.append('sg_words_differ')
    if raw0 is not None and sg.record_plate(raw0) is not None and (sg.record_plate(raw) or (None,))[0] != sg.record_plate(raw0)[0]:
        bad.append('sg_plate_form_changed')
    s0, s1 = sg._slot_words(model, before), sg._slot_words(model, after)
    for k, ws in s1.items():
        if len(ws) > 1 and len(s0.get(k, ())) <= 1:
            bad.append('sg_slot_two_words:' + k)
    for x in sorted(set(after) - set(before)):
        if model in OWNERS.get(x, ()):
            continue
        slot = SG_SLOT_OF.get(x)
        if slot is None:
            info['sg_not_a_swap_part:' + str(place(x) in gps.SLOTS)] += 1
            if place(x) in gps.SLOTS:
                info['sg_slot_not_a_part'] += 1
            else:
                info['sg_place_not_offered'] += 1
            continue
        g, why = sg.partswap_grade(model, x)
        info['sg_grade:%s:%s' % (g, why)] += 1
    has = set(CARS.get(model, {}))
    for x in sorted(set(after) - set(before)):
        if model not in OWNERS.get(x, ()) and place(x) not in has:
            info['new_place_on_model'] += 1
    return bad, info


# ---------------------------------------------------------------- one save
def save_rules(b0, b1, st0, st1, tuned_keys, picks, sgv0, full_check=False):
    bad = []
    try:
        ents0, secs0, gaps0, head0, tail0 = M._load(b0)
        ents1, secs1, gaps1, head1, tail1 = M._load(b1)
    except M.SaveError as e:
        return ['load:' + str(e)], None
    if len(ents0) != len(ents1) or [e[0] for e in ents0] != [e[0] for e in ents1]:
        bad.append('section_list_changed')
    for i, (a, z) in enumerate(zip(secs0, secs1)):
        try:
            json.loads(z)
        except ValueError:
            bad.append('section_not_json:%08x' % ents1[i][0])
        if ents0[i][0] not in (M.SEC_INV, nv.SEC_VEH) and a != z:
            bad.append('other_section_changed:%08x' % ents0[i][0])
    if gaps0 != gaps1 or tail0 != tail1:
        bad.append('gaps_or_tail_changed')
    for i in range(len(ents1) - 1):
        if ents1[i][3] + ents1[i][4] + len(gaps1[i]) != ents1[i + 1][3]:
            bad.append('header_offsets')
    end = ents1[-1][3] + ents1[-1][4] + 4
    if len(b1) != end + M._padding(end) or any(b1[end:]):
        bad.append('size_or_padding')
    if head0[16 + 20 * len(ents0):] != head1[16 + 20 * len(ents1):] or head0[:16] != head1[:16]:
        bad.append('head_changed')
    if st1['why'] != st0['why']:
        bad.append('state_why:%s' % st1['why'])
    n = len(picks)
    if st1['rows'] != st0['rows'] + n:
        bad.append('rows:%d->%d' % (st0['rows'], st1['rows']))
    if st0['rows'] + n > 40 and n:
        bad.append('over_40_rows')
    if st1['row_keys'][:st0['rows']] != st0['row_keys'] or st1['cols']['guid'][:st0['rows']] != st0['cols']['guid']:
        bad.append('rows_changed')
    k0, k1 = [r['key'] for r in st0['recs']], [r['key'] for r in st1['recs']]
    if k1[:len(k0)] != k0 or len(k1) != len(k0) + n:
        bad.append('record_list_changed')
    for a, z in zip(st0['recs'], st1['recs']):
        if a['key'] not in tuned_keys and (a['blob'] != z['blob'] or a['crc'] != z['crc']):
            bad.append('other_record_changed:%08x' % a['key'])
        if a['key'] in tuned_keys and not z['sound']:
            bad.append('tuned_record_unsound:%08x' % a['key'])
    if any(not r['sound'] for r in st1['recs'][len(k0):]):
        bad.append('new_record_unsound')
    i0, i1 = M._invs(secs0[M._sec(ents0, M.SEC_INV)]), M._invs(secs1[M._sec(ents1, M.SEC_INV)])
    b0_, _ = sd._broken(i0)
    b1_, _ = sd._broken(i1)
    if {p['id'] for p in b1_} - {p['id'] for p in b0_}:
        bad.append('doctor_broken:' + ','.join(sorted({p['id'] for p in b1_} - {p['id'] for p in b0_})))
    r0, raws0, proj0 = sgv0
    COUNT['sv'] += 1
    if (full_check and COUNT['sv'] % 2 == 1) or COUNT['sv'] % 10 == 1:
        COUNT['sg_full_reads'] += 1
        r1, raws1, proj1 = sg_view(b1)
    else:
        s1 = sg.fl.Save(b1)
        raws1 = {rec[sg.K_REC_ID] & U: sg._record_raw(rec) for rec in sg.fl.payload(s1.text(sg.SEC_VEH), sg.SEC_VEH)[sg.K_RECORDS]}
        return bad, raws1
    if r1.get('problem') != r0.get('problem'):
        bad.append('sg_problem:%s' % r1.get('problem'))
    if proj1[:len(proj0)] != proj0 or len(proj1) != len(proj0) + n:
        diff = [i for i, (x, y) in enumerate(zip(proj0, proj1)) if x != y]
        bad.append('sg_vehicles_differ:%d->%d:%s' % (len(proj0), len(proj1), diff[:3]))
    if r1.get('freeSpots') != r0.get('freeSpots'):
        bad.append('sg_free_spots:%s->%s' % (r0.get('freeSpots'), r1.get('freeSpots')))
    return bad, raws1


class Run:
    def __init__(self, name):
        self.name = name
        self.n = collections.Counter()
        self.refused = collections.Counter()
        self.unexpected_refusals = []
        self.bad = []
        self.info = collections.Counter()
        self.lines = []

    def log(self, **x):
        self.lines.append(x)


def one_tune(R, b0, item, st0, sgv0, doc0, c, o, cat, expect_refuse=False, step2=False):
    text = tune_text('%08x' % c['key'], o) if 'raw' not in o else '%08x|%s' % (c['key'], o['raw'])
    R.n['builds'] += 1
    R.n['builds:' + cat] += 1
    try:
        b1, log = send_tunes(R, b0, item, [text])
    except M.SaveError as e:
        code = str(e) or 'SaveError'
        R.refused['%s:%s' % (cat, code)] += 1
        if not expect_refuse:
            why = None
            if o.get('f') or o.get('d') or o.get('t'):
                try:
                    ce.plan(c['parts'], c['model'], c['kind'], o.get('f') or [], o.get('d') or [], o.get('t'), c['factory'])
                except ValueError as v:
                    why = str(v)
            R.unexpected_refusals.append({'save': R.name, 'cat': cat, 'code': code, 'plan_why': why, 'mid': c['mid'], 'kind': c['kind'],
                                          'tune': text})
        R.log(cat=cat, mid=c['mid'], kind=c['kind'], out='refused', code=code, exp=expect_refuse)
        return None
    except Exception as e:                       # a crash of ours: the worst case
        R.bad.append({'save': R.name, 'cat': cat, 'mid': c['mid'], 'what': 'exception', 'err': '%s: %s' % (type(e).__name__, e),
                      'trace': traceback.format_exc()[-800:], 'tune': text})
        R.log(cat=cat, mid=c['mid'], out='exception')
        return None
    if expect_refuse:
        R.bad.append({'save': R.name, 'cat': cat, 'mid': c['mid'], 'what': 'written_but_must_be_refused', 'tune': text})
    st1 = state(b1)
    bad, raws1 = save_rules(b0, b1, st0, st1, {c['key']}, [], sgv0, full_check=not cat.startswith('rnd'))
    rec1 = next(r for r in st1['recs'] if r['key'] == c['key'])
    after = parts_of(rec1)
    bad += car_rules(c, c['parts'], after, o)
    sbad, info = sg_rules(c['model'], c['parts'], after, (raws1 or {}).get(c['key']), sgv0[1].get(c['key']))
    bad += sbad
    R.info.update(info)
    COUNT['doc'] += 1
    if (not cat.startswith('rnd') and COUNT['doc'] % 2 == 1) or COUNT['doc'] % 10 == 1:
        R.n['doctor_scans'] += 1
        ok1, ids1 = doctor_ids(b1)
        if not ok1 or set(ids1) - set(doc0):
            bad.append('doctor_new:' + ','.join(sorted(set(ids1) - set(doc0))[:4]))
    rows = (log[-1] or {}).get('partRows') if log else None
    R.n['written'] += 1
    R.n['written:' + cat] += 1
    R.info['len_growth:%s' % min(10, max(-10, (len(after) - len(c['parts'])) // 8 * 8))] += 1
    R.info['max_parts_seen'] = max(R.info['max_parts_seen'], len(after))
    if bad:
        R.bad.append({'save': R.name, 'cat': cat, 'mid': c['mid'], 'kind': c['kind'], 'what': bad, 'tune': text})
    R.log(cat=cat, mid=c['mid'], kind=c['kind'], out='written', bad=bad, parts=[len(c['parts']), len(after)], rows=rows)
    if step2:
        two(R, b1, c, o, after, cat)
    return b1


item_of_save = {}


def two(R, b1, c, o, after, cat):
    """On the written save: the same tune again changes nothing; then every part of another car off again."""
    item1 = dict(item_of_save[R.name])          # a tune does not change the list's count: the same item
    st1, cars1 = cars_of(b1)
    c1 = next((x for x in cars1 if x['key'] == c['key']), None)
    if c1 is None:
        R.bad.append({'save': R.name, 'cat': cat, 'mid': c['mid'], 'what': 'car_not_tunable_after_write'})
        return
    again = {k: v for k, v in o.items() if k in ('f', 't')}
    if again:
        try:
            b2, _ = send_tunes(R, b1, item1, [tune_text('%08x' % c['key'], again)])
            p2 = parts_of(next(r for r in state(b2)['recs'] if r['key'] == c['key']))
            R.n['again'] += 1
            if p2 != after:
                R.bad.append({'save': R.name, 'cat': cat, 'mid': c['mid'], 'what': 'same_tune_again_changed_parts',
                              'n': [len(after), len(p2)]})
        except M.SaveError as e:
            R.refused['again:%s' % e] += 1
    foreign = [w for w in o.get('f') or () if c['model'] not in OWNERS.get(w, ()) and w not in c1['factory'] and w in after]
    if foreign:
        try:
            b3, _ = send_tunes(R, b1, item1, [tune_text('%08x' % c['key'], {'d': foreign})])
            p3 = parts_of(next(r for r in state(b3)['recs'] if r['key'] == c['key']))
            R.n['off_again'] += 1
            left = set(foreign) & set(p3)
            fac = {place(p): p for p in c1['factory'] if place(p)}
            back = [w for w in foreign if place(w) in fac and fac[place(w)] not in p3]
            two_ = ce.doubled(p3) - ce.doubled(c['parts'])
            if left or back or two_:
                R.bad.append({'save': R.name, 'cat': cat, 'mid': c['mid'], 'what': 'off_again', 'left': hx(left), 'factory_missing': len(back),
                              'two': sorted(two_)})
        except M.SaveError as e:
            R.refused['off_again:%s' % e] += 1


def one_pick(R, b0, item, st0, sgv0, doc0, m, o, cat, expect_refuse=False):
    text = tune_text(m['id'], o)
    R.n['picks'] += 1
    R.n['picks:' + cat] += 1
    e = nv.pick_entry(text)
    try:
        b1, log = send(b0, item, picks=[text])
    except M.SaveError as x:
        R.refused['pick:%s:%s' % (cat, x)] += 1
        if not expect_refuse:
            R.unexpected_refusals.append({'save': R.name, 'cat': 'pick:' + cat, 'code': str(x), 'id': m['id'], 'kind': nv.body_kind(m),
                                          'entry': None if e is None else (e.get('refused') or 'ok'), 'pick': text})
        return None
    except Exception as x:
        R.bad.append({'save': R.name, 'cat': 'pick:' + cat, 'what': 'exception', 'err': '%s: %s' % (type(x).__name__, x),
                      'trace': traceback.format_exc()[-800:], 'pick': text})
        return None
    if expect_refuse:
        R.bad.append({'save': R.name, 'cat': 'pick:' + cat, 'what': 'written_but_must_be_refused', 'pick': text})
    st1 = state(b1)
    bad, raws1 = save_rules(b0, b1, st0, st1, set(), [text], sgv0, full_check=True)
    new = st1['recs'][-1]
    after = parts_of(new)
    base = [p & U for p in m['build']['parts']]
    c = {'model': m['hash'], 'kind': nv.body_kind(m), 'factory': base, 'mid': m.get('base') or m['id'], 'parts': base}
    # a new car: its catalog build with the options; the build itself may lose tracker words and get a plate design (pick rules)
    # what _add_phone_cars writes: the entry's build less OMITTED_PART and the plate_text words (0.8.3)
    written = lambda ps: nv._no_plate_words([p & U for p in ps if (p & U) != nv.OMITTED_PART])      # noqa: E731
    want = written((e or {}).get('build', {}).get('parts', ()))
    if e is not None and after != want:
        bad.append('pick_parts_not_entry:%d/%d' % (len(after), len(want)))
    bad += car_rules(dict(c, factory=written(base)), written(base), after, o, m['hash'], nv.body_kind(m))
    sbad, info = sg_rules(m['hash'], base, after, (raws1 or {}).get(new['key']), None)
    bad += sbad
    R.info.update({'pick_' + k: v for k, v in info.items()})
    ok1, ids1 = doctor_ids(b1)
    if not ok1 or set(ids1) - set(doc0):
        bad.append('doctor_new:' + ','.join(sorted(set(ids1) - set(doc0))[:4]))
    R.n['picks_written'] += 1
    if bad:
        R.bad.append({'save': R.name, 'cat': 'pick:' + cat, 'id': m['id'], 'what': bad, 'pick': text})
    R.log(cat='pick:' + cat, id=m['id'], out='written', bad=bad)
    return b1


def pick_options(rnd, m, how):
    c = {'model': m['hash'], 'kind': nv.body_kind(m), 'factory': [p & U for p in m['build']['parts']], 'mid': m.get('base') or m['id'],
         'parts': [p & U for p in m['build']['parts']], 'e': m}
    return build(rnd, c, how), c


def run_save(path, seed, n_random, fixed):
    name = os.path.basename(path)
    R = Run(name)
    b0 = open(path, 'rb').read()
    t0 = time.time()
    item = phone_item(b0)
    item_of_save[name] = item
    st0, cars = cars_of(b0)
    sgv0 = sg_view(b0)
    ok0, doc0 = doctor_ids(b0)
    R.info['rows'] = st0['rows']
    R.info['tunable_cars'] = len(cars)
    rnd = random.Random('%d %s' % (seed, name))
    no_model = [c for c in cars if c['mid'] is None]
    good = [c for c in cars if c['mid'] is not None and c['rows'] == 1]
    R.info['cars_no_model'] = len(no_model)
    if fixed:
        # 1. every car: its own parts, other cars' parts, the extremes, the finish, and the bad ones
        order = sorted(good, key=lambda c: rnd.random())
        fixed_cars, seen_k = [], set()
        for c in order:                              # one car of every kind first, then the rest up to --cars
            if c['kind'] not in seen_k:
                fixed_cars.append(c)
                seen_k.add(c['kind'])
        fixed_cars += [c for c in order if c not in fixed_cars][:max(0, (A.cars or len(good)) - len(fixed_cars))]
        fixed_cars = fixed_cars[:A.cars or len(fixed_cars)]
        if A.kinds:                                  # only cars of these kinds, one of each model
            seen_m = set()
            fixed_cars = [c for c in good if c['kind'] in A.kinds.split(',') and c['model'] not in seen_m and not seen_m.add(c['model'])]
            R.info['special_cars'] = len(fixed_cars)
        for c in fixed_cars:
            for how in ('own', 'foreign', 'mixed', 'max64', 'allplaces', 'body', 'wheels', 'finish'):
                o = build(rnd, c, how)
                if not o:
                    R.n['empty:' + how] += 1
                    continue
                one_tune(R, b0, item, st0, sgv0, doc0, c, o, 'fixed:' + how, step2=how in ('foreign', 'max64', 'body'))
            for why in BAD:
                o = bad_build(rnd, c, why)
                if o is None:
                    continue
                one_tune(R, b0, item, st0, sgv0, doc0, c, o, 'bad:' + why, expect_refuse=True)
        for c in no_model:                          # a car whose model no list knows: refused
            one_tune(R, b0, item, st0, sgv0, doc0, c, {'f': [WORDS_BY_PLACE['spoiler'][0]]}, 'no_model', expect_refuse=True)
        # 2. several cars at once (the page sends every changed car in one Prepare)
        if len(good) >= 3:
            group = rnd.sample(good, min(6, len(good)))
            opts = [(c, build(rnd, c, 'mixed')) for c in group]
            opts = [(c, o) for c, o in opts if o]
            texts = [tune_text('%08x' % c['key'], o) for c, o in opts]
            R.n['batch'] += 1
            try:
                b1, _ = send_tunes(R, b0, item, texts)
                st1 = state(b1)
                bad, raws1 = save_rules(b0, b1, st0, st1, {c['key'] for c, _ in opts}, [], sgv0, full_check=True)
                for c, o in opts:
                    after = parts_of(next(r for r in st1['recs'] if r['key'] == c['key']))
                    bad += car_rules(c, c['parts'], after, o)
                    bad += sg_rules(c['model'], c['parts'], after, raws1.get(c['key']), sgv0[1].get(c['key']))[0]
                if bad:
                    R.bad.append({'save': name, 'cat': 'batch', 'what': bad})
                R.n['batch_written'] += 1
            except M.SaveError as e:
                R.refused['batch:%s' % e] += 1
                R.unexpected_refusals.append({'save': name, 'cat': 'batch', 'code': str(e), 'cars': len(texts)})
        # 3. new cars (picks) of every kind, own parts and parts of other cars, while the list has room
        if A.picks and item.get('room', 0) > 0:
            offer = [m for m in CAT['offer'].values() if not CAT['withheld'].get(m['id'])]
            by_kind = collections.defaultdict(list)
            for m in offer:
                by_kind[nv.body_kind(m)].append(m)
            owned = {r['model'] for r in st0['recs']}
            for k in sorted(by_kind):
                free = [m for m in by_kind[k] if m['hash'] not in owned]
                for m in rnd.sample(free, min(1, len(free))):
                    for how in ('own', 'foreign', 'max64'):
                        o, c = pick_options(rnd, m, how)
                        o = {x: v for x, v in o.items() if x in ('f', 't')}
                        if o:
                            one_pick(R, b0, item, st0, sgv0, doc0, m, o, k + ':' + how)
            for mid in sorted(CAT['withheld'])[:4]:   # a model the list withholds (no wheels ...): no pick
                one_pick(R, b0, item, st0, sgv0, doc0, {'id': mid, 'hash': 0, 'build': {'parts': []}}, {'f': [WORDS_BY_PLACE['spoiler'][0]]},
                         'withheld', expect_refuse=True)
    # 4. random builds with a fixed seed
    kinds = ['own', 'foreign', 'mixed', 'max64', 'allplaces', 'body', 'wheels', 'finish', 'foreign', 'mixed']
    for i in range(n_random):
        if not good:
            break
        c = rnd.choice(good)
        if rnd.random() < .08:
            why = rnd.choice(BAD)
            o = bad_build(rnd, c, why)
            if o is not None:
                one_tune(R, b0, item, st0, sgv0, doc0, c, o, 'rnd_bad:' + why, expect_refuse=True)
                continue
        how = rnd.choice(kinds)
        o = build(rnd, c, how)
        if not o:
            R.n['rnd_empty'] += 1
            continue
        one_tune(R, b0, item, st0, sgv0, doc0, c, o, 'rnd:' + how, step2=rnd.random() < .1)
    R.info['seconds'] = int(time.time() - t0)
    return R


def _files():
    """[(name, path)]: the NN_ files of the saves dir, else the test data saves of engine/testdata (vehicles, learn)."""
    if A.saves:
        out = [(f, os.path.join(A.saves, f)) for f in sorted(os.listdir(A.saves)) if re.match(r'\d\d_', f)]
        if A.only:
            out = [x for x in out if x[0][:2] in A.only.split(',')]
        return out
    td = os.path.join(A.engine, 'testdata')
    out = [('%s_%s' % (d, f), os.path.join(td, d, f)) for d in ('vehicles', 'learn') if os.path.isdir(os.path.join(td, d))
           for f in sorted(os.listdir(os.path.join(td, d))) if f.endswith('.dat')]
    return out[:A.files] if A.files else out


def main():
    if A.out:
        os.makedirs(A.out, exist_ok=True)
    files = _files()
    per = -(-A.n // max(1, len(files)))
    kinds, total = collections.Counter(), collections.Counter()
    for f, path in files:
        R = run_save(path, A.seed, per, A.fixed)
        R.info.update({k: v for k, v in COUNT.items()})
        for x in R.bad:
            what = x.get('what')
            for w in (what if isinstance(what, list) else [what]):
                kinds[str(w).split(':')[0] if str(w).startswith('sg_slot_two_words') else str(w)] += 1
        total['builds'] += R.n['builds']
        total['written'] += R.n['written']
        total['bad'] += len(R.bad)
        if A.out:
            out = {'save': f, 'n': R.n, 'refused': R.refused, 'unexpected_refusals': R.unexpected_refusals, 'bad': R.bad, 'info': R.info}
            json.dump(out, open(os.path.join(A.out, f + '.json'), 'w', encoding='utf-8'), indent=1, default=str)
            with open(os.path.join(A.out, f + '.lines.jsonl'), 'w', encoding='utf-8') as fh:
                for x in R.lines:
                    fh.write(json.dumps(x, default=str) + '\n')
        print('%s: builds %d written %d picks %d/%d refused %d unexpected %d BAD %d (%ds)' % (
            f, R.n['builds'], R.n['written'], R.n['picks_written'], R.n['picks'], sum(R.refused.values()), len(R.unexpected_refusals), len(R.bad),
            R.info['seconds']), flush=True)
        for x in R.bad[:3]:
            print('   BAD', str({k: v for k, v in x.items() if k != 'trace'})[:300], flush=True)
    print('\n%d saves, %d builds, %d written; bad: %d %s' % (len(files), total['builds'], total['written'], total['bad'], dict(kinds)))
    for k in ('exception', 'written_but_must_be_refused', 'sg_slot_two_words'):
        print('%s %s: %d' % ('FAIL' if kinds.get(k) else 'ok  ', k, kinds.get(k, 0)))
    ok = bool(files) and total['builds'] > 0 and not total['bad']
    print('%d passed, %d failed' % (int(ok), int(not ok)))
    sys.exit(0 if ok else 1)

if __name__ == '__main__':
    main()
