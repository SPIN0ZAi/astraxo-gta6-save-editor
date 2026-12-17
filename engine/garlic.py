"""GarlicSaves（HTOS）接口：解密、加密、传输密钥推导。走 curl，因为 Cloudflare 会拦 Python 自带的 HTTP 指纹。"""
import json, re, select, subprocess, time, urllib.request, shutil, os, socket, threading, zipfile
from pathlib import Path
import same_user        # 2026-12-12: the relay answers only this user's programs (OracleRelay._handle)

DEFAULT_SERVER = 'https://garlicsaves.com'
# Each PC needs its own GarlicSaves key (data/config.json workerKey: "Log in to GarlicSaves", or a key pasted on the page).
# 0.3.2: there is no shared fallback key any more. GarlicTransfer's public key, used before when a PC had none, has been
# refused by GarlicSaves since 2026-11-26, so such a PC got confusing failures after long waits. Without a key every call
# that would send one raises GarlicNoKey at once (need_key): no curl, no request, no wait.
NO_KEY = 'no GarlicSaves key on this PC yet: log in to GarlicSaves first (nothing was sent)'
NOWIN = 0x08000000 if os.name == 'nt' else 0


class GarlicError(Exception):
    pass


class GarlicNoKey(Exception):
    """This PC has no GarlicSaves key yet. Raised at once by every call that would send the key: nothing is sent and
    nothing waits. Not a GarlicError on purpose, so that no retry, skip or wait meant for GarlicSaves' own failures can
    take it in: whatever needed GarlicSaves ends at once. code: what the page gets (app.py: job.error.code no_key)."""
    code = 'no_key'

    def __init__(self, msg=NO_KEY):
        super().__init__(msg)


class GarlicRateLimited(GarlicError):
    """GarlicSaves refused a new job: this key sent more than it takes in a minute. retry_after: the seconds it asked
    to wait (Retry-After), or None."""
    def __init__(self, msg, retry_after=None):
        super().__init__(msg)
        self.retry_after = retry_after


class GarlicTooLarge(GarlicError):
    """The upload was refused as too big (GarlicSaves sits behind Cloudflare): send fewer files per job."""


TOO_LARGE = re.compile(r'\b413\b|too large|too big', re.I)
# GarlicSaves (and Cloudflare in front of it) block bursts, not totals: new jobs go one at a time, JOB_GAP s apart. It
# counts new jobs per minute per key; a refusal without Retry-After is taken to last RATE_WINDOW s. The editor waits a
# refusal out once by itself when it asks for no more than WAIT_MAX s.
JOB_GAP = 10
RATE_WINDOW = 60
WAIT_MAX = 90
TRAILER = b'\n#gse#'
_GATE = threading.Lock()
# The PS5 transfer key (derive). The transfer side waits 180 s for the relay (vendor/poc/dt_ppr_client.py, and
# vendor/poc/dt_pair.py when pairing), so derive returns the key, or gives up, within DERIVE_TIMEOUT s. Volunteer hosts
# take 3 s to 2+ minutes and GarlicSaves itself sometimes stalls for a while: a job is asked about until it is done,
# failed or unknown to GarlicSaves, never dropped because one status or result request went wrong (2026-11-30: a single
# 20 s curl timeout used to drop the job).
DERIVE_TIMEOUT = 170    # s
HEDGE_AFTER = 12        # s: the only job still working this long after it was made: a second host is asked as well (the PS5 waits)
DERIVE_JOBS = 3         # jobs per derive at most; one that failed or that GarlicSaves no longer knows may be replaced
DERIVE_TRIES = 4        # attempts at making one per derive at most, also those that never reached GarlicSaves
DERIVE_RUNNING = 2      # jobs of one derive at once at most
READ_CONNECT = 6        # s: curl --connect-timeout of a status or result request,
READ_LIMIT = 12         # s: and its curl -m, so one stalled request cannot use up the PS5's wait;
READ_LIMIT_MAX = 30     # s: after a curl timeout the next request of that job may take longer, -m growing to this (and
                        #    --connect-timeout to half of it), so a GarlicSaves that is slow but working still gets read
RETRY_FIRST = 1.5       # s: a status or result request that got no usable answer is sent again after this,
RETRY_MAX = 5           # s: growing to this; back to RETRY_FIRST after two usable answers in a row
POLL_FIRST = 1.0        # s: the status is asked after this, slowing by 0.5 s per answer
POLL_MAX = 3.0          # s: to this
LATE_JOB = 6            # s: no new job with less than this left before the deadline (it could not bring the key in time)
MALFORMED_MAX = 3       # a job whose result was not a key this many times counts as failed
GONE_TRIES = 3          # GarlicSaves no longer knows a job (its own JSON answer: 404, "not found", 401/403) only after
GONE_SPAN = 5           # s: this many such answers in a row, spanning this: a hiccup of its job store drops no job that works
CALM_FIRST = 3          # s: a status or result request refused for the rate limit (429): no request and no new job of that
CALM_STEP = 1           # s: derive for this long, or the Retry-After when longer, growing by CALM_STEP per refusal,
CALM_MAX = 5            # s: to this at most, also when the Retry-After asks for more (a key that is done must not wait),
LAST_READ = 3           # s: and never into the last LAST_READ s before the deadline: those keep one more read of the job
# A job's status on GarlicSaves (as Save Garage and GarlicTransfer read it): queued, waiting for a helper (a volunteer PS5);
# running once a helper took it; then done or failed. A second job helps only when a helper took the first and is slow:
# one beside a job still queued would only wait in the same queue.
QUEUED = ('queued',)
PICKED = ('running', 'processing')

# ---- A save job's wait (decrypt_many, encrypt; 0.3.3) ----
# A GarlicSaves decrypt of 2 saves (28 MB) normally takes 8-15 s in all (median 13 s, worst 120 s over 9 runs on
# 2026-11-28..30). On 2026-12-01 one took 6 min 12 s: a GarlicSaves console sat 5.5 min on "Downloading files..." (its own
# words: it fetches what the editor sent) and the owner thought the editor had hung. So while GarlicSaves works on a save
# job (_watch), the page shows the time and GarlicSaves' step (on_job: app.py job.garlicJob), the job log says so every
# TELL_EVERY s, and logs\unlocks.log gets one line per job (unlock_log, _unlock_line). A decrypt whose only job shows no
# new step (a status that differs from the last one, or a new line of its console) for STALL_AFTER s while a console has
# it gets ONE backup job with the same saves, and the first of the two that GarlicSaves says is done is used (the owner,
# 2026-12-01: "sure"). None while the job waits in GarlicSaves' queue (a second one would only wait there too), while its
# last status read had no usable answer, when the first upload was too slow for a backup's to fit its limit, too close to
# the decrypt's end for a backup to finish, while GarlicSaves turned a new job of this key down lately (refused_until),
# or within BACKUP_EVERY s of this engine's last backup job or of a wait that left a job at GarlicSaves; one request, a
# refusal is not waited out, nothing is sent again. Encrypt gets the timer, never a backup job. A status read without a
# usable answer (no JSON status) is asked again; a job counts as lost only after READ_TRIES of them in a row spanning
# LOST_AFTER s (0.3.2: at the first such read, or never when GarlicSaves answered without a status).
STALL_AFTER = 60        # s: the only job of a decrypt, a console has it, no new step this long: one backup job
TELL_EVERY = 30         # s: a "still waiting for GarlicSaves" line in the job log this often
BACKUP_EVERY = 600      # s: no backup job within this long of this engine's last one, or of a wait that left a job behind
BACKUP_SEND_MAX = 120   # s: a backup's upload limit: twice the first job's own upload, STALL_AFTER s at least, this at most
READ_TRIES = 3          # a job counts as lost after this many status reads in a row without a usable answer,
LOST_AFTER = 60         # s: spanning at least this long since its last usable one
# 1.2.7 (Save Garage #389, #380; 1942c0a7, 629b2624, b6fc45fa by NotHGM): long waits on a slow line or in a long queue.
# A result download has no fixed time limit while data moves (it ends when less than 1 KB/s came for a minute, or after
# RESULT_LIMIT s), so an 8-11 MiB save image finishes at 9 KB/s too; a job GarlicSaves finished whose result did not
# come here is kept KEEP_RESULT s, and the same saves again (Try again) fetch that result first instead of a new job.
# Time a job waits in GarlicSaves' queue (no console has it yet) does not count toward the wait's limit, up to
# QUEUE_WAIT_MAX s of queue in all.
RESULT_LIMIT = 3610
KEEP_RESULT = 1800
QUEUE_WAIT_MAX = 3600
STEPS = ('queued', 'start', 'fetch', 'work', 'return')              # a job's steps at GarlicSaves, in order
STEP_FETCH = re.compile(r'\bDownloading files\b')                    # its console fetches what the editor sent,
STEP_DECRYPT = re.compile(r'Decrypting \S+ \((\d+)/(\d+)\)')         # unlocks save n of m (as app.py DECRYPTING),
STEP_ENCRYPT = re.compile(r'\bPFS image\b|\binto PFS\b')             # builds the encrypted image,
STEP_RETURN = re.compile(r'\bUploading result\b')                    # sends the result back (GarlicTransfer's worker.c)
STEP_WORDS = {'send': 'sending the saves', 'queued': 'queued, waiting for a free GarlicSaves console',
              'start': 'a GarlicSaves console took the job', 'fetch': 'its console is fetching the files',
              'return': 'its console is sending the result back', 'backup': 'sending a backup job',
              'result': 'downloading the result'}


def _phase(status):
    """'queued' (waits at GarlicSaves for a helper), 'picked' (a helper has it), or None when the status does not say."""
    s = str(status or '').strip().lower()
    return 'queued' if s in QUEUED else 'picked' if s in PICKED else None


def _status(tail):
    """(HTTP status, Retry-After seconds or None) from the -w trailer _json adds."""
    parts = tail.decode('ascii', 'replace').split()
    code = int(parts[0]) if parts and parts[0].isdigit() else 0
    return code, int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None


def _whole_answer(out):
    """1.2.7: does curl's output end with the -w text (TRAILER and a real HTTP status) that _json and _read add? curl
    writes it only after the whole answer, so an answer that has it was not cut off."""
    if not isinstance(out, bytes) or TRAILER not in out:
        return False
    return 100 <= _status(out.rpartition(TRAILER)[2])[0] <= 599


def _input_key(op, paths, extra=''):
    """1.2.7: what a save job sends, as a short key (_keep, _kept_job): the operation, extra (encrypt: the account) and
    each file's name and bytes. '' when a file cannot be read."""
    import hashlib
    h = hashlib.sha256(('%s|%s' % (op, extra)).encode('utf-8'))
    try:
        for p in paths:
            h.update(os.path.basename(str(p)).encode('utf-8') + b'|')
            with open(p, 'rb') as f:
                for chunk in iter(lambda: f.read(1 << 20), b''):
                    h.update(chunk)
    except OSError:
        return ''
    return h.hexdigest()


def _secs(s):
    """Seconds for a curl option: 310 -> '310', 10.5 -> '10.5'."""
    return ('%.1f' % s).rstrip('0').rstrip('.')


def _short(e):
    """A short reason for the log. Never the curl command line: it carries the worker key."""
    if isinstance(e, subprocess.TimeoutExpired):
        return 'no answer in %d s' % e.timeout
    s = str(e) or type(e).__name__
    s = s[len('network: '):] if s.startswith('network: ') else s
    # 2026-12-05: a server error page (HTML) says nothing to the user; keep only its status
    s = re.sub(r'\s*:?\s*<!DOCTYPE.*$', ' (GarlicSaves server error page)', s, flags=re.S | re.I)
    return s[:100]


def _key40(r):
    """The 40 key bytes of a ppr_derive result (hex key1 16, key2 16, nonce1 4, nonce2 4), or None when it is not one."""
    try:
        parts = [bytes.fromhex(r[k]) for k in ('key1', 'key2', 'nonce1', 'nonce2')]
    except (KeyError, TypeError, ValueError):
        return None
    return b''.join(parts) if [len(p) for p in parts] == [16, 16, 4, 4] else None


# 1.2.7, from Save Garage 1.60.0 (secapp-160) by NotHGM (https://github.com/NotHGM/save-garage): a GarlicSaves result archive
# is unpacked only when it has at most RESULT_MAX_ENTRIES entries and RESULT_MAX_UNPACKED bytes in all. A real result holds
# one folder per save (at most 64 a job) with a few files each, about 10 MiB a save: far below both.
RESULT_MAX_ENTRIES = 4096
RESULT_MAX_UNPACKED = 1 << 30


def _zip_cap(infos):
    """GarlicError('unsafe archive') when a result archive is too big to unpack (RESULT_MAX_ENTRIES, RESULT_MAX_UNPACKED)."""
    if len(infos) > RESULT_MAX_ENTRIES or sum(i.file_size for i in infos) > RESULT_MAX_UNPACKED:
        raise GarlicError('unsafe archive (too big to unpack)')


# 1.2.7 (Save Garage #285, ae14ce2e by NotHGM): Windows' own curl (Schannel) checks every certificate's revocation with
# Windows' revocation servers. A network that blocks them (school, work, some antivirus) ends every GarlicSaves request
# with curl 35 CRYPT_E_NO_REVOCATION_CHECK, while the browser works. --ssl-revoke-best-effort (curl 7.70+, Schannel) goes on
# when that server cannot be reached; a certificate that IS revoked is still refused. Never --ssl-no-revoke, never -k.
# Only after such an error (REVOKE_SEEN, revoke_retry): every other PC sends its requests exactly as before.
_REVOKE = {}
REVOKE_SEEN = {'on': False}
REVOKE_ERROR = re.compile(r'CRYPT_E_NO_REVOCATION_CHECK|CRYPT_E_REVOCATION_OFFLINE|0x80092012|0x80092013', re.I)


def revoke_needed(code, err):
    """Was curl's exit `code` with stderr `err` Windows' revocation check that could not be done (curl 35)? Then from
    now on this engine's curl calls carry revoke_args."""
    if code == 35 and REVOKE_ERROR.search(err.decode('utf-8', 'replace') if isinstance(err, bytes) else str(err or '')):
        REVOKE_SEEN['on'] = True
        return True
    return False


def with_revoke(cmd):
    """cmd (a curl command line starting with curl, -sS) with revoke_args after -sS, when this engine saw the error."""
    extra = revoke_args(cmd[0]) if REVOKE_SEEN['on'] else []
    if not extra or extra[0] in cmd:
        return list(cmd)
    return list(cmd[:2]) + extra + list(cmd[2:])


def revoke_args(curl):
    """['--ssl-revoke-best-effort'] for a Windows Schannel curl of 7.70 or newer, else []. Its version is asked once
    per curl (curl --version, nothing sent anywhere)."""
    if os.name != 'nt':
        return []
    got = _REVOKE.get(curl)
    if got is None:
        got = []
        try:
            p = subprocess.Popen([curl, '--version'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NOWIN)
            out = p.communicate(timeout=10)[0] or b''
            m = re.match(rb'curl (\d+)\.(\d+)', out)
            if m and (int(m.group(1)), int(m.group(2))) >= (7, 70) and b'Schannel' in out.split(b'\n', 1)[0]:
                got = ['--ssl-revoke-best-effort']
        except Exception:
            pass
        _REVOKE[curl] = got
    return list(got)


def find_curl():
    """The curl to run. Windows: its own (System32) first, then the one in PATH. 1.2.1 (2026-12-14, a user on v1.6.86 could not log
    in): a curl of Cygwin or MSYS2 earlier in PATH takes the { } out of what we give it, so '%{http_code}' came back as
    '%http_code': no login ("invalid literal for int()") and "Cannot reach the decryption service". Mac and Linux: as before."""
    if os.name == 'nt':
        own = os.path.join(os.environ.get('SystemRoot') or r'C:\Windows', 'System32', 'curl.exe')
        if os.path.isfile(own):
            return own
    return shutil.which('curl') or 'curl'


class Garlic:
    def __init__(self, server=None, key=None, proxy=None):
        self.server = (server or DEFAULT_SERVER).rstrip('/')
        self.key = key or ''            # '': no key on this PC (need_key); app.py sets it when one is saved, used at once
        self.tokens = {}
        self.proxy = proxy if proxy is not None else self.detect_proxy()
        self.curl = find_curl()
        self.server_down = False        # 1.0.1: the last reachable() said no because GarlicSaves' own server failed (HTTP 5xx)
        self.refused_until = 0.0        # time.monotonic(): GarlicSaves turned a new job down lately, derive makes no job but its first

    @staticmethod
    def detect_proxy():
        p = urllib.request.getproxies()
        v = p.get('https') or p.get('http') or ''
        if v and '://' not in v:
            v = 'http://' + v
        return v

    def need_key(self):
        """GarlicNoKey at once when this PC has no GarlicSaves key: first thing in every call that would send it."""
        if not self.key:
            raise GarlicNoKey()

    def _curl(self, args, timeout=320, binary_out=None, connect=None, speed=False):
        self.need_key()                 # every request that carries the key goes through here
        cmd = [self.curl, '-sS', '-m', _secs(timeout - 10)]
        if connect:                     # derive: a GarlicSaves that does not take the connection fails fast
            cmd += ['--connect-timeout', _secs(connect)]
        if speed:                       # 1.2.7, a result download: ends on a stall (under 1 KB/s for 60 s), not at a fixed time
            cmd += ['--speed-limit', '1024', '--speed-time', '60']
        if self.proxy:
            cmd += ['-x', self.proxy]
        cmd += ['-H', 'X-Worker-Key: ' + self.key]
        for a in args:      # GarlicSaves now wants the per-job read token on job status/result requests
            m = re.search(r'/api/v1/jobs/([0-9a-fA-F-]{8,})', a) if isinstance(a, str) else None
            if m and self.tokens.get(m.group(1)):
                cmd += ['-H', 'X-Job-Token: ' + self.tokens[m.group(1)]]
                break
        cmd += list(args)
        r = subprocess.run(with_revoke(cmd), capture_output=True, timeout=timeout, creationflags=NOWIN)
        if revoke_needed(getattr(r, 'returncode', 0), getattr(r, 'stderr', b'')) and with_revoke(cmd) != cmd:    # 1.2.7: once more, best effort
            r = subprocess.run(with_revoke(cmd), capture_output=True, timeout=timeout, creationflags=NOWIN)
        if r.returncode == 43 and _whole_answer(r.stdout):
            # 1.2.7 (Save Garage #309, fixed there in 1.58.0 by NotHGM): Windows' curl behind a VPN in TUN mode ends every
            # request that has a -w text with exit 43 ("A libcurl function was given a bad argument") after the transfer
            # is done. Its answer, and the -w text that curl writes only after the answer, are whole: use them.
            if not getattr(self, '_told43', False):
                self._told43 = True
                note = getattr(self, 'note', None)
                if note:
                    note('curl exit 43 after a complete answer, used')
            return r.stdout
        if r.returncode != 0:
            raise GarlicError('network: ' + r.stderr.decode('utf-8', 'replace').strip()[:200])
        return r.stdout

    def _json(self, args, http=None, any429=False, **kw):
        """A GarlicSaves API call. A new job (POST) refused for the rate limit raises GarlicRateLimited at once, with the
        wait GarlicSaves asked for; a refused status read waits and asks again. Used by derive's new jobs only:
        http, a dict that gets the HTTP status ('code') and the start of the answer ('body'); any429, a 429 that is not
        JSON (Cloudflare's own page) is a rate limit too."""
        for attempt in range(12):
            out = self._curl(list(args) + ['-w', TRAILER.decode() + '%{http_code} %header{retry-after}'], **kw)
            out, _, tail = out.rpartition(TRAILER) if TRAILER in out else (out, b'', b'')
            code, retry = _status(tail)
            if http is not None:
                http['code'], http['body'] = code, out[:300]
            try:
                j = json.loads(out)
            except ValueError:
                if not (any429 and code == 429):
                    if code == 429 and '-X' in args and 'POST' in args:
                        self._refused(retry)            # a page in front of GarlicSaves turned the new job down
                    raise GarlicError('bad response%s: %s' % (' (HTTP %d)' % code if code else '', out[:120].decode('utf-8', 'replace')))
                j = None
            if code == 429 or isinstance(j, dict) and 'rate limit' in str(j.get('error', '')).lower():
                if '-X' in args and 'POST' in args:      # a new job: GarlicSaves will not take it now, so say it at once
                    self.rate_limited_at = time.time()
                    self._refused(retry)
                    msg = (j.get('error') if isinstance(j, dict) else None) or 'rate limit exceeded'
                    raise GarlicRateLimited(str(msg)[:120], retry)
                pause = min(retry or 10 + attempt * 5, 30)
                note = getattr(self, 'note', None)
                if note:
                    note('GarlicSaves is busy (rate limit): waiting %d s' % pause)
                time.sleep(pause)
                continue
            return j
        raise GarlicError('rate limit exceeded; try again later')

    def _refused(self, retry):
        """GarlicSaves turned a new job down (any job of this key: a derive, a decrypt): for RATE_WINDOW s, or the
        Retry-After when longer, derive makes no job but its first (refused_until, a time.monotonic() value)."""
        self.refused_until = max(self.refused_until, time.monotonic() + max(RATE_WINDOW, retry or 0))

    def _pace(self, cancel=None, deadline=None, hold=None, want=None):
        """New jobs go one at a time, at least JOB_GAP s apart. derive passes `cancel` (an Event) and `deadline`
        (time.monotonic()): False, and no job may be sent, when its turn comes after the derive is over or with less
        than LATE_JOB s left; `hold`, a function giving the time.monotonic() before which that derive sends no job
        (GarlicSaves asked it to slow down): None, nothing sent, when its turn comes before that (the caller waits,
        outside the gate, and asks again); and `want`, asked last, when the job would go now: False, nothing sent,
        when that derive no longer wants it (a job beside another one, see derive). The gap is measured with
        time.monotonic(): a clock set back (time sync, waking from sleep) must not hold every new job, nor the gate."""
        with _GATE:
            last = getattr(self, '_last_job', None)
            wait = 0 if last is None else last + JOB_GAP - time.monotonic()
            if wait > 0:
                if cancel is None:
                    time.sleep(wait)
                elif cancel.wait(wait):
                    return False
            if cancel is not None and (cancel.is_set() or deadline is not None and time.monotonic() > deadline - LATE_JOB):
                return False
            if hold is not None and hold() > time.monotonic():
                return None
            if want is not None and not want():
                return False
            self._last_job = time.monotonic()
            return True

    def _wait_out(self, seconds, cancel=None):
        cb = getattr(self, 'on_wait', None)              # the page shows a countdown meanwhile
        if cb:
            cb(seconds)
        try:
            if cancel is None:
                time.sleep(seconds)
            else:
                cancel.wait(seconds)                     # a derive that got its key meanwhile stops waiting
        finally:
            if cb:
                cb(0)

    def _create(self, args, timeout, cancel=None, deadline=None, may_wait=None, hold=None, want=None, sending=None, **kw):
        """POST a new job, paced. When GarlicSaves says slow down, wait what it asks (RATE_WINDOW s when it doesn't say)
        and send it once more; a second refusal, or a wait longer than WAIT_MAX, raises GarlicRateLimited.
        derive passes `cancel`, `deadline`, `hold` and `want` (see _pace): None, nothing sent, once the derive no longer
        wants the job or holds it past the last moment it could help; a wait that would end too late for the job to
        help (the Retry-After, or the derive's own hold when longer) is not waited (GarlicRateLimited); `may_wait`,
        asked before a refusal is waited out: False (GarlicRateLimited at once) when that derive waited one out
        already; and `sending`, called with 1 when the request goes out and with -1 and the answer (GarlicSaves' JSON, or
        None: refused or no usable answer) the moment it has one, before any wait (keys.log). kw: for _json."""
        for attempt in range(2):
            go = None
            while go is None:                       # derive: held (GarlicSaves said slow down): wait, then its turn
                if hold is not None:
                    until = hold()
                    if deadline is not None and until > deadline - LATE_JOB:
                        return None                 # held past the last moment a new job could help: nothing is sent
                    if cancel.wait(max(0.0, until - time.monotonic())):
                        return None
                go = self._pace(cancel, deadline, hold, want)
            if not go:
                return None
            if sending:
                sending(1)
            got = None
            try:
                got = self._json(args, timeout=timeout, **kw)
                return got
            except GarlicRateLimited as e:
                refused = e
            finally:
                if sending:
                    sending(-1, got)
            wait = RATE_WINDOW if refused.retry_after is None else max(1, refused.retry_after)
            ready = time.monotonic() + wait
            if hold is not None:
                ready = max(ready, hold())          # derive: its own hold (refused_until for a second job) may last longer
            if (attempt or wait > WAIT_MAX or deadline is not None and ready > deadline - LATE_JOB
                    or may_wait is not None and not may_wait(wait)):
                raise refused
            self._wait_out(wait, cancel)

    def reachable(self):
        """Does GarlicSaves answer? The page's network check and the first step of a download. Needs no key.
        0.9.5 (2026-12-12): asks GarlicSaves' public statistics, /api/v1/stats (JSON, no key, the address GarlicTransfer
        0.4.26 reads for its status), and 200 is an answer. Since 2026-12-12 the front page "/" asked before answers every
        program with Cloudflare's browser check (403 "Just a moment..."), while the API answers as always: every user's
        page said "Cannot reach the decryption service". The front page is asked second, only when the statistics gave
        another HTTP answer (moved or closed); no answer at all (offline, timed out) asks nothing more, so an offline PC
        waits no longer than before.
        0.9.6 (the review of 0.9.5): a 429 from the statistics is an answer too (GarlicSaves is there, it only asks to be
        asked less often; a refused job says so itself, garlic_busy). The second question goes to the jobs API, not the
        front page (behind the browser check, so it could never say yes): a made-up job without a key, which GarlicSaves
        answers itself with JSON 401 "Missing X-Worker-Key header" (or 404 "Job not found"). A route that is gone (HTML
        404), Cloudflare's check (403) or a 5xx is no answer. No key is ever sent here.
        1.0.1 (2026-12-12, the owner: "add the GarlicSaves is down when server are down"): GarlicSaves' own server was down
        for a few minutes (Cloudflare answered both questions "502 Bad Gateway") and the page said "Check your network or
        proxy". server_down now says why a check said no: True when both questions got a server error (HTTP 5xx), so this PC
        reached GarlicSaves and its side fails; False after a yes, for no answer at all (offline, timed out, a proxy that
        could not connect) and for every other answer (the browser check, a route that is gone), which may be this PC's VPN."""
        def ask(path, fmt):
            cmd = [self.curl, '-sS', '-m', '10', '-o', os.devnull, '-w', fmt]
            if self.proxy:
                cmd += ['-x', self.proxy]
            r = subprocess.run(with_revoke(cmd + [self.server + path]), capture_output=True, timeout=15, creationflags=NOWIN)
            if revoke_needed(getattr(r, 'returncode', 0), getattr(r, 'stderr', b'')) and with_revoke(cmd) != cmd:     # 1.2.7: once more, best effort
                r = subprocess.run(with_revoke(cmd + [self.server + path]), capture_output=True, timeout=15, creationflags=NOWIN)
            return r.stdout.decode('latin-1').strip()
        down = False
        try:
            stats = ask('/api/v1/stats', '%{http_code}')
            if stats in ('200', '429'):
                return True
            if not stats.isdigit() or stats == '000':
                return False
            code, _, kind = ask('/api/v1/jobs/00000000-0000-0000-0000-000000000000', '%{http_code} %{content_type}').partition(' ')
            if code in ('401', '404') and kind.strip().lower().startswith('application/json'):
                return True
            down = stats.startswith('5') and code.isdigit() and code.startswith('5')
            return False
        except Exception:
            return False
        finally:
            self.server_down = down

    def _wait(self, job_id, timeout=600, on_status=None, on_log=None):
        t0 = time.time(); last = None; seen = 0
        while time.time() - t0 < timeout:
            j = self._json([self.server + '/api/v1/jobs/' + job_id], timeout=60)
            if j.get('status') != last and on_status:
                on_status(j.get('status'))
            last = j.get('status')
            logs = j.get('logs')
            if on_log and isinstance(logs, list):          # the worker's own lines, e.g. "Decrypting x (3/8)..."
                for e in logs[seen:]:
                    m = e.get('msg') if isinstance(e, dict) else e
                    if m:
                        on_log(str(m))
                seen = len(logs)
            if last == 'done':
                return j
            if last == 'failed':
                raise GarlicError(j.get('error') or 'job failed')
            time.sleep(3)
        raise GarlicError('job timed out')

    def _submit(self, fields, files, timeout=320, backup=False):
        """Create a job with one or more (path, file name) parts named "files", as GarlicTransfer does. backup: a decrypt's
        backup job (_backup): one request, never sent again; a refusal is not waited out (GarlicRateLimited at once, no
        page countdown) and leaves rate_limited_at as it was (app.py garlic_limited: a refused backup job is no limit the
        user ran into; refused_until still holds derive's second jobs). It costs at most that one job and never holds up
        the job it backs up."""
        self.need_key()                 # before the pacing wait and the retries below
        args = ['-X', 'POST', self.server + '/api/v1/jobs']
        for k, v in fields.items():
            args += ['--form-string', '%s=%s' % (k, v)]
        for file_path, filename in files:
            args += ['-F', 'files=@%s;filename=%s;type=application/octet-stream' % (Path(file_path).as_posix(), filename)]
        last, was = None, getattr(self, 'rate_limited_at', None)
        for attempt in range(1 if backup else 4):     # Cloudflare 偶发 5xx，重试 (a backup job: never)
            try:
                j = self._create(args, timeout, may_wait=(lambda s: False) if backup else None)
                if j.get('job_id'):
                    self.tokens[j['job_id']] = j.get('job_token') or ''
                    return j['job_id']
                last = GarlicError(j.get('error') or 'no job id')
            except GarlicRateLimited:
                if backup:
                    self.rate_limited_at = was        # a refused backup job: no limit the user ran into (garlic_limited)
                raise                                 # sending it again only uses up more of the key's allowance
            except GarlicError as e:
                last = e
            if TOO_LARGE.search(str(last)):
                raise GarlicTooLarge(str(last)[:160])
            if 'invalid api key' in str(last).lower():
                raise last
            if backup:
                break                                 # one request: a backup job is never sent again
            time.sleep(3 + attempt * 3)
        raise last

    def decrypt_many(self, image_paths, out_dir, on_status=None, on_log=None):
        """Unlock several encrypted save images in ONE job (the GarlicSaves worker unlocks up to 64 per job, one folder
        per image named after it). Returns {file name: unlocked folder} for the images that came back.
        While GarlicSaves works on it (_watch): on_status and on_log get the job's statuses and its console's lines as
        before, on_status also the editor's own lines about the wait; the page its time and step (on_job); a job with no
        new step for STALL_AFTER s may get one backup job (_backup), the first of the two done is used; logs\\unlocks.log
        gets one line at the end (unlock_log)."""
        self.need_key()
        names = [os.path.basename(p) for p in image_paths]
        size = sum(os.path.getsize(p) for p in image_paths)
        fields, files = {'operation': 'decrypt', 'include_sce_sys': 'true', 'platform': 'ps5'}, list(zip(image_paths, names))
        limit = max(320, 180 + size // (200 << 10))       # big uploads on a slow line
        st = self._save_wait('decrypt', len(names), size)
        kept = _input_key('decrypt', image_paths)
        try:
            jid = self._kept_job(kept, on_status) or self._submit(fields, files, timeout=limit)
            jid = self._watch(st, jid, 600 + 60 * len(names), on_status, on_log,
                              lambda cap: self._submit(fields, files, timeout=min(limit, cap), backup=True))
            self._own_step(st, 'result')
            os.makedirs(out_dir, exist_ok=True)
            z = os.path.join(out_dir, '_unlock-%s.zip' % jid[:12])
            try:
                self._fetch_result(jid, z, kept)
                st['fetched'] = True
                with zipfile.ZipFile(z) as zf:
                    tops = []
                    _zip_cap(zf.infolist())                     # 1.2.7: no archive too big to unpack (RESULT_MAX_*)
                    for i in zf.infolist():                     # 防路径穿越
                        n = i.filename.replace('\\', '/')
                        if n.startswith('/') or '..' in n.split('/') or ':' in n:
                            raise GarlicError('unsafe archive')
                        if n.split('/')[0] not in tops:
                            tops.append(n.split('/')[0])
                    zf.extractall(out_dir)
            except zipfile.BadZipFile:
                self._keep(kept, jid)               # 1.2.7: cut on the way here: Try again fetches it once more
                raise GarlicError('GarlicSaves sent back no unlocked files')
            finally:
                if os.path.exists(z):
                    os.remove(z)
            st['end'] = 'ok'
        except Exception as e:
            st['end'] = 'failed: ' + _wait_cause(e, st)
            raise
        finally:
            self._wait_over(st)
        if len(names) == 1 and len(tops) == 1:              # one image: its folder, whatever the worker called it
            return {names[0]: os.path.join(out_dir, tops[0])}
        return {n: os.path.join(out_dir, n) for n in names if n in tops and os.path.isdir(os.path.join(out_dir, n))}

    def encrypt(self, workspace_zip, account_id_hex, out_path, on_status=None):
        """Lock (encrypt) a workspace for one account into the save image out_path. While GarlicSaves works on it: the
        same timer as decrypt_many (_watch: on_status, on_job, logs\\unlocks.log), never a backup job."""
        self.need_key()
        st = self._save_wait('encrypt', 1, _size(workspace_zip))
        try:
            kept = _input_key('encrypt', [workspace_zip], account_id_hex)
            jid = (self._kept_job(kept, on_status)
                   or self._submit({'operation': 'encrypt', 'account_id': account_id_hex, 'platform': 'ps5'}, [(workspace_zip, 'workspace.zip')]))
            jid = self._watch(st, jid, 600, on_status, None, None)
            self._own_step(st, 'result')
            z = out_path + '.zip'
            self._fetch_result(jid, z, kept)
            st['fetched'] = True
            with zipfile.ZipFile(z) as zf:
                files = [i for i in zf.infolist() if not i.is_dir()]
                if len(files) != 1:
                    raise GarlicError('unexpected encrypt result')
                _zip_cap(files)                         # 1.2.7: read into memory, so never a file too big for it
                data = zf.read(files[0])
            os.remove(z)
            if len(data) < 0x1000 or data[:2] == b'PK':
                raise GarlicError('encrypt result is not a save image')
            with open(out_path, 'wb') as f:
                f.write(data)
            st['end'] = 'ok'
            return out_path
        except Exception as e:
            st['end'] = 'failed: ' + _wait_cause(e, st)
            raise
        finally:
            self._wait_over(st)

    def _fetch_result(self, jid, z, kept):
        """1.2.7: download a finished job's result into z: no fixed time while data moves (speed, RESULT_LIMIT); when it
        does not come whole, the job is kept (_keep) for the next try with the same saves."""
        try:
            self._curl([self.server + '/api/v1/jobs/%s/result' % jid, '-o', z], timeout=RESULT_LIMIT, speed=True)
        except (GarlicError, OSError, subprocess.SubprocessError):
            self._keep(kept, jid)
            raise

    def _keep(self, kept, jid):
        """1.2.7: a job GarlicSaves finished whose result did not come here whole: kept KEEP_RESULT s (in memory, never on
        disk: its id and read token stay in this engine), keyed by what was sent (_input_key)."""
        if kept:
            if not hasattr(self, 'kept_jobs'):
                self.kept_jobs = {}
            self.kept_jobs[kept] = (jid, time.monotonic())

    def _kept_job(self, kept, say=None):
        """1.2.7: the id of a kept job (_keep) for the same saves, when GarlicSaves still says it is done; else None (a new
        job is made, as before). One status read."""
        got = getattr(self, 'kept_jobs', {}).pop(kept, None) if kept else None
        if not got or time.monotonic() - got[1] > KEEP_RESULT:
            return None
        r, why, key = self._read(self.server + '/api/v1/jobs/' + got[0])
        if r is None or str(r.get('status')).strip().lower() != 'done':
            return None
        if say:
            say('GarlicSaves finished these saves before: fetching that result again, no new job')
        return got[0]

    def _save_wait(self, op, count, size):
        """One save job's wait (decrypt_many, encrypt), from its start (before the upload): what _watch, the page (on_job)
        and unlocks.log keep of it, told to the page at once (step send). t0, at: time.monotonic() of its start and of the
        editor's own latest step; since: time.time() of its start (the page's clock, as job.started); step: the editor's
        own step (send, backup, result), None while the jobs' own steps count; post: how long the request that made the
        first job took (its upload); jobs: the jobs made (the first one, the backup job); live: those still asked about;
        backup: None, asked, sent, refused or no answer; asked: when the backup's request went out; held: why a slow job
        got no backup job; told: what was said once; ring: the highest save number passed to on_log; tell: the last
        "still waiting" line; result: when fetching the result began; fetched: it came; end: how it ended; cause: why it
        failed, in unlocks.log's words, when _watch knows; page: what on_job got last."""
        now = time.monotonic()
        st = {'op': op, 'count': count, 'mb': size / 1e6, 't0': now, 'at': now, 'since': round(time.time(), 1),
              'step': 'send', 'post': 0.0, 'jobs': [], 'live': [], 'backup': None, 'asked': None, 'held': None,
              'told': set(), 'ring': 0, 'tell': now, 'result': None, 'fetched': False, 'end': None, 'cause': None,
              'page': None}
        self._page(st)
        return st

    def _own_step(self, st, step):
        """The editor's own step in a save job's wait: backup (it sends the backup job), result (it fetches the result),
        or None (the jobs' own steps count again)."""
        st['step'] = step
        if step:
            st['at'] = time.monotonic()
            if step == 'result':
                st['result'] = st['at']
        self._page(st)

    def _read(self, url):
        """One status read of a save job's job, as _wait's (curl -m 50): (GarlicSaves' answer, None, False) when it
        says the job's status, else (None, why, key): no usable answer (a network error or time-out, a page that is not
        GarlicSaves' JSON, an answer without a status such as 404 "Job not found" or a 5xx error); key: GarlicSaves
        refused the key ("invalid api key"). why: a short reason for the job log (never the curl command line)."""
        http = {}
        try:
            r = self._json([url], http=http, timeout=60)
        except (GarlicError, OSError, subprocess.SubprocessError) as e:
            return None, _short(e), 'invalid api key' in str(e).lower()
        if isinstance(r, dict) and isinstance(r.get('status'), str) and r['status'].strip():
            return r, None, False
        err = str(r.get('error') or '') if isinstance(r, dict) else ''
        why = 'HTTP %d%s' % (http.get('code') or 0, ': ' + err[:80] if err else ', no status')
        return None, why, 'invalid api key' in err.lower()

    def _watch(self, st, jid, timeout, on_status, on_log, again):
        """A save job's wait (st: _save_wait): _wait's loop (each job's status every 3 s, its new status to on_status and
        its console's new lines to on_log, as _wait) over the job and, for a decrypt, at most one backup job (_backup;
        again(cap): makes it, its upload limited to cap s, and gives its id, or raises; None: never one). Returns the id
        of the first job GarlicSaves says is done: the other one is not asked about again (left to GarlicSaves). A status
        read without a usable answer (_read) is no news and is asked again the next round; READ_TRIES of them in a row,
        and no usable answer for LOST_AFTER s, and that job is lost. A job lost or failed is dropped while the other one
        still runs; the last one raises GarlicError, as _wait did. An answer that GarlicSaves refused the key ends the
        wait at once. Gives up `timeout` s after the first job was made (job timed out, as _wait): a backup job never
        moves that. on_status gets only real statuses (never None) and the editor's own lines about the wait (a "still
        waiting" line every TELL_EVERY s, why no backup job, the backup job); once there are two jobs every line about one
        of them says which ("first job: ", "backup job: "), and a console line "Decrypting x (n/m)" behind what the ring
        shows already goes to on_status, not on_log (app.py's ring never goes back because of the other job)."""
        say = on_status or (lambda m: None)
        end = time.monotonic() + timeout
        tick, queue_used = time.monotonic(), 0.0     # 1.2.7: time in GarlicSaves' queue (QUEUE_WAIT_MAX)
        live = st['live']
        first = self._made(st, jid, 'first job')
        st['post'] = max(0.0, first['made'] - (getattr(self, '_last_job', None) or st['t0']))   # _pace: when its request went out
        live.append(first)
        self._own_step(st, None)
        while time.monotonic() < end:
            for j in list(live):
                two = len(st['jobs']) > 1
                tag = j['tag'] + ': ' if two else ''
                r, why, key = self._read(self.server + '/api/v1/jobs/' + j['id'])
                now = time.monotonic()
                if key:
                    st['cause'] = 'key refused'                 # nothing of this key goes on: no backup, no waiting
                    raise GarlicError('GarlicSaves: Invalid API key (%s)' % why)
                if r is None:                                   # no news; the job is lost only when this lasts
                    j['unclear'] += 1
                    if not j['said']:
                        j['said'] = True
                        say('no usable answer from GarlicSaves about the %s (%s); asking again' % (j['tag'] if two else 'job', why))
                    if j['unclear'] < READ_TRIES or now - j['heard'] < LOST_AFTER:
                        continue
                    _mark(st, j, 'lost')
                    live.remove(j)
                    if not live:
                        st['cause'] = 'no answer'
                        raise GarlicError('GarlicSaves gave no usable answer about the job for %s (%s)' % (_mmss(now - j['heard']), why))
                    say('no usable answer from GarlicSaves about the %s for %s (%s): still waiting for the %s'
                        % (j['tag'], _mmss(now - j['heard']), why, live[0]['tag']))
                    continue
                j['unclear'], j['heard'] = 0, now
                status = r['status']
                if status != j['status']:
                    j['status'], j['at'] = status, now
                    if _phase(status) == 'queued':
                        _move(st, j, 'queued', back=True)       # (back) in GarlicSaves' queue
                    elif _phase(status) == 'picked':
                        _move(st, j, 'start')
                    if on_status:
                        on_status(tag + status)
                logs = r.get('logs')
                if isinstance(logs, list):                      # its console's own lines, e.g. "Decrypting x (3/8)..."
                    for e in logs[j['seen']:]:
                        m = e.get('msg') if isinstance(e, dict) else e
                        if m:
                            m = str(m)
                            j['at'] = now
                            if not _line(st, j, m):
                                say(tag + m[:200])              # behind the ring (the other job got further): the log only
                            elif on_log:
                                on_log(tag + m)
                    j['seen'] = len(logs)
                if status == 'done':
                    _mark(st, j, 'done')
                    others = [x for x in live if x is not j]
                    for x in others:
                        _mark(st, x, 'left')
                    if two:
                        say('the %s finished first: using its result; the %s is not asked about again' % (j['tag'], others[0]['tag'])
                            if others else 'the %s is done: using its result' % j['tag'])
                    return j['id']
                if status == 'failed':
                    _mark(st, j, 'failed')
                    live.remove(j)
                    if not live:
                        st['cause'] = 'job failed'
                        raise GarlicError(r.get('error') or 'job failed')
                    say('the %s failed (%s): still waiting for the %s'
                        % (j['tag'], str(r.get('error') or 'no reason given')[:80], live[0]['tag']))
            if self._backup(st, end, say, again):
                continue                                        # it went out: both jobs are asked about at once
            self._page(st)
            now = time.monotonic()
            if now - st['tell'] >= TELL_EVERY:                  # a job log that never looks frozen
                st['tell'] = now
                say('still waiting for GarlicSaves (%s), %s so far' % ('; '.join(
                    (x['tag'] + ': ' if len(live) > 1 else '') + _words(st, x)
                    + (', no new step for %s' % _mmss(now - x['at']) if now - x['at'] >= TELL_EVERY else '')
                    + (', no usable answer for %s' % _mmss(now - x['heard']) if x['unclear'] else '')
                    for x in live), _mmss(now - st['t0'])))
            now = time.monotonic()
            if live and all(_phase(x['status']) == 'queued' for x in live) and queue_used < QUEUE_WAIT_MAX:
                gain = min(now - tick, QUEUE_WAIT_MAX - queue_used)  # 1.2.7: no console has it yet: that time is not counted
                end += gain; queue_used += gain
            tick = now
            time.sleep(3)
        st['cause'] = 'timed out'
        for x in live:
            _mark(st, x, 'left')
        raise GarlicError('job timed out')

    def _backup(self, st, end, say, again):
        """A decrypt's backup job (STALL_AFTER), asked about once per round of _watch: due when its only job, which a
        GarlicSaves console has, has shown no new step for STALL_AFTER s and its last status read was answered. Held (each
        reason said once): while that job is (back) in GarlicSaves' queue; when 1.5 times the first job's own upload would
        not fit in the backup's limit (a slow line: its upload would only be cut); with less than that limit, JOB_GAP and
        STALL_AFTER s left before the decrypt gives up; while GarlicSaves takes no new job of this key (refused_until);
        within BACKUP_EVERY s of this engine's last backup job, or of the end of a wait that left a job at GarlicSaves
        (backup_at). One request, never sent again whatever comes of it (_submit backup=True); its upload limit is twice
        the first job's own upload, STALL_AFTER s at least, BACKUP_SEND_MAX s at most, and the first job is not asked
        about meanwhile. True when it went out (made or not): _watch then asks about the jobs at once."""
        live = st['live']
        if again is None or st['backup'] or len(st['jobs']) != 1 or len(live) != 1:
            return False
        j, now = live[0], time.monotonic()
        quiet = now - j['at']
        if quiet < STALL_AFTER or j['unclear']:
            return False
        cap = min(BACKUP_SEND_MAX, max(STALL_AFTER, 2 * st['post']))
        last, left = getattr(self, 'backup_at', None), getattr(self, 'backup_left', False)
        held = ('still queued' if j['step'] == 'queued' else 'slow line' if 1.5 * st['post'] > cap - 10
                else 'too late' if end - now < cap + JOB_GAP + STALL_AFTER else 'rate limit' if now < self.refused_until
                else ('job left' if left else 'recent backup') if last is not None and now < last + BACKUP_EVERY else None)
        if held:
            if held not in st['told']:
                st['told'].add(held)
                say({'still queued': 'the job is still queued at GarlicSaves (no console has it yet): no backup job while it waits',
                     'slow line': 'no new step from GarlicSaves for %s, but the first upload took %d s: a backup job\'s upload '
                                  'would not fit in its %d s, so none is sent' % (_mmss(quiet), st['post'], cap),
                     'too late': 'no new step from GarlicSaves for %s, but too close to giving up for a backup job' % _mmss(quiet),
                     'rate limit': 'GarlicSaves turned a new job of this key down lately: no backup job for %d s'
                                   % (self.refused_until - now + 1),
                     'recent backup': 'a backup job went out %s ago: no other one within %d min'
                                      % (_mmss(now - (last or now)), BACKUP_EVERY // 60),
                     'job left': 'a job left at GarlicSaves %s ago may still run there: no backup job within %d min of that'
                                 % (_mmss(now - (last or now)), BACKUP_EVERY // 60)}[held])
            st['held'] = held
            return False
        self.backup_at, self.backup_left = now, False
        st['backup'], st['asked'] = 'asked', round(now - st['t0'], 1)
        say('no new step from GarlicSaves for %s (%s): sending a backup job with the same saves; the first of the two to '
            'finish is used' % (_mmss(quiet), _words(st, j)))
        self._own_step(st, 'backup')
        try:
            bid = again(cap)
        except GarlicNoKey:
            raise
        except Exception as e:                                  # refused, or no answer: never sent again
            st['backup'] = 'no answer' if _no_answer(e) else 'refused'
            say('backup job not made (%s): still waiting for the first job' % _short(e))
        else:
            st['backup'] = 'sent'
            live.append(self._made(st, bid, 'backup job'))
            say('backup job made (its upload took %.1f s): GarlicSaves now has 2 jobs for these saves' % (time.monotonic() - now))
        self._own_step(st, None)
        return True

    def _made(self, st, jid, tag):
        """A job of a save job's wait, made just now (the first one, or the backup job): what _watch keeps of it. at: its
        newest step; heard: its last usable answer; unclear: status reads in a row without one; said: that was said;
        seen: how many of its console's lines came; step, n, of: its step (STEPS) and the save its console decrypts;
        marks: unlocks.log's steps."""
        now = time.monotonic()
        j = {'id': jid, 'tag': tag, 'made': now, 'status': None, 'seen': 0, 'step': 'queued', 'n': None, 'of': None,
             'at': now, 'heard': now, 'unclear': 0, 'said': False, 'marks': []}
        _mark(st, j, 'made')
        st['jobs'].append(j)
        return j

    def _page(self, st, over=False):
        """Tells on_job (app.py: job.garlicJob) what the page shows of a save job's wait, when that changed; over: the
        wait is over (None). op; since: when it began (time.time(), as job.started); step: send, backup or result (the
        editor's own), else queued, start, fetch, work or return: that of the job shown, the one that got furthest
        (STEPS, then the save number; on a tie the one with the newest step), as app.py's ring; n, of: the save its
        console decrypts (step work of a decrypt), else None; stepSince: when the step shown began (the editor's own), or
        the newest status or line of the job shown (a time.time() value; it goes back only when the page goes from the
        editor's own step back to a job's, or to the other job); backup: sent while the backup job and the first one are
        both asked about, else None. Never costs the saves."""
        cb = getattr(self, 'on_job', None)
        if not cb:
            return
        info = None
        if not over:
            live = st['live']
            j = max(live, key=lambda x: (STEPS.index(x['step']), x['n'] or 0, x['at'])) if live else None
            own = bool(st['step']) or j is None
            work = not own and j['step'] == 'work' and j['n'] is not None
            at = st['at'] if own else j['at']
            info = {'op': st['op'], 'since': st['since'], 'step': (st['step'] or 'send') if own else j['step'],
                    'n': j['n'] if work else None, 'of': j['of'] if work else None,
                    'stepSince': round(st['since'] + at - st['t0'], 1),
                    'backup': 'sent' if st['backup'] == 'sent' and len(live) == 2 else None}
        if info != st['page']:
            st['page'] = info
            try:
                cb(info)
            except Exception:
                pass

    def _wait_over(self, st):
        """A save job's wait is over, however it ended: a job GarlicSaves may still run (left, lost, or the wait ended
        before it did) holds backup jobs for BACKUP_EVERY s (backup_at); the page shows the wait no more (on_job None) and
        logs\\unlocks.log gets its line (unlock_log). Never costs the saves."""
        if any(not {'done', 'failed'} & {w for w, _ in x['marks']} for x in st['jobs']):
            self.backup_at, self.backup_left = time.monotonic(), True
        self._page(st, over=True)
        out = getattr(self, 'unlock_log', None)
        if out:
            try:
                out(_unlock_line(st))
            except Exception:
                pass                                            # a log line never costs the saves

    # ---- 传输密钥推导 ----
    def _ask(self, url, limit=None):
        """One status or result request of a derive job, limited to `limit` s (READ_LIMIT; connecting: READ_CONNECT, or
        half the limit when that is more) so that one stalled request cannot use up the PS5's wait.
        (kind, value, Retry-After):
          ('ok', JSON)      GarlicSaves answered (HTTP 200, JSON);
          ('key', why)      GarlicSaves refused this app's key ("invalid api key", as JSON or not);
          ('gone', why)     GarlicSaves itself (its JSON) says it does not know the job: 404/410, "not found", 401/403;
          ('busy', why, s)  refused for the rate limit (429 or a "rate limit" error); s: its Retry-After, or None;
          ('slow', why)     no answer in time (curl timed out);
          ('retry', why)    no usable answer this time: network error, 5xx, a page that is not GarlicSaves' JSON
                            (Cloudflare, a 404 from the hosting in front of it), another error."""
        limit = READ_LIMIT if limit is None else limit
        try:
            out = self._curl([url, '-w', TRAILER.decode() + '%{http_code} %header{retry-after}'], timeout=limit + 10,
                             connect=min(limit, max(READ_CONNECT, limit / 2)))
        except subprocess.TimeoutExpired as e:
            return 'slow', _short(e), None
        except (GarlicError, OSError, subprocess.SubprocessError) as e:
            return ('slow' if 'curl: (28)' in str(e) else 'retry'), _short(e), None
        out, _, tail = out.rpartition(TRAILER) if TRAILER in out else (out, b'', b'')
        code, retry = _status(tail)
        try:
            j = json.loads(out)
        except ValueError:
            j = None
        mine = isinstance(j, dict)                  # GarlicSaves' own answer, not a page from something in front of it
        err = str(j.get('error') or '') if mine else ''
        low = err.lower()
        text = low if mine and code < 400 else out[:300].decode('utf-8', 'replace').lower()
        if 'invalid api key' in low or 'invalid api key' in text:
            return 'key', 'GarlicSaves: ' + (err[:120] if 'invalid api key' in low else 'Invalid API key (HTTP %d)' % code), None
        if code == 429 or 'rate limit' in low:
            return 'busy', 'HTTP %d%s' % (code, ': ' + err[:60] if err else ''), retry
        if mine and (code in (404, 410) or 400 <= code < 500 and 'not found' in low):
            return 'gone', 'GarlicSaves no longer knows the key job (%s)' % (err[:80] or 'HTTP %d' % code), None
        if mine and code in (401, 403):
            return 'gone', 'GarlicSaves would not show the key job (%s)' % (err[:80] or 'HTTP %d' % code), None
        if code == 200 and mine:
            return 'ok', j, None
        return 'retry', 'HTTP %d%s' % (code, ': ' + err[:60] if err else '' if mine else ', not JSON'), None

    def derive(self, client_hex, server_hex, timeout=None, abort=None):
        """The PS5 transfer key for one connection: 40 bytes (key1 16, key2 16, nonce1 4, nonce2 4), or an exception,
        within `timeout` s (DERIVE_TIMEOUT; the transfer side waits 180 s). abort: a function, asked twice a second
        from this thread; True when nobody waits for the key any more (the transfer side hung up): derive stops at once
        and makes no more jobs.

        One GarlicSaves job, asked about after POLL_FIRST s, slowing to POLL_MAX s. A job is never dropped because a
        status or result request went wrong (network error, curl timeout, 5xx, a Cloudflare page, bad JSON, a result
        that is not a key): the same job is asked again after RETRY_FIRST s, growing to RETRY_MAX s, and a request that
        timed out goes again with a longer limit (to READ_LIMIT_MAX s). A job ends only when it is done, failed or
        unknown to GarlicSaves (its own answer, GONE_TRIES times in a row over GONE_SPAN s), or at the deadline; one
        that ended without a key may be replaced. The only job, HEDGE_AFTER s after a GarlicSaves helper took it (status
        running) with no key yet: a second one is made as well; none while it still waits in GarlicSaves' queue (status
        queued: a second job would only wait there too), and HEDGE_AFTER s after it was made when its status says
        neither. The first key wins and every other job of this derive is dropped at once.
        GarlicSaves rate-limits new jobs per key and blocks bursts, so: one attempt at a new job at a time, at most
        DERIVE_JOBS jobs, DERIVE_RUNNING at once and DERIVE_TRIES attempts, all paced (_pace); an attempt that made no
        job is followed by the next after JOB_GAP s, then 2 and 4 times that; a new job while another runs only in a
        moment when that one has just answered (no request of it unanswered or waiting), and never beside one still
        queued: when GarlicSaves itself is in trouble a second host would not help, and a job sent into that may be made
        without the editor ever hearing of it. A job beside another one is asked about once more right before it goes
        out (it may have waited its turn, or a refusal, out): not beside a job done or queued again, and the second
        job only while a helper has had the first HEDGE_AFTER s; otherwise it is not sent, and the loop decides again.
        No job but the first while GarlicSaves turned a new job of this key down less than RATE_WINDOW s ago, or its
        Retry-After when longer (refused_until); when that lasts past the last moment a job could help and nothing
        running can bring the key, the derive ends at once (GarlicRateLimited). A refused new job (429) is waited out
        once per derive (_create); another one, or one whose wait would end too late, makes no more jobs
        (GarlicRateLimited unless a job still running brings the key). A refused status or result request (429) holds
        every request and new job of this derive for CALM_FIRST s, or its Retry-After, growing to CALM_MAX s at most,
        and never into the last LAST_READ s before the deadline, so a job that is done still brings its key. A refused
        key ("invalid api key"), or a new job GarlicSaves would not take (401/403), makes no more jobs; jobs already
        running may still bring the key.
        Each derive ends with one line for keys.log (key_log, set by app.py): how it ended and how long it took, the jobs
        it made (and requests for one still unanswered), whether a second one went out, and how long the first waited at
        GarlicSaves for a helper. Each request's answer, and the job it made, count in that line in the same step as the
        answer comes (create, sending), never later.
        No key on this PC: GarlicNoKey at once, before anything else (no job, no thread, no wait, no keys.log line)."""
        self.need_key()
        timeout = DERIVE_TIMEOUT if timeout is None else timeout
        t0 = time.monotonic(); end = t0 + timeout
        over = threading.Event()            # the derive is over (key, given up, aborted): its job threads stop at once
        halt = threading.Event()            # no new job: the derive is over, or GarlicSaves refused one or the key
        wake = threading.Event()            # a job thread ended, a job answered or a key came: the loop below looks again
        lock = threading.Lock()
        # live: {job id: {'ok': its last request was answered, 'asked': when the request now waiting was sent (or None),
        #                 'done': GarlicSaves finished it, only its result is left, 'made': when it was made, 'phase': what
        #                 its status last said (_phase), 'picked': since when a helper has it, 'queue': how long it
        #                 waited for one (both None until known), 'gone': when it ended}}
        # keys.log: 'cause' and 'said', what ended the last job or attempt and what stopped new ones, in keys.log's words;
        # 'job0', the first job; 'hedge', 'sent' (a job went out beside another), 'asked' (a request for one went out,
        # not answered yet) or 'tried' (one went out, made no job); 'asking', new-job requests out, not answered yet;
        # 'held', why a second job was held back ('still queued', 'rate limit'); 'told', what was logged once already.
        st = {'key': None, 'jobs': 0, 'tries': 0, 'creating': 0, 'polling': 0, 'first': None, 'hedged': False,
              'live': {}, 'stop': None, 'why': None, 'rate': None, 'err': None, 'stall': None, 'waited': False,
              'fails': 0, 'next': 0.0, 'calm': 0.0, 'calms': 0,
              'cause': None, 'said': None, 'job0': None, 'hedge': None, 'asking': 0, 'held': None, 'told': set()}
        say = getattr(self, 'note', None) or (lambda m: None)
        form = ['-X', 'POST', self.server + '/api/v1/jobs', '--form-string', 'operation=ppr_derive',
                '--form-string', 'client_value=' + client_hex, '--form-string', 'server_value=' + server_hex]

        def ended(why, stop=None, cause=None):
            """A job, or an attempt at one, ended without a key. stop ('refused', 'rate'): GarlicSaves refused the key
            or new jobs, so no more are made; jobs already running may still bring the key. cause: the same in the
            words of keys.log (never GarlicSaves' own text)."""
            with lock:
                st['err'], st['cause'] = why, cause or st['cause']
                if stop and not st['stop']:
                    st['stop'], st['why'], st['said'] = stop, why, cause
            if stop:
                halt.set()
            else:
                say(why)

        def missed(why):
            """An attempt that made no job (no answer, or not one from GarlicSaves): the next one goes JOB_GAP s after
            it was sent, then 2 and 4 times that, so an outage is not asked again and again."""
            sent = getattr(self, '_last_job', None) or time.monotonic()     # set by _pace when it was sent
            with lock:
                st['fails'] += 1
                st['next'] = max(st['next'], sent + JOB_GAP * 2 ** (st['fails'] - 1))
            ended(why, cause='job not taken')

        def tried(beside):
            """An attempt beside a running job went out and made no job."""
            if beside:
                with lock:
                    if st['hedge'] in (None, 'asked'):
                        st['hedge'] = 'tried'

        def due_of(j):
            """When a second job is due beside the only job j: HEDGE_AFTER s after a helper took it, or after the first
            job was made when its status does not say; None while it waits in GarlicSaves' queue (call under lock)."""
            if j['phase'] == 'picked':
                return j['picked'] + HEDGE_AFTER
            return st['first'] + HEDGE_AFTER if j['phase'] is None else None

        def wanted(hedge):
            """Asked right before a job beside another one goes out (it may have waited its turn, or a refusal, out
            meanwhile): still of use? Never beside a job that is done or (again) queued at GarlicSaves; the second job
            (hedge) only while a helper has had the first HEDGE_AFTER s, a clock that starts again when the job went
            back to the queue. A hedge not sent now may still go later: the loop below decides again."""
            with lock:
                jobs = list(st['live'].values())
                why = 'the other key job is done, or back in GarlicSaves\' queue' if any(
                    j['done'] or j['phase'] == 'queued' for j in jobs) else None
                if not why and hedge and len(jobs) == 1:
                    due = due_of(jobs[0])
                    if due is None or time.monotonic() < due:
                        why = 'a GarlicSaves helper took the other key job only a moment ago'
                if why and hedge:
                    st['hedged'] = False
            if why:
                say(why + ': not sending a second request now')
            return not why

        def may_wait(seconds):
            """_create asks before it waits a refused new job out: once per derive, and not once it makes no more."""
            with lock:
                if st['waited'] or st['stop']:
                    return False
                st['waited'] = True
                return True

        def create(extra, beside, hedge=False):
            """Make one job: its id (this thread now counts as polling it), or None when this attempt ended. extra: this
            derive made a job before, so this one also waits while GarlicSaves lately turned a new job down; beside:
            another job of this derive is alive (asked about again right before it goes, wanted); hedge: the second
            job beside a slow first one."""
            http, made = {}, []
            calm = (lambda: max(st['calm'], self.refused_until)) if extra else (lambda: st['calm'])

            def sending(n, answer=None):
                """This attempt's request goes out (1), or has its answer (-1; answer: GarlicSaves' JSON, or None). In
                the same step a job it made counts (and this thread will poll it), or an answer without one counts as
                a second request tried: a derive that ends meanwhile never writes its keys.log line from before the
                answer. (Until 2026-12-01 a refused second request counted as tried only once its Retry-After had been
                waited out, so a key that came during that wait was logged "hedge asked" or "hedge tried, no job"
                depending on which thread ran first.)"""
                with lock:
                    st['asking'] += n
                    if n > 0:
                        if beside and st['hedge'] in (None, 'tried'):
                            st['hedge'] = 'asked'
                        return
                    jid = str(answer.get('job_id') or '') if isinstance(answer, dict) else ''
                    if not re.fullmatch(r'[\w-]{1,100}', jid):
                        if beside and st['hedge'] in (None, 'asked'):
                            st['hedge'] = 'tried'   # answered, and no job: refused, or no usable answer
                        return
                    self.tokens[jid] = answer.get('job_token') or ''
                    now = time.monotonic()
                    me = {'ok': True, 'asked': None, 'done': False, 'made': now, 'phase': _phase(answer.get('status')),
                          'picked': None, 'queue': None, 'gone': None}
                    if me['phase'] == 'picked':
                        me['picked'], me['queue'] = now, 0.0
                    st['jobs'] += 1; st['creating'] -= 1; st['polling'] += 1; st['fails'] = 0
                    st['live'][jid] = me
                    st['first'] = st['first'] or now
                    st['job0'] = st['job0'] or me
                    if beside:
                        st['hedge'] = 'sent'
                    made.append(jid)
            try:
                j = self._create(form, 40, halt, end, may_wait, calm, want=(lambda: wanted(hedge)) if beside else None,
                                 sending=sending, http=http, any429=True)
            except GarlicRateLimited as e:          # another refusal, or a wait that would end too late
                with lock:
                    st['rate'] = e
                tried(beside)
                ended('GarlicSaves: ' + str(e), 'rate', 'rate limited')
                return None
            except (GarlicError, OSError, subprocess.SubprocessError) as e:     # no answer, or not one from GarlicSaves
                tried(beside)
                if 'invalid api key' in (str(e) + http.get('body', b'').decode('utf-8', 'replace')).lower():
                    ended('GarlicSaves: Invalid API key (HTTP %d)' % http.get('code', 0), 'refused', 'key refused')
                else:
                    missed('GarlicSaves did not take the key job (%s)' % _short(e))
                return None
            if made:                                # a job: counted as its answer came (sending)
                return made[-1]
            if j is None:                           # the derive is over, too late for a new job, or it is no longer wanted
                if http.get('code') is not None:
                    tried(beside)                   # after a refusal that was being waited out: it went out, made no job
                return None
            tried(beside)
            msg = 'GarlicSaves: ' + str(j.get('error') if isinstance(j, dict) and j.get('error') else j)[:120]
            if 'invalid api key' in msg.lower():
                ended(msg, 'refused', 'key refused')    # e.g. {"error":"Invalid API key"} when the worker key was revoked
            elif http.get('code') in (401, 403):
                ended(msg, 'refused', 'new job refused (HTTP %d)' % http['code'])
            else:
                missed(msg)                         # e.g. a 5xx with a JSON error: another attempt may work
            return None

        def poll(jid):
            """Ask GarlicSaves about one job until it brings the key or ends."""
            url = self.server + '/api/v1/jobs/' + jid
            me = st['live'][jid]
            pause, backoff, limit = POLL_FIRST, RETRY_FIRST, READ_LIMIT
            good, bad, gone, gone_at, told, seen = 0, 0, 0, None, False, time.monotonic()
            while not over.is_set():
                now = time.monotonic()
                if now >= end:
                    return
                if now < st['calm']:                # GarlicSaves asked this derive to slow down
                    over.wait(min(st['calm'], end) - now)
                    continue
                me['asked'] = now
                kind, val, retry = self._ask(url + '/result' if me['done'] else url, round(min(limit, max(1.0, end - now)), 1))
                me['asked'] = None
                if over.is_set():
                    return
                if kind == 'ok' and me['done']:
                    key = _key40(val)
                    if key is not None:
                        with lock:
                            if st['key'] is None:
                                st['key'] = key     # the first key wins
                        over.set(); halt.set()
                        return
                    bad += 1
                    if bad >= MALFORMED_MAX:
                        return ended('GarlicSaves sent back something other than a key %d times' % bad, cause='not a key')
                    kind, val = 'retry', 'the result was not a key'
                if kind == 'key':
                    return ended(val, 'refused', 'key refused')
                if kind == 'gone':                  # dropped only when GarlicSaves keeps saying so
                    gone, gone_at = gone + 1, gone_at or now
                    if gone >= GONE_TRIES and time.monotonic() - gone_at >= GONE_SPAN:
                        return ended(val, cause='job unknown to GarlicSaves')
                    kind = 'retry'
                else:
                    gone, gone_at = 0, None
                if kind == 'ok':
                    if time.monotonic() - now < 0.75 * READ_LIMIT:
                        limit = READ_LIMIT          # a quick answer again: back to the short limit
                    good, seen = good + 1, time.monotonic()
                    if good >= 2:
                        backoff = RETRY_FIRST
                    status = val.get('status')
                    phase = _phase(status)
                    with lock:
                        me['ok'] = True
                        me['done'] = status == 'done'   # finished: no second host is asked, only its result is left
                        if phase == 'queued':
                            me['picked'] = None         # (back) in GarlicSaves' queue
                        elif phase == 'picked' or status == 'done':
                            if me['picked'] is None:
                                me['picked'] = seen     # a helper has it by now
                            if me['queue'] is None:
                                me['queue'] = me['picked'] - me['made']
                        me['phase'] = phase
                    wake.set()                      # it answers: the loop may make a job it held back
                    if status == 'done':
                        continue
                    if status == 'failed':
                        return ended('GarlicSaves could not make the key (job failed%s)'
                                     % (': ' + str(val['error'])[:80] if val.get('error') else ''), cause='job failed')
                    over.wait(max(0.0, min(pause, end - time.monotonic())))
                    pause = min(POLL_MAX, pause + 0.5)
                    continue
                good, fresh = 0, False
                with lock:
                    me['ok'], st['stall'] = False, val
                    if kind == 'busy':              # every job of this derive waits, and no new job is made meanwhile
                        t = time.monotonic()
                        fresh = st['calm'] <= t
                        if fresh:                   # one refusal per window: the replies to requests already sent add none
                            st['calms'] += 1
                        wait = min(CALM_MAX, max(retry or 0, CALM_FIRST + CALM_STEP * (st['calms'] - 1)))
                        # never into the last LAST_READ s (a job done meanwhile still gets its key read), then a short pause
                        st['calm'] = max(st['calm'], min(t + wait, max(end - LAST_READ, t + min(wait, RETRY_FIRST))))
                        wait = st['calm'] - t
                if kind == 'busy':
                    if fresh:
                        say('GarlicSaves is busy (rate limit): asking about the key job again in %d s' % max(1, round(wait)))
                    continue
                if not told:
                    told, quiet = True, round(time.monotonic() - seen)
                    say('GarlicSaves %s (%s); still waiting on the same key job'
                        % ('did not answer for %d s' % quiet if quiet else 'gave no usable answer', val))
                if kind == 'slow':                  # slow, maybe still working: the next request may take longer
                    limit = min(READ_LIMIT_MAX, limit + (READ_LIMIT_MAX - READ_LIMIT) / 2)
                over.wait(max(0.0, min(backoff, end - time.monotonic())))
                backoff = min(RETRY_MAX, backoff * 1.5)

        def worker(extra, beside, hedge):
            jid = None
            try:
                jid = create(extra, beside, hedge)
                if jid:
                    poll(jid)
            except Exception as e:                  # never leave the derive waiting on a thread that died
                ended('key job error: %s' % _short(e), cause='error')
            finally:
                with lock:
                    if jid:
                        st['polling'] -= 1
                        me = st['live'].pop(jid, None)
                        if me:
                            me['gone'] = time.monotonic()
                    else:
                        st['creating'] -= 1
                wake.set()

        aborted, res = False, 'failed: error'       # keys.log, should this derive itself go wrong
        try:
            try:
                while True:
                    wake.clear()
                    gone = abort is not None and abort()
                    now, nap, tell = time.monotonic(), 0.5, []
                    with lock:
                        if st['key'] is not None or now >= end:
                            break
                        if gone:
                            aborted = True
                            break
                        alive, jobs = st['creating'] + st['polling'], list(st['live'].values())
                        more = (not st['stop'] and st['jobs'] + st['creating'] < DERIVE_JOBS and st['tries'] < DERIVE_TRIES
                                and now < end - LATE_JOB)
                        refused = self.refused_until if st['jobs'] else 0.0
                        if not alive and more and refused >= end - LATE_JOB:
                            # nothing left that could bring the key, and GarlicSaves takes no new job of this key until
                            # it is too late for one to help: give up now, not at the deadline
                            st['stop'], st['said'] = 'rate', 'rate limited'
                            st['rate'] = GarlicRateLimited('no new key job before the PS5 stops waiting (rate limit)',
                                                           int(refused - now) + 1)
                            break
                        hold = max(st['next'], st['calm'])  # after an attempt that made no job, or GarlicSaves said slow down
                        answering = all(j['ok'] and j['asked'] is None for j in jobs)    # every job just answered
                        ready = more and not st['creating'] and now >= hold and answering
                        due = None                          # when the only job has been slow long enough for a second host
                        if more and not st['hedged'] and st['jobs'] == 1 and len(jobs) == 1 and not jobs[0]['done']:
                            j = jobs[0]
                            # a helper has had it HEDGE_AFTER s without a key, or its status does not say and it was made
                            # that long ago; None while it is queued
                            due = due_of(j)
                            if due is None and ready and now >= st['first'] + HEDGE_AFTER:    # still queued: a second would queue too
                                st['held'] = 'still queued'
                                if 'queued' not in st['told']:
                                    st['told'].add('queued')
                                    tell.append('the key job is still queued at GarlicSaves, not sending a second request')
                        if not ready:
                            make = hedge = False
                        elif not alive:
                            make, hedge = True, False       # the first job, a replacement or another attempt
                        elif st['hedged']:                  # the second job's replacement, never beside one queued or done
                            make, hedge = alive < DERIVE_RUNNING and all(j['phase'] != 'queued' and not j['done'] for j in jobs), False
                        else:
                            make = hedge = due is not None and now >= due
                        if make and now < refused:          # GarlicSaves turned a new job down lately: only a first job goes
                            make = hedge = False
                            nap = min(nap, refused - now)
                            if alive:
                                st['held'] = 'rate limit'
                            if 'rate' not in st['told']:
                                st['told'].add('rate')
                                tell.append('GarlicSaves turned a new job down lately: no other key job for %d s'
                                            % max(1, round(refused - now)))
                        if make:
                            if hedge:
                                st['hedged'] = True
                                j = jobs[0]
                                tell.append('a GarlicSaves helper is slow: asking a second one (no key %d s after it took the job)'
                                            % (now - j['picked']) if j['phase'] == 'picked' else
                                            'no key after %d s: asking a second GarlicSaves host as well' % (now - t0))
                            st['creating'] += 1; st['tries'] += 1
                            threading.Thread(target=worker, args=(st['jobs'] > 0, alive > 0, hedge), name='garlic-derive',
                                             daemon=True).start()
                        elif not alive and not more:
                            break                           # nothing running and nothing more to try
                        if more and now < hold:
                            nap = min(nap, hold - now)      # look again when the next job may be made,
                        if due is not None and due > now:
                            nap = min(nap, due - now)       # or when the hedge is due
                    for m in tell:
                        say(m)
                    wake.wait(max(0.01, nap))
            finally:
                over.set(); halt.set()
            with lock:
                key, stop, why, rate, err = st['key'], st['stop'], st['why'], st['rate'], st['err'] or st['stall']
                said, cause = st['said'], st['cause']
            if key is not None:
                res = 'ok'
                return key
            if aborted:
                res = 'cancelled: PS5 gave up'
                raise GarlicError('derive stopped: the transfer side no longer waits for the key')
            if stop == 'rate':
                res = 'failed: rate limited' + ('' if rate.retry_after is None else ' (retry after %d s)' % rate.retry_after)
                raise GarlicRateLimited('GarlicSaves: ' + str(rate), rate.retry_after)
            if stop:
                res = 'failed: ' + (said or 'refused')
                raise GarlicError('derive failed: ' + why)
            if time.monotonic() >= end:
                res = 'failed: no key in %d s' % timeout
                raise GarlicError('derive failed: no key from GarlicSaves in %d s%s' % (timeout, ' (last: %s)' % err if err else ''))
            res = 'failed: ' + (cause or 'no key')
            raise GarlicError('derive failed: ' + (err or 'no key from GarlicSaves'))
        finally:
            out = getattr(self, 'key_log', None)
            if out:
                try:
                    with lock:
                        line = _key_line(res, time.monotonic() - t0, st)
                    out(line)
                except Exception:
                    pass                            # a log line never costs the key


def _key_line(res, secs, st):
    """The keys.log line of one derive (st: its state, read under its lock): how it ended (ok, failed: why, cancelled:
    PS5 gave up), how long it took, the jobs it made (and requests for a new one that had no answer yet when it ended:
    GarlicSaves may still make those), whether a second one went out beside the first (sent; asked, no answer yet;
    tried, no job), and how long the first waited at GarlicSaves for a helper. Fixed words and numbers only: never a
    key, a handshake value, the worker key, a job id or an account name."""
    job0 = st['job0']
    if job0 is None:
        queue = '-'                                 # no job was made
    elif job0['queue'] is not None:
        queue = '%.1f s' % job0['queue']
    elif job0['phase'] == 'queued':
        queue = '>%.1f s' % ((job0['gone'] or time.monotonic()) - job0['made'])     # still queued when it or the derive ended
    else:
        queue = '?'                                 # its status did not say
    second = {'sent': 'hedge sent', 'asked': 'hedge asked', 'tried': 'hedge tried, no job'}.get(st['hedge']) or (
        'hedge no' + (' (%s)' % st['held'] if st['held'] else ''))
    jobs = '%d' % st['jobs'] + (' (+%d asked)' % st['asking'] if st['asking'] else '')
    return 'key %s | %.1f s | jobs %s | %s | queued %s' % (res, secs, jobs, second, queue)


def _size(path):
    """A file's size, 0 when it cannot be read (unlocks.log only)."""
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def _mmss(s):
    """1:05 for 65.3 s."""
    s = max(0, int(s))
    return '%d:%02d' % (s // 60, s % 60)


def _no_answer(e):
    """True when a request got no answer (curl failed or timed out: GarlicSaves may still have made the job), False when
    GarlicSaves, or a page in front of it, answered (refused)."""
    return isinstance(e, (subprocess.SubprocessError, OSError)) or str(e).startswith('network: ')


def _mark(st, j, word):
    """unlocks.log: when `word` first happened to job j of a save job's wait, in s since the wait began."""
    if all(w != word for w, _ in j['marks']):
        j['marks'].append((word, round(time.monotonic() - st['t0'], 1)))


def _move(st, j, step, n=None, of=None, back=False):
    """Job j reached `step` (STEPS): its step moves on, never back (but to queued, back=True: GarlicSaves put it back in
    its queue); n, of: the save its console decrypts. n only goes up as well: a console that names a lower save again
    keeps the highest one, so the page never switches to the other job's older news for that (stepSince); a requeue
    starts n over."""
    if back or STEPS.index(step) >= STEPS.index(j['step']):
        j['step'] = step
        if back:
            j['n'] = j['of'] = None
        if n is not None and (j['n'] is None or n >= j['n']):
            j['n'], j['of'] = n, of
    _mark(st, j, step)


def _line(st, j, m):
    """A new line m of job j's console: its step (any line: a console has the job). False when there are two jobs and
    it is a "Decrypting x (n/m)" line behind what app.py's ring shows already (the other job got further): it then goes
    to the log only. With one job every line goes to on_log, as before."""
    r = STEP_DECRYPT.search(m)
    if r:
        n = int(r.group(1))
        _move(st, j, 'work', n, int(r.group(2)))
        if n < st['ring'] and len(st['jobs']) > 1:
            return False
        st['ring'] = max(st['ring'], n)
        return True
    _move(st, j, 'fetch' if STEP_FETCH.search(m) else 'work' if STEP_ENCRYPT.search(m) else
          'return' if STEP_RETURN.search(m) else 'start')
    return True


def _words(st, j):
    """Job j's step in the job log's words."""
    if j['step'] == 'work':
        return 'decrypting save %d of %d' % (j['n'], j['of']) if j['n'] else 'its console is %sing' % st['op']
    return STEP_WORDS[j['step']]


def _wait_cause(e, st):
    """unlocks.log's words for why a save job's wait failed when _watch did not say (never GarlicSaves' own text)."""
    if st['cause']:
        return st['cause']
    if isinstance(e, GarlicNoKey):
        return 'no key'
    if isinstance(e, GarlicRateLimited):
        return 'rate limited'
    if isinstance(e, GarlicTooLarge):
        return 'too large'
    if 'invalid api key' in str(e).lower():
        return 'key refused'
    if not st['jobs']:
        return 'job not made'
    if st['result'] is not None and not st['fetched']:
        return 'result not fetched'                     # the download of the result itself failed
    if st['fetched'] and isinstance(e, (GarlicError, zipfile.BadZipFile)):
        return 'bad result'                             # not a ZIP, an unsafe one, not a save image
    return 'error'


def _unlock_line(st):
    """The logs\\unlocks.log line of one save job's wait (st: Garlic._save_wait); format in docs/API.md "## job.garlicJob".
    Fixed words and numbers only: never a job id, a key, a path, a file or account name, or GarlicSaves' own text."""
    now = time.monotonic()

    def marks(j):
        return ', '.join('%s %.1f' % m for m in j['marks'])
    b = st['backup']
    if b == 'sent' and len(st['jobs']) > 1:
        backup = 'asked %.1f, %s' % (st['asked'], marks(st['jobs'][1]))
    elif b:
        backup = 'asked %.1f, %s' % (st['asked'], 'refused' if b == 'refused' else 'no answer')
    else:
        backup = 'no' + (' (%s)' % st['held'] if st['held'] else '')
    n = st['count']
    return '%s %s | %d save%s, %.1f MB | %.1f s | first: %s | backup: %s | result %s' % (
        st['op'], st['end'] or 'failed: error', n, '' if n == 1 else 's', st['mb'], now - st['t0'],
        marks(st['jobs'][0]) if st['jobs'] else '-', backup,
        '%.1f s' % (now - st['result']) if st['end'] == 'ok' and st['result'] is not None else '-')


def _hung_up(c):
    """True once the transfer side has closed its end of `c` (it sends nothing after its 32 bytes). Asked from the
    thread that owns `c`: on Windows, closing a socket while another thread waits in recv() on it resets the
    connection, and the transfer side would lose the key."""
    try:
        readable, _, _ = select.select([c], [], [], 0)
        return bool(readable) and not c.recv(1, socket.MSG_PEEK)
    except (OSError, ValueError):
        return True


class OracleRelay:
    """本机端口：收 32 字节 -> 回 40 字节。vendor/poc 的传输代码把它当成本地 oracle。
    No GarlicSaves key on this PC (0.3.2): each request is answered at once by closing without a byte (the transfer side
    stops with "connection closed after 0/40 bytes" instead of waiting up to 180 s); a key saved later is used at once."""
    def __init__(self, garlic, log=lambda m: None):
        self.g = garlic; self.log = log
        self.fails = 0                      # key requests that failed (an upload stops on a new one: app.job_upload)
        self.sock = socket.socket(); self.sock.bind(('127.0.0.1', 0)); self.sock.listen(8)
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while True:
            try:
                c, _ = self.sock.accept()
            except OSError:                 # e.g. a connection reset before it was taken: keep serving the next ones
                if self.sock.fileno() < 0:
                    return                  # the relay was closed
                time.sleep(0.2)
                continue
            threading.Thread(target=self._handle, args=(c,), daemon=True).start()

    def _handle(self, c):
        try:
            # 2026-12-12: a key made with this user's GarlicSaves key only for this user's programs (the editor's own PS5
            # transfer helpers); another user account's program is closed on at once, and that is no failed key request
            # (it must not stop an upload). same_user.owner_ok: GSE_ANY_USER, which only opens the page, plays no part.
            try:
                peer = c.getpeername()
            except OSError:
                return
            if not same_user.owner_ok(c, peer):
                self.log('refused a key request from a program of another user account')
                return
            c.settimeout(60)                # the transfer side sends its 32 bytes at once
            d = b''
            while len(d) < 32:
                x = c.recv(32 - len(d))
                if not x:
                    return
                d += x
            c.settimeout(None)
            self.g.need_key()               # no key on this PC: the transfer side is answered at once (closed, no key)
            t0 = time.time()
            self.log('getting the transfer key from GarlicSaves (can take a minute)')
            key = self.g.derive(d[:16].hex(), d[16:].hex(), abort=lambda: _hung_up(c))
            if len(key) != 40:              # never hand the transfer side anything but a whole key
                raise GarlicError('the key is %d bytes, not 40' % len(key))
            c.sendall(key)
            self.log('key derived in %.1fs' % (time.time() - t0))
        except Exception as e:
            self.fails += 1
            self.log('key derive failed: %r' % e)
        finally:
            c.close()
