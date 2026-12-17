"""The own looks the Characters category keeps on this PC (Trial, 2026-12-11; engine/characters.py writes the looks).

Before another character's look goes into a save, Lucia's or Jason's own look is kept here, so that "Back to Lucia" puts the
very same bytes back, also weeks later, when the save on the PS5 has long had the other look. One small file per save account
and character in the app's data folder (app.DATA / 'own_looks'):

    <account>-<lucia|jason>.json = {"v": 2, "copies": [{"at": <unix time>, "slot": "<the slot's file>",
                                                        "look": characters.own()}, ...]}      the newest last

WHOSE COPY IT IS
  Two saves of one account can hold two different Lucias, and the slot's name does not say which: Save Swap puts a friend's
  game, or another one of the user's own, into the same slot. So a copy also names the game it is of (look['game'],
  characters.game), and only a save of that very game gets it back (find):
    this slot's newest copy of the game       everything comes back, the clothes too ('here')
    else the newest one of another slot       the game was saved into another slot while the look was on: only the face, hair
                                              and body come back, because that save may have clothes this one does not own
    else none                                 the look the game starts with
  No copy takes another one's place: each look that differs stays in the file, up to COPIES (_trim says which go first).

2026-12-14: a copy also has the barber's hairstyle row and, for Jason, what Niko Bellic's look changes (look['more'],
characters.py WHAT ELSE IN THE SAVE). A copy from before gets it added while a look of an older version is on
(characters.with_rest: those looks changed none of it), before the look that takes it out goes in. A save that came with a
look has no copy of its own; what it has of these parts, and Jason's look records with his tattoos, which Niko Bellic's look
replaces (characters.rest), is kept alone then, under 'left' in the same file:
{'slot', 'game', 'rest'}, one for each save. It goes into the change as 'rest'.

Never sent anywhere: the page gets only the time and the slot (app._characters_view), and a copy that comes from the page is
thrown away (with_copies). A copy holds what the save holds of the look (characters.own), nothing about a person; the file's
name has the account number, as the folders of the saves here have it. The save's backup stays as always: this is a second,
smaller way back.
"""
import json
import os
import re
import time
from pathlib import Path

import characters

COPIES = 40                             # copies kept in one file, 20 to 35 KB each
_SEEN = {}                              # file -> ((time, size), its copies, its 'left'): the page's state asks every second


def _file(folder, account, inv):
    return Path(folder) / ('%s-%s.json' % (re.sub(r'[^0-9A-Za-z_-]', '_', str(account or 'unknown'))[:64], characters.WHO[inv]))


def _save(x):
    return x['slot'], x['look']['game']


def copies(folder, account, inv):
    """[{'at', 'slot', 'look', 'mark' (characters.mark)}] of the whole copies in the file (characters.copy_ok), the newest
    last; [] without a readable file."""
    return _read(folder, account, inv)[0]


def left(folder, account, slot, inv, game):
    """What was kept of the other parts of the save of this game in this slot (characters.rest), {} without."""
    return next((x['rest'] for x in _read(folder, account, inv)[1] if (x['slot'], x['game']) == (slot, game)), {})


def _read(folder, account, inv):
    """(copies(), the whole ones of 'left')"""
    p = _file(folder, account, inv)
    try:
        st = p.stat()
        key = (st.st_mtime_ns, st.st_size)
        if p not in _SEEN or _SEEN[p][0] != key:
            d = json.loads(p.read_text('utf-8'))
            _SEEN[p] = (key, [{'at': x['at'], 'slot': x['slot'], 'look': x['look'], 'mark': characters.mark(x['look'])} for x in d['copies']
                              if type(x['at']) is int and isinstance(x['slot'], str) and characters.copy_ok(x['look'], inv)],
                        [{k: x[k] for k in ('slot', 'game', 'rest')} for x in d.get('left', [])
                         if isinstance(x['slot'], str) and isinstance(x['game'], str) and characters.rest_ok(x['rest'], inv)])
        return _SEEN[p][1:]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return [], []


def find(folder, account, slot, inv, game):
    """The copy for the save of this game (characters.game) in this slot: {'slot' (whose it is), 'at', 'look', 'mark', 'here'
    (it is this slot's own)}: its own newest, else the newest of another slot; None without one of this game."""
    got = [x for x in copies(folder, account, inv) if x['look']['game'] == game]
    mine = [x for x in got if x['slot'] == slot]
    return dict((mine or got)[-1], here=bool(mine)) if got else None


def with_copies(folder, account, slot, raw, changes):
    """(the changes with the kept copy in each 'characters' change: 'own' and 'here', and 'rest' where this save has no copy
    of its own; [(inv, own look, or {'game', 'rest'})] to keep before the new save is made). raw is the save the edit starts
    from: its own look is taken only while no other look is on."""
    out, new = [], []
    for c in changes:
        if isinstance(c, dict) and c.get('src') == 'characters':
            c = {k: v for k, v in c.items() if k not in ('own', 'here', 'rest')}
            inv = c.get('inv')
            if type(inv) is int and inv in (0, 1):
                mine = characters.own(raw, inv) if c.get('look') != 'own' else None
                g = characters.game(raw, inv)
                kept = find(folder, account, slot, inv, g)
                if mine and kept and kept['here'] and characters.fell(raw, inv):
                    mine = None                              # 2026-12-16: the game took a look off and filled in its own start face:
                if mine:                                     # that is not the own look; the copy from before the look stays the one
                    new.append((inv, mine))
                if kept:
                    if kept['here'] and not mine:
                        more = characters.with_rest(kept['look'], raw, inv)
                        if more:
                            kept['look'] = more
                            new.append((inv, more))
                    c.update(own=kept['look'], here=kept['here'])
                if g and not mine and not (kept and kept['here']):
                    had = left(folder, account, slot, inv, g)
                    now = characters.rest(raw, inv, had) if c.get('look') != 'own' else had
                    if now != had:
                        new.append((inv, {'game': g, 'rest': now}))
                    if now:
                        c['rest'] = now
        out.append(c)
    return out, new


def _but_times(look):
    """What makes a copy another one: everything but the times, which the game moves on by itself, and what came with the
    copies of 2026-12-14 (a copy of the same look without it makes way for the one that has it)."""
    return {k: v for k, v in look.items() if k not in ('times', 'sum', 'more')}


def _trim(both):
    """At most COPIES: the oldest one that has a newer one of the same save (slot and game) goes first, then the oldest."""
    while len(both) > COPIES:
        saves = [_save(x) for x in both]
        del both[next((i for i, s in enumerate(saves) if s in saves[i + 1:]), 0)]
    return both


def keep(folder, account, slot, new, now=None):
    """Write the copies of with_copies for this slot, each file in one go (a new file, then it takes the old one's place),
    and read them again. OSError when that did not work: then no look goes into the save."""
    for inv, look in new:
        old, others = _read(folder, account, inv)
        if 'rest' in look:                                   # no copy: what the save has of the other parts
            _put(folder, account, inv, old, [x for x in others if (x['slot'], x['game']) != (slot, look['game'])] + [dict(look, slot=slot)])
            if left(folder, account, slot, inv, look['game']) != look['rest']:
                raise OSError('what was kept does not read back')
            continue
        mine = {'at': int(time.time() if now is None else now), 'slot': slot, 'look': look}
        if [x['look'] for x in old if _save(x) == _save(mine)][-1:] == [look]:
            continue                                         # the same look is kept already
        was = {k: v for k, v in look.items() if k not in ('sum', 'more')}
        for x in old:                                        # a copy from before that only got its 'more' now keeps its time
            if 'more' not in x['look'] and _save(x) == _save(mine) and {k: v for k, v in x['look'].items() if k != 'sum'} == was:
                mine['at'] = x['at']
        both = [{k: x[k] for k in mine} for x in old if _save(x) != _save(mine) or _but_times(x['look']) != _but_times(look)]
        _put(folder, account, inv, _trim(both + [mine]), others)
        if [x['look'] for x in copies(folder, account, inv)][-1:] != [look]:
            raise OSError('the kept look does not read back')


def _put(folder, account, inv, both, others):
    p = _file(folder, account, inv)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + '.tmp')
    d = {'v': 2, 'copies': [{k: x[k] for k in ('at', 'slot', 'look')} for x in both]}
    tmp.write_text(json.dumps(dict(d, left=others[-COPIES:]) if others else d), 'utf-8')
    os.replace(tmp, p)
