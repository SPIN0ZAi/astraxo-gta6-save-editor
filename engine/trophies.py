# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-12. This is a modified version, not the official Save Garage;
# NotHGM does not make, check or support it. See NOTICE.md.
"""Trophies by name (Trial, 2026-12-10): the 55 trophies of the game, what this save has done for each, and the save
progress behind 11 of them.

    read(b)         every trophy with its state in save b; reads only
    apply(b, ids)   the progress behind the chosen trophies, up to what a finished game has -> (new bytes, log)

The list (names, grades, what to do) is Save Garage's trophydata.py by NotHGM (GPL-3.0, engine/sgx, copied unchanged).
The writing is done by writers that exist: Save Garage's modules, Whiteshark's (engine/contrib) and our Gold medals.
Only Stick Fiddler has a few lines of its own here (_stick), because the line Save Garage uses for it does not give it.

The editor sets the PROGRESS. The trophy itself is given by the game, on the PS5; nothing here writes a trophy, the
save's own trophy marks (below) or anything outside the save.

THE SAVE'S OWN TROPHY MARKS (found 2026-12-10)
  Section 3000010d holds a set of 54 records (348d4be2) that follows the console profile. Save Garage took it for the
  trophy list without names. It is in the order of the trophy list without the Platinum: AWARDS below. Checked on 583
  saves on this PC (the same order in every one):
    Whip It Good        226 saves with 100 or more base vehicles: 226 have its mark; 98 is the most without it
    Dime on the Dollar  53 of 53 saves with $250,000 of Marked Bills sold have it, none below (new playthroughs aside)
    Maximum Withdrawal  4 of 4 saves with 5 vaults, 4 vaults is the most without it
    The Shootist        open in the save our Gold medals went into (2026-12-09), there in the next save the game wrote
    Actions Speak Louder / On the Spot / Strangers & Freaks   the open marks count to 497, 9 and 6, for 500, 10 and 8
    the five chapters   each has fewer saves than the one before it
  'given' says what the mark says. It is a mark, not proof: the card "All trophies & challenges" copies the whole set.

PLATINUM ("Vice Got a Price!")
  It has no mark of its own: 'given' is True when all 54 are. As those can be copied in, it reads 'done' only when the
  11 that can be set are done by their progress as well; marked without them it reads 'partial' (the page: marked as
  yours, not done yet). The game gives it when it has given every other trophy.

WHAT THE MARKS SAY ABOUT SAVE GARAGE'S 12
  * Stick Fiddler ("Finish any one arcade game"): its line counts games STARTED. 375 saves have 2 or more started and no
    mark; the one real playthrough with a FINISHED game has it. So the state here is the count of finished games
    (numarcadegametypescompleted), and _stick writes a finished game.
  * Fair Game ("Hunt a unique animal for Bret"): its line counts finished target decks. Two players have a finished deck
    and no mark; the marks come with a legendary animal sold to Bret. Filling the decks would not give it, so it is not
    offered (reason 'hunt').
  * Positive Mental Attitude: there are 18 spots; the line is full at 15. Done here means all 18 (2 of 2 saves with 18
    have the mark; none of our saves has 8 to 17, so where exactly it comes is not known).

THE GOODTIME STATE ("Reveal every region of the map")
  With the whole map open there is nothing left to walk into, so the game may never give it. Here the map is opened but
  for one named region (Save Garage's fog.py, 'leave'), every other named region is marked visited, and the player
  goes into the one left. The region's own cells are not known, so about 90 to 160 small parts around it stay covered
  as well ('leaves'); the PS5 report in fog.py (the trophy came on entering the region) is from an older version that
  opened those. The region left is fog.py's choice: in all 413 saves on this PC that have one it is an island group
  (Saint Attaway Islands 382, Zephyr Islands 25, Frampton Islands 6: a boat or an aircraft, maybe only later in the
  story); 'island' says so, and the page has other words for a region on land. After the edit the state is 'ready',
  not 'done'. A save with every named region on the map has none to leave: 'blocked', apply refuses with 'map_open'.
  A map section fog.py does not know (its 'problem': another version, a region listed twice) reads 'unknown', and
  apply refuses with 'layout'.

EARN CASH, NOT KUDOS
  The races line writes the race counters and the game's own race results (activities2, THE GAME'S RACE RECORDS). The
  results go only into race areas the game has made already; a save without some of them gets fewer results, or the
  counters alone. Save Garage's PS5 report ('sg') was with the results, so such a save says 'open' and note 'onerace'
  (the game may give it after one race won); apply's log names the race areas left out ('skipped').

PROOF (what we know, per trophy; the page says it in words)
  seen   a save the game wrote after this edit has the mark      open   nobody has shown it yet
  rule   real saves have the mark from exactly this number       all    saves with all of them have the mark
  sg     Save Garage writes that the trophy came on a PS5        leave  the same, with an older version of this edit
  ('rule' and 'all' come from play: the mark has not been seen after the edit yet)

A trophy the editor can set is done only when its progress is; its mark alone is not (the page keeps its button). The
Platinum is done only with those 11 (PLATINUM above).

Errors: TrophyError, nothing is written: 'unknown_trophy', 'not_settable', 'layout' (the save is not laid out as the
writer knows it), 'map_open' (The Goodtime State: no region is left to walk into), 'verify_failed' (a check after
writing did not pass), 'failed'. e.detail names the trophy.
"""
import json

import money

# the order of the trophy list without the Platinum = the order of the records in the save
AWARDS = (
    ('just_like_paradise', 0xaf850e8d), ('paradise_lost', 0xbd49aa16), ('tits_ass_drug_money', 0x21257204),
    ('vice_city_baby', 0x13a0d6fb), ('top_of_the_world_ma', 0x45cb3b4f), ('you_gotta_know', 0x36399c2c),
    ('trust', 0xd88de0da), ('break_the_bank', 0xcadb4575), ('family_matters', 0xfd1ba9f1), ('dwnfall', 0x3c690b8e),
    ('hi_jacked', 0x2241d73c), ('snow_storm', 0xcabd2838), ('a_long_road', 0x8b8e2c87), ('cunning_stunts', 0xbf719465),
    ('master_of_none', 0x2778e472), ('the_shootist', 0x15884091), ('top_fun', 0x62ebdb5b),
    ('earn_cash_not_kudos', 0xf92507cb), ('baited_my_tackle', 0x44ae9ee1), ('stick_fiddler', 0x71df7942),
    ('road_to_rehabilitation', 0xd6a01a0d), ('this_was_no_boat_accident', 0x0918fefe), ('the_lone_rider', 0xea51c170),
    ('strangers_and_freaks', 0x69dc408b), ('supply_and_demand', 0x9c9825fe), ('spin_on_this', 0x8dff08cc),
    ('positive_mental_attitude', 0x8450c383), ('fair_game', 0xcbe6d2ae), ('dont_touch_my_deck', 0x6a1d0f1c),
    ('you_wainker', 0xad7995d4), ('one_last_thing', 0xdda87631), ('hot_together', 0xdcaa0171),
    ('retail_therapy', 0x4be1dfe3), ('whip_it_good', 0x39c83bb0), ('gunslinger', 0xb56d32f8),
    ('catch_me_if_you_can', 0xa3730f04), ('challenging_tank', 0x12ea6df1), ('sneakthief', 0x008ac932),
    ('maximum_withdrawal', 0x5c818122), ('a_classic_blitz_play', 0xca205c52), ('the_goodtime_state', 0x713a950b),
    ('pest_control', 0xaa5d8750), ('in_the_beginning', 0xb8672363), ('capital_offense', 0xd5005c95),
    ('lets_go_bowling', 0xe2c2f81a), ('personal_best', 0xd51b5cc7), ('actions_speak_louder', 0xe37df98c),
    ('bad_luck_i_guess', 0xf13a1508), ('the_truth_is_out_there', 0x01f9b687), ('ten_pin', 0x37bca20c),
    ('dime_on_the_dollar', 0xbf0895b1), ('treat_yo_self', 0x04a5a0ce), ('little_boxes', 0x72cdfd39),
    ('on_the_spot', 0x25e86353))
COUNTED = {'actions_speak_louder': 500, 'on_the_spot': 10, 'strangers_and_freaks': 8}   # marks that count while open
K_PROGRESS, K_PARTS = '$0x7f35e4f5', '$0xa0f018c6'

# the trophies that can be set, in the game's order, and how sure we are (PROOF above)
PROOF = {'cunning_stunts': 'open', 'the_shootist': 'seen', 'top_fun': 'sg', 'earn_cash_not_kudos': 'sg',
         'stick_fiddler': 'open', 'positive_mental_attitude': 'all', 'one_last_thing': 'open', 'whip_it_good': 'rule',
         'maximum_withdrawal': 'rule', 'the_goodtime_state': 'leave', 'dime_on_the_dollar': 'rule'}
IDS = tuple(PROOF)
OURS = {'fair_game': 'hunt'}                     # settable in Save Garage's list, not here, and why
ARCADE_DONE, ARCADE_STARTED = 'numarcadegametypescompleted', 'numarcadegametypesstarted'
ARCADE_ANY, ARCADE_PICK = 'arcadegameany', 'arcadegamesurvivor'
ISLANDS = ('saintattawayislands', 'zephyrislands', 'framptonislands')   # the island groups fog.py may leave covered


class TrophyError(money.SaveError):
    """See the module text. Nothing was written. detail: the trophy's name, when one is to blame."""

    def __init__(self, code, detail=''):
        super().__init__(code)
        self.detail = detail


class _Mods:
    """Save Garage's and the contributed modules, imported when first needed (as the other Trials do)."""

    def __init__(self):
        from sgx import (activities, activities2, challenges, checklist, collectibles2, compendium, discovery, featurelib,
                         fencing, fog, robberies, savedit, trophydata, vehicles_compendium)
        from contrib import activities_complete, stunt_completion
        import neon_medals
        self.med, self.act, self.chal, self.check = activities, activities2, challenges, checklist
        self.coll, self.comp, self.disc, self.fl, self.fence = collectibles2, compendium, discovery, featurelib, fencing
        self.fog, self.rob, self.savedit, self.data, self.cars = fog, robberies, savedit, trophydata, vehicles_compendium
        self.lines, self.stunts, self.gold = activities_complete, stunt_completion, neon_medals


_MODS = []


def _mods():
    if not _MODS:
        _MODS.append(_Mods())
    return _MODS[0]


# ---------------------------------------------------------------- the writers
def _raise(st, fl, base, qual, owner, new, label):
    """Raise one stats row to `new` (never lower it); the row must be there."""
    cur = st.value(base, qual, owner)
    if cur is None:
        raise fl.FeatureError('layout_changed')
    if cur < new:
        st.set(base, qual, new, label, owner)


def _stick(m, b):
    """Stick Fiddler: one arcade game finished, the rows the game moves when it happens (Save Garage's activities2, the
    owner's saves A4 -> A5: completed.survivor and the count of finished games 0 -> 1; the same rows hold in the two
    playthroughs here with a finished game). A game never started is marked started too, with its count and line."""
    fl = m.fl
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    games = [g for g, _ in m.act.ARCADE]
    if st.value(ARCADE_DONE, 0, ARCADE_ANY) is None or any(st.value(r, 0, g) is None for r in ('started', 'completed')
                                                         for g in games + [ARCADE_ANY]):
        raise fl.FeatureError('layout_changed')
    if not any(st.value('completed', 0, g) for g in games):
        st.set('completed', 0, True, 'Arcade game finished', ARCADE_PICK)
        st.set('started', 0, True, 'Arcade game started', ARCADE_PICK)
    st.set('started', 0, True, 'Arcade games: any started', ARCADE_ANY)
    st.set('completed', 0, True, 'Arcade games: any finished', ARCADE_ANY)
    _raise(st, fl, ARCADE_DONE, 0, ARCADE_ANY, sum(1 for g in games if st.value('completed', 0, g)), 'Arcade games finished')
    begun = sum(1 for g in games if st.value('started', 0, g))
    _raise(st, fl, ARCADE_STARTED, 0, ARCADE_ANY, begun, 'Arcade games started')
    _raise(st, fl, m.check.TP, 'arcadegameany', fl.STORY, fl.pct32(st.value(ARCADE_STARTED, 0, ARCADE_ANY), len(games)),
           'Video games, part of 100% completion')
    m.check.refresh_overall(st)
    txt, log = st.apply()
    if not log:
        return b, []
    s.set_text(fl.STATS, txt)
    return s.build(), log


def _left(m, b, r=None):
    """The region The Goodtime State leaves covered: {'key', 'place', 'leaves' (regions and cells that stay covered),
    'island'}, or None when every named region is on the map. r: fog.read(b), when read already."""
    r = r or m.fog.read(b)
    k = r['leaveDefault']
    n = next((x for x in r['namedRegions'] if x['key'] == k), None) if k else None
    return n and {'key': k, 'place': n['name'], 'leaves': 1 + n['keptCovered'], 'island': k in ISLANDS}


def _races(m, b):
    """Earn Cash, Not Kudos (EARN CASH, NOT KUDOS above): (the race areas the races line leaves out in b, because the
    game has not made them yet, by name; whether it has any race result left to write)."""
    rr = m.act._read_records(m.fl.Save(b))
    if rr is None:                                        # no race area can be read: counters only
        return [p[2] for p in m.act.RACE_CONTENT], False
    return [x['label'] for x in rr if not x['present']], any(x['present'] and x['won'] < x['known'] for x in rr)


def _challenges(m, b):
    """One Last Thing: every menu challenge, then the counters. "All trophies & challenges" copies complete challenge
    sets and leaves the counters behind; Save Garage's writer only counts what it completes itself. In every save the
    game wrote, each set's counter is its number of complete challenges and the total is their sum: raised to that."""
    b, log = m.chal.apply(b, {'categories': 'all'})
    fl = m.fl
    r = m.chal.read(b)
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    row, moved = 'challengescompleted', {}
    for q, n in [(int(c['id'], 16), c['done']) for c in r['categories']] + [(0, r['done'])]:
        old = st.value(row, q)
        _raise(st, fl, row, q, fl.STORY, n, 'Challenges completed')
        if st.value(row, q) != old:
            moved[(fl.h(row), q, fl.h(fl.STORY))] = (old, st.value(row, q))
    if not moved:
        return b, log
    _raise(st, fl, m.check.TP, row, fl.STORY, fl.pct32(st.value(row), m.check.BY_KEY['challenges']['of']),
           'Challenges, part of 100% completion')
    m.check.refresh_overall(st)
    txt, more = st.apply()
    s.set_text(fl.STATS, txt)
    chal, follow = m.act.mirror_trackers(s.text(m.chal.SEC), moved)      # the trackers that show the counter follow it
    s.set_text(m.chal.SEC, chal)
    return s.build(), log + more + follow


def _writers(m):
    """{trophy id: (writer(b) -> (bytes, log), the sections it may change)}"""
    stats, chal = m.fl.STATS, m.chal.SEC
    unlocks = (0x6df5d2cf, 0x7f587594)                    # the two unlock lists (explore_trials.UNLOCK_LISTS)
    activity = (stats, chal, m.act.POOLS, m.act.SCRIPT_PERSISTENT) + unlocks
    # this line only: the Races card (contrib.activities_complete) also opens the other lines' menu entries
    line = lambda key: lambda b: m.act.apply(b, {'lines': [key], 'level': 'full', 'unverified_ok': True})
    return {
        'cunning_stunts': (lambda b: m.stunts.apply(b, {'groups': 'all', 'challenges': False, 'basePar': False,
                                                        'fillRecords': False}), (stats, m.disc.SEC)),
        # 1.2.7: the golds also bring the courses' records and the range cheats (engine/neon_medals.py _records)
        'the_shootist': (m.gold.apply, (stats, chal, m.act.POOLS) + unlocks),
        'top_fun': (line('drones'), activity),
        'earn_cash_not_kudos': (line('races'), activity),
        'stick_fiddler': (lambda b: _stick(m, b), (stats,)),
        'positive_mental_attitude': (lambda b: m.med.apply(b, {'spots': 'all', 'character': 'lucia'}), (stats, chal)),
        'one_last_thing': (lambda b: _challenges(m, b), (stats, chal)),
        'whip_it_good': (lambda b: m.cars.apply(b, {'count': 'min'}), (stats, chal, m.comp.SEC)),
        'maximum_withdrawal': (lambda b: m.rob.apply(b, {'lines': ['vaults'], 'vaults': 'large'}), (stats, m.disc.SEC)),
        'the_goodtime_state': (lambda b: m.fog.apply(b, {'leave': _left(m, b)['key']}), (stats, m.fog.SEC)),
        'dime_on_the_dollar': (lambda b: m.fence.apply(b, {'lines': ['markedbills'], 'character': 'lucia'}), (stats, chal))}


# ---------------------------------------------------------------- reading
def _marks(m, b):
    """{trophy id: (given, what an open mark counts or None)}, or {} when the 54 records are not the ones we know."""
    try:
        root = m.fl.payload(m.fl.Save(b).text(m.chal.SEC), m.chal.SEC)
        recs = next(x for x in root[m.chal.K_SETS] if int(x[m.chal.K_SETID]['$data'], 16) == m.chal.AWARD_SET)[m.chal.K_LIST]
        if [int(r[m.chal.K_ID]['$data'], 16) for r in recs] != [h for _, h in AWARDS]:
            return {}
        out = {}
        for (tid, _), r in zip(AWARDS, recs):
            p = r[m.chal.K_PARAM]
            n = len(p[K_PARTS]) if K_PARTS in p else p.get(K_PROGRESS)
            out[tid] = (r[m.chal.K_DONE] is True, n if type(n) is int else None)
        return out
    except Exception:                                     # an early or unknown save: no marks, the rest still shows
        return {}


def _items(m, b, st, tid):
    """The items behind a trophy, where a counter alone can be wrong (an edit raised only one of the two): the lower of
    both counts. (value, of) or None when the counter is enough."""
    if tid == 'stick_fiddler':
        return min(st.value(ARCADE_DONE, 0, ARCADE_ANY),
                   sum(1 for g, _ in m.act.ARCADE if st.value('completed', 0, g))), 1
    if tid == 'one_last_thing':
        r = m.chal.read(b)
        return min(r['done'], st.value('challengescompleted')), 50
    if tid == 'positive_mental_attitude':
        r = m.med.read(b)['meditation']
        return min(r['done'], r['counters']['unique']), r['total']
    if tid in ('earn_cash_not_kudos', 'top_fun'):
        key = 'races' if tid == 'earn_cash_not_kudos' else 'drones'
        x = m.act.READERS[key](st)
        return min(x['done'], st.value(*(('uniqueraceswon',) if key == 'races' else ('droneracesroutescompleted',)))), \
            20 if key == 'races' else x['itemsTotal']
    if tid == 'the_shootist':
        r = m.gold.read(b)
        if r['state'] not in ('locked', 'open'):
            raise TrophyError('layout')
        return min(r['gold'], st.value('shootingrangegoldmedals')), r['all']
    return None


def _state(m, b, st, tid, row):
    """(state, value, of, unit) of a trophy that can be set; state 'unknown' when this save cannot show it."""
    d = row['detail'] or {}
    try:
        got = _items(m, b, st, tid)
    except Exception:
        return 'unknown', None, None, None
    if got is not None:
        v, of = got
        return 'done' if v >= of else 'partial' if v > 0 else 'none', v, of, 'count'
    if row['state'] not in ('done', 'partial', 'none') or d.get('value') is None:
        return 'unknown', None, None, None
    return row['state'], d['value'], d['of'], d.get('unit') or 'count'


def read(b):
    """Every trophy, in the game's order: {'trophies': [...], 'summary': {...}}. Reads only.
    Each: id, name, grade, hidden (a story trophy: the page asks before it shows it), todo (what to do), settable,
    state ('done' | 'ready' (the player's turn in the game) | 'partial' | 'none' | 'unknown'), value, of, unit ('count' | 'dollars' | 'percent'), reason (why it
    cannot be set), proof (how sure we are that the game then gives it), trial, given (the save's own mark, or None).
    The Goodtime State also: place, leaves (what stays covered), island (the place is an island group), blocked
    'mapopen' (the editor cannot help in this save). Earn Cash, Not Kudos may have note 'onerace' (EARN CASH above)."""
    m = _mods()
    try:
        st = m.fl.Stats(m.fl.Save(b).text(m.fl.STATS))
        rows = m.data.read(b)['trophies']
    except Exception:
        raise TrophyError('layout')
    marks, out = _marks(m, b), []
    for x in rows:
        tid = x['id']
        can = tid in PROOF
        given, n = marks.get(tid, (None, None))
        if x['grade'] == 'platinum' and marks:
            given = all(g for g, _ in marks.values())
        row = {'id': tid, 'name': x['name'], 'grade': x['grade'], 'hidden': x['hidden'], 'todo': x['req'], 'settable': can,
               'state': 'done' if given else 'none', 'value': None, 'of': None, 'unit': None,
               'reason': None if can else OURS.get(tid) or x['reason'], 'proof': PROOF.get(tid), 'trial': can, 'given': given}
        if can:
            row['state'], row['value'], row['of'], row['unit'] = _state(m, b, st, tid, x)
            if tid == 'the_goodtime_state' and row['state'] != 'unknown':
                _goodtime(m, b, row, given)
            if tid == 'earn_cash_not_kudos' and row['state'] not in ('done', 'unknown'):
                skipped, more = _races(m, b)
                if skipped or not more:                   # counters only, or not every race result: not what SG saw
                    row['proof'], row['note'] = 'open', 'onerace'
        elif not given and tid == 'a_long_road' and x['detail']:
            row.update(value=x['detail']['value'], of=100, unit='percent', state='partial' if x['detail']['value'] else 'none')
        elif not given and tid in COUNTED and n:
            row.update(value=n, of=COUNTED[tid], unit='count', state='partial')
        out.append(row)
    mine = [r for r in out if r['settable']]
    plat = next((r for r in out if r['grade'] == 'platinum'), None)
    if plat and plat['given'] is True and not all(_finished(r) for r in mine):
        plat['state'] = 'partial'                         # marked, the 11 not all done: not earned (PLATINUM above)
    return {'trophies': out, 'summary': {'total': len(out), 'settable': len(mine),
                                         'settableDone': sum(_finished(r) for r in mine),
                                         'done': sum(_finished(r) for r in out),
                                         'given': sum(r['given'] is True for r in out) if marks else None}}


def _finished(r):
    """Done for the summary and the page (which reads the same state): its state is 'done' and nothing blocks it. One
    the editor can set: by its progress, its mark alone is not proof (THE SAVE'S OWN TROPHY MARKS above); one only the
    game gives: read() says 'done' exactly when the save marks it, the Platinum only with the 11 done too (PLATINUM)."""
    return r['state'] == 'done' and not r.get('blocked')


def _goodtime(m, b, row, given):
    """The Goodtime State's row (THE GOODTIME STATE above), from one reading of the map section."""
    try:
        r = m.fog.read(b)
    except Exception:
        r = {'problem': 'unread'}
    if r['problem']:                                      # a map section we do not know: nothing to say, nothing to write
        row.update(state='unknown', value=None, of=None, unit=None)
        return
    left = _left(m, b, r)
    row['place'], row['leaves'], row['island'] = (left['place'], left['leaves'], left['island']) if left else (None, 0, False)
    if left:                                              # open but for that region already: the player's turn
        try:
            row['state'] = 'ready' if m.fog.apply(b, {'leave': left['key']})[0] is b else row['state']
        except Exception:
            row.update(state='unknown', value=None, of=None, unit=None)
    elif row['state'] != 'done' or given is not True:
        row['blocked'] = 'mapopen'


# ---------------------------------------------------------------- writing
def _facts(m, b):
    """What setting a trophy must never move: the story, Wyman's five cars and the save's own trophy marks."""
    import explore_trials
    return explore_trials._facts(m, b), _marks(m, b)


def _verify(m, b, out, ids, writers):
    """The finished save against the one it came from: TrophyError('verify_failed') unless every check passes."""
    try:
        e1, s1, *_ = money._load(b)
        e2, s2, *_ = money._load(out)
        if [e[0] for e in e1] != [e[0] for e in e2]:
            raise TrophyError('verify_failed')
        may = {h & 0xffffffff for t in ids for h in writers[t][1]}
        if any(s1[n] != s2[n] for n, e in enumerate(e1) if (e[0] & 0xffffffff) not in may):
            raise TrophyError('verify_failed')
        if _facts(m, b) != _facts(m, out):
            raise TrophyError('verify_failed')
        was, now = ({r['id']: r for r in read(x)['trophies']} for x in (b, out))
        for t in now.values():
            if t['id'] in ids and t['state'] not in ('done', 'ready'):
                raise TrophyError('verify_failed', t['name'])
            if was[t['id']]['state'] == 'done' and t['state'] != 'done':     # nothing is undone
                raise TrophyError('verify_failed', t['name'])
        money.scan(out)                                   # the editor still reads the save
    except TrophyError:
        raise
    except Exception:
        raise TrophyError('verify_failed')


def apply(b, ids):
    """Set the progress behind the trophies `ids`, one by one in the game's order -> (new bytes, log). All or nothing. A
    trophy whose progress is done is left alone, so another feature of the same Prepare never has its work done twice;
    when all are done, b itself comes back with an empty log."""
    if not isinstance(ids, (list, tuple)) or not ids or not all(isinstance(i, str) for i in ids):
        raise TrophyError('unknown_trophy')
    try:
        m = _mods()
    except Exception:
        raise TrophyError('failed')
    names = {t.id: t.name for t in m.data.TROPHIES}
    for i in ids:
        if i not in names:
            raise TrophyError('unknown_trophy')
        if i not in PROOF:
            raise TrophyError('not_settable', names[i])
    writers, out, log = _writers(m), b, []
    for t in [i for i in IDS if i in ids]:
        before = next(r for r in read(out)['trophies'] if r['id'] == t)
        if before.get('blocked'):
            raise TrophyError('map_open', names[t])
        if before['state'] in ('done', 'ready'):
            continue
        if before['state'] == 'unknown':
            raise TrophyError('layout', names[t])
        try:
            new, wlog = writers[t][0](out)
        except (m.fl.FeatureError, money.SaveError) as e:
            raise TrophyError('layout' if str(e) in ('layout_changed', 'layout', 'missing', 'no_section') or str(e).startswith('fog_')
                              else 'verify_failed' if str(e) == 'verify_failed' else 'failed', names[t])
        except Exception:                                 # a save shaped in a way the writer did not expect
            raise TrophyError('layout', names[t])
        if not isinstance(new, (bytes, bytearray)) or bytes(new) == out:
            raise TrophyError('failed', names[t])         # nothing was written, yet it is not done
        entry = {'what': 'trophy', 'id': t, 'name': names[t], 'from': before['value'], 'of': before['of'], 'trial': True,
                 'proof': before['proof']}
        if t == 'earn_cash_not_kudos':                    # what the races line really wrote (EARN CASH above)
            rec = next((e for e in wlog if isinstance(e, dict) and e.get('what') == 'race_records'), None) \
                if isinstance(wlog, list) else None
            label = {p[1]: p[2] for p in m.act.RACE_CONTENT}
            skipped = _races(m, out)[0] if rec is None else [label.get(n, n) for n in rec.get('skipped') or []]
            if rec is None or skipped:
                entry.update(proof='open', note='onerace', skipped=skipped)
            else:
                entry['proof'] = 'sg'
        out = bytes(new)
        log.append(entry)
    if log:
        _verify(m, b, out, [x['id'] for x in log], writers)
    return out, log
