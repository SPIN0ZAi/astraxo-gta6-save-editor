# Testing page (2026-12-16)

The owner: "you can build it for everyone, but just do a tab or like a section. Like this is testing, testing section.
People can test, but very organized, very nice, very clean."

A side card under Share with Friends (flask, "Testing", "New things, try them first") opens one page with three big new
features for PS5 story saves. The editor makes a save, the user uploads it to the PS5 and tells us if it worked. Every
feature carries the "Testing" chip: nothing here is promised to work.

| Feature | Steps |
| --- | --- |
| Play any mission again | Which mission? · What comes with you? · Which save gets it? · Check · done |
| New Game Plus | What comes with you? (says where the story starts) · Which save gets it? · Check · done |
| Game modes | Pick a mode · Which save gets it? · Check · done |

Below the three cards, "Your tests" lists what this user made here, each with "Did it work on your PS5?"
Yes / No / Not tried yet. The answer is kept in this browser (localStorage `axo.testing.answers`) and handed to
`host.report(id, answer)`.

## Files

- `testing.js`: draws and decides (`window.TestingPage`: card, open, page, after, action, input, reset, scene, state).
  All choices live in its own state, so a redraw (morph) at any time draws the same step with the same choices; elements
  keep their ids, so focus, typing and scroll stay. A new step moves the focus to its title once.
- `testing.locales.js`: its words (`ts*`) in the 10 languages, and the demo scene names.
- `testing.css`: its looks (turquoise to violet), one column on a phone, sticky bottom bar, reduced motion, forced colours.
- `app.js` (lines marked "2026-12-16 Testing"): the side card, the view, clicks (`ts*` actions), the search box, the
  after-render call, demo scenes, and `testingHost()`.
- `mock.js`: `SaveDemo.testing(action, body)` and 11 scenes (`testing`, `testing_replay`, `testing_carry`, `testing_into`,
  `testing_check`, `testing_making`, `testing_done`, `testing_ngplus`, `testing_modes`, `testing_error`, `testing_nosaves`).
- `selftest.cjs`: `testingChecks()`; the harness also loads `testing.locales.js` and `testing.js`.

## What the engine answers (POST, JSON; engine/testpage.py)

`/api/testing` {} ->
```
{ok, points:[{id, chapter:1..5, n, title, ready, why:null|'no_point'|'new_game', kind:'own'|'pack', from, when, who,
              pct, before, save, get}],
 reading:N, listing:true|false,
 start:{id, title, kind, from, when, pct}|null,
 carry:[{id:'money'|'skills'|'tattoos'|'guns'|'cars'|'clothes', count:number|null, can, why}],
 mains:[{slot, name, when, pct, main, locked, auto}],
 modes:[{id:'tank'|'survivor'|'godfather'|'hunted', icon, chips:[step codes]}],
 tests:[{id, feature:'replay'|'ngplus'|'mode', name, title, mode, when, answer:null|'yes'|'no'}]}
```
Slow parts run beside the page: the first answer comes within about 2 s; while `listing` is true (Community saves are
listed) or `reading` > 0 (saves still read) or a `count` is null, the page asks again. A `kind:'pack'` point is a
Community save (`who` its title, `get` true until it is on this PC); `before` = main missions to play before the one
picked (the page says it when > 0).

`/api/testing_plan` and `/api/testing_make` get
`{feature, point, mode, source, into, carry:{id:true}}` (`source` is the main save; `carry` names only what comes; an
empty `carry` gives the older save as it is). Plan answers
`{ok, nothing, brings:[{id, n, of}], stays:[{id, n}], already:[{id}], warnings:[codes], point}` (`already`: game-mode
steps the save has already). Make answers `{ok, job}` at once; the editor's usual job screen shows the work (the save
the user replaces is kept first), then the page says "Ready. Upload it to your PS5."
An error is the usual HTTP error with `{error, detail}`; the page says it in plain words (`tsErr_<code>`: `busy`,
`no_session`, `bad_slot`, `no_point`, `save_unreadable`, `testing_other`, ...; else "We could not check this. Nothing was
changed." / "The save was not made. Nothing was changed."), with the detail small under it and Try again.

`/api/testing_report` `{id, answer}` (answer `'yes'`, `'no'` or `null`): sent when the user answers; errors are ignored.

All ids and codes are said in words from `testing.locales.js` (`tsCarry_*`, `tsChip_*`, `tsS_*`, `tsW_*`, `tsWhy_*`,
`tsErr_*`, `tsMode_*`); `engine/test_testpage.py` checks that every engine code has words in all 10 languages.
`pct` is 0-100; `from`, `when`, `name`, `title` are shown as the engine sends them (esc()).

After `make`, "Go to Upload" leaves the page (`view = ''`) and the usual Upload step takes over when the engine says the
save is ready (`readyToUpload`). Back on the start page, Your tests is read again.

## Test

`node ui/selftest.cjs` (all of it), or look at it: `?mock=1`, demo scenes "Testing ...".
