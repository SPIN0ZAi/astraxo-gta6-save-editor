"""Copy Save Garage's save-editing modules into engine/sgx as one package (0.7.6).

Save Garage (Copyright (C) 2026 NotHGM, GPL-3.0 with the additional terms in NOTICE-SaveGarage,
https://github.com/NotHGM/save-garage) is the engine Sidesave / GTA 6 Unlocks (by JTA2K, github.com/Gabaniasty/sidesave)
builds on. Its feature modules import each other by plain name ("import money"), and our engine has its own modules
with some of the same names (money, garlic, main, app). So they live in a package, engine/sgx, and each import of a
Save Garage module is rewritten to a relative one ("from . import money"). Nothing else in the files changes: no line
of their code is edited, only how the modules find each other. A header line says so in every copied file.

Usage: python -I tools/vendor_savegarage.py <save-garage checkout> [<commit label>]
Writes engine/sgx (replacing it), plus engine/sgx/SOURCE.txt with the commit, and checks every module imports.
Left out: the server, sign-in, updater, workers, firewall, Xbox and cloud parts (we only use the save editors).

2026-12-11, one or two NEW modules of a newer Save Garage beside the copy that is there (the share codes of 1.57.0):
  python -I tools/vendor_savegarage.py --add sharecode2,sharecode2_data <checkout> "<commit> Version 1.57.0"
Writes only those files, the same way, and one line more in SOURCE.txt. Refused: a module engine/sgx already has (its copy
is of one version), and one that imports a Save Garage module engine/sgx does not have. No git is run in the checkout.

2026-12-11, the whole of Save Garage 1.57.0 (its installed app folder, read only: only its engine/*.py files are read):
  python -I -B tools/vendor_savegarage.py "<Save Garage>\\app" "0962b68de5fd36df0a4a9c74e8023f5398702651 Version 1.57.0"
With a commit label no git is run in the checkout at all. Its five new network and phone parts are left out too (only its
app and garlic use them). The lines of SOURCE.txt about our own ports outside engine/sgx ("engine/...") are kept.
Afterwards every copied module must import (in a fresh Python, nothing written next to the copy); one that does not stops
the run with a list.

2026-12-14, a few modules of a NEWER Save Garage in a package of their own, beside engine/sgx (which stays as it is):
  python -I -B tools/vendor_savegarage.py --beside sgx161 charlooks,barber,... <checkout> "<commit> Version 1.61.0"
Writes engine/sgx161 (replacing it) with only those modules. An import of one of them is made relative; an import of
another Save Garage module is taken from engine/sgx ("from sgx import items"), so everything else of the editor keeps the
copy it is tested with. Refused: a module that uses a name the engine/sgx copy of another module does not have. A data file
that one of them reads ('bodysliders.json') becomes a module with the same name, bodysliders.py, DATA = what the file holds:
a build takes every module along, and a file only when it is listed. Without that file in the checkout the copy stops.

2026-12-16 (1.2.7), some modules of engine/sgx replaced by a newer Save Garage's, the rest left as they are (the
Completion modules of 1.63.1):
  python -I -B tools/vendor_savegarage.py --update activities2,collectibles2,... <checkout> "<commit> Version 1.63.1"
Rewrites only those files in engine/sgx, the same way as the whole copy (indented imports too), each with the newer
commit in its header, and one line more in SOURCE.txt. Refused before anything is written: a module engine/sgx does not
have (that is --add), one that imports a Save Garage module engine/sgx does not have, and one that uses a name of
another module (module.name, from module import name) that the engine/sgx copy of that module does not have. The other
modules of the same --update count with their new copy. Afterwards every module of engine/sgx must still import.
"""
import os
import re
import shutil
import subprocess
import sys

# A commit label starts with the commit: its full 40 hex digits, or (2026-12-16, Save Garage 1.63.1, known here only by its
# release notes' short id bdf5ee11) a short id of 7 or more. The label is copied into SOURCE.txt as it was given.
LABEL = re.compile(r'[0-9a-f]{7,40}(?![0-9a-z])')
BESIDE = None                             # --beside: the package of its own (see above)
if len(sys.argv) > 3 and sys.argv[1] == '--beside':
    BESIDE = sys.argv[2]
    del sys.argv[1:3]
    sys.argv.insert(1, '--add')
    if not re.fullmatch(r'sgx\d{3}', BESIDE):
        raise SystemExit('--beside needs a package name like sgx161')
UPDATE = False                            # --update: these modules of engine/sgx replaced (see above)
if len(sys.argv) > 2 and sys.argv[1] == '--update':
    UPDATE = True
    sys.argv[1] = '--add'
ADD = []                                  # --add: only these modules (see above)
if len(sys.argv) > 2 and sys.argv[1] == '--add':
    ADD = [n for n in sys.argv[2].split(',') if n]
    del sys.argv[1:3]
SKIP = {'app', 'main', 'garlic', 'updater', 'bootstrap', 'localworker', 'relayworker', 'winfirewall', 'cloudcheck',
        'xboxsave', 'platforms', 'encsave', 'ed25519', 'installtoken', 'poolrouting', 'drafts',
        # 1.57.0, used by its app and garlic only: the GarlicSaves waiting line (saveline), curl inside Python for phones
        # (curlshim), the process-free mode for phones (inproc), a phone's network adapters (netifs), the 3D models' grant
        # of its official releases (assetgrant)
        'saveline', 'curlshim', 'inproc', 'netifs', 'assetgrant',
        # 1.61.0: short mission summaries written from GTABase.com's pages (missions.py reads them only if they are there):
        # the owner's rule, GTABase's work only with its permission and credit
        'missionbios_gtabase'}
src_root = os.path.abspath(sys.argv[1])
eng = os.path.join(src_root, 'engine')
here = os.path.dirname(os.path.abspath(__file__))
out = os.path.join(here, '..', 'engine', 'sgx')
mods = {f[:-3] for f in os.listdir(eng) if f.endswith('.py')} - SKIP

if len(sys.argv) > 2:
    commit = sys.argv[2]                  # a label given: no git is run in the checkout
elif ADD:
    commit = ''
else:
    try:
        commit = subprocess.run(['git', '-C', src_root, 'log', '-1', '--format=%H %s'], capture_output=True, text=True).stdout.strip()
    except OSError:
        commit = ''


def beside():
    """engine/<BESIDE>: the modules of ADD alone, the rest of Save Garage's from engine/sgx."""
    import ast
    import importlib
    import json
    import pprint
    sgx, pkg = os.path.join(here, '..', 'engine', 'sgx'), os.path.join(here, '..', 'engine', BESIDE)
    have = {f[:-3] for f in os.listdir(sgx) if f.endswith('.py')} - {'__init__'}
    if not LABEL.match(commit) or set(ADD) - mods:
        raise SystemExit('--beside needs a commit label and modules of the checkout: %s' % ', '.join(ADD))
    head = ('# Save Garage module (Copyright (C) 2026 NotHGM, GPL-3.0 with the additional terms in NOTICE-SaveGarage,\n'
            '# https://github.com/NotHGM/save-garage), %s. Copied unchanged into Astra XO\'s engine/%s by\n'
            '# tools/vendor_savegarage.py --beside: only its imports of other Save Garage modules were changed.\n') % (commit.split()[0][:12], BESIDE)
    sys.path.insert(0, os.path.join(here, '..', 'engine'))

    def imports(m):
        parts = [p.strip() for p in m.group('names').split(',')]
        lines = []
        for pre, names in (('import ', [p for p in parts if p.split()[0] not in mods]),
                           ('from . import ', [p for p in parts if p.split()[0] in ADD]),
                           ('from sgx import ', [p for p in parts if p.split()[0] in mods and p.split()[0] not in ADD])):
            if names:
                lines.append('%s%s%s' % (m.group('ind'), pre, ', '.join(names)))
        lines[-1] += m.group('tail')
        return '\n'.join(lines)

    done = {}
    for name in ADD:
        with open(os.path.join(eng, name + '.py'), encoding='utf-8') as f:
            src = f.read()
        tree = ast.parse(src)
        names = {a.asname or a.name: a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names if a.name in mods and a.name not in ADD}
        lost = sorted(set(names.values()) - have)
        for n in ast.walk(tree):
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and names.get(n.value.id) in have \
                    and not hasattr(importlib.import_module('sgx.' + names[n.value.id]), n.attr):
                lost.append('%s.%s' % (names[n.value.id], n.attr))
        if lost or frm.search(src) and {m.group('mod') for m in frm.finditer(src)} & mods or dyn.search(src):
            raise SystemExit('%s needs what engine/sgx does not have: %s' % (name, ', '.join(dict.fromkeys(lost)) or 'another kind of import'))
        done[name] = head + one.sub(imports, src)
        for data in re.findall(r"'(\w+)\.json'", src):
            try:
                with open(os.path.join(eng, data + '.json'), encoding='utf-8') as f:
                    done[data] = '%s# The values of its %s.json.\nDATA = %s\n' % (head, data, pprint.pformat(json.load(f), width=150, compact=True, sort_dicts=False))
            except OSError:
                raise SystemExit('%s reads %s.json, which the checkout does not have' % (name, data))
    if os.path.isdir(pkg):
        shutil.rmtree(pkg)
    os.makedirs(pkg)
    for name, text in done.items():
        with open(os.path.join(pkg, name + '.py'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
    with open(os.path.join(pkg, '__init__.py'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('"""Some of Save Garage\'s modules (by NotHGM, GPL-3.0; see SOURCE.txt and NOTICE-SaveGarage) of a newer version\n'
                'than engine/sgx, which they use for the rest."""\n')
    with open(os.path.join(pkg, 'SOURCE.txt'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('Save Garage by NotHGM, https://github.com/NotHGM/save-garage, GPL-3.0 with the additional terms in\n'
                'NOTICE-SaveGarage. Commit: %s\nCopied by tools/vendor_savegarage.py --beside: %s.\n'
                'Their imports of each other were made relative, those of other Save Garage modules point to engine/sgx; nothing\n'
                'else changed. A data file of his (.json) is a module here, with the same values.\n' % (commit, ', '.join(n + '.py' for n in sorted(done))))
    code = 'import sys\nsys.path.insert(0, sys.argv[1])\nimport importlib\nfor m in sys.argv[3:]:\n    importlib.import_module(sys.argv[2] + "." + m)\n'
    bad = subprocess.run([sys.executable, '-I', '-B', '-c', code, os.path.join(here, '..', 'engine'), BESIDE] + sorted(done), capture_output=True, text=True)
    if bad.returncode:
        raise SystemExit('these copied modules do not import:\n%s' % bad.stderr[-2000:])
    print('copied %d modules into %s (each one imports)' % (len(done), os.path.normpath(pkg)))


HEADER = ('# Save Garage module (Copyright (C) 2026 NotHGM, GPL-3.0 with the additional terms in NOTICE-SaveGarage,\n'
          '# https://github.com/NotHGM/save-garage), %s. Copied unchanged into Astra XO\'s engine/sgx by\n'
          '# tools/vendor_savegarage.py: only its imports of other Save Garage modules were made relative.\n') % commit[:12]

one = re.compile(r'^(?P<ind>[ \t]*)import (?P<names>[A-Za-z_0-9]+(?:\s+as\s+\w+)?(?:\s*,\s*[A-Za-z_0-9]+(?:\s+as\s+\w+)?)*)(?P<tail>[ \t]*(?:#.*)?)$', re.M)
frm = re.compile(r'^(?P<ind>[ \t]*)from (?P<mod>[A-Za-z_0-9]+) import ', re.M)
dyn = re.compile(r"__import__\('(?P<mod>[A-Za-z_0-9]+)'\)")       # sharecode2_data (1.57.0): the same call, made relative


def fix_import(m):
    parts = [p.strip() for p in m.group('names').split(',')]
    ours = [p for p in parts if p.split()[0] in mods]
    rest = [p for p in parts if p.split()[0] not in mods]
    if not ours:
        return m.group(0)
    lines = []
    if rest:
        lines.append('%simport %s' % (m.group('ind'), ', '.join(rest)))
    lines.append('%sfrom . import %s%s' % (m.group('ind'), ', '.join(ours), m.group('tail')))
    return '\n'.join(lines)


if BESIDE:
    sys.dont_write_bytecode = True
    beside()
    sys.exit()
def names_missing(srcs):
    """[module.name] that the new copies (srcs: {module: source as Save Garage wrote it}) use of another Save Garage
    module whose engine/sgx copy, the one that stays, does not have it. A module of srcs counts with its new copy."""
    import ast
    import importlib
    sys.path.insert(0, os.path.join(here, '..', 'engine'))
    lost = []

    def has(mod, attr):
        if mod in srcs:
            tree = ast.parse(srcs[mod])
            return any(isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)) and n.name == attr
                       or isinstance(n, ast.Assign) and any(isinstance(x, ast.Name) and x.id == attr
                                                            for t in n.targets for x in ast.walk(t))
                       or isinstance(n, (ast.AnnAssign, ast.AugAssign)) and isinstance(n.target, ast.Name) and n.target.id == attr
                       or isinstance(n, (ast.Import, ast.ImportFrom)) and any((a.asname or a.name.split('.')[0]) == attr for a in n.names)
                       for n in tree.body) or any(isinstance(n, ast.Global) and attr in n.names for n in ast.walk(tree))
        return hasattr(importlib.import_module('sgx.' + mod), attr)

    def used(tree, alias):
        return {(alias[n.value.id], n.attr) for n in ast.walk(tree)
                if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in alias}

    for name, src in srcs.items():
        tree = ast.parse(src)
        try:                                  # a name the engine/sgx copy of this module uses already: no new need
            with open(os.path.join(here, '..', 'engine', 'sgx', name + '.py'), encoding='utf-8') as f:
                was = ast.parse(f.read())
            before = used(was, {a.asname or a.name: a.name for n in ast.walk(was) if isinstance(n, (ast.Import, ast.ImportFrom))
                                for a in n.names if a.name in mods})
        except OSError:
            before = set()
        alias = {}
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                alias.update({a.asname or a.name: a.name for a in n.names if a.name in mods})
            elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module in mods:
                lost += ['%s.%s' % (n.module, a.name) for a in n.names if not has(n.module, a.name)]
        for n in ast.walk(tree):
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in alias \
                    and alias[n.value.id] != name and (alias[n.value.id], n.attr) not in before \
                    and not has(alias[n.value.id], n.attr):
                lost.append('%s.%s' % (alias[n.value.id], n.attr))
    return sorted(set(lost))


kept = []                                 # SOURCE.txt's lines on our own ports outside engine/sgx: they stay
if ADD:
    have = {f[:-3] for f in os.listdir(out) if f.endswith('.py')}
    if UPDATE:
        if not commit or not LABEL.match(commit) or set(ADD) - mods or set(ADD) - have:
            raise SystemExit('--update needs a commit label and modules engine/sgx has: %s' % ', '.join(ADD))
    elif not commit or not LABEL.match(commit) or set(ADD) - mods or set(ADD) & have:
        raise SystemExit('--add needs a commit label and modules engine/sgx does not have yet: %s' % ', '.join(ADD))
else:
    if os.path.isfile(os.path.join(out, 'SOURCE.txt')):
        with open(os.path.join(out, 'SOURCE.txt'), encoding='utf-8') as f:
            kept = [l for l in f.read().splitlines(True) if l.startswith('engine/')]
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
missing, texts, srcs = set(), {}, {}
for name in sorted(ADD or mods):
    with open(os.path.join(eng, name + '.py'), encoding='utf-8') as f:
        s = srcs[name] = f.read()
    s = one.sub(fix_import, s)
    s = frm.sub(lambda m: '%sfrom .%s import ' % (m.group('ind'), m.group('mod')) if m.group('mod') in mods else m.group(0), s)
    s = dyn.sub(lambda m: "__import__('%s', globals(), locals(), ('*',), 1)" % m.group('mod') if m.group('mod') in mods else m.group(0), s)
    if ADD:
        need = {n.split()[0] for m in re.finditer(r'^[ \t]*from \. import ([^#\n]+)', s, re.M) for n in m.group(1).split(',')} \
            | set(re.findall(r'^[ \t]*from \.(\w+) import ', s, re.M)) | set(re.findall(r"__import__\('(\w+)', globals", s))
        if need - have - set(ADD):
            raise SystemExit('%s needs %s, which engine/sgx does not have' % (name, ', '.join(sorted(need - have - set(ADD)))))
    for skipped in SKIP:
        if re.search(r'^\s*(?:import|from)\s+%s\b' % skipped, s, re.M):
            missing.add((name, skipped))
    texts[name] = HEADER + s
if ADD:                                   # nothing is written before every name the new copies use is there
    gone = names_missing(srcs)
    if gone:
        raise SystemExit('%s refused, the engine/sgx copies lack: %s' % ('--update' if UPDATE else '--add', ', '.join(gone)))
for name, text in texts.items():
    with open(os.path.join(out, name + '.py'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
if ADD and not UPDATE:
    with open(os.path.join(out, 'SOURCE.txt'), 'a', encoding='utf-8', newline='\n') as f:
        f.write('Added by tools/vendor_savegarage.py --add from a newer version, commit %s: %s; imports made relative,\n'
                'nothing else changed.\n' % (commit, ', '.join(n + '.py' for n in sorted(ADD))))
    print('added %s to %s' % (', '.join(sorted(ADD)), os.path.normpath(out)))
    sys.exit()
if UPDATE:
    with open(os.path.join(out, 'SOURCE.txt'), 'a', encoding='utf-8', newline='\n') as f:
        f.write('Replaced by tools/vendor_savegarage.py --update with a newer version, commit %s: %s; imports made\n'
                'relative, nothing else changed (each file\'s header names its commit).\n' % (commit, ', '.join(n + '.py' for n in sorted(ADD))))
    mods = {f[:-3] for f in os.listdir(out) if f.endswith('.py')} - {'__init__'}
else:
    with open(os.path.join(out, '__init__.py'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('"""Save Garage\'s save editors (by NotHGM, GPL-3.0; see SOURCE.txt and NOTICE-SaveGarage), as a package."""\n')
    with open(os.path.join(out, 'SOURCE.txt'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('Save Garage by NotHGM, https://github.com/NotHGM/save-garage, GPL-3.0 with the additional terms in\n'
                'NOTICE-SaveGarage. Commit: %s\nFound through Sidesave / GTA 6 Unlocks by JTA2K (github.com/Gabaniasty/sidesave).\n'
                'Copied by tools/vendor_savegarage.py: %d modules, imports made relative, nothing else changed.\n' % (commit, len(mods))
                + ''.join(kept))
for name, skipped in sorted(missing):
    print('NOTE %s imports left-out module %s' % (name, skipped))
# every copied module imports: a fresh Python (-I -B, so no cache is written beside the copy) on engine/sgx as a package
probe = ('import importlib, sys\nsys.path.insert(0, sys.argv[1])\nfor m in sys.argv[2:]:\n    try:\n'
         '        importlib.import_module("sgx." + m)\n    except Exception as e:\n        print("%s: %r" % (m, e))\n')
bad = subprocess.run([sys.executable, '-I', '-B', '-c', probe, os.path.dirname(os.path.abspath(out))] + sorted(mods),
                     capture_output=True, text=True)
if bad.returncode or bad.stdout.strip():
    raise SystemExit('these copied modules do not import:\n%s%s' % (bad.stdout, bad.stderr[-2000:]))
print('vendored %d modules into %s (each one imports)' % (len(mods), os.path.normpath(out)))
