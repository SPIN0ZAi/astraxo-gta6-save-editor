r"""Offline test of item paid-by-content (GTA6 Save Editor 0.3.2): in the user build an upload is free only when every save
file it sends is byte for byte (SHA-256) the PS5's own file of that download; anything else holds a save before anything
goes to the PS5 ("finding 11": Restore original, then an edited save copied into the transfer library by hand, went free).
A free upload's files are checked again by dt_source as it sends them. The owner's build never looks.

  python -I engine/test_paid_by_content.py [--keep]

  C  code: in app.py job_upload, job_restore, load_account, restore_session, settle_save, _import_slot and the helper
     plumbing are 0.3.1's line for line, job_download gains one line (note_originals) and _send_upload only the ps5-pro
     item's lines and this item's; dt_source.py is 0.3.1's plus the ps5-pro item's parts and, in send_save_chunks, one
     line (own_files); DT_EXPECT_SHA256 is passed only by _send_upload and read only by own_files
  D  the decision (app.hold_save / upload_check) on made-up sessions in a temp folder, through the real dt_metadata
     selection, the real Restore original (job_restore) and the real edit path (_import_slot; encryption stood in):
     restore untouched -> free; edited -> paid; restore then tamper (each file in turn) -> paid; orig\ tampered too ->
     paid; after a restart (originals.json); a session from before 0.3.2 (orig\ and pristine\); planted manifests; what
     cannot be worked out; owner build and standalone never look; old Astra XO; a refused hold; the helper's environment
  G  dt_source's send-time check (send_save_chunks of 0.3.1 and of this tree, records captured): without DT_EXPECT_SHA256
     byte for byte 0.3.1's; with it the same records for the PS5's own files, and nothing at all of a save with a file
     that changed (also between validate_payload and the send) or that is not the PS5's own
  E  end to end: job_upload through the job framework, the real dt_metadata and a real dt_source helper on spare ports
     (44204-44206), a fake PS5 and a fake key service on 127.0.0.1: free, paid, changed after Upload was pressed, a
     manifest planted after the decision, the owner build
  R  real sessions on this PC (only read; every database opened read-only): the new rule against 0.3.1's per-slot flags
     (orig\ against the transfer library), the PS5 path of every file an upload would send
  V  the 0.3.2 review: note_originals hashes and keeps nothing in the owner build and outside Astra XO; Restore original
     puts back by content every file that is not its orig\ copy (an edit whose import replaced the file and then failed,
     a file changed while the editor waited for the PS5, a file that is no story slot), so the next upload is free
     again, and leaves alone a file without an orig\ copy; the upload_changed detail (no Upload again for an account with
     no save to use, as before for one that can pay; the page selftest's copies); History: "Originals restored" only
     for a free upload, paid and notOwn for a paid one, the owner build as 0.3.1 (each with a 0.3.1 control)

No PS5, no LAN, no GarlicSaves, no Astra XO: the bridge calls are recorded stand-ins, encryption is stood in, and the
made-up sessions, the data folder and the logs are in a temp folder. Ports: chosen by the system, and 44204-44206 for the
real helper (never 1004-1006). Printed: counts and save file names only, never a console ID, an account ID or a name.
Not part of the build (build_editor.ps1 leaves engine/test_*.py out of its snapshot).
"""
import ast, collections, contextlib, difflib, hashlib, io, itertools, json, os, random, re, shutil, socket, sqlite3, struct
import sys, tempfile, threading, time, traceback, types
from pathlib import Path

sys.dont_write_bytecode = True                      # nothing is written beside the sources or into backups
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'         # nor by the helpers started from here (they inherit it)
sys.stdout.reconfigure(errors='replace')
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BACKUP = ROOT / 'backups' / 'before-0.3.2'
OLD_APP = BACKUP / 'engine' / 'app.py'                                   # 0.3.1, as installed and published
OLD_SOURCE = BACKUP / 'vendor' / 'poc' / 'dt_source.py'
NEW_APP = HERE / 'app.py'
NEW_SOURCE = ROOT / 'vendor' / 'poc' / 'dt_source.py'
TEMPLATE = ROOT / 'vendor' / 'poc' / 'templates' / 'single-save.db'
for _k in [k for k in os.environ if k.upper().startswith(('DT_', 'AXO_', 'GSE_'))]:
    del os.environ[_k]                              # this process only: no port, key service, bridge or mode from outside
sys.path[:0] = [str(HERE), str(ROOT / 'vendor')]
from poc.dt_psk_client import recv_exact, recv_record, send_record
import poc.dt_metadata as META

PASSED, FAILED, SKIPPED = [], [], []
TMP = Path(tempfile.mkdtemp(prefix='gse-paid-'))
OWNER, TITLE, ENTRY, HOST = '1a2b3c4d', 'PPSA01547', 82, 'A1B2C3D4E5F6'     # made up
MB = 1 << 20
SIZES = {'sdimg_SAVEDATAPlayer': 700001, 'sdimg_SAVEDATASARC0000': 2 * MB + 1, 'sdimg_SAVEDATASARC0001': 2 * MB,
         'sdimg_SAVEDATASARC0002': 3 * MB + 5, 'sdimg_SAVEDATASettingsProfileSettings': 300000,
         'sdimg_sce_sdmemory': 4 * MB + 17}         # the six files of a GTA VI save entry, around dt_source's 2 MB chunks
NAMES = list(SIZES)
SLOTS = [n for n in NAMES if re.fullmatch(r'sdimg_(SAVEDATASARC\d+|sce_sdmemory)', n)]
P = 44204                                           # the real helper: TCP 44204 / 44205 and UDP 44206 stand in for 1004-1006
COUNTER = itertools.count(1)
PRIVATE = re.compile(r'/user/home/|%s|[0-9a-f]{8,}' % OWNER, re.I)       # a PS5 path, the account or another ID in a line


def check(ok, name, detail=''):
    (PASSED if ok else FAILED).append(name)
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok or detail == '' else '  --  ' + str(detail)[:1500]), flush=True)
    return ok


def skip(name, why):
    SKIPPED.append(name)
    print('skip %s: %s' % (name, why), flush=True)


def wait_for(pred, timeout):
    end = time.time() + timeout
    while time.time() < end:
        if pred():
            return True
        time.sleep(0.05)
    return pred()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def content(name, salt=b''):
    """A made-up save file (random bytes, the same for the same name and salt)."""
    return random.Random(hashlib.sha256(name.encode() + b'|' + salt).digest()).randbytes(SIZES[name])


def ps5_path(name, owner=OWNER, title=TITLE):
    return '/user/home/%s/savedata_prospero/%s/%s' % (owner, title, name)


def gfp5(entry_id, path='', size=0, final=False):
    """A GFP5 record as the PS5 sends it (dt_download keeps it in the manifest): file header, or the save's final header."""
    h = bytearray(1304)
    struct.pack_into('<I', h, 0, 0x35504647)
    struct.pack_into('<I', h, 4, entry_id)
    struct.pack_into('<Q', h, 0x20, size)
    struct.pack_into('<Q', h, 0xF0, size)
    struct.pack_into('<H', h, 0x110, 0x8180)
    h[274] = 1 if final else 0
    p = path.encode()
    h[276:276 + len(p)] = p
    return bytes(h)


def lib_file(sess, name):
    return sess / 'lib' / 'Saves' / OWNER / TITLE / name


def originals_now():
    return {ps5_path(n): sha(content(n)) for n in NAMES}


def items_for(entry_id, files):
    """Manifest items for {name: (path, bytes)}."""
    return [{'path': path, 'file': name, 'size': len(data), 'sha256': sha(data), 'header': gfp5(entry_id, path, len(data)).hex()}
            for name, (path, data) in files.items()]


def write_manifest(lib, entry_id, items, root_too=True):
    meta = lib / 'Transfer-Metadata'
    (meta / str(entry_id)).mkdir(parents=True, exist_ok=True)
    final = gfp5(entry_id, final=True).hex()
    (meta / str(entry_id) / 'manifest.json').write_text(json.dumps(
        {'entry_id': entry_id, 'files': items, str(entry_id): {'files': items, 'final_header': final}}, indent=2) + '\n')
    if root_too:
        root = meta / 'manifest.json'
        doc = json.loads(root.read_text()) if root.is_file() else {}
        doc[str(entry_id)] = {'files': items, 'final_header': final}
        root.write_text(json.dumps(doc, indent=2) + '\n')


def make_session(app, note=True):
    """A session folder as job_download and load_account leave it (transfer library with metadata.db and manifests, the
    orig and pristine copies, account.json, the decrypted slots), in the temp data folder, with STATE pointing at it.
    `note`: the PS5's files noted as job_download notes them (0.3.2); without it the session is one from before 0.3.2."""
    sess = app.DATA / 'consoles' / HOST / 'sessions' / ('20261201-%06d' % next(COUNTER))
    lib = sess / 'lib'
    saves = lib / 'Saves' / OWNER / TITLE
    saves.mkdir(parents=True)
    for name in NAMES:
        (saves / name).write_bytes(content(name))
    write_manifest(lib, ENTRY, items_for(ENTRY, {n: (ps5_path(n), content(n)) for n in NAMES}))
    meta = lib / 'Transfer-Metadata'
    shutil.copyfile(TEMPLATE, meta / 'metadata.db')
    total = sum(SIZES.values())
    with contextlib.closing(sqlite3.connect(str(meta / 'metadata.db'))) as db:
        for t in ('user_info_tbl', 'users_savedata_tbl', 'dir_entry_info_tbl'):
            db.execute('DELETE FROM %s' % t)
        db.execute("INSERT INTO user_info_tbl VALUES (?, 'tester', 0, 0, 'tester', 'tester', '', 'np', 1, 1, 0, 'u', 1, 1)", (int(OWNER, 16),))
        db.execute('INSERT INTO users_savedata_tbl VALUES (?, ?, ?, ?, 0, 1, 1, 0, 1764547200)', (int(OWNER, 16), TITLE, TITLE, total))
        db.execute("INSERT INTO dir_entry_info_tbl VALUES (?, ?, 1, 3, 0, '', '', ?, ?, ?, 0)",
                   (ENTRY, '/user/home/%s/savedata_prospero/%s/' % (OWNER, TITLE), total, total, total))
        db.commit()
    acc = {'entryId': ENTRY, 'owner': OWNER, 'title': TITLE, 'name': 'tester', 'saved': 0, 'downloaded': True, 'new': False}
    if note:
        app.note_originals(sess, [acc])             # as job_download does, right after the files came over
    shutil.copytree(saves, sess / 'pristine' / OWNER / TITLE)
    (sess / 'orig').mkdir()
    for name in NAMES:
        shutil.copyfile(saves / name, sess / 'orig' / name)
    (sess / 'account.json').write_text(json.dumps(acc), 'utf-8')
    (sess / 'accounts.json').write_text(json.dumps([acc]), 'utf-8')
    slots = []
    for name in SLOTS:
        inner = 'memory.dat' if name == 'sdimg_sce_sdmemory' else name.replace('sdimg_SAVEDATA', '')
        d = sess / 'dec' / name
        d.mkdir(parents=True)
        (d / inner).write_bytes(b'JSAV' + bytes(60))       # the decrypted game file: _import_slot only copies its folder here
        slots.append({'file': name, 'inner': inner, 'dir': str(d), 'account': '0102030405060708', 'modified': False,
                      'changes': [], 'items': [], 'locked': False})
    (sess / 'decrypted').write_text(OWNER, 'utf-8')
    app.STATE.update(console={'host': '127.0.0.1', 'name': 'Test PS5', 'hostId': HOST, 'firmware': '14230000', 'ps5Pro': False},
                     paired=True, session=str(sess), user={'id': OWNER, 'name': 'tester'}, entryId=ENTRY, title=TITLE,
                     slots=slots, readyToUpload=True, accounts=[acc])
    return sess


def fake_encrypt(src, account, out, on_status=None):
    """GarlicSaves' encryption stood in: the edited save of that slot, encrypted (made-up bytes of the same size)."""
    Path(out).write_bytes(content(Path(out).name, b'edited'))
    return out


def edit(app, name):
    """An edit of slot `name` the way the editor makes it (_import_slot: copy, encrypt, import into the transfer library)."""
    slot = next(s for s in app.STATE['slots'] if s['file'] == name)
    app._import_slot(slot, b'JSAV edited', [{'kind': 'bank', 'from': 1, 'to': 2}])
    return slot


class Bridge:
    """The Astra XO bridge as app.py calls it (axo_limits.bridge_port / hold / spend / refund), recorded in order."""

    def __init__(self, app):
        self.app, self.calls, self.port, self.refuse, self.detail = app, [], 1, None, None
        m = app.axo_limits
        self.saved = {k: getattr(m, k) for k in ('bridge_port', 'hold', 'spend', 'refund', 'access')}
        m.bridge_port = lambda: self.port
        m.hold = self.hold
        m.spend = lambda ticket: self.calls.append('spend') or {'ok': True, 'left': 4}
        m.refund = lambda ticket: self.calls.append('refund') or {'ok': True, 'left': 5}
        m.access = lambda: None

    def hold(self, psn, detail=''):
        self.calls.append('hold')
        self.detail = detail
        if self.refuse:
            raise self.app.axo_limits.LimitError(self.refuse, 'refused here')
        return {'ticket': 'b' * 32, 'mode': 'limited', 'left': 4}

    def restore(self):
        for k, v in self.saved.items():
            setattr(self.app.axo_limits, k, v)


def upload(app, bridge):
    """app.job_upload with the transfer stood in: (error code or None, the bridge calls and SEND in order, the files the
    transfer was told to allow (UPLOAD_CHECK at that moment), or 'not sent')."""
    seen, real = {}, app._send_upload

    def fake_send(c, lib, up):
        bridge.calls.append('SEND')
        seen['expect'] = app.UPLOAD_CHECK['expect']
    app._send_upload = fake_send
    bridge.calls = []
    try:
        app.job_upload()
        code = None
    except app.Fail as e:
        code = e.code
    finally:
        app._send_upload = real
    return code, list(bridge.calls), seen.get('expect', 'not sent')


class FakeHelper:
    """A dt_source stand-in for _send_upload: prints `lines`."""

    def __init__(self, lines):
        self.stdout, self.pid = iter([x + '\n' for x in lines]), 0

    def poll(self):
        return 0

    def wait(self, *a):
        return 0


DONE = ['[tcp] connection from (\'192.0.2.7\', 50000)', '[data] GFP5 id=82 type=2 path=x size=1', '[data] GFP5 file complete id=82 bytes=1',
        '[cmd] response complete cmd=0xb3', '[cmd] response complete cmd=0x94']


def env_upload(app, bridge, lines=DONE):
    """app.job_upload with the real _send_upload and the helpers stood in (dt_metadata: nothing; dt_source: `lines`):
    (error code or None, error detail, the environment dt_source would get, the bridge calls)."""
    seen, saved = {}, (app.spawn, app.run_tool)

    def spawn(args, env=None, stdin_text=None):
        bridge.calls.append('SPAWN')
        seen['env'] = dict(env or {})
        return FakeHelper(lines)
    app.spawn, app.run_tool = spawn, lambda args, timeout=120: ''
    bridge.calls = []
    try:
        app.job_upload()
        code, detail = None, ''
    except app.Fail as e:
        code, detail = e.code, e.detail
    finally:
        app.spawn, app.run_tool = saved
    return code, detail, seen.get('env'), list(bridge.calls)


# ================= C: the code =================
def defs(src):
    tree = ast.parse(src)
    return ({n.name: ast.get_source_segment(src, n) for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))},
            [ast.dump(n) for n in tree.body if not isinstance(n, (ast.FunctionDef, ast.ClassDef))])


def added_removed(a, b):
    d = [x for x in difflib.unified_diff(a.splitlines(), b.splitlines(), lineterm='', n=0) if x[:1] in '+-' and not x.startswith(('+++', '---'))]
    return [x[1:] for x in d if x[0] == '+'], [x[1:] for x in d if x[0] == '-']


def users_of(src, const):
    """Top-level functions whose code holds the string constant `const`."""
    return sorted({f.name for f in ast.parse(src).body if isinstance(f, ast.FunctionDef) for x in ast.walk(f)
                   if isinstance(x, ast.Constant) and x.value == const})


def first_need_key(src):
    """0.3.2, the no-key rule (checklist item 5): `src` (a PS5 job of app.py) without its first statement when that is
    need_key() (engine\\test_no_key.py checks what it does), and whether it was."""
    fn = ast.parse(src).body[0]
    body = fn.body[1:] if ast.get_docstring(fn) is not None else fn.body
    first = body[0] if body else None
    if (isinstance(first, ast.Expr) and isinstance(first.value, ast.Call) and getattr(first.value.func, 'id', None) == 'need_key'
            and not first.value.args and first.lineno == first.end_lineno):
        lines = src.splitlines()
        return '\n'.join(lines[:first.lineno - 1] + lines[first.lineno:]), True
    return src, False


# 2026-12-14, the Save Garage bridge (owner's copy, Trial): a download or Upload that goes through Save Garage needs no
# GarlicSaves key here, so the way to it comes before need_key(). Exactly these lines, once, as the first statement; every
# other way still meets need_key() first (checked on the source with them taken out). Their own tests: engine\test_sgbridge.py
SG_UPLOAD = ("    send = sg_sender() if bridge_note(STATE['session']) else None   # 2026-12-14: this download goes back through Save Garage\n"
             "    if send is None:\n"
             "        need_key()                                  # 0.3.2: before any save is held (hold_save) or any helper starts\n",
             "    need_key()                                      # 0.3.2: before any save is held (hold_save) or any helper starts\n")
SG_DOWNLOAD = ("    if bridge_on():\n        return job_download_sg(owner)\n    need_key() ", "    need_key() ")


def without_bridge(src, lines):
    """(the source with the bridge's lines as they were before it, True when they are there once and start its first statement)."""
    body = ast.parse(src).body[0].body
    first = body[1] if ast.get_docstring(ast.parse(src).body[0]) is not None else body[0]
    ok = src.count(lines[0]) == 1 and src[:src.index(lines[0])].count('\n') == first.lineno - 1
    return (src.replace(lines[0], lines[1]), True) if ok else (src, False)


def t_code():
    old_src, new_src = OLD_APP.read_text('utf-8'), NEW_APP.read_text('utf-8')
    # 2026-12-12 (adversarial review of 0.9.4): the checks below compare lines as str.splitlines() cuts them. It also cuts
    # at \x0b \x0c \x1c-\x1e \x85 \u2028 \u2029, where Python does not: behind a comment, code could hide on a line that
    # looks unchanged. Neither file holds any of them.
    hide = re.compile('[\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029]')
    check(not hide.search(new_src) and not hide.search(NEW_SOURCE.read_text('utf-8')),
          'C0 app.py and dt_source.py: no character that splitlines() ends a line at and Python does not (code hidden behind it)')
    oa, na = defs(old_src)[0], defs(new_src)[0]
    same = ['job_upload', 'load_account', 'restore_session', 'settle_save', '_import_slot', 'start_job', 'kill_proc',
            'spawn', 'run_tool', 'vendor_env', 'read_slot', 'unlock_slots', 'use_console']
    # 0.3.2, the no-key rule: job_upload gains exactly one line, need_key(), as its first statement (before any save is held)
    keyed = dict(na)
    ju, sg_up = without_bridge(na['job_upload'], SG_UPLOAD)
    keyed['job_upload'], had = first_need_key(ju)
    had = had and sg_up
    # 0.6.4 (the owner: "the engine tests that fail now ... how to fix it?"): pinned to the last published editor, line for
    # line (engine\test_pins.py: 0.6.3, plus this update's own lines); every update since this round changed some of these
    # definitions on purpose, each with its own tests, so the old base could never pass again
    import test_pins
    diff = test_pins.drift('app.py', same) + ([] if had else ['job_upload: no need_key() first'])
    check(not diff, 'C1 app.py: %s are as in %s, line for line (job_upload: need_key() as its first statement, the 0.3.2 no-key '
          'rule)' % (', '.join(same), test_pins.BASE_NAME), diff)
    # 0.3.2 review: Restore original also puts back, by content, every other file that is not its orig copy (V2-V5)
    add, rem = added_removed(oa['job_restore'], na['job_restore'])
    jr = na['job_restore']
    check(len([x for x in add if 'restore_by_content(' in x]) == 1 and jr.count('restore_by_content(') == 1
          and jr.index("if s['modified']:") < jr.index('_use_base(s, None)') < jr.index('restore_by_content(sess)')
          < jr.index("STATE['readyToUpload'] = True") and not test_pins.drift('app.py', ['job_restore']),
          'C1 job_restore: one restore_by_content(sess) line (0.3.2 review), after the slots marked modified and before '
          'readyToUpload; as in %s, line for line' % test_pins.BASE_NAME, (add, rem, test_pins.diff_of('app.py', 'job_restore')))
    jd, sg_down = without_bridge(na['job_download'], SG_DOWNLOAD)
    jd, had = first_need_key(jd)        # 0.3.2, the no-key rule: need_key() first (checked here, then left out)
    # 1.0.1 (the owner: "add the GarlicSaves is down when server are down"): the GarlicSaves check raises garlic_fail()
    # (garlic_down when GarlicSaves' own server fails, else garlic_unreachable as before; engine\test_garlic_down.py D6).
    # That one line, there exactly once, is compared as 0.3.1's raise; everything else as before.
    j101 = jd.count("\n        raise garlic_fail()\n") == 1
    add, rem = added_removed(oa['job_download'], jd.replace("\n        raise garlic_fail()\n", "\n        raise Fail('garlic_unreachable')\n"))
    # 2026-12-12 (download-key-hint 9e3e6c4, in 0.9.4): two more lines, exactly these with their indent, in the error part
    # right after the rate-limit check (garlic_busy) and right before the slow-key check; what they do is tested in
    # engine\test_dl_port_retry.py (A6, A7). (The review of c0d8829: moved out of "if err:", under garlic_busy's raise,
    # before the rate-limit check or first in "if err:", each fails here.) The lines are compared as str.splitlines()
    # cuts them; it also cuts at \x0b \x0c \x1c-\x1e \x85 \u2028 \u2029, where Python does not, so behind a comment
    # code could hide on lines that look unchanged (the adversarial review of ab017f0): job_download holds none of them.
    # The 'no files' check is found as a whole line: a comment on the KEY_NONE lines may hold its text, and note_originals
    # could then go before build_accounts (every download would stop; the adversarial review of fc8d279).
    key = [x for x in add if 'KEY_NONE' in x]
    add = [x for x in add if x not in key]
    check(had and sg_down and j101 and rem == [] and len(add) == 1 and add[0].split('#')[0].rstrip() == '    note_originals(sess, accounts)'
          and jd.index("\n        raise Fail('download_failed', 'no files')\n") < jd.index('note_originals(sess, accounts)') < jd.index("sess / 'pristine'")
          and not re.search('[\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029]', na['job_download'])
          and [x.split('#')[0].rstrip() for x in key] == ['        if KEY_NONE.search(err):', "            raise Fail('garlic_unreachable', KEY_NONE_MSG)"]
          and "raise Fail('garlic_busy', LIMIT_DETAIL)\n%s\n        if KEY_SLOW.search(err) and" % '\n'.join(key) in jd,
          'C2 job_download: 0.3.1\'s plus one line, note_originals(sess, accounts), right after the files came over (before the '
          'pristine copies), and the no-key rule\'s need_key() as its first statement; and 0.9.4\'s two lines that say '
          'GarlicSaves gave no key, in the error part right after the rate-limit check and before the slow-key check',
          (had, add, key, rem))
    add, rem = added_removed(oa['_send_upload'], na['_send_upload'])
    pro_rem = [x for x in rem if re.search(r'ps5Pro|DT_PS5_PRO', x)]
    pro_add = [x for x in add if re.search(r'DT_PS5_PRO|\[compat\] power request|power_reply_line\(', x)]
    mine = [x for x in add if x not in pro_add]
    su = na['_send_upload']
    check(len(pro_rem) == 2 and len(pro_add) == 3 and "env['DT_EXPECT_SHA256'] = json.dumps(expect)" in su
          and "UPLOAD_CHECK['expect'], None" in su and '[guard] not sent' in su and 'upload_changed' in su
          and "env['DT_PS5_PRO']" not in su and not test_pins.drift('app.py', ['_send_upload']),
          'C3 _send_upload: the ps5-pro item\'s lines (2 out, 3 in) and this item\'s: the allowed files to dt_source '
          '(DT_EXPECT_SHA256) and its [guard] line -> upload_changed; as in %s, line for line' % test_pins.BASE_NAME,
          (pro_rem, pro_add, test_pins.diff_of('app.py', '_send_upload')))
    check(users_of(new_src, 'DT_EXPECT_SHA256') == ['_send_upload'] and 'DT_EXPECT_SHA256' not in old_src,
          'C3 app.py: only _send_upload passes DT_EXPECT_SHA256', users_of(new_src, 'DT_EXPECT_SHA256'))
    hs = na['hold_save']
    check(hs.index('UPLOAD_CHECK[\'expect\'] = None') < hs.index('if NO_LIMITS or not AXO_TOKEN:') < hs.index('upload_check()')
          < hs.index('axo_limits.hold('), 'C3 hold_save: forgets the last upload\'s files, returns at once in the owner\'s copy and '
          'outside Astra XO, else checks the bytes before any hold')
    os_, ns_ = OLD_SOURCE.read_text('utf-8'), NEW_SOURCE.read_text('utf-8')
    (do, mo), (dn, mn) = defs(os_), defs(ns_)
    pro = {'power_reply_kind', 'derive_session', 'serve_command', 'local_link_local', 'main'}
    item = {'own_files', 'CheckedFile', 'send_save_chunks'}
    later = {'data_ways', 'pick_way', 'watch_data', 'data_server', 'refuse_other_console'}       # 0.9.2: another address on the next try (engine\test_ipv6.py)
    console = {'serve_data', 'refuse_console_settings'}     # 1.2.5: Console Settings (engine\test_ps5pro.py C4, C5)
    changed = sorted(k for k in set(do) | set(dn) if do.get(k) != dn.get(k))
    check(set(do) <= set(dn) and set(changed) <= pro | item | later | console and {'own_files', 'CheckedFile'} <= set(dn) - set(do),
          'C4 dt_source.py: since 0.3.1 only the ps5-pro item\'s parts, this item\'s (own_files, CheckedFile, send_save_chunks) '
          'and 0.9.2\'s next try (data_ways, pick_way, watch_data, data_server, refuse_other_console) and 1.2.5\'s Console Settings '
          '(serve_data, refuse_console_settings) changed or were added', changed)
    tries = [m for m in mn if "id='DATA_TRY'" in m or "id='DATA_WAIT'" in m]
    check([m for m in mn if 'LOCAL_PSK' not in m and m not in tries] == mo and len(tries) == 2,
          'C4 dt_source.py module code: 0.3.1\'s (and the ps5-pro item\'s LOCAL_PSK, 0.9.2\'s DATA_WAIT and DATA_TRY)')
    add, rem = added_removed(do['send_save_chunks'], dn['send_save_chunks'])
    lines = dn['send_save_chunks'].splitlines()
    i = next((i for i, x in enumerate(lines) if 'own_files(' in x), 0)
    check(rem == [] and len(add) == 1 and add[0].strip().startswith('assets = own_files(assets)')
          and 'manifest_path.write_text' in lines[i - 1] and lines[i + 1].strip() == 'for entry, path in assets:',
          'C5 send_save_chunks: 0.3.1\'s plus one line, assets = own_files(assets), after the manifest is written and before the '
          'first record of the save', (add, rem))
    check(users_of(ns_, 'DT_EXPECT_SHA256') == ['own_files'] and 'DT_EXPECT_SHA256' not in os_,
          'C5 dt_source.py: only own_files reads DT_EXPECT_SHA256', users_of(ns_, 'DT_EXPECT_SHA256'))
    calls = sorted({f.name for f in ast.parse(ns_).body if isinstance(f, (ast.FunctionDef, ast.ClassDef)) for x in ast.walk(f)
                    if isinstance(x, ast.Call) and getattr(x.func, 'id', None) in ('own_files', 'CheckedFile')})
    check(calls == ['own_files', 'send_save_chunks'], 'C5 own_files is called by send_save_chunks only; CheckedFile made by own_files only', calls)


# ================= D: the decision =================
def t_decision(app, bridge):
    want = originals_now()
    # D1 a fresh download
    sess = make_session(app)
    rec = json.loads((sess / 'originals.json').read_text('utf-8'))
    check(rec == {'files': {'%s/%s' % (OWNER, TITLE): {n: sha(content(n)) for n in NAMES}}},
          'D1 note_originals: originals.json holds the SHA-256 of each of the 6 files the PS5 sent')
    chk = app.upload_check()
    check(chk == {'paid': False, 'expect': want, 'changed': [], 'files': 6},
          'D1 a fresh download: free, and the 6 files with their SHA-256 are what the transfer may send', chk)
    code, calls, expect = upload(app, bridge)
    check(code is None and calls == ['SEND'] and expect == want, 'D1 job_upload: no save held; the transfer gets the 6 files to check',
          (code, calls))
    check(any('free upload: all 6 save files are the PS5\'s own' in x['m'] for x in app.JOB['log']), 'D1 Show details says why it is free')
    # D2 edited
    edit(app, 'sdimg_SAVEDATASARC0001')
    edited = content('sdimg_SAVEDATASARC0001', b'edited')
    check(lib_file(sess, 'sdimg_SAVEDATASARC0001').read_bytes() == edited, 'D2 the edit (_import_slot) put the edited save into the '
          'transfer library (dt_local_saves import)')
    chk = app.upload_check()
    check(chk['paid'] and chk['changed'] == ['sdimg_SAVEDATASARC0001'] and chk['expect'] is None, 'D2 edited -> paid', chk)
    code, calls, expect = upload(app, bridge)
    check(code is None and calls == ['hold', 'SEND', 'spend'] and expect is None and bridge.detail == '1 save: bank',
          'D2 job_upload: a save held before the transfer, spent after it; nothing to check in the transfer', (code, calls, bridge.detail))
    # D3 Restore original
    app.job_restore()
    check(all(lib_file(sess, n).read_bytes() == content(n) for n in NAMES) and not any(s['modified'] for s in app.STATE['slots']),
          'D3 Restore original (job_restore) put the PS5\'s files back')
    code, calls, expect = upload(app, bridge)
    check(code is None and calls == ['SEND'] and expect == want, 'D3 restore untouched -> free', (code, calls))
    # D4 finding 11: Restore original, then the edited save (still in enc\ after the edit) copied into the library by hand
    shutil.copyfile(sess / 'enc' / 'sdimg_SAVEDATASARC0001', lib_file(sess, 'sdimg_SAVEDATASARC0001'))
    check(not any(s['modified'] for s in app.STATE['slots']), 'D4 control: no slot is marked modified (0.3.1 let this upload go free)')
    code, calls, expect = upload(app, bridge)
    check(code is None and calls == ['hold', 'SEND', 'spend'] and expect is None and bridge.detail == '1 save: not the PS5\'s own file',
          'D4 restore then tamper (finding 11) -> paid: a save held before the transfer', (code, calls, bridge.detail))
    check(any('not the PS5\'s own file of this download: sdimg_SAVEDATASARC0001' in x['m'] for x in app.JOB['log']),
          'D4 Show details names the file')
    lib_file(sess, 'sdimg_SAVEDATASARC0001').write_bytes(content('sdimg_SAVEDATASARC0001'))
    # D5 each file in turn: a byte changed, other bytes of the same size, one byte more, one byte less
    bad = []
    for name in NAMES:
        good = content(name)
        for kind, data in (('a byte', bytes([good[0] ^ 1]) + good[1:]), ('same size', content(name, b'other')),
                           ('longer', good + b'\0'), ('shorter', good[:-1])):
            lib_file(sess, name).write_bytes(data)
            with contextlib.redirect_stdout(io.StringIO()):       # dt_metadata notes a size change on its stdout
                chk = app.upload_check()
            if not (chk['paid'] and chk['changed'] == [name]):
                bad.append((name, kind, chk['changed']))
        lib_file(sess, name).write_bytes(good)
    check(not bad, 'D5 each of the 6 files changed in 4 ways (24 cases, slot files and the other two alike) -> paid, that file named', bad)
    check(app.upload_check()['paid'] is False, 'D5 the files put back -> free again')
    # D6 orig\ changed too: in this run the PS5's files are what note_originals saw, not orig\
    shutil.copyfile(sess / 'enc' / 'sdimg_SAVEDATASARC0001', sess / 'orig' / 'sdimg_SAVEDATASARC0001')
    shutil.copyfile(sess / 'enc' / 'sdimg_SAVEDATASARC0001', lib_file(sess, 'sdimg_SAVEDATASARC0001'))
    chk = app.upload_check()
    check(chk['paid'] and chk['changed'] == ['sdimg_SAVEDATASARC0001'], 'D6 the edit copied over orig\\ and the library -> paid', chk)
    edit(app, 'sdimg_SAVEDATASARC0001')
    app.job_restore()                              # Restore original imports what orig\ holds now: the edited save
    chk = app.upload_check()
    check(lib_file(sess, 'sdimg_SAVEDATASARC0001').read_bytes() == content('sdimg_SAVEDATASARC0001', b'edited') and chk['paid']
          and chk['changed'] == ['sdimg_SAVEDATASARC0001'] and not any(s['modified'] for s in app.STATE['slots']),
          'D6 an edit, then Restore original with a changed orig\\ copy: Restore imports it, the upload is still paid', chk)
    shutil.copyfile(sess / 'pristine' / OWNER / TITLE / 'sdimg_SAVEDATASARC0001', sess / 'orig' / 'sdimg_SAVEDATASARC0001')
    shutil.copyfile(sess / 'pristine' / OWNER / TITLE / 'sdimg_SAVEDATASARC0001', lib_file(sess, 'sdimg_SAVEDATASARC0001'))
    # D7 after a restart: the session's originals.json
    app.ORIGINALS.clear()
    check(app.upload_check() == {'paid': False, 'expect': want, 'changed': [], 'files': 6}, 'D7 after a restart: untouched -> free (originals.json)')
    for f in (sess / 'orig' / 'sdimg_SAVEDATAPlayer', lib_file(sess, 'sdimg_SAVEDATAPlayer')):
        f.write_bytes(content('sdimg_SAVEDATAPlayer', b'edited'))
    chk = app.upload_check()
    check(chk['paid'] and chk['changed'] == ['sdimg_SAVEDATAPlayer'], 'D7 after a restart: orig\\ and the library changed alike -> paid', chk)
    for f in (sess / 'orig' / 'sdimg_SAVEDATAPlayer', lib_file(sess, 'sdimg_SAVEDATAPlayer')):
        f.write_bytes(content('sdimg_SAVEDATAPlayer'))
    rec_text = (sess / 'originals.json').read_text('utf-8')
    for label, text in (('not JSON', '{"files": '), ('another account only', json.dumps({'files': {'99999999/%s' % TITLE: rec['files']['%s/%s' % (OWNER, TITLE)]}})),
                        ('a list', '[]'), ('no SHA-256 values', json.dumps({'files': {'%s/%s' % (OWNER, TITLE): {n: 'x' for n in NAMES}}}))):
        (sess / 'originals.json').write_text(text, 'utf-8')
        chk = app.upload_check()
        check(chk['paid'] and sorted(chk['changed']) == sorted(NAMES), 'D7 after a restart, originals.json %s -> paid (nothing counts as '
              'the PS5\'s own)' % label, chk['changed'])
    (sess / 'originals.json').write_text(rec_text, 'utf-8')
    # D8 a session downloaded before 0.3.2: orig\ where it matches pristine\
    sess = make_session(app, note=False)
    check(not (sess / 'originals.json').exists() and app.upload_check() == {'paid': False, 'expect': want, 'changed': [], 'files': 6},
          'D8 a session from before 0.3.2, untouched -> free (orig\\ matches pristine\\)')
    name = 'sdimg_sce_sdmemory'
    steps = [('the library changed', [lib_file(sess, name)], True), ('orig\\ changed too', [sess / 'orig' / name], True),
             ('pristine\\ changed too (all three alike: the documented limit)', [sess / 'pristine' / OWNER / TITLE / name], False)]
    for label, files, paid in steps:
        for f in files:
            f.write_bytes(content(name, b'edited'))
        chk = app.upload_check()
        check(chk['paid'] is paid and chk['changed'] == ([name] if paid else []), 'D8 before 0.3.2: %s -> %s' % (label, 'paid' if paid else 'free'), chk)
    for f in (lib_file(sess, name), sess / 'orig' / name, sess / 'pristine' / OWNER / TITLE / name):
        f.write_bytes(content(name))
    (sess / 'orig' / name).unlink()
    chk = app.upload_check()
    check(chk['paid'] and chk['changed'] == [name], 'D8 before 0.3.2: a file without its orig\\ copy -> paid', chk)
    shutil.copyfile(lib_file(sess, name), sess / 'orig' / name)
    acc = json.loads((sess / 'account.json').read_text('utf-8'))
    (sess / 'account.json').write_text(json.dumps(dict(acc, owner='99999999')), 'utf-8')
    chk = app.upload_check()
    check(chk['paid'] and len(chk['changed']) == 6, 'D8 before 0.3.2: orig\\ of another account -> paid', chk['changed'])
    (sess / 'account.json').write_text(json.dumps(acc), 'utf-8')
    # D9 manifests planted in the library
    sess = make_session(app)
    evil = content('sdimg_SAVEDATASARC0001', b'edited')
    lib = sess / 'lib'
    (lib / 'Saves' / OWNER / TITLE / 'evil.bin').write_bytes(evil)
    files = {n: (ps5_path(n), content(n)) for n in NAMES}
    files['evil.bin'] = files.pop('sdimg_SAVEDATASARC0001')[0], evil
    time.sleep(0.05)
    write_manifest(lib, 999, items_for(999, files), root_too=False)
    chk = app.upload_check()
    check(chk['paid'] and chk['changed'] == ['evil.bin'], 'D9 a newer manifest for the same save, sending another file under '
          'SARC0001\'s PS5 path -> paid (dt_metadata picks it)', chk)
    files = {n: (ps5_path(n), content(n)) for n in NAMES if n != 'sdimg_SAVEDATASARC0001'}
    copied = items_for(999, files)
    copied.insert(2, dict(copied[1], path=ps5_path('sdimg_SAVEDATASARC0001'),
                          header=gfp5(999, ps5_path('sdimg_SAVEDATASARC0001'), SIZES['sdimg_SAVEDATASARC0000']).hex()))
    write_manifest(lib, 999, copied, root_too=False)
    chk = app.upload_check()
    check(chk['paid'] and chk['changed'] == ['sdimg_SAVEDATASARC0000'], 'D9 a newer manifest sending the PS5\'s own SARC0000 under '
          'SARC0001\'s PS5 path (one slot copied over another) -> paid', chk)
    write_manifest(lib, 999, items_for(999, {n: (ps5_path(n), content(n)) for n in NAMES}), root_too=False)
    check(app.upload_check()['paid'] is False, 'D9 a newer manifest listing the PS5\'s own files -> free')
    shutil.rmtree(lib / 'Transfer-Metadata' / '999')
    (lib / 'Saves' / OWNER / TITLE / 'sdimg_SAVEDATASARC0099').write_bytes(evil)
    check(app.upload_check()['paid'] is False, 'D9 an extra file in the save folder that no manifest lists (never sent) -> free')
    (lib / '82').mkdir()
    (lib / '82' / 'sdimg_SAVEDATASARC0001').write_bytes(evil)
    lib_file(sess, 'sdimg_SAVEDATASARC0001').unlink()
    chk = app.upload_check()
    check(chk['paid'] and chk['changed'] == ['sdimg_SAVEDATASARC0001'], 'D9 the file moved to the old layout (lib\\82\\, where '
          'dt_source also looks) and changed -> paid', chk)
    (lib / '82' / 'sdimg_SAVEDATASARC0001').write_bytes(content('sdimg_SAVEDATASARC0001'))
    check(app.upload_check()['paid'] is False, 'D9 the PS5\'s own file there -> free')
    # D10 what cannot be worked out: dt_metadata cannot either, so nothing goes; edited slots decide, as in 0.3.1
    sess = make_session(app)
    db = sess / 'lib' / 'Transfer-Metadata' / 'metadata.db'
    db.rename(db.with_suffix('.gone'))
    check(app.upload_check() == {'paid': False, 'expect': {}, 'changed': [], 'files': 0},
          'D10 no metadata.db: free, and the transfer may send nothing at all')
    app.STATE['slots'][0]['modified'] = True
    chk = app.upload_check()
    check(chk['paid'] and chk['expect'] is None and chk['changed'] == [app.STATE['slots'][0]['file']], 'D10 ... with a slot marked modified -> paid', chk)
    app.STATE['slots'][0]['modified'] = False
    db.with_suffix('.gone').rename(db)
    lib_file(sess, 'sdimg_SAVEDATAPlayer').unlink()
    check(app.upload_check() == {'paid': False, 'expect': {}, 'changed': [], 'files': 0}, 'D10 a save file missing: free, may send nothing')
    lib_file(sess, 'sdimg_SAVEDATAPlayer').write_bytes(content('sdimg_SAVEDATAPlayer'))
    # D11 the bytes decide, not the flag
    app.STATE['slots'][1]['modified'] = True
    check(app.upload_check()['paid'] is False, 'D11 a slot marked modified whose bytes are all the PS5\'s own -> free (the bytes decide)')
    app.STATE['slots'][1]['modified'] = False
    # D12-D13 the owner's copy and the editor outside Astra XO never look
    lib_file(sess, 'sdimg_SAVEDATASARC0000').write_bytes(content('sdimg_SAVEDATASARC0000', b'edited'))
    app.STATE['slots'][0]['modified'] = True
    real_check, looked = app.upload_check, []
    app.upload_check = lambda: looked.append(1) or real_check()
    try:
        app.UPLOAD_CHECK['expect'] = {'left over': 'x'}
        app.OWNER_BUILD = app.NO_LIMITS = True     # 0.7.1: hold_save reads NO_LIMITS (OWNER_BUILD or FREE_BUILD), set at start
        code, calls, expect = upload(app, bridge)
        check(code is None and calls == ['SEND'] and expect is None and not looked,
              'D12 owner build, edited and changed: no save held, the bytes are not even read, nothing to check in the transfer', (code, calls, looked))
        app.OWNER_BUILD, app.NO_LIMITS, token = False, False, app.AXO_TOKEN
        app.AXO_TOKEN = ''
        code, calls, expect = upload(app, bridge)
        check(code is None and calls == ['SEND'] and expect is None and not looked, 'D13 standalone (outside Astra XO): the same', (code, calls))
        app.AXO_TOKEN = token
    finally:
        app.upload_check, app.OWNER_BUILD, app.NO_LIMITS = real_check, False, False
    # D14 an Astra XO without the bridge
    bridge.port = None
    code, calls, _ = upload(app, bridge)
    check(code == 'saves_old_loader' and calls == [], 'D14 old Astra XO: a changed upload is refused before anything is sent', (code, calls))
    lib_file(sess, 'sdimg_SAVEDATASARC0000').write_bytes(content('sdimg_SAVEDATASARC0000'))
    app.STATE['slots'][0]['modified'] = False
    code, calls, _ = upload(app, bridge)
    check(code is None and calls == ['SEND'], 'D14 old Astra XO: an untouched upload is free', (code, calls))
    bridge.port = 1
    # D15 a refused hold
    bridge.refuse = 'saves_none'
    lib_file(sess, 'sdimg_sce_sdmemory').write_bytes(content('sdimg_sce_sdmemory', b'edited'))
    code, calls, _ = upload(app, bridge)
    check(code == 'saves_none' and calls == ['hold'], 'D15 none left: a changed upload is refused, nothing sent', (code, calls))
    lib_file(sess, 'sdimg_sce_sdmemory').write_bytes(content('sdimg_sce_sdmemory'))
    code, calls, _ = upload(app, bridge)
    check(code is None and calls == ['SEND'], 'D15 none left: an untouched upload is free', (code, calls))
    bridge.refuse = None
    # D16 what the real _send_upload hands dt_source
    code, _, env, calls = env_upload(app, bridge)
    check(code is None and calls == ['SPAWN'] and json.loads(env.get('DT_EXPECT_SHA256', 'null')) == want and app.UPLOAD_CHECK['expect'] is None,
          'D16 a free upload: dt_source gets DT_EXPECT_SHA256 with the 6 PS5 paths and their SHA-256 (used once, then forgotten)', (code, calls))
    lib_file(sess, 'sdimg_SAVEDATASARC0002').write_bytes(content('sdimg_SAVEDATASARC0002', b'edited'))
    code, _, env, calls = env_upload(app, bridge)
    check(code is None and calls == ['hold', 'SPAWN', 'spend'] and 'DT_EXPECT_SHA256' not in env, 'D16 a paid upload: no DT_EXPECT_SHA256', (code, calls))
    app.OWNER_BUILD = app.NO_LIMITS = True
    code, _, env, calls = env_upload(app, bridge)
    app.OWNER_BUILD = app.NO_LIMITS = False
    check(code is None and calls == ['SPAWN'] and 'DT_EXPECT_SHA256' not in env, 'D16 the owner build: no DT_EXPECT_SHA256', (code, calls))
    lib_file(sess, 'sdimg_SAVEDATASARC0002').write_bytes(content('sdimg_SAVEDATASARC0002'))
    guard = '[guard] not sent: sdimg_SAVEDATASARC0002 (changed after Upload was pressed)'
    code, detail, env, calls = env_upload(app, bridge, DONE[:1] + [guard] + DONE[1:])
    check(code == 'upload_changed' and detail.startswith('sdimg_SAVEDATASARC0002 changed after Upload was pressed') and not PRIVATE.search(detail)
          and calls == ['SPAWN'], 'D16 dt_source\'s [guard] line: the upload stops as upload_changed, the file named, no path or ID',
          (code, detail, calls))


# ================= V: the 0.3.2 review =================
def old_function(app, name):
    """A function of 0.3.1's app.py (backups\\before-0.3.2), run with this app module's globals: the same temp folders and
    stand-ins (the 0.3.1 controls of V)."""
    node = next(n for n in ast.parse(OLD_APP.read_text('utf-8')).body if isinstance(n, ast.FunctionDef) and n.name == name)
    ns = {}
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(OLD_APP), 'exec'), app.__dict__, ns)
    return ns[name]


def logged(app):
    return [x['m'] for x in app.JOB['log']]


def t_review(app, bridge, real_history):
    want = originals_now()
    old_restore = old_function(app, 'job_restore')
    # V1 note_originals only where an upload is priced (hold_save: the user build under Astra XO). After a download the
    # owner's copy and the editor outside Astra XO hash nothing, keep nothing and write no originals.json
    hashed, real_sha, saved = [], app._sha256, (app.OWNER_BUILD, app.AXO_TOKEN, app.NO_LIMITS)
    app._sha256 = lambda f: hashed.append(Path(f).name) or real_sha(f)
    try:
        for label, owner_build, token in (('the owner build', True, saved[1]), ('the editor outside Astra XO', False, '')):
            app.OWNER_BUILD, app.AXO_TOKEN, app.NO_LIMITS = owner_build, token, owner_build   # 0.7.1: NO_LIMITS goes with it
            hashed.clear()
            app.JOB['log'] = []
            kept = dict(app.ORIGINALS)
            sess = make_session(app)                    # note_originals as job_download calls it, right after the files came
            check(not (sess / 'originals.json').exists() and not hashed and app.ORIGINALS == kept
                  and not any('own files of this download' in x for x in logged(app)),
                  'V1 a download in %s: nothing hashed, no originals.json, nothing kept in memory or said in Show details' % label,
                  (len(hashed), (sess / 'originals.json').exists(), logged(app)[-2:]))
        app.OWNER_BUILD, app.AXO_TOKEN, app.NO_LIMITS = saved
        hashed.clear()
        app.JOB['log'] = []
        sess = make_session(app)
        check((sess / 'originals.json').exists() and sorted(hashed) == sorted(NAMES)
              and 'noted the PS5\'s own files of this download: 6' in logged(app),
              'V1 a download in the user build under Astra XO: the 6 files hashed and noted, as before', len(hashed))
    finally:
        app._sha256 = real_sha
        app.OWNER_BUILD, app.AXO_TOKEN, app.NO_LIMITS = saved
    # V2 an edit whose import replaced the file in the library and then failed (the slot is not marked modified): an upload
    # holds a save (the bytes are not the PS5's); Restore original now puts the PS5's file back by content, free again
    sess = make_session(app)
    name = 'sdimg_SAVEDATASARC0001'
    real_tool = app.run_tool

    def import_then_fail(args, timeout=120):
        real_tool(args, timeout)                        # dt_local_saves import: the edited save replaces the library file...
        raise app.Fail('tool_failed', 'the manifest could not be written')     # ...then it fails, as a locked manifest can
    app.run_tool = import_then_fail
    try:
        edit(app, name)
        code = None
    except app.Fail as e:
        code = e.code
    finally:
        app.run_tool = real_tool
    slot = next(s for s in app.STATE['slots'] if s['file'] == name)
    chk = app.upload_check()
    check(code == 'tool_failed' and lib_file(sess, name).read_bytes() == content(name, b'edited') and not slot['modified']
          and chk['paid'] and chk['changed'] == [name],
          'V2 an edit whose import replaced the file and then failed: the edited save is in the library, its slot not marked '
          'modified, an upload holds a save', (code, slot['modified'], chk['changed']))
    old_restore()
    check(lib_file(sess, name).read_bytes() == content(name, b'edited') and app.upload_check()['paid'],
          'V2 control: 0.3.1\'s Restore original (only the slots marked modified) left it there, so the upload still held a save')
    app.JOB['log'] = []
    app.job_restore()
    check(all(lib_file(sess, n).read_bytes() == content(n) for n in NAMES)
          and app.upload_check() == {'paid': False, 'expect': want, 'changed': [], 'files': 6}
          and 'Restore original: %s was not the downloaded file; put back' % name in logged(app),
          'V2 Restore original puts it back by content (Show details names the file): free again', logged(app)[-4:])
    code, calls, expect = upload(app, bridge)
    check(code is None and calls == ['SEND'] and expect == want, 'V2 the upload after it: no save held, the 6 PS5 files to check',
          (code, calls))
    # V3 the upload_changed advice: a free upload whose file changes in the library while the editor waits for the PS5
    # stops as upload_changed; its detail says what each way costs, and Restore original then makes the upload free
    sess = make_session(app)
    real_stage = app.stage

    def stage(s, **kw):
        if s == 'waiting_console':                      # after the free decision: the file changes in the library
            lib_file(sess, name).write_bytes(content(name, b'edited'))
        return real_stage(s, **kw)
    guard = '[guard] not sent: %s (changed after Upload was pressed)' % name
    app.stage = stage
    try:
        code, detail, env, calls = env_upload(app, bridge, DONE[:1] + [guard] + DONE[1:])
    finally:
        app.stage = real_stage
    check(code == 'upload_changed' and calls == ['SPAWN'] and 'DT_EXPECT_SHA256' in env,
          'V3 a free upload, a file changed while the editor waits for the PS5: upload_changed, no save asked', (code, calls))
    check(detail.startswith(name + ' changed after Upload was pressed') and 'Restore original first to send them for free' in detail
          and 'uses one of your saves' in detail and len(detail) <= 300 and not PRIVATE.search(detail),
          'V3 its detail: Restore original first is free, Upload again uses a save; the file name only (%d characters)' % len(detail),
          detail)
    old_restore()
    check(app.upload_check()['paid'], 'V3 control: after 0.3.1\'s Restore original the changed file stayed, the next upload held a save')
    app.job_restore()
    code, calls, expect = upload(app, bridge)
    check(lib_file(sess, name).read_bytes() == content(name) and code is None and calls == ['SEND'] and expect == want,
          'V3 Restore original, then Upload: the PS5\'s own file is back, no save held', (code, calls))
    # V3b 0.3.2 final check: an account with no save to use (Off, or limited with none left, by the limits the page shows)
    # cannot send the changed file, so the detail leaves Upload again out (the page then offers only Restore original); an
    # account that can pay, or whose limits are not known, gets the detail as before, byte for byte
    as_before = ('sdimg_SAVEDATASARC0001 changed after Upload was pressed, so it was not sent (a free upload sends only the '
                 'PS5\'s own files). Press Restore original first to send them for free; Upload again sends this file as it is '
                 'and uses one of your saves.')
    without = as_before[:as_before.index('; Upload again')] + '.'
    pay, none = app.guard_detail(guard), app.guard_detail(guard, no_save=True)
    check(pay == app.guard_detail(guard, no_save=False) == as_before and detail == as_before,
          'V3b guard_detail for an account that can pay or whose limits are not known: the text as before (V3\'s detail too)', pay)
    check(none == without and 'Upload again' not in none and 'one of your saves' not in none and not PRIVATE.search(none),
          'V3b guard_detail with no save to use: the same text without its Upload again half', none)
    saved_limits = dict(app.LIMITS)
    off, empty, one = ({'mode': 'off', 'limit': 0, 'used': 0, 'left': 0}, {'mode': 'limited', 'limit': 20, 'used': 20, 'left': 0},
                       {'mode': 'limited', 'limit': 20, 'used': 19, 'left': 1})
    try:
        rule = []
        for v, want_none in ((off, True), (empty, True), (dict(empty, left=None), True), (one, False),
                             ({'mode': 'unlimited', 'limit': None, 'used': 3, 'left': None}, False), (None, False)):
            app.LIMITS.update(t=time.time(), v=v, busy=False)      # the limits the page shows now (no refresh starts)
            rule.append((v and v['mode'], v and v['left'], app.no_save_to_use(), want_none))
        check(all(r[2] == r[3] for r in rule),
              'V3b no_save_to_use, the page\'s rule: Off and limited with none left (or left unknown) have no save to use; 1 left, '
              'unlimited and limits not known do', rule)
        app.LIMITS.update(t=time.time(), v=off, busy=False)
        outside = []
        for attrs in ((('OWNER_BUILD', True), ('NO_LIMITS', True)), (('AXO_TOKEN', ''),)):   # 0.7.1: the owner build is NO_LIMITS too
            kept = [(a, getattr(app, a)) for a, _ in attrs]
            for a, value in attrs:
                setattr(app, a, value)
            try:
                outside.append(app.no_save_to_use())
            finally:
                for a, value in kept:
                    setattr(app, a, value)
        kept, bridge.port = bridge.port, None       # an Astra XO without the bridge
        try:
            outside.append(app.no_save_to_use())
        finally:
            bridge.port = kept
        check(outside == [False, False, False], 'V3b no_save_to_use in the owner build, outside Astra XO and in an Astra XO without '
              'the bridge: False (no limits there, as limits_state)', outside)
        got = {}
        for label, v in (('Off', off), ('none left', empty), ('1 left', one), ('limits not known', None)):
            app.LIMITS.update(t=time.time(), v=v, busy=False)
            code, d, _, calls = env_upload(app, bridge, DONE[:1] + [guard] + DONE[1:])
            got[label] = (code, calls, d)
        check(got['Off'] == got['none left'] == ('upload_changed', ['SPAWN'], none),
              'V3b dt_source\'s [guard] line, no save to use (Off; none left): upload_changed, its detail without Upload again', got)
        check(got['1 left'] == got['limits not known'] == ('upload_changed', ['SPAWN'], as_before),
              'V3b dt_source\'s [guard] line, an account that can pay (1 left; limits not known): the detail as before', got)
    finally:
        app.LIMITS.update(saved_limits)
    copies = {}
    for rel in ('ui', 'ui-next'):           # the page selftest's copies of both texts (ENGINE_DETAIL), the file named the same
        m = re.search(r'const ENGINE_DETAIL = \{\s*pay:("(?:[^"\\\n]|\\.)*"),\s*none:("(?:[^"\\\n]|\\.)*")\s*\}',
                      (ROOT / rel / 'selftest.cjs').read_text('utf-8'))
        copies[rel] = (json.loads(m.group(1)), json.loads(m.group(2))) if m else None
    check(copies == {'ui': (pay, none), 'ui-next': (pay, none)},
          'V3b ui\\ and ui-next\\selftest.cjs: their copies of the detail (ENGINE_DETAIL) are what guard_detail returns', copies)
    # V4 a file that is no story slot (the Player file), changed outside the editor: Restore original puts it back too
    sess = make_session(app)
    lib_file(sess, 'sdimg_SAVEDATAPlayer').write_bytes(content('sdimg_SAVEDATAPlayer', b'edited'))
    check(app.upload_check()['changed'] == ['sdimg_SAVEDATAPlayer'], 'V4 the Player file changed in the library: paid')
    app.job_restore()
    check(lib_file(sess, 'sdimg_SAVEDATAPlayer').read_bytes() == content('sdimg_SAVEDATAPlayer') and app.upload_check()['paid'] is False,
          'V4 Restore original puts back a changed file that is no story slot too: free')
    # V5 what Restore original leaves alone: a file without its orig copy, and a file missing from the library; it still
    # finishes, ready to upload, as before
    other, gone = 'sdimg_SAVEDATASettingsProfileSettings', 'sdimg_SAVEDATASARC0002'
    (sess / 'orig' / other).unlink()
    lib_file(sess, other).write_bytes(content(other, b'edited'))
    lib_file(sess, gone).unlink()
    app.STATE['readyToUpload'] = False
    try:
        app.job_restore()
        end = 'done'
    except Exception as e:
        end = repr(e)[:200]
    check(end == 'done' and lib_file(sess, other).read_bytes() == content(other, b'edited') and not lib_file(sess, gone).exists()
          and app.STATE['readyToUpload'], 'V5 a file without its orig copy and one missing from the library: left as they are, '
          'Restore original still finishes', end)
    # V6 History (record_history): in the user build "Originals restored" only for a free upload; a paid one says so and
    # names the files that were not the PS5's own with no edit made here; the owner's copy as 0.3.1 (the slots marked)
    app.record_history = real_history
    last = lambda: json.loads(app.HISTORY_FILE.read_text('utf-8').splitlines()[-1])
    try:
        sess = make_session(app)
        upload(app, bridge)
        r = last()
        check(r['restored'] is True and r.get('paid') is False and r['slots'] == [] and r.get('notOwn') == [],
              'V6 a free upload: restored (the page\'s "Originals restored"), paid false', r)
        lib_file(sess, name).write_bytes(content(name, b'edited'))
        code, calls, _ = upload(app, bridge)
        r = last()
        check(calls == ['hold', 'SEND', 'spend'] and r['restored'] is False and r.get('paid') is True and r['slots'] == []
              and r.get('notOwn') == [name], 'V6 a paid upload with no edit made here: not "Originals restored", paid, the file named', r)
        old_function(app, 'record_history')(sess, app.STATE['console'])
        check(last()['restored'] is True, 'V6 control: 0.3.1\'s record_history called that upload "Originals restored"')
        lib_file(sess, name).write_bytes(content(name))
        edit(app, 'sdimg_SAVEDATASARC0002')
        code, calls, _ = upload(app, bridge)
        r = last()
        check(calls == ['hold', 'SEND', 'spend'] and r['restored'] is False and r.get('paid') is True and r.get('notOwn') == []
              and [(s['file'], s['changes']) for s in r['slots']] == [('sdimg_SAVEDATASARC0002', [{'kind': 'bank', 'from': 1, 'to': 2}])],
              'V6 an edited save: its change listed, paid, nothing else named', r)
        app.OWNER_BUILD = app.NO_LIMITS = True
        try:
            code, calls, _ = upload(app, bridge)
        finally:
            app.OWNER_BUILD = app.NO_LIMITS = False
        r = last()
        check(calls == ['SEND'] and r['restored'] is False and [s['file'] for s in r['slots']] == ['sdimg_SAVEDATASARC0002']
              and 'paid' not in r and 'notOwn' not in r,
              'V6 the owner build: as 0.3.1, from the slots marked modified (no paid, no notOwn)', r)
        lib_file(sess, 'sdimg_SAVEDATASARC0002').write_bytes(content('sdimg_SAVEDATASARC0002'))     # still marked modified
        code, calls, _ = upload(app, bridge)
        r = last()
        check(calls == ['SEND'] and r['restored'] is True and r.get('paid') is False and r['slots'] == [],
              'V6 a slot still marked modified whose bytes are the PS5\'s own: free, so restored, no change listed', r)
    finally:
        app.record_history = lambda sess, c: None


# ================= G: dt_source's send-time check =================
def load_source(path, name):
    """A dt_source.py as a module of its own (executed from its text: nothing cached), its prints and records captured."""
    mod = types.ModuleType(name)
    mod.__file__ = str(path)
    exec(compile(Path(path).read_text('utf-8'), str(path), 'exec'), mod.__dict__)
    mod.LINES, mod.RECS = [], []
    mod.print = lambda *a, sep=' ', end='\n', file=None, flush=False: mod.LINES.append(sep.join(map(str, a)))
    mod.send_record = lambda sock, key, nonce, seq, data: mod.RECS.append((seq, bytes(data)))
    return mod


def files_of(recs):
    """{file name: bytes} sent in `recs` (a save's GFP5 records), and whether its final header came."""
    out, cur, left, final = {}, None, 0, False
    for _, r in recs:
        if left:
            out[cur] += r
            left -= len(r)
        elif len(r) == 1304 and struct.unpack_from('<I', r)[0] == 0x35504647:
            if r[274]:
                final = True
                continue
            cur = r[276:1300].split(b'\0', 1)[0].decode().rsplit('/', 1)[-1]
            out[cur], left = b'', struct.unpack_from('<Q', r, 0x20)[0]
    return out, final


def t_guard(app):
    sess = make_session(app)
    lib, up = sess / 'lib', sess / 'upload'
    up.mkdir()
    with contextlib.redirect_stdout(io.StringIO()):
        META.create_filtered_metadata(up / 'generated-metadata.db', lib / 'Transfer-Metadata' / 'metadata.db', OWNER, 'tester', [ENTRY],
                                      lib, up / 'generated-upload-manifest.json')
    os.environ.update(DT_ASSETS=str(lib), DT_MANIFEST=str(up / 'generated-upload-manifest.json'),
                      DT_METADATA=str(up / 'generated-metadata.db'), DT_UPLOAD_KIND='save')
    old, new = load_source(OLD_SOURCE, 'dt_source_031'), load_source(NEW_SOURCE, 'dt_source_032')
    want = originals_now()

    def send(mod, file_type=2, expect=None):
        if expect is None:
            os.environ.pop('DT_EXPECT_SHA256', None)
        else:
            os.environ['DT_EXPECT_SHA256'] = expect if isinstance(expect, str) else json.dumps(expect)
        del mod.RECS[:], mod.LINES[:]
        try:
            mod.send_save_chunks(None, b'k' * 16, b'n' * 4, 7, file_type, ENTRY)
            err = None
        except Exception as e:
            err = e
        os.environ.pop('DT_EXPECT_SHA256', None)
        return list(mod.RECS), list(mod.LINES), err
    try:
        o2, n2, n2g = send(old, 2), send(new, 2), send(new, 2, want)
        sent, final = files_of(n2[0])
        check(o2[2] is None and n2[2] is None and n2[:2] == o2[:2] and sent == {n: content(n) for n in NAMES} and final,
              'G1 no DT_EXPECT_SHA256: send_save_chunks sends byte for byte what 0.3.1 sends (%d records, the 6 files, the final header)' % len(o2[0]))
        check(n2g[2] is None and n2g[:2] == o2[:2], 'G2 DT_EXPECT_SHA256 with the PS5\'s own files: the same records and lines, in the same chunks')
        o3, n3, n3g = send(old, 3), send(new, 3), send(new, 3, want)
        check(n3[:2] == o3[:2] and n3g[:2] == o3[:2] and o3[2] is None and n3g[2] is None,
              'G2 a header-only request (type 3): the same records as 0.3.1, with and without the check')
        bad, quiet = [], contextlib.redirect_stdout(io.StringIO())      # dt_metadata notes a size change on its stdout
        for name in NAMES:
            good = content(name)
            for kind, data in (('a byte', good[:-1] + bytes([good[-1] ^ 0x80])), ('another file', content(name, b'edited')),
                               ('longer', good + b'x')):
                lib_file(sess, name).write_bytes(data)
                with quiet:
                    recs, lines, err = send(new, 2, want)
                    ctl = send(old, 2)
                guard = [x for x in lines if x.startswith('[guard]')]
                if not (isinstance(err, ValueError) and recs == [] and guard == ['[guard] not sent: %s (changed after Upload was pressed)' % name]
                        and not any(x.startswith('[data]') for x in lines) and files_of(ctl[0])[0].get(name) == data):
                    bad.append((name, kind, len(recs), lines[-2:], repr(err)))
            lib_file(sess, name).write_bytes(good)
            with quiet:
                send(old, 2)                        # the transfer's manifest back to this file's size
        check(not bad, 'G3 each of the 6 files changed in 3 ways (18 cases): not one record of the save goes, one [guard] line names the '
              'file (control: 0.3.1 sends the changed file)', bad)
        for label, expect in (('one PS5 path missing', {k: v for k, v in want.items() if not k.endswith('SARC0002')}),
                              ('another file\'s SHA-256 under a path', dict(want, **{ps5_path('sdimg_SAVEDATASARC0000'): want[ps5_path('sdimg_SAVEDATASARC0001')]})),
                              ('nothing allowed ({})', {}), ('not JSON', '{"'), ('a list', '[]'), ('upper-case SHA-256 (still the same files)', None)):
            if expect is None:
                recs, lines, err = send(new, 2, {k: v.upper() for k, v in want.items()})
                check(err is None and recs == o2[0], 'G4 %s: sent as 0.3.1 sends it' % label)
                continue
            recs, lines, err = send(new, 2, expect)
            check(isinstance(err, ValueError) and recs == [] and len([x for x in lines if x.startswith('[guard] not sent: ')]) == 1,
                  'G4 DT_EXPECT_SHA256 with %s: nothing of the save goes' % label, (len(recs), lines[-2:]))
        real_validate = new.validate_payload

        def racing(path, file_id, entry):        # the file is replaced right after dt_source looked at it, before it is sent
            size = real_validate(path, file_id, entry)
            if path.name == 'sdimg_SAVEDATASARC0002':
                path.write_bytes(content('sdimg_SAVEDATASARC0002', b'edited'))
            return size
        new.validate_payload = racing
        try:
            recs, lines, err = send(new, 2, want)
        finally:
            new.validate_payload = real_validate
            lib_file(sess, 'sdimg_SAVEDATASARC0002').write_bytes(content('sdimg_SAVEDATASARC0002'))
        check(isinstance(err, ValueError) and recs == [] and '[guard] not sent: sdimg_SAVEDATASARC0002 (changed after Upload was pressed)' in lines,
              'G5 a file replaced between dt_source\'s own look at it and the send: nothing of the save goes', (len(recs), lines[-2:]))
        lib_file(sess, 'sdimg_SAVEDATAPlayer').write_bytes(content('sdimg_SAVEDATAPlayer', b'edited'))
        recs, lines, err = send(new, 3, want)
        lib_file(sess, 'sdimg_SAVEDATAPlayer').write_bytes(content('sdimg_SAVEDATAPlayer'))
        check(isinstance(err, ValueError) and recs == [], 'G5 a header-only request (type 3) with a changed file: refused too')
        guards = [x for x in new.LINES + lines if x.startswith('[guard]')]
        check(guards and not any(PRIVATE.search(x) for x in guards), 'G6 the [guard] line carries a file name only: no PS5 path, account or ID', guards)
    finally:
        for k in ('DT_ASSETS', 'DT_MANIFEST', 'DT_METADATA', 'DT_UPLOAD_KIND', 'DT_EXPECT_SHA256'):
            os.environ.pop(k, None)


# ================= E: end to end with a real helper =================
def oracle_key(asked):
    """The fake key service's 40 bytes for 32 asked bytes: PS5->PC key, PC->PS5 key, then their nonce prefixes."""
    return hashlib.sha256(b'gse-fake-oracle-a' + asked).digest() + hashlib.sha256(b'gse-fake-oracle-b' + asked).digest()[:8]


class Oracle:
    """Stands in for the editor's key relay on 127.0.0.1: 32 bytes in, 40 bytes out."""

    def __init__(self):
        self.sock = socket.socket()
        self.sock.bind(('127.0.0.1', 0))
        self.sock.listen(64)
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while True:
            try:
                c, _ = self.sock.accept()
            except OSError:
                return
            threading.Thread(target=self._one, args=(c,), daemon=True).start()

    def _one(self, c):
        with c:
            try:
                c.settimeout(10)
                c.sendall(oracle_key(recv_exact(c, 32)))
            except (OSError, EOFError):
                pass


class Channel:
    """The fake PS5's end of one encrypted connection, with the fake key service's keys."""

    def __init__(self, sock, client_value, server_value):
        k = oracle_key(client_value + server_value)
        self.sock, self.tx, self.rx, self.txn, self.rxn = sock, k[:16], k[16:32], k[32:36], k[36:40]
        self.out = self.inn = 0

    def send(self, data):
        send_record(self.sock, self.tx, self.txn, self.out, data)
        self.out += 1

    def recv(self):
        r = recv_record(self.sock, self.rx, self.rxn, self.inn)
        self.inn += 1
        return r


def command_hello(sock):
    hello = recv_exact(sock, 64)
    cv = os.urandom(16)
    sock.sendall(cv + bytes(48))
    ch = Channel(sock, cv, hello[:16])
    ch.send(b'')
    return ch


def data_hello(sock):
    cv = os.urandom(16)
    sock.sendall(cv + bytes(48))
    hello = recv_exact(sock, 64)
    ch = Channel(sock, cv, hello[:16])
    ch.send(b'')
    return ch


def ask(ch, cmd, sub, version, body):
    ch.send(struct.pack('<BBHIQ', cmd, sub, version, 0, len(body)))
    if body:
        ch.send(body)
    got = []
    while True:
        head = ch.recv()
        got.append(head)
        result, size = struct.unpack('<BBHIQ', head)[3:]
        if result == 33:
            continue
        n = 0
        while n < size:
            part = ch.recv()
            got.append(part)
            n += len(part)
        return got


def power_body():
    """A made-up 88-byte power request (random bytes, hardware 1): the original reply, data over IPv4."""
    b = bytearray(random.Random(5).randbytes(88))
    struct.pack_into('<I', b, 44, 1)
    struct.pack_into('<I', b, 48, 0x287)
    b[52:56] = bytes(4)
    struct.pack_into('<I', b, 76, 0x14230000)
    struct.pack_into('<I', b, 84, 0x14230000)
    return bytes(b)


def fake_ps5(entry_id):
    """The PS5's side of a send-back against the helper on 127.0.0.1:P (commands) and P+1 (data): a power request, the save
    over the data connection (every file, then its final header), then done (0xB3, 0x94)."""
    out = {'recs': [], 'data_error': None, 'cmd_error': None}
    try:
        with socket.create_connection(('127.0.0.1', P), timeout=20) as s:
            s.settimeout(20)
            ch = command_hello(s)
            ask(ch, 0x93, 6, 0x140, power_body())
            try:
                with socket.create_connection(('127.0.0.1', P + 1), timeout=20) as d:
                    d.settimeout(20)
                    dch = data_hello(d)
                    body = struct.pack('<II', 2, entry_id)
                    dch.send(struct.pack('<BBHIQ', 0xB2, 3, 0x140, 0, len(body)))
                    dch.send(body)
                    out['ack'] = dch.recv()
                    while True:
                        r = dch.recv()
                        out['recs'].append((len(out['recs']), r))
                        if len(r) == 1304 and struct.unpack_from('<I', r)[0] == 0x35504647 and r[274]:
                            break
                    dch.send(struct.pack('<BBHIQ', 0xB3, 4, 0x140, 0, 0))
                    dch.recv()
            except Exception as e:
                out['data_error'] = type(e).__name__
            ask(ch, 0xB3, 4, 0x140, b'')
            ask(ch, 0x94, 2, 0x140, b'')
    except Exception as e:
        out['cmd_error'] = type(e).__name__
    out['files'], out['final'] = files_of(out['recs'])
    return out


def ports_free(base):
    socks = []
    try:
        for port in (base, base + 1):
            s = socket.socket()
            socks.append(s)
            s.bind(('0.0.0.0', port))
            s.listen(1)
        u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        socks.append(u)
        if os.name == 'nt':
            u.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        u.bind(('0.0.0.0', base + 2))
        return True
    except OSError:
        return False
    finally:
        for s in socks:
            s.close()


def e_case(app, bridge, real_spawn, real_run_tool, prepare=None, during=None, before_metadata=None, owner=False):
    """One upload through the job framework (start_job, job_upload, the real _send_upload, dt_metadata and dt_source on the
    spare ports) and the fake PS5. Returns what happened."""
    sess = make_session(app)
    if prepare:
        prepare(sess)
    seen = {}
    bridge.calls = []

    def spawn(args, env=None, stdin_text=None):
        bridge.calls.append('SPAWN')
        seen['env'] = dict(env or {})
        env = dict(env or {}, DT_PORT=str(P), DT_DATA_PORT=str(P + 1), DT_DISCOVERY_PORT=str(P + 2))
        if {env['DT_PORT'], env['DT_DATA_PORT'], env['DT_DISCOVERY_PORT']} & {'1004', '1005', '1006'}:
            raise RuntimeError('refusing a PS5 port')
        seen['p'] = real_spawn(args, env=env, stdin_text=stdin_text)
        return seen['p']

    def run_tool(args, timeout=120):
        if before_metadata and args and args[0] == 'poc.dt_metadata':
            before_metadata(sess)
        return real_run_tool(args, timeout)
    app.spawn, app.run_tool = spawn, run_tool
    app.OWNER_BUILD = app.NO_LIMITS = owner
    log = sess / 'upload' / 'dt-source.log'
    text = lambda: log.read_text('utf-8', 'replace') if log.is_file() else ''
    ps5 = None
    try:
        app.JOB['status'] = 'idle'
        app.start_job('upload', app.job_upload)
        wait_for(lambda: app.JOB['status'] != 'running' or (('source listening on %d' % P) in text() and ('listening on UDP %d' % (P + 2)) in text()), 60)
        if app.JOB['status'] == 'running':
            if during:
                during(sess)
            ps5 = fake_ps5(ENTRY)
        wait_for(lambda: app.JOB['status'] != 'running', 60)
    finally:
        if app.JOB['status'] == 'running':
            app.kill_proc()
            wait_for(lambda: app.JOB['status'] != 'running', 30)
        app.spawn, app.run_tool, app.OWNER_BUILD, app.NO_LIMITS = real_spawn, real_run_tool, False, False
    return {'status': app.JOB['status'], 'error': app.JOB.get('error'), 'calls': list(bridge.calls), 'env': seen.get('env', {}),
            'ps5': ps5 or {}, 'uploaded': (sess / 'uploaded').exists(), 'ended': seen.get('p') is not None and seen['p'].poll() is not None,
            'log': [x['m'] for x in app.JOB['log']], 'sess': sess}


def t_end_to_end(app, bridge, real_spawn, real_run_tool):
    if os.name != 'nt':
        skip('E1-E5', 'Windows only (the helper joins the engine\'s job object)')
        return
    if not check(ports_free(P), 'E0 the spare ports %d-%d are free' % (P, P + 2)):
        return
    want = {n: content(n) for n in NAMES}
    shas = originals_now()
    r = e_case(app, bridge, real_spawn, real_run_tool)
    got = r['ps5'].get('files')
    check(r['status'] == 'done' and r['calls'] == ['SPAWN'] and r['uploaded'] and r['ended'],
          'E1 untouched: the upload finishes with no save held (bridge never asked); the helper is gone after it', (r['status'], r['error'], r['calls']))
    check(json.loads(r['env'].get('DT_EXPECT_SHA256', 'null')) == shas and got == want and r['ps5'].get('final'),
          'E1 dt_source got the 6 PS5 paths to allow; the fake PS5 got the 6 files byte for byte and the final header',
          (sorted((got or {}).keys()), r['ps5'].get('data_error'), r['ps5'].get('cmd_error')))
    changed = content('sdimg_SAVEDATASARC0001', b'edited')
    r = e_case(app, bridge, real_spawn, real_run_tool, prepare=lambda s: lib_file(s, 'sdimg_SAVEDATASARC0001').write_bytes(changed))
    got = r['ps5'].get('files') or {}
    check(r['status'] == 'done' and r['calls'] == ['hold', 'SPAWN', 'spend'] and 'DT_EXPECT_SHA256' not in r['env'] and r['uploaded']
          and got == dict(want, sdimg_SAVEDATASARC0001=changed),
          'E2 restore then tamper: one save held before the helper starts, spent after; sent as it is (no check: it is paid)',
          (r['status'], r['error'], r['calls'], sorted(got)))
    r = e_case(app, bridge, real_spawn, real_run_tool,
               during=lambda s: lib_file(s, 'sdimg_SAVEDATASARC0002').write_bytes(content('sdimg_SAVEDATASARC0002', b'edited')))
    err = r['error'] or {}
    check(r['status'] == 'error' and err.get('code') == 'upload_changed' and err.get('detail', '').startswith('sdimg_SAVEDATASARC0002 changed')
          and r['calls'] == ['SPAWN'] and not r['uploaded'] and r['ended'],
          'E3 a file replaced after Upload was pressed (helper waiting for the PS5): the upload stops as upload_changed, no save asked or '
          'given back, the helper is gone', (r['status'], err, r['calls']))
    check(r['ps5'].get('recs') == [] and r['ps5'].get('data_error') and not r['ps5'].get('files'),
          'E3 the fake PS5 got not one record of the save after the request\'s answer', (len(r['ps5'].get('recs') or []), r['ps5'].get('data_error')))
    check(not any(PRIVATE.search(x) for x in r['log'] if 'upload_changed' in x or '[guard]' in x),
          'E3 Show details: the file name, no PS5 path or ID', [x for x in r['log'] if 'upload_changed' in x])

    def plant(sess):                         # a newer manifest for the same save, planted between the check and dt_metadata
        lib = sess / 'lib'
        (lib / 'Saves' / OWNER / TITLE / 'evil.bin').write_bytes(changed)
        files = {n: (ps5_path(n), content(n)) for n in NAMES}
        files['evil.bin'] = (files.pop('sdimg_SAVEDATASARC0001')[0], changed)
        write_manifest(lib, 999, items_for(999, files), root_too=False)
    r = e_case(app, bridge, real_spawn, real_run_tool, before_metadata=plant)
    err = r['error'] or {}
    check(r['status'] == 'error' and err.get('code') == 'upload_changed' and err.get('detail', '').startswith('sdimg_SAVEDATASARC0001 changed')
          and r['calls'] == ['SPAWN'] and r['ps5'].get('recs') == [],
          'E4 a manifest planted after the check (dt_metadata picks it, another file under SARC0001\'s path): not sent, upload_changed',
          (r['status'], err, r['calls'], len(r['ps5'].get('recs') or [])))
    r = e_case(app, bridge, real_spawn, real_run_tool, prepare=lambda s: lib_file(s, 'sdimg_SAVEDATASARC0001').write_bytes(changed), owner=True)
    got = r['ps5'].get('files') or {}
    check(r['status'] == 'done' and r['calls'] == ['SPAWN'] and 'DT_EXPECT_SHA256' not in r['env'] and got == dict(want, sdimg_SAVEDATASARC0001=changed),
          'E5 the owner build: a changed save uploads with no save held and nothing checked', (r['status'], r['error'], r['calls']))


# ================= R: real sessions on this PC (only read) =================
class ReadOnlySqlite:
    """poc.dt_metadata's sqlite3 while real sessions are read: every database opened read-only."""

    def __getattr__(self, name):
        return getattr(sqlite3, name)

    @staticmethod
    def connect(path, *a, **k):
        return sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True)


def data_folders():
    out = [Path.home() / 'GTA6SaveEditor', ROOT / 'data']
    local = os.environ.get('LOCALAPPDATA')
    if local:
        out += [Path(local) / 'GTA6SaveEditor'] + sorted(Path(local).glob('Packages/*/LocalCache/Local/GTA6SaveEditor'))
    return [d for d in out if d.is_dir()]


def stats(folder):
    return {str(p): (p.stat().st_size, p.stat().st_mtime_ns) for p in folder.rglob('*') if p.is_file()}


def t_real(app):
    sessions = [s for d in data_folders() for s in sorted(d.glob('consoles/*/sessions/*'))
                if (s / 'lib' / 'Transfer-Metadata' / 'metadata.db').is_file() and (s / 'account.json').is_file() and (s / 'orig').is_dir()]
    if not sessions:
        skip('R', 'no downloaded session on this PC')
        return
    n = collections.Counter()
    odd, same = [], True
    saved, real_plan, plans = META.sqlite3, app.upload_plan, {}

    def plan_once(lib, entry_id, user_id):          # upload_check asks for the plan made just before (each file hashed once)
        key = (str(lib), entry_id, user_id)
        if key not in plans:
            plans[key] = real_plan(lib, entry_id, user_id)
        return plans[key]
    META.sqlite3 = ReadOnlySqlite()
    app.upload_plan = plan_once
    try:
        for i, s in enumerate(sessions):
            before = stats(s)
            try:
                chosen = json.loads((s / 'account.json').read_text('utf-8'))
                with contextlib.closing(ReadOnlySqlite.connect(s / 'lib' / 'Transfer-Metadata' / 'metadata.db')) as db:
                    rows = db.execute('SELECT id, path FROM dir_entry_info_tbl ORDER BY id').fetchall()
            except Exception:
                n['unreadable'] += 1
                continue
            hit = None
            for entry_id, path in rows:                 # as restore_session picks the session's GTA VI entry
                parts = path.strip('/').split('/')
                if len(parts) > 2 and parts[-1] in app.GTA_TITLES and (s / 'lib' / 'Saves' / parts[2] / parts[-1]).is_dir() \
                        and entry_id == chosen.get('entryId'):
                    hit = (entry_id, parts[2], parts[-1])
                    break
            if not hit:
                n['no GTA VI entry'] += 1
                continue
            entry_id, owner, title = hit
            flags = []
            for f in sorted((s / 'lib' / 'Saves' / owner / title).glob('sdimg_*')):     # 0.3.1 (restore_session): orig\ against the library
                if app.SLOT_RE.fullmatch(f.name) and (s / 'dec' / f.name).is_dir():
                    o = s / 'orig' / f.name
                    flags.append({'file': f.name, 'modified': o.is_file() and o.read_bytes() != f.read_bytes()})
            app.STATE.update(session=str(s), user={'id': owner, 'name': 'x'}, entryId=entry_id, title=title, slots=flags)
            with contextlib.redirect_stdout(io.StringIO()) as quiet:
                try:
                    plan = app.upload_plan(s / 'lib', entry_id, owner)
                except Exception as e:
                    plan = None
                    n['plan: ' + type(e).__name__] += 1
                chk = app.upload_check()
            n['size notes from dt_metadata'] += quiet.getvalue().count('[metadata]')
            if plan is None:
                continue
            n['sessions'] += 1
            n['files'] += len(plan)
            n['files in a slot'] += sum(1 for _, name, _ in plan if app.SLOT_RE.fullmatch(name))
            forms = [m for m in (app.PS5_SAVE_FILE.fullmatch(p) for p, _, _ in plan)
                     if m and m.group(1).lower() == owner.lower() and m.group(2) == title.upper()]
            n['files with the PS5 path form'] += sum(1 for m, (_, name, _) in zip(forms, plan) if m.group(3) == name)
            old_paid = any(x['modified'] for x in flags)
            n['paid' if chk['paid'] else 'free'] += 1
            if chk['paid'] == old_paid:
                n['as 0.3.1'] += 1
            else:
                odd.append((i, '0.3.1 %s, now %s' % ('paid' if old_paid else 'free', 'paid' if chk['paid'] else 'free'), chk['changed'][:6]))
            if stats(s) != before:
                same = False
            plans.clear()
    finally:
        META.sqlite3, app.upload_plan = saved, real_plan
    print('     R: %d session folders; %s' % (len(sessions), ', '.join('%s %d' % kv for kv in sorted(n.items()))), flush=True)
    check(n['sessions'] > 0 and n['files'] == n['files with the PS5 path form'],
          'R1 every file an upload of a real session would send has the PS5 path the check expects (account, game, file name): '
          '%d files in %d sessions' % (n['files'], n['sessions']))
    check(not odd and n['as 0.3.1'] == n['sessions'], 'R2 real sessions: paid or free exactly as 0.3.1 decided them from orig\\ and the '
          'library (%d free, %d paid)' % (n['free'], n['paid']), odd[:10])
    check(same, 'R3 nothing in the real session folders changed (size and time of every file)')


# ================= main =================
def main():
    t0 = time.monotonic()
    keep = '--keep' in sys.argv[1:]
    import app
    app.DATA = TMP / 'data'                             # never the editor's real data folder
    app.DATA.mkdir(parents=True)
    app.HISTORY_FILE = app.DATA / 'history.jsonl'
    app.AXO_TOKEN = 'test-token-' + 'p' * 20            # started as Astra XO starts the editor (the user build)
    app.OWNER_BUILD = app.NO_LIMITS = False
    app.G.server = 'http://127.0.0.1:9'                 # nothing here may reach GarlicSaves
    app.G.key = 'test-key'                              # 0.3.2: an upload needs this PC's GarlicSaves key, else no_key
    app.G.encrypt = fake_encrypt
    app.same_subnet = lambda host: True
    app.CLEANUP_SCOPE = lambda proc: False              # the editor's cleanup may end nothing here
    app.PS5_TCP, app.PS5_UDP = (P, P + 1), (P + 2,)     # its port check looks at the spare ports only
    real_history = app.record_history                   # V6 runs it (into the temp data folder); the rest of the test does not
    app.record_history = lambda sess, c: None
    oracle = Oracle()
    app.relay = lambda: types.SimpleNamespace(port=oracle.port)
    real_sleep, real_spawn, real_run_tool = time.sleep, app.spawn, app.run_tool
    app.time.sleep = lambda s: None if s == 3 else real_sleep(s)       # job_upload's 3 s grace after a transfer
    bridge = Bridge(app)
    try:
        for name, fn in (('C code', t_code), ('D decision', lambda: t_decision(app, bridge)),
                         ('V the 0.3.2 review', lambda: t_review(app, bridge, real_history)), ('G dt_source check', lambda: t_guard(app)),
                         ('E end to end', lambda: t_end_to_end(app, bridge, real_spawn, real_run_tool)), ('R real sessions', lambda: t_real(app))):
            print('---- ' + name, flush=True)
            t1 = time.monotonic()
            try:
                fn()
            except Exception:
                check(False, '%s raised' % name, traceback.format_exc()[-2000:])
            finally:
                app.spawn, app.run_tool, app.OWNER_BUILD, app.NO_LIMITS = real_spawn, real_run_tool, False, False
            print('     (%.1f s)' % (time.monotonic() - t1), flush=True)
    finally:
        app.kill_proc()
        app.time.sleep = real_sleep
        bridge.restore()
        if keep:
            print('kept: %s' % TMP)
        else:
            shutil.rmtree(TMP, ignore_errors=True)
    print('%d/%d passed, %d skipped (%.0f s)' % (len(PASSED), len(PASSED) + len(FAILED), len(SKIPPED), time.monotonic() - t0))
    sys.exit(1 if FAILED else 0)


if __name__ == '__main__':
    main()
