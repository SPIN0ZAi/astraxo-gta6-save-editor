"""Free key setup (Trial, 2026-12-17): puts the official Save Garage for Windows, by NotHGM, on this PC for the "Free key"
switch (engine/app.py sg_switch; the bridge itself is engine/sgbridge.py). The owner: "His tool will not show ... it will
show like downloading free key by his name". NotHGM said yes, as long as his name shows ("Save Garage by NotHGM").

Only from NotHGM's GitHub releases (github.com/NotHGM/save-garage): the latest release, read from api.github.com, and its
Windows installer SaveGarage-<version>-windows-x64-setup.exe. Nothing from any other address. Before it runs, all of this
must hold, else nothing runs and the reason is raised (SetupError):
  - the release is published (no draft, no prerelease), its tag is v<version>, and <version> is sgbridge.MIN_VERSION or newer;
  - exactly one asset has that name, at NotHGM's own download address, with its size and GitHub's sha256 digest;
  - the release's SHA256SUMS.txt is signed (SHA256SUMS.txt.sig) with NotHGM's release key, the Ed25519 key his README
    gives under "Updates" (fingerprint 869f51ec785be3965a30092c9f9efab9a553096f3d6e95ed585ab691ab325e0a); the list is for
    <version>, and it names the installer with the same sha256 as GitHub's digest;
  - the file that came has exactly that size and that sha256.
Redirects may go to GitHub's own file servers only, over HTTPS. The installer then runs as Save Garage's README says ("an
installer for your Windows account, no administrator rights"), silently: /S, the switch of NSIS installers (Save Garage's
uninstaller is NSIS), so no window, no question and no start of Save Garage after it. Afterwards the installed copy must be
that version (sgbridge.find()), else none of it is used. The installer file is deleted afterwards, whatever happened.
"""
import hashlib, http.client, json, os, re, shutil, subprocess, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

import sgbridge

API = 'https://api.github.com/repos/NotHGM/save-garage/releases/latest'
DOWNLOAD = 'https://github.com/NotHGM/save-garage/releases/download/'      # + v<version>/<file name>
HOSTS = ('github.com', 'objects.githubusercontent.com', 'release-assets.githubusercontent.com')    # where GitHub sends a download
SECURE = True                   # tests: False (a stand-in GitHub on 127.0.0.1)
PROXIES = None                  # None: the proxy Windows and the environment set, as a browser; tests: {}
RUN_WITH = []                   # tests: [python, '-I'], to run a stand-in installer
# NotHGM's release key (the public half): his README, "Updates", gives it as PEM and its fingerprint (sha256 of these 32 bytes)
PUBLIC_KEY = bytes.fromhex('6f0bfbc6f95630242a67f5559cdc2254de0cc75f52b385075b21d56e9e8b3f51')
FINGERPRINT = '869f51ec785be3965a30092c9f9efab9a553096f3d6e95ed585ab691ab325e0a'
SUMS, SIG = 'SHA256SUMS.txt', 'SHA256SUMS.txt.sig'
API_LIMIT, SUMS_LIMIT, SIG_LIMIT, SETUP_LIMIT = 1 << 20, 64 << 10, 1024, 400 << 20
TIMEOUT = 30                    # seconds for each read: a dead connection ends; turning the switch off ends a slow one
INSTALL_SECONDS = 600
AGENT = 'GTA6SaveEditor-free-key-setup'
VERSION = re.compile(r'(\d{1,6})\.(\d{1,6})\.(\d{1,6})')
NOWIN = sgbridge.NOWIN


class SetupError(Exception):
    """code: sg_net (GitHub not reached), sg_release (the release is not as described above), sg_too_old, sg_signature (not
    NotHGM's signed release), sg_hash (the file that came is another), sg_disk, sg_install, sg_open, cancelled."""

    def __init__(self, code, detail=''):
        super().__init__(code)
        self.code, self.detail = code, str(detail or '')[:300]


def setup_name(version):
    return 'SaveGarage-%s-windows-x64-setup.exe' % version


def _allowed(url):
    """An address GitHub may send a download on to: its own file servers, over HTTPS, no user name, no other port."""
    u = urllib.parse.urlsplit(url)
    return u.scheme == ('https' if SECURE else 'http') and u.netloc.lower() in HOSTS and '@' not in u.netloc


class _Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _allowed(newurl):
            raise SetupError('sg_release', 'GitHub sent the download on to another address')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _where(url):
    return urllib.parse.urlsplit(url).netloc or '?'


def _get(url, limit, accept, to=None, on_bytes=None, stop=lambda: False):
    """The answer at url: its bytes, or with `to` (size, sha256) of what was written there. At most `limit` bytes."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler(PROXIES), _Redirect())
    try:
        r = opener.open(urllib.request.Request(url, headers={'User-Agent': AGENT, 'Accept': accept}), timeout=TIMEOUT)
    except SetupError:
        raise
    except urllib.error.HTTPError as e:
        raise SetupError('sg_net', 'HTTP %d from %s' % (e.code, _where(url)))
    except (OSError, ValueError, http.client.HTTPException) as e:
        raise SetupError('sg_net', '%s at %s' % (type(e).__name__, _where(url)))
    f = None
    try:
        if r.geturl() != url and not _allowed(r.geturl()):
            raise SetupError('sg_release', 'GitHub sent the download on to another address')
        n = r.headers.get('Content-Length')
        if n is not None and (not n.strip().isdigit() or int(n) > limit):
            raise SetupError('sg_release', 'larger than %d bytes' % limit)
        if (r.headers.get('Content-Encoding') or 'identity').strip().lower() != 'identity':
            raise SetupError('sg_release', 'an encoded answer')
        if to is not None:
            try:
                f = open(to, 'wb')
            except OSError as e:
                raise SetupError('sg_disk', type(e).__name__)
        got, h, parts = 0, hashlib.sha256(), []
        while True:
            if stop():
                raise SetupError('cancelled')
            try:
                chunk = r.read1(1 << 16) if hasattr(r, 'read1') else r.read(1 << 16)
            except (OSError, ValueError, http.client.HTTPException) as e:
                raise SetupError('sg_net', '%s at %s' % (type(e).__name__, _where(url)))
            if not chunk:
                break
            got += len(chunk)
            if got > limit:
                raise SetupError('sg_release', 'larger than %d bytes' % limit)
            h.update(chunk)
            if f is None:
                parts.append(chunk)
            else:
                try:
                    f.write(chunk)
                except OSError as e:
                    raise SetupError('sg_disk', type(e).__name__)
            if on_bytes:
                on_bytes(got)
        if f is None:
            return b''.join(parts)
        try:
            f.close()
        except OSError as e:
            raise SetupError('sg_disk', type(e).__name__)
        return got, h.hexdigest()
    finally:
        if f is not None and not f.closed:
            f.close()
        r.close()


def latest():
    """NotHGM's latest release as {version, setup, sums, sig}: each file {name, url, size, sha256 (GitHub's, or None)}."""
    try:
        rel = json.loads(_get(API, API_LIMIT, 'application/vnd.github+json').decode('utf-8'))
    except (UnicodeDecodeError, ValueError):
        raise SetupError('sg_release', 'GitHub sent no release')
    if not isinstance(rel, dict) or rel.get('draft') is not False or rel.get('prerelease') is not False:
        raise SetupError('sg_release', 'not a published release')
    m = re.fullmatch(r'v' + VERSION.pattern, str(rel.get('tag_name') or ''))
    if not m:
        raise SetupError('sg_release', 'its tag is not v<version>')
    version = '.'.join(str(int(x)) for x in m.groups())
    if version != str(rel['tag_name'])[1:]:
        raise SetupError('sg_release', 'its tag is not v<version>')
    if tuple(int(x) for x in m.groups()) < sgbridge.MIN_VERSION:
        raise SetupError('sg_too_old', '%s, at least %s' % (version, '.'.join(map(str, sgbridge.MIN_VERSION))))
    assets = [a for a in rel.get('assets') or [] if isinstance(a, dict)]

    def one(name, limit):
        found = [a for a in assets if a.get('name') == name]
        if len(found) != 1:
            raise SetupError('sg_release', ('no %s' if not found else 'more than one %s') % name)
        a, url = found[0], DOWNLOAD + 'v%s/%s' % (version, name)
        if a.get('browser_download_url') != url or a.get('state', 'uploaded') != 'uploaded':
            raise SetupError('sg_release', '%s is not at NotHGM\'s download address' % name)
        size = a.get('size')
        if type(size) is not int or not 0 < size <= limit:
            raise SetupError('sg_release', '%s has no proper size' % name)
        d = re.fullmatch(r'sha256:([0-9a-f]{64})', str(a.get('digest') or ''))
        return {'name': name, 'url': url, 'size': size, 'sha256': d[1] if d else None}
    out = {'version': version, 'setup': one(setup_name(version), SETUP_LIMIT), 'sums': one(SUMS, SUMS_LIMIT), 'sig': one(SIG, SIG_LIMIT)}
    if not out['setup']['sha256']:
        raise SetupError('sg_release', 'GitHub gives no sha256 for the installer')
    return out


def signed_list(sums, sig, version):
    """{file name: sha256} of SHA256SUMS.txt, when NotHGM's release key signed it and it is the list of `version`."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    if hashlib.sha256(PUBLIC_KEY).hexdigest() != FINGERPRINT:
        raise SetupError('sg_signature', 'the pinned key is not NotHGM\'s')
    if len(sig) != 64:
        raise SetupError('sg_signature', 'the signature has %d bytes' % len(sig))
    try:
        Ed25519PublicKey.from_public_bytes(PUBLIC_KEY).verify(sig, sums)
    except InvalidSignature:
        raise SetupError('sg_signature', 'SHA256SUMS.txt is not signed with NotHGM\'s release key')
    try:
        lines = sums.decode('ascii').split('\n')
    except UnicodeDecodeError:
        raise SetupError('sg_signature', 'SHA256SUMS.txt is not plain text')
    if lines and lines[-1] == '':
        lines.pop()
    out = {}
    for line in lines:
        m = re.fullmatch(r'([0-9a-f]{64}) [ *](SaveGarage-([0-9.]+)-[A-Za-z0-9][A-Za-z0-9._-]{0,80})', line)
        if not m or m[2] in out:
            raise SetupError('sg_signature', 'a line of SHA256SUMS.txt is not one of its files')
        if m[3] != version:
            raise SetupError('sg_signature', 'the signed list names version %s' % m[3])
        out[m[2]] = m[1]
    return out


def fetch_setup(rel, folder, on_progress=lambda got, total: None, stop=lambda: False):
    """The installer of `rel` (latest()), checked, in `folder`: its path. Raises SetupError; nothing half kept."""
    sums = _get(rel['sums']['url'], SUMS_LIMIT, 'application/octet-stream', stop=stop)
    sig = _get(rel['sig']['url'], SIG_LIMIT, 'application/octet-stream', stop=stop)
    s = rel['setup']
    want = signed_list(sums, sig, rel['version']).get(s['name'])
    if want is None:
        raise SetupError('sg_signature', 'the signed list does not name the installer')
    if want != s['sha256']:
        raise SetupError('sg_signature', 'GitHub and the signed list give the installer different sha256')
    folder = Path(folder)
    part, final = folder / (s['name'] + '.part'), folder / s['name']
    try:
        folder.mkdir(parents=True, exist_ok=True)
        part.unlink(missing_ok=True)
        final.unlink(missing_ok=True)
    except OSError as e:
        raise SetupError('sg_disk', type(e).__name__)
    try:
        on_progress(0, s['size'])
        size, sha = _get(s['url'], s['size'], 'application/octet-stream', to=part, on_bytes=lambda got: on_progress(got, s['size']), stop=stop)
        if size != s['size'] or sha != want:
            raise SetupError('sg_hash', '%d bytes, sha256 %s; NotHGM\'s release: %d bytes, %s' % (size, sha[:16], s['size'], want[:16]))
        os.replace(part, final)
    except OSError as e:
        raise SetupError('sg_disk', type(e).__name__)
    finally:
        try:
            part.unlink(missing_ok=True)
        except OSError:
            pass                                # setup() removes the folder anyway
    return final


def run_installer(path, version):
    """Run the checked installer silently, for this Windows user only, and wait for it. The installed copy must be `version`.
    It is never stopped half way (a half install would be worse), only after INSTALL_SECONDS without an end."""
    if sgbridge.is_open():
        raise SetupError('sg_open')             # its files are in use: it cannot be replaced now
    busy = sgbridge.procs_in(sgbridge.install_dir())     # 2.0.0 (review): also a copy of it another program runs
    if busy:
        raise SetupError('sg_open', 'running from its folder: %s' % ', '.join(sorted(set(busy))))
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(('SAVEGARAGE_', 'GSE_', 'AXO_', 'ASTRA', 'DT_', 'PYTHON', '_MEI', '_PYI'))}
    try:
        p = subprocess.Popen(RUN_WITH + [str(path), '/S'], cwd=str(Path(path).parent), env=env, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NOWIN)
    except OSError as e:
        raise SetupError('sg_install', 'it did not start (%s)' % type(e).__name__)
    end = time.monotonic() + INSTALL_SECONDS
    while p.poll() is None:
        if time.monotonic() > end:
            if os.name == 'nt':                 # only the installer started here, by its ID, with its own children
                subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], capture_output=True, creationflags=NOWIN, timeout=15)
            else:
                p.kill()
            raise SetupError('sg_install', 'no end in %d s' % INSTALL_SECONDS)
        time.sleep(0.5)
    if p.returncode != 0:
        raise SetupError('sg_install', 'it ended with code %s' % p.returncode)
    f = sgbridge.find()
    if not f['installed'] or f['version'] != version or not f['ok']:
        raise SetupError('sg_install', 'afterwards Save Garage is %s, not %s' % (f['version'] if f['installed'] else 'not there', version))


def setup(folder, on_progress=lambda step, got, total: None, stop=lambda: False):
    """Get, check and install NotHGM's latest Save Garage: its version. on_progress(step, got, total) with step 'check',
    'download' (bytes so far, of total) or 'install'. stop() true before the installer runs: 'cancelled'. Once it runs it is
    let finish, and stop() is the caller's to look at afterwards."""
    folder = Path(folder)
    shutil.rmtree(folder, ignore_errors=True)       # what an earlier try left
    try:
        on_progress('check', None, None)
        rel = latest()
        if stop():
            raise SetupError('cancelled')
        path = fetch_setup(rel, folder, lambda got, total: on_progress('download', got, total), stop)
        if stop():
            raise SetupError('cancelled')
        on_progress('install', None, None)
        run_installer(path, rel['version'])
        return rel['version']
    finally:
        shutil.rmtree(folder, ignore_errors=True)
