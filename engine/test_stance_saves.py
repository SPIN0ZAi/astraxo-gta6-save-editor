# -*- coding: utf-8 -*-
# Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
"""The Stance card's words (Trial, 2026-12-16) written the normal way (car_editor.plan through neon_vehicles.tune_cars, option f=)
on real saves of this PC, read back with our reader and with Save Garage's (engine/sgx/garage.py record_words, record_tlvs),
and taken back again. Saves are read only: every change is in memory, nothing is written to disk; no PS5, no network.

    python -I -X utf8 engine\\test_stance_saves.py [list.json] [--max N]

list.json: {any: [path, ...]} (the save study's list); else the saves test_car_editor.py reads. At least 100 saves are needed."""
import json, random, struct, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import car_editor as ce, money, neon_vehicles as nv          # noqa: E402
from sgx import garage as sg                                  # noqa: E402

OK = BAD = 0
FAILS = []


def check(x, what, extra=None):
    global OK, BAD
    if x:
        OK += 1
    else:
        BAD += 1
        if len(FAILS) < 25:
            FAILS.append('%s %s' % (what, '' if extra is None else str(extra)[:300]))


def read(b):
    _, secs, _, _, _, ii, iv = nv._sections(b)
    return nv._state(secs[ii], secs[iv])


def files(argv):
    lst = next((a for a in argv if a.endswith('.json')), None)
    if lst:
        d = json.load(open(lst, encoding='utf-8'))
        out = sorted({p for v in d.values() for p in v})
        return [Path(p) for p in out if Path(p).is_file()]
    import test_car_editor
    return test_car_editor.saves()


def tail(raw):
    """Everything of a record but its word list: the head (spec, model, number) and every TLV after the words."""
    t = sg.record_tlvs(raw)
    return None if t is None else (raw[16:26], [(tag, flag, raw[o:o + n]) for tag, o, n, flag in t if not (tag == 1 and o == 38)])


def main(argv):
    mx = int(argv[argv.index('--max') + 1]) if '--max' in argv else 10 ** 9
    too_many = [0]                                          # join 2026-12-16: tunes over 211 words a car (see below)
    data = json.load(open(HERE / 'neon' / 'stance.json', encoding='utf-8'))
    by = {}
    for w, (p, k, *h) in data['steps'].items():
        if not p.startswith('suspension') or h:                  # heights: only the proven ones, as the card offers
            by.setdefault(p, []).append(int(w, 16))
    rnd = random.Random(16)
    used_files = cars = undone = undone_bytes = reordered = clashed = fac_kept = to_factory = 0
    skipped, fac_list = [], []
    models, per_place, why_not = set(), {}, {}
    for f in files(argv):
        if used_files >= mx:
            break
        try:
            b = f.read_bytes()
            st = read(b)
        except Exception:
            continue
        if st['why'] == 'layout' or not st['recs']:
            continue
        used_files += 1
        keys = set(st['row_keys'])
        for rec in st['recs'][:6]:
            if nv._model_id(rec['model']) is None or not nv._tunable(rec, keys):
                continue
            parts = [p & 0xffffffff for p in nv._parts_of(rec['blob'])]
            r = next(x for x in range(st['rows']) if st['row_keys'][x] == rec['key'])
            e, factory = nv._factory_of(rec, nv._row_preset(st, r))
            factory = [p & 0xffffffff for p in factory]
            kind = nv.car_kind(e, rec['model'])
            put, places = [], []
            # one height kind a car: for both axles, or front and rear (the two clash, car_editor._clash)
            want = ['suspension'] if rnd.random() < 0.5 else ['suspension_front', 'suspension_rear']
            for k in ('rim_size', 'size', 'width', 'spacing', 'camber', 'rim_offset'):
                both, front, rear = 'wheel_%s' % k, 'wheel_%s_front' % k, 'wheel_%s_rear' % k
                want += [both] if rnd.random() < 0.5 or not (by.get(front) or by.get(rear)) else [front, rear]
            for p in want:
                ws = [w for w in by.get(p, []) if w not in parts]
                rnd.shuffle(ws)
                for w in ws[:4]:
                    others = [x for x in parts if ce.place_of(x) not in places]
                    if not any(ce._clash(p, q) for q in places) and ce.may(rec['model'], kind, w, others, factory) is None:
                        put.append(w), places.append(p)
                        break
            if not put:
                continue
            # join 2026-12-16 (cars-fit): at most 211 words a car (car_editor.MAX_WORDS). A '90 Elegy with 209 can not take ten
            # new stance places: the engine must refuse that tune, then the test puts on fewer words
            try:
                ce.plan(parts, rec['model'], kind, put, (), None, factory)
            except ValueError as y:
                if str(y) == 'too_many':
                    over = '%08x|f=%s' % (rec['key'], ','.join('%08x' % w for w in put))
                    try:
                        nv.tune_cars(b, [over])
                        check(False, 'a tune over 211 words a car is refused', (f.name, over[:40]))
                    except money.SaveError as x:
                        check(str(x) == 'not_in_catalog', 'a tune over 211 words a car is refused', (f.name, str(x)))
                    too_many[0] += 1
                    while put and len(put) + len(parts) > ce.MAX_WORDS:
                        put.pop(), places.pop()
                    if not put:
                        continue
            tune = '%08x|f=%s' % (rec['key'], ','.join('%08x' % w for w in put))
            try:
                new, log = nv.tune_cars(b, [tune])
            except money.SaveError as x:
                why_not[str(x)] = why_not.get(str(x), 0) + 1
                if str(x) == 'car_rows_changed':            # rows the writer will not touch: a skip, counted and listed, not a pass
                    skipped.append((f.name, '%08x' % rec['model'], str(x)))
                else:
                    check(False, 'a stance tune is written', (f.name, str(x)))
                continue
            st2 = read(new)
            raw1, raw2 = rec['blob'], st2['by_key'][rec['key']]['blob']
            got = [p & 0xffffffff for p in nv._parts_of(raw2)]
            plan = ce.plan(parts, rec['model'], kind, put, (), None, factory)[0]
            check(got == plan and all(w in got for w in put), 'our reader: the words are on as plan says', (f.name, rec['key']))
            sgw = sg.record_words(raw2)
            check(sgw is not None and [w & 0xffffffff for w in sgw] == got, 'Save Garage reader: the same words', (f.name, rec['key']))
            check(tail(raw1) is not None and tail(raw1) == tail(raw2), 'nothing else in the record changed', (f.name, rec['key']))
            check(all(a['blob'] == z['blob'] for a, z in zip(st['recs'], st2['recs']) if a['key'] != rec['key']) and len(st['recs']) == len(st2['recs']),
                  'every other car is byte for byte the same', f.name)
            check(len(raw2) == len(raw1) + 4 * (len(got) - len(parts)) and struct.unpack_from('<I', raw2)[0] == len(raw2), 'the record length is right')
            # the build the engine reads for this car stays the same with the stance words on (_closest_build leaves them out)
            r2 = next(i for i in range(st2['rows']) if st2['row_keys'][i] == rec['key'])
            fac_after = [p & 0xffffffff for p in nv._factory_of(st2['by_key'][rec['key']], nv._row_preset(st2, r2))[1]]
            check(fac_after == factory, 'the factory build read after the stance words is the same', (f.name, '%08x' % rec['model']))
            cars += 1
            models.add(rec['model'])
            for p in places:
                per_place[p] = per_place.get(p, 0) + 1
            # back: each place's old word again (f=), or off where it had none (d=): the record's bytes are the old ones
            # (a word for both axles takes off the car's word of one axle, and the other way round: that one comes back too)
            back_f = [x for x in parts if x not in got]
            back_d = [w for w in got if w not in parts and ce.place_of(w) not in {ce.place_of(x) for x in back_f}]
            if set(back_d) & set(factory):
                fac_kept += 1                               # a factory word the record lacked: the editor never takes those off (plan 'factory')
                fac_list.append((f.name, '%08x' % rec['model'], ['%08x' % w for w in set(back_d) & set(factory)]))
                continue
            t2 = '%08x' % rec['key'] + ('|f=' + ','.join('%08x' % w for w in back_f) if back_f else '') + ('|d=' + ','.join('%08x' % w for w in back_d) if back_d else '')
            try:
                b3, _ = nv.tune_cars(new, [t2])
            except money.SaveError as x:
                kind_why = ''
                try:
                    ce.plan(got, rec['model'], kind, back_f, back_d, None, factory)
                except ValueError as y:
                    kind_why = str(y)
                st2b = read(new)                                # what the engine reads as the build now (it reads it from the words)
                r2 = next(i for i in range(st2b['rows']) if st2b['row_keys'][i] == rec['key'])
                fac2 = [p & 0xffffffff for p in nv._factory_of(st2b['by_key'][rec['key']], nv._row_preset(st2b, r2))[1]]
                try:
                    ce.plan(got, rec['model'], kind, back_f, back_d, None, fac2)
                    why2 = ''
                except ValueError as y:
                    why2 = str(y)
                check(False, 'taken back', (f.name, str(x), kind_why, 'with the build read again:', why2 or 'ok',
                                            'build changed: %s' % (sorted(set(fac2) ^ set(factory))[:4] and [(ce.place_of(w), '%08x' % w, w in fac2) for w in sorted(set(fac2) ^ set(factory))][:6])))
                continue
            raw3 = read(b3)['by_key'][rec['key']]['blob']
            w1, w3 = [p & 0xffffffff for p in nv._parts_of(raw1)], [p & 0xffffffff for p in nv._parts_of(raw3)]
            # the same words and the same rest of the record; the order of the words is the old one unless a word for both axles
            # had taken off a word of one axle (it comes back at another place in the list): counted apart, not hidden
            # d= takes a place back to the car's factory word when the factory build has one (car_editor.plan): a record that had
            # none there gets the factory word. That is the editor's rule, checked here as such and counted
            extra, fwords = set(w3) - set(w1), set(factory)
            if extra and extra <= fwords and not set(w1) - set(w3) and tail(raw1) == tail(raw3):
                to_factory += 1
                continue
            check(sorted(w1) == sorted(w3) and tail(raw1) == tail(raw3), 'undo gives the old words and the old rest of the record', (f.name, rec['key'], 'lost', [(ce.place_of(x), '%08x' % x) for x in set(w1) - set(w3)], 'extra', [(ce.place_of(x), '%08x' % x) for x in set(w3) - set(w1)], 'tail', tail(raw1) == tail(raw3)))
            undone += raw3 == raw1
            reordered += raw3 != raw1 and sorted(w1) == sorted(w3)
            clashed += any(ce.place_of(x) not in places for x in parts if x not in got)
            undone_bytes += b3 == b

    print('-- stance words on real saves: %d cars of %d models in %d saves; undone to the same record bytes %d (same words in another order %d; '
          'a word of one axle had been taken off by one for both %d), to the same save bytes %d; not written %s'
          % (cars, len(models), used_files, undone, reordered, clashed, undone_bytes, why_not))
    print('   per place:', ', '.join('%s %d' % kv for kv in sorted(per_place.items())))
    print('   taken off with d=: back to the factory word the record did not have (the editor\'s rule): %d' % to_factory)
    print('   not taken back: the word put on was the factory word of a place the record had empty: %d %s' % (fac_kept, fac_list[:20]))
    print('   skipped (not written, car_rows_changed): %d %s' % (len(skipped), skipped[:20]))
    print('   tunes over 211 words refused, then fewer words put on: %d' % too_many[0])
    check(reordered <= clashed, 'every change of order comes from an axle word taken off', (reordered, clashed))
    check(used_files >= 100, 'at least 100 saves', used_files)
    check(len(models) >= 40, 'many models', len(models))
    bikes = ce._bike_words()[0] - ce._not_bikes()
    for p in by:
        if all(w in bikes for w in by[p]):
            continue                                        # bike only (wheel_rim_size_front: the Sanchez): on a bike when one comes
        check(per_place.get(p, 0) > 0, 'every stance place written at least once: ' + p, per_place.get(p, 0))
    for x in FAILS:
        print('    FAIL', x)
    print('test_stance_saves: %d passed, %d failed' % (OK, BAD))
    return 1 if BAD else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
