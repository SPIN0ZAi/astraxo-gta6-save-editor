# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-12. This is a modified version, not the official Save Garage;
# NotHGM does not make, check or support it. See NOTICE.md.
"""Radio (Trial, 1.2.7; a user on Discord, 2026-12-15: "Be able to inject radio stations").

What a save can do: say which music is open. The music itself is in the game's own files on the console, so nobody can put
a song or a station of their own in through a save. 22 stations are always on. Two sources of music are locked until the
player finds their posters (the game's line "Unique Playlists", 2 of them), and some songs come with the story:

  vault   The Vault Radio, a station on the radio wheel: one WAiNK poster in The Vault, the night club
  sniper  The Sniper of La Perle, a playlist under On Demand: four flyers around town
  songs   the songs the story opens later, in the stations this save already lists

WHERE IT IS (629 different saves of this PC, read only, 2026-12-16)
  * The station list of ScriptRadioFlow (1ed95b5e) has one row in every save: empty (435 saves) or The Vault Radio (194).
    The edit of that row is Save Garage's (sgx/radio.py), unchanged.
  * The songs stand there too, {list, track, open}, most of them in two lists: a station's and one of 14 without a name we
    know (most of these hold songs of one station, 9b76ac83 of two). In no save are the rows of one track open here and
    locked there. VCRR's talk episodes are left alone, the game locks them again after they air: Save Garage's edit leaves
    VCRR's own rows alone, this one also the list that has 9 of them (d1394acd; 16 saves have one locked there).
  * The posters are finds like any other collectible (UniqueCollectibles, section e4fcc5fa: key, time, flag). Which keys
    they are is this editor's own finding; Save Garage lists them as not identified:
      - 6b0a8203, 7d35264c, 6b7782d1 and e04d6c7b are the four flyers: in a save played by hand they have the times
        02:42:15, 02:43:31, 02:44:13 and 02:47:10 of one night, and the poster follows at 02:49:38;
      - 03b2ce68, 0e91e426 and 9d1f8143 are the one poster in The Vault: always found in the same second, and the station
        is on in exactly the saves that have them (194 of 194).
  * The line "Unique Playlists" of the 100% list is totalprogressmade / 69ed6abb, joaat('musicmixsets'): 0 with one or two
    flyers, 50 with the poster alone, 100 with all of them. It weighs 1, as every collectible line.
  * Twice a save had the poster's keys without the station (another tool had marked them); the next save the game wrote
    had the station on. So the keys are what the game goes by, and the edit writes both, as the game has them.
  * No other mark of the playlist exists (every value of every section compared): the four flyers are the mark. That the
    game opens The Sniper of La Perle from them has not been seen on a PS5 yet.

  read(b)         what is on, what can be switched on (read only)
  apply(b, want)  want {'vault': True, 'sniper': True, 'songs': True}, any of them -> (new bytes, what changed); all or
                  nothing. What is on already stays as it is, also the time of a flyer found in play.
RadioError, nothing written: bad_request, layout, verify_failed."""
import json

import money as M

VAULT, SNIPER = 'The Vault Radio', 'The Sniper of La Perle'
FLYERS = (0x6b0a8203, 0x7d35264c, 0x6b7782d1, 0xe04d6c7b)
POSTER = (0x03b2ce68, 0x0e91e426, 0x9d1f8143)
LINE, LINE_WEIGHT = 0x69ed6abb, 1.0            # "Unique Playlists", 50 for each of the two
PARTS = ('vault', 'sniper', 'songs')
FOUND = 5                                      # the flag the game writes for a find (its time beside it)
EARLY = 30.0                                   # the lowest story % a save here has the station at is 30.7: under it nobody has tried
# the stations every player has from the start (finalboss.io and allthings.how list the same 22); names only
ALWAYS = ('Afrobank FM', 'Back Country Radio', 'CircoLoco Records Radio', 'Cocoteo FM', 'Dirty South Classics', 'Emotion 98.3',
          'Flash FM', 'Gloriana Blues Radio', 'Honey FM', 'Kaleidoscope FM', 'Leonida Jazz Radio', 'Radio La Ola', 'Radio On-U',
          'Stockyard FM', 'Symphony FM', 'The Chamber 106.6', 'The Wipe', 'Vice City FM', 'Vice City Rap Radio', 'V-Rock', 'WKTT',
          'Worldwide FM')
WRITES = {'vault': {M.SEC_COLL, M.SEC_STAT}, 'sniper': {M.SEC_COLL, M.SEC_STAT}, 'songs': set()}     # and the radio's own, always


class RadioError(Exception):
    pass


def _sg():
    from sgx import checklist, featurelib, heistprep, radio
    return checklist, featurelib, heistprep, radio


def _bad():
    """What a reader raises for a file or a section laid out another way: this editor's error, Save Garage's, Python's own."""
    from sgx import money as sgmoney
    return M.SaveError, sgmoney.SaveError, KeyError, IndexError, TypeError, ValueError, AttributeError


# ---- the posters -----------------------------------------------------------------------------------------------------
def _finds(txt):
    """{key: (row, time, flag)} of the unique collectibles."""
    t = M._collectibles(txt)['U']
    return {k & 0xffffffff: (n, t[M.K_CTIME][n], t[M.K_CFLAGS][n]) for n, k in enumerate(t[M.K_CKEYS])}


def _now(secs, ents):
    """The save's own clock: the time the game gives a find made now."""
    j = json.loads(secs[M._sec(ents, M.SEC_SPAWN)])
    for k in M.SPAWN_TIME:
        j = j[k]
    if not isinstance(j, int) or isinstance(j, bool) or j <= 1:
        raise RadioError('layout')
    return j


def _mark(txt, keys, now):
    """The collectibles section with `keys` found now: their time and flag, nothing else (as money._apply_collectibles)."""
    tab = M._collectibles(txt)['U']
    at = {k & 0xffffffff: n for n, k in enumerate(tab[M.K_CKEYS])}
    cols = {M.K_CTIME: list(tab[M.K_CTIME]), M.K_CFLAGS: list(tab[M.K_CFLAGS])}
    for k in keys:
        cols[M.K_CTIME][at[k]], cols[M.K_CFLAGS][at[k]] = now, FOUND
    s, spl = txt.decode('latin-1'), []
    for col, vals in cols.items():
        a, b = M._at(s, M.CODE, M._sk(M.SEC_COLL), M.K_UNIQUE, col, '$data')
        toks = txt[a + 1:b - 1].split(b',')
        if s[a] != '[' or s[b - 1] != ']' or [int(x) for x in toks] != tab[col]:
            raise RadioError('layout')
        spl.append((a + 1, b - 1, b','.join(t if v == o else b'%d' % v for t, v, o in zip(toks, vals, tab[col]))))
    new = M._splice(txt, spl)

    def change(j):
        for col, vals in cols.items():
            j[M.CODE][M._sk(M.SEC_COLL)][M.K_UNIQUE][col]['$data'] = vals
    M._check(txt, new, change)
    return new


# ---- read ------------------------------------------------------------------------------------------------------------
def _have(finds, keys):
    """How many of keys are found; None when the save does not list one of them."""
    return None if any(k not in finds for k in keys) else sum(1 for k in keys if finds[k][2])


def _music(rows):
    """The rows of sgx/radio.py that are songs: not VCRR's talk episodes, in whichever list they stand."""
    vcrr = _sg()[3].VCRR
    talk = {t for st, t, _, _ in rows if st == vcrr}
    return [x for x in rows if x[1] not in talk]


def read(b):
    """{'vault', 'sniper', 'songs', 'stations', 'story', 'early'}; read only. Each part: 'on' (nothing left to do), 'can' (it
    can be switched on) and 'problem' ('layout' or None). stations: the 22, with the number of their songs that are locked;
    songs['elsewhere']: the locked ones that stand in none of the 22 by name, only in a list without a name we know."""
    _, fl, _, R = _sg()
    s = finds = story = None
    try:
        M._load(b)                                # a file this editor's own writer refuses is offered nothing
        s = fl.Save(b)
        finds = _finds(s.text(M.SEC_COLL))
    except _bad():
        pass
    try:
        story = fl.Stats(s.text(M.SEC_STAT)).value('totalprogressmade', 'story') if s else None
        story = float(story) if isinstance(story, (int, float)) and not isinstance(story, bool) else None
    except _bad():
        story = None
    r = R.read(b) if s else {}
    poster = None if finds is None else _have(finds, POSTER)
    flyers = None if finds is None else _have(finds, FLYERS)
    v = r['vault'] if 'vault' in r else {'unlocked': False, 'canUnlock': False, 'problem': 'layout_changed'}
    bad = bool(v['problem']) or poster is None
    vault = {'name': VAULT, 'on': bool(v['unlocked']) and poster == len(POSTER), 'station': bool(v['unlocked']), 'poster': poster == len(POSTER),
             'can': not bad and not (v['unlocked'] and poster == len(POSTER)), 'problem': 'layout' if bad else None}
    sniper = {'name': SNIPER, 'on': flyers == len(FLYERS), 'found': flyers or 0, 'of': len(FLYERS),
              'can': flyers is not None and flyers < len(FLYERS), 'problem': 'layout' if flyers is None else None}
    try:
        rows = R._rows(s.text(R.SEC))[1]
    except _bad():
        rows = None
    music = _music(rows or ())
    at = {}                                       # station name: its locked songs
    for st, t, on, _ in music:
        if not on:
            at.setdefault((R.STATIONS.get(st) or '').lower(), set()).add(t)
    here = [at.get(n.lower(), set()) for n in ALWAYS]
    stations = [{'name': n, 'locked': len(x)} for n, x in zip(ALWAYS, here)]
    shut = set().union(*at.values())
    songs = {'total': len({t for _, t, _, _ in music}), 'locked': len(shut), 'elsewhere': len(shut - set().union(*here)),
             'can': bool(shut), 'on': rows is not None and not shut, 'problem': 'layout' if rows is None else None}
    return {'vault': vault, 'sniper': sniper, 'songs': songs, 'stations': stations, 'story': story, 'early': story is not None and story < EARLY}


# ---- the edit --------------------------------------------------------------------------------------------------------
def apply(b, want):
    """Switch the chosen parts on -> (new bytes, [{'what', ...}, ...]), one entry per part that changed something."""
    if not isinstance(want, dict) or set(want) - set(PARTS) or any(v is not True for v in want.values()):
        raise RadioError('bad_request')
    if not want:
        return b, []
    try:
        return _apply(b, want)
    except _bad() as e:                           # RadioError is none of them: it passes
        raise RadioError('verify_failed' if str(e) == 'verify_failed' else 'layout')


def _apply(b, want):
    _, fl, HP, R = _sg()
    log, now = [], read(b)
    if any(now[p]['problem'] for p in want):
        raise RadioError('layout')
    s = fl.Save(b)
    before = s.text(M.SEC_COLL)
    finds, clock, line = _finds(before), None, None
    todo = {'vault': [k for k in POSTER if not finds[k][2]] if want.get('vault') else [],
            'sniper': [k for k in FLYERS if not finds[k][2]] if want.get('sniper') else []}
    keys = todo['vault'] + todo['sniper']
    out = b
    if keys:
        clock = _now(s.secs, s.ents)
        txt = _mark(before, keys, clock)
        s.set_text(M.SEC_COLL, txt)
        out = s.build()
        HP._others_unchanged(b, out, M.SEC_COLL, txt)
        out, line = _line(out, finds, keys)
    out, station = R.apply(out, {'vault': True}) if want.get('vault') else (out, [])
    out, rows = _open(out) if want.get('songs') else (out, 0)
    if station or todo['vault']:
        log.append({'what': 'vault', 'station': bool(station), 'poster': len(todo['vault'])})
    if todo['sniper']:
        log.append({'what': 'sniper', 'flyers': len(todo['sniper']), 'had': len(FLYERS) - len(todo['sniper'])})
    if rows:
        log.append({'what': 'songs', 'songs': now['songs']['locked'], 'rows': rows})
    if not log:
        return b, []
    if line:
        log[0]['line'] = line
    ents, secs, gaps, head, tail = M._load(out)   # Save Garage's writer keeps the old length; a save the game writes ends with
    out = M._rebuild(head, ents, secs, gaps, tail)                                  # 2 to 17 zero bytes, and so does this one
    # once more, on the finished file: the asked parts are on and no other part changed, just the asked finds are new and the
    # asked songs open, and no section but the ones of these parts is another one
    after = read(out)
    ents0, secs0, *_ = M._load(b)
    ents1, secs1, *_ = M._load(out)
    was, got = (R._rows(x[M._sec(e, R.SEC)])[1] for e, x in ((ents0, secs0), (ents1, secs1)))
    opened = {t for _, t, _, _ in _music(was)} if want.get('songs') else ()
    may = {R.SEC}.union(*(WRITES[p] for p in want))
    if any(not after[p]['on'] for p in want) or any(now[p]['on'] != after[p]['on'] for p in PARTS if p not in want) \
            or after['vault']['station'] != (now['vault']['station'] or 'vault' in want) \
            or [x[:3] for x in got] != [(st, t, on or t in opened) for st, t, on, _ in was] \
            or _finds(secs1[M._sec(ents1, M.SEC_COLL)]) != {**finds, **{k: (finds[k][0], clock, FOUND) for k in keys}} \
            or [e[0] for e in ents0] != [e[0] for e in ents1] or any(x != y and e[0] not in may for e, x, y in zip(ents0, secs0, secs1)):
        raise RadioError('verify_failed')
    return out, log


def _open(b):
    """Every song that is still locked, open -> (bytes, the number of rows changed): the word false of its rows becomes true,
    nothing else."""
    _, fl, HP, R = _sg()
    s = fl.Save(b)
    before = t = s.text(R.SEC)
    shut = [x for x in _music(R._rows(before)[1]) if not x[2]]
    if not shut:
        return b, 0
    for _, _, _, (x, y) in reversed(shut):        # from the end, so the earlier places hold
        t = t[:x] + b'true' + t[y:]
    tracks, want = {x[1] for x in shut}, json.loads(before)
    for r in want[R.SCRIPT][fl.key(R.SEC)][R.INNER][R.K_TRACKS]:
        if int(r[R.K_TRACK]['$data'], 16) in tracks:
            r[R.K_ON] = True
    if json.loads(t) != want or len(before) - len(t) != len(shut):
        raise RadioError('verify_failed')
    s.set_text(R.SEC, t)
    out = s.build()
    HP._others_unchanged(b, out, R.SEC, t)
    return out, len(shut)


def _line(b, finds, keys):
    """"Unique Playlists" of the 100% list after `keys` were marked: 50 for each playlist that is complete now, only ever
    raised, and the overall figure up by the line's weight of the rise -> (bytes, (old, new) or None). A save without the
    line (or with a figure that is not a number) keeps its list as it is: the game counts it again by itself."""
    CL, fl, HP, _ = _sg()
    s = fl.Save(b)
    stats = fl.Stats(s.text(M.SEC_STAT))
    old, whole = stats.value('totalprogressmade', LINE), stats.value('totalprogressmade', 0)
    have = {k for k, x in finds.items() if x[2]} | set(keys)
    new = 50.0 * ((have >= set(POSTER)) + (have >= set(FLYERS)))
    if not isinstance(old, float) or not isinstance(whole, float) or new <= old:
        return b, None
    exact = CL.overall(stats) == whole              # in step with its 35 lines, as the game keeps it: it stays so
    stats.set('totalprogressmade', LINE, new, 'Unique Playlists')
    rise = fl.f32(whole + fl.f32(fl.f32(LINE_WEIGHT / 100) * fl.f32(new - old)))
    stats.set('totalprogressmade', 0, min(CL.overall(stats) if exact else rise, 100.0), '100% completion')
    txt, _ = stats.apply()
    s.set_text(M.SEC_STAT, txt)
    out = s.build()
    HP._others_unchanged(b, out, M.SEC_STAT, txt)
    return out, (old, new)
