r"""After an Upload, a new download first (2026-12-12; the owner lost an outfit change).

  python -I engine/test_fresh_after_upload.py

What happened: Upload #1 of one download put outfit changes on the PS5. A later Prepare from the SAME download started from
the downloaded saves again, and Upload #2 sent every save of that download: the outfit change was gone and the other saves
(the autosave too) went back to the download. Since then a change of a save of the page is refused with save_download_old
(the code the page knows: "Download your saves from the PS5 again first ...") while the session holds job_upload's
'uploaded' marker:

  A  without the marker each job works: job_patch (a PS5 user's save), job_doctor, job_swap, job_swap_many
  B  with the marker each one refuses before anything is made: no import into the transfer library, no kept backup, no
     stage, no file in the session, the slots and readyToUpload as they were; job_swap_many before its first swap
  C  the routes the page calls (/api/patch, /api/swap, /api/swap_many, /api/doctor_fix) end their job with that code
  D  public_state 'uploaded': true only with the marker (downloadOld as before, also true for an old download); an old
     download that was never uploaded still takes a Prepare (only the Upload counts here)
  E  not affected: Restore original (allowed after an Upload; the guard stays after it), the library editor (a library
     save, not the download), a new download (changes work again)
  F  code: the functions that build a file for Upload (_import_slot's callers) are the guarded jobs or are reached only
     through them, each guarded job checks before its first step, and the other imports into the transfer library are
     Restore original's and My backups' own (after need_fresh)

No network, no PS5, no GarlicSaves: _import_slot and run_tool are recorded and app.G is a stand-in that refuses every call.
The saves are copies of engine\testdata\vehicles in a temp folder, the data folder is a temp folder; no key is used or printed.
"""
import ast, copy, hashlib, json, os, shutil, sys, tempfile, threading, time, urllib.error, urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(errors='replace')
import app  # noqa: E402

PASSED, FAILED = [], []
SAVES = HERE / 'testdata' / 'vehicles'
DETAIL = 'Download your saves from the PS5 again first, so nothing you played since is lost.'
A, B = 'sdimg_SAVEDATASARC0001', 'sdimg_SAVEDATASARC0002'
CONSOLE = {'host': '127.0.0.1', 'name': 'PS5', 'hostId': 'TESTHOST', 'firmware': '0'}   # never contacted: every job here is stood in or refused


def check(ok, name, detail=''):
    (PASSED if ok else FAILED).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' :: %s' % (str(detail)[:400],)), flush=True)
    return bool(ok)


class NoGarlic:
    """app.G: GarlicSaves is never reached here."""
    key = proxy = server = None

    def __getattr__(self, k):
        raise AssertionError('GarlicSaves reached (%s)' % k)


def stamp(ago, root):
    """A new download folder name in `root` (its time) about `ago` seconds back."""
    ago = int(ago)
    while True:
        name = time.strftime('%Y%m%d-%H%M%S', time.localtime(time.time() - ago))
        if not (root / name).exists():
            return name
        ago += 1


def tree(sess):
    """Every file of a session folder with its sha256 (to see that a refusal made nothing)."""
    return {str(p.relative_to(sess)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(sess.rglob('*')) if p.is_file()}


def main():
    names = ('save05.dat', 'save06.dat', 'save07.dat', 'save08.dat')
    if not all((SAVES / n).is_file() for n in names):
        check(False, 'the save copies engine\\testdata\\vehicles\\save05-08.dat are there (untracked test data)')
        return
    S05, S06, S07, S08 = ((SAVES / n).read_bytes() for n in names)
    tmp = Path(tempfile.mkdtemp(prefix='axo-fresh-test-'))
    srv = None
    try:
        app.DATA = tmp / 'data'
        app.SWAP_LIB = app.DATA / 'swaplib'
        app.FRIENDS = app.DATA / 'friends'
        app.FRIEND_SENT, app.FRIEND_BACKUPS = app.FRIENDS / 'sent.json', app.FRIENDS / 'backups'
        app.CFG, app.G, app.AXO_TOKEN = {}, NoGarlic(), ''
        docs = tmp / 'docs'
        app.documents_dir = lambda: docs
        app.console_dir = lambda: tmp / 'console'
        imports, tools = [], []

        def fake_import(slot, data, changes, label=None, list_param=None):      # as _import_slot, without GarlicSaves
            mod = Path(app.STATE['session']) / 'mod' / Path(slot['dir']).name
            shutil.rmtree(mod, ignore_errors=True)
            shutil.copytree(slot['dir'], mod)
            (mod / slot['inner']).write_bytes(data)
            imports.append((slot['file'], [c.get('kind') for c in changes]))
            with app.LOCK:
                slot['modified'] = True
                slot['changes'] = changes
                app.STATE['readyToUpload'] = True
        app._import_slot = fake_import
        app.run_tool = lambda args, *a, **k: tools.append(list(args))
        mp = app.money_policy()
        scans = {}

        def download(ago, files):
            """One PS5 download `ago` seconds back, as load_account leaves it: the saves in sess\\dec, the PS5's own files
            in sess\\orig."""
            sess = tmp / 'sessions' / stamp(ago, tmp / 'sessions')
            slots = []
            for file, data in files.items():
                d = sess / 'dec' / file
                (d / 'sce_sys').mkdir(parents=True)
                inner = file.replace('sdimg_SAVEDATA', '')
                (d / inner).write_bytes(data)
                (sess / 'orig').mkdir(parents=True, exist_ok=True)
                (sess / 'orig' / file).write_bytes(b'ENC-' + hashlib.sha256(data).digest())
                h = hashlib.sha256(data).hexdigest()
                if h not in scans:
                    scans[h] = app.scan_save(data, mp)
                info = copy.deepcopy(scans[h])
                slots.append({'file': file, 'inner': inner, 'dir': str(d), 'subtitle': 'Game ' + file[-1], 'revision': '',
                              'account': 'acc', 'items': info['items'], 'ledger': info['ledger'], 'modified': False, 'changes': [],
                              'locked': False, 'garageFree': info.get('garageFree'), 'policySig': app.policy_sig(mp), 'progress': 50})
            app.STATE.update(console=dict(CONSOLE), session=str(sess), user={'id': 'u-test', 'name': 'user'}, entryId='1',
                             title='PPSA01547', slots=slots, readyToUpload=False, libedit=None)
            return sess, slots

        def cash(slot):
            """A real change of the slot's cash row, as the page sends it."""
            it = next(i for i in slot['items'] if i['kind'] == 'cash')
            c = {'inv': it['inv'], 'idx': it['idx'], 'value': it['value'], 'newValue': it['value'] - 1 if it['value'] > 0 else 1}
            if it.get('src'):
                c['src'] = it['src']
            return [c]

        def lib(name, data, t):
            """A save in the Save Swap list (taken from a folder)."""
            d = app.SWAP_LIB / name / 'save'
            d.mkdir(parents=True)
            (d / 'SARC0001').write_bytes(data)
            (d.parent / 'source.json').write_text(json.dumps({'label': name, 'kind': 'folder'}), 'utf-8')
            os.utime(d / 'SARC0001', (t, t))
            return next(s['id'] for s in app.swap_sources() if Path(s['path']) == d / 'SARC0001')

        def quiet(fn):
            """fn() from a clean job state: -> (error code or None, its detail, the job's stage and log lines after it)."""
            with app.LOCK:
                app.JOB['stage'] = None
                del app.JOB['log'][:]
            try:
                fn()
                code, detail = None, ''
            except app.Fail as e:
                code, detail = e.code, str(e.detail)
            return code, detail, app.JOB['stage'], [x['m'] for x in app.JOB['log']]

        src1, src2 = lib('one', S06, 1790000100), lib('two', S08, 1790000200)

        # ---------------------------------------------------------------- A: no Upload yet, every job works
        print('A. a download that was not uploaded: every change works', flush=True)
        sess, (sa, sb) = download(120, {A: S07, B: S05})
        ps = app.public_state()
        check(ps['uploaded'] is False and ps['downloadOld'] is False, 'A public_state: not uploaded, not old', (ps['uploaded'], ps['downloadOld']))
        check(app.uploaded() is False, 'A uploaded() is false without the marker')
        r = quiet(lambda: app.job_patch(A, cash(sa)))
        check(r[0] is None and imports[-1:] == [(A, ['cash'])], 'A job_patch (a PS5 user\'s save): prepared', (r, imports[-1:]))
        r = quiet(lambda: app.job_doctor(B, ['variants']))
        check(r[0] is None and imports[-1:] == [(B, ['doctor'])], 'A job_doctor (Save Doctor fix): prepared', (r, imports[-1:]))
        r = quiet(lambda: app.job_swap(src1, A))
        check(r[0] is None and imports[-1:] == [(A, ['swap'])] and sa.get('base'), 'A job_swap: prepared', (r, imports[-1:]))
        r = quiet(lambda: app.job_swap_many([{'source': src2, 'slot': A}, {'source': src1, 'slot': B}]))
        check(r[0] is None and imports[-2:] == [(A, ['swap']), (B, ['swap'])] and r[3][:1] == ['save swap 1 of 2'],
              'A job_swap_many: both prepared', (r[0], imports[-2:], r[3][:2]))
        check(len(imports) == 5 and app.STATE['readyToUpload'] is True, 'A five imports, ready to upload', len(imports))

        # ---------------------------------------------------------------- B: after the Upload every change is refused
        print('B. the same download after its Upload: every change is refused', flush=True)
        (sess / 'uploaded').touch()                         # what job_upload leaves when the PS5 has the saves
        with app.LOCK:
            app.STATE['readyToUpload'] = False
        ps = app.public_state()
        check(ps['uploaded'] is True and ps['downloadOld'] is True, 'B public_state: uploaded (and old, as before)', (ps['uploaded'], ps['downloadOld']))
        slots0, files0, n0, rows0 = copy.deepcopy(app.STATE['slots']), tree(sess), len(imports), len(app._safe_rows())
        jobs = (('job_patch', lambda: app.job_patch(A, [{'inv': 0, 'idx': 0, 'value': 1, 'newValue': 2}])),
                ('job_patch with Outfit editor and pocket parts', lambda: app.job_patch(B, [], {'x': 1}, {'y': 1})),
                ('job_doctor', lambda: app.job_doctor(B, ['variants'])),
                ('job_swap', lambda: app.job_swap(src2, B)),
                ('job_swap_many', lambda: app.job_swap_many([{'source': src1, 'slot': A}, {'source': src2, 'slot': B}])))
        for name, fn in jobs:
            code, detail, st, lines = quiet(fn)
            check(code == 'save_download_old' and detail == DETAIL, 'B %s: save_download_old with the engine\'s text' % name, (code, detail))
            check(st is None and lines == [], 'B %s: refused before its first step (no stage, no log line)' % name, (st, lines[:3]))
        check(len(imports) == n0 and not tools, 'B nothing went into the transfer library', imports[n0:])
        check(app.STATE['slots'] == slots0 and app.STATE['readyToUpload'] is False, 'B the slots and readyToUpload are as they were')
        check(tree(sess) == files0 and len(app._safe_rows()) == rows0, 'B no file in the session, no kept backup')

        # ---------------------------------------------------------------- C: the routes the page calls
        print('C. the routes the page calls', flush=True)
        srv = ThreadingHTTPServer(('127.0.0.1', 0), app.H)
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))

        def post(path, body):
            req = urllib.request.Request('http://127.0.0.1:%d%s' % (port, path), data=json.dumps(body).encode(),
                                         headers={'Content-Type': 'application/json'})
            try:
                with op.open(req, timeout=60) as f:
                    return f.status, json.loads(f.read())
            except urllib.error.HTTPError as e:
                return e.code, json.loads(e.read() or b'{}')

        def job(path, body):
            code, res = post(path, body)
            if code != 200 or 'job' not in res:
                return code, res
            end = time.time() + 120
            while app.JOB['status'] == 'running' and time.time() < end:
                time.sleep(0.05)
            return app.JOB['status'], app.JOB.get('error') or {}
        for path, body in (('/api/patch', {'slot': A, 'changes': cash(sa)}),
                           ('/api/swap', {'source': src1, 'slot': B}),
                           ('/api/swap_many', {'pairs': [{'source': src1, 'slot': A}, {'source': src2, 'slot': B}]}),
                           ('/api/doctor_fix', {'slot': B, 'ids': ['variants']})):
            st, err = job(path, body)
            check(st == 'error' and err.get('code') == 'save_download_old', 'C %s: the job ends with save_download_old' % path, (st, err))
        check(len(imports) == n0 and not tools and tree(sess) == files0, 'C nothing was made')

        # ---------------------------------------------------------------- E: Restore original stays allowed
        print('E. Restore original, the library editor and a new download are not affected', flush=True)
        st, err = job('/api/restore', {})
        check(st == 'done' and [t[4] for t in tools] == [A, B] and all(t[:2] == ['poc.dt_local_saves', 'import'] for t in tools),
              'E Restore original after an Upload: allowed, the downloaded saves go back into the transfer library', (st, err, tools))
        check(app.STATE['readyToUpload'] is True and not any(s['modified'] for s in app.STATE['slots']), 'E ...ready to upload them')
        check(quiet(lambda: app.job_patch(A, cash(sa)))[0] == 'save_download_old' and app.public_state()['uploaded'] is True,
              'E ...and a change still needs a new download (the marker stays)')
        # the library editor edits a library save, not the download: the marker of the PS5 session does not count there
        top = docs / 'GTA VI Saves' / '2026-01-01 10-00 - Tester' / 'Lib save'
        top.mkdir(parents=True)
        (top / 'SARC0001').write_bytes(S08)
        os.utime(top / 'SARC0001', (1790000300, 1790000300))
        owner0 = app.OWNER_BUILD
        app.OWNER_BUILD = True
        try:
            sid = next(s['id'] for s in app.swap_sources() if s['path'] == str(top / 'SARC0001'))
            app.job_libedit_open(sid)
            ls = app.STATE['libedit']
            ls['library']['mode'] = 'new'
            n1, before = len(imports), sorted(p.name for p in (docs / 'GTA VI Saves').iterdir())
            r = quiet(lambda: app.job_patch(app.LIBEDIT_FILE, cash(ls)))
            after = sorted(p.name for p in (docs / 'GTA VI Saves').iterdir())
            check(r[0] is None and len(after) == len(before) + 1 and len(imports) == n1 and (top / 'SARC0001').read_bytes() == S08,
                  'E the library editor saves a new copy while the PS5 download is uploaded (no upload import)', (r[:2], before, after))
        finally:
            app.OWNER_BUILD = owner0
            app.STATE['libedit'] = None

        # ---------------------------------------------------------------- D: only the Upload counts, not the age
        print('D. an old download that was never uploaded', flush=True)
        sess2, (oa,) = download(app.RESTORE_HOURS * 3600 + 600, {A: S07})
        ps = app.public_state()
        check(ps['uploaded'] is False and ps['downloadOld'] is True, 'D public_state: old, not uploaded', (ps['uploaded'], ps['downloadOld']))
        n2 = len(imports)
        r = quiet(lambda: app.job_patch(A, cash(oa)))
        check(r[0] is None and len(imports) == n2 + 1, 'D a Prepare on it still works (only the Upload counts here)', r[:2])

        # ---------------------------------------------------------------- E: a new download: changes work again
        sess3, (na, nb) = download(30, {A: S07, B: S05})
        ps = app.public_state()
        check(ps['uploaded'] is False and ps['downloadOld'] is False, 'E a new download: not uploaded', (ps['uploaded'], ps['downloadOld']))
        n3 = len(imports)
        oks = [quiet(lambda: app.job_patch(A, cash(na)))[0], quiet(lambda: app.job_doctor(B, ['variants']))[0],
               quiet(lambda: app.job_swap(src1, A))[0], quiet(lambda: app.job_swap_many([{'source': src2, 'slot': B}]))[0]]
        check(oks == [None] * 4 and len(imports) == n3 + 4, 'E a new download: Prepare, Save Doctor fix and Save Swap work again', oks)
        with app.LOCK:
            app.STATE.update(session=None, slots=[])
        check(app.uploaded() is False and app.public_state()['uploaded'] is False, 'D no download: not uploaded')
    finally:
        if srv is not None:
            srv.shutdown()
            srv.server_close()
        shutil.rmtree(tmp, ignore_errors=True)

    # -------------------------------------------------------------------- F: the code
    print('F. the code', flush=True)
    src = (HERE / 'app.py').read_text('utf-8')
    mod = ast.parse(src)
    funcs = {}
    for node in mod.body:
        if isinstance(node, ast.FunctionDef):
            funcs[node.name] = node
        elif isinstance(node, ast.ClassDef):
            funcs.update({'%s.%s' % (node.name, m.name): m for m in node.body if isinstance(m, ast.FunctionDef)})

    def called(c):
        return getattr(c.func, 'id', None) or getattr(c.func, 'attr', None)

    def calls(fn, names, skip=None):
        return sorted(c.lineno for c in ast.walk(fn) if isinstance(c, ast.Call) and called(c) in names
                      and not (skip is not None and skip.lineno <= c.lineno <= skip.end_lineno))

    def callers(name):
        return sorted(k for k, f in funcs.items() if k != name and calls(f, {name}))
    check(callers('_import_slot') == ['_patch_one', '_variants_other_saves', 'job_doctor', 'job_swap'],
          'F the functions that build a file for Upload (_import_slot) are known ones', callers('_import_slot'))
    check(callers('_patch_one') == ['job_patch'] and callers('_variants_other_saves') == ['job_patch'],
          'F _patch_one and _variants_other_saves run only inside job_patch', (callers('_patch_one'), callers('_variants_other_saves')))
    jp = funcs['job_patch']
    libif = next(n for n in jp.body if isinstance(n, ast.If) and 'LIBEDIT_FILE' in ast.unparse(n.test))
    g = calls(jp, {'need_new_download'}, libif)
    check(len(g) == 1 and not calls(libif, {'need_new_download'}) and g[0] > libif.end_lineno
          and g[0] < min(calls(jp, {'policy_now', 'check_changes', '_patch_one'}, libif)),
          'F job_patch: the check for a PS5 user\'s save, after the library editor\'s branch, before its first step', g)
    for name, first in (('job_doctor', {'stage', 'fix', '_import_slot', 'read_bytes'}),
                        ('job_swap', {'stage', 'safe_backup', '_import_slot', 'read_bytes', 'write_bytes'}),
                        ('job_swap_many', {'job_swap', 'log'})):
        g = calls(funcs[name], {'need_new_download'})
        check(len(g) == 1 and g[0] < min(calls(funcs[name], first)), 'F %s: the check comes before its first step' % name, g)
    nn, up = funcs['need_new_download'], funcs['uploaded']
    names = {x.id for f in (nn, up) for x in ast.walk(f) if isinstance(x, ast.Name)}
    check(calls(nn, {'uploaded'}) and not calls(nn, {'download_old', 'need_fresh'}) and 'RESTORE_HOURS' not in names
          and any(isinstance(x, ast.Constant) and x.value == 'uploaded' for x in ast.walk(up))
          and any(isinstance(x, ast.Constant) and x.value == 'save_download_old' for x in ast.walk(nn)),
          'F need_new_download asks uploaded() (the session\'s marker) only, not the age rule; its code is save_download_old')
    imp = sorted(k for k, f in funcs.items() if any(isinstance(c, ast.Call) and called(c) == 'run_tool' and c.args
                                                    and isinstance(c.args[0], ast.List) and len(c.args[0].elts) > 1
                                                    and [getattr(e, 'value', None) for e in c.args[0].elts[:2]] == ['poc.dt_local_saves', 'import']
                                                    for c in ast.walk(f)))
    check(imp == ['_import_slot', 'job_backup_restore', 'job_restore', 'job_sg_own', 'restore_by_content'],
          'F the other imports into the transfer library: Restore original\'s and My backups\' own', imp)
    so = funcs['job_sg_own']        # 2026-12-14: a Save Garage download that goes on without it: same guard, before anything is packed
    check(calls(so, {'uploaded'}) and calls(so, {'uploaded'})[0] < min(calls(so, {'run_tool', 'encrypt', 'restore_by_content'})),
          'F Send without Save Garage checks the Upload before it packs anything')
    br = funcs['job_backup_restore']
    check(calls(br, {'need_fresh'}) and calls(br, {'need_fresh'})[0] < min(calls(br, {'run_tool', 'job_swap', 'safe_backup'})),
          'F My backups checks need_fresh (it counts the Upload too) before it puts anything back')


if __name__ == '__main__':
    t0 = time.time()
    main()
    print('%d/%d passed (%.0f s)' % (len(PASSED), len(PASSED) + len(FAILED), time.time() - t0))
    sys.exit(1 if FAILED else 0)
