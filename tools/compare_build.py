"""Checks a PyInstaller onedir build of the GTA VI Save Editor against the source it was built from. Read-only on both.

  python -I tools/compare_build.py --build <folder with GTA6SaveEditor.exe> [--copy <source root>] [--kind owner|user]
                                   [--json out.json]
  python -I tools/compare_build.py --source <source root> [--json out.json]

tools/build_editor.ps1 runs it on every build (step 6) with --copy <its snapshot> --kind <kind>, and before it builds
(step 4) with --source <its snapshot>. Without --copy only the exe, the Astra XO flag, the build kind and the neon data
are checked ("which kind is this folder?": tools/check_kind.ps1).

Engine modules are not files in a build: PyInstaller compiles them into the PYZ archive inside GTA6SaveEditor.exe (main is
the entry script of the CArchive). Each one is compared by compiling the source exactly as PyInstaller does
(compile(bytes, path, 'exec', optimize=0)) and comparing the code objects field by field, recursively, ignoring only
co_filename (PyInstaller rewrites it to a relative name). Every module the app imports (main and up, from the source)
must be in the exe and identical (since 2026-12-11 also the modules of the engine's packages, sgx.* and contrib.*,
followed through 'import sgx.x', 'from sgx import x' and relative imports); a module nothing imports (selftest,
authorize) is not built, which is fine.
Data files (ui, vendor, engine/workers, engine/unlocks.json, LICENSE, README.md, astraxo_only.flag; since 0.4.0 also
engine/neon as update_app.ps1 bundles it, engine/tested.json, engine/gun_kits.json, engine/neon_catalog_pins.json and the
root NOTICE.md) are compared byte for byte, both ways. update_app.ps1 bundles of engine/neon only NEON_FILES and the
*.webp files right in NEON_PIC_DIRS: any other file there (a tool, a test, a stray copy) never goes into a build, is named
as left out, and is a failure when a build holds it. __pycache__ folders are caches, not sources: they are counted, not
compared (but one inside the build's engine/neon is a file that does not belong there).
Neon data (0.4.0 and later: a neon module in the exe, neon data in the build, or a neon module in the copy; a build from
before 0.4.0 gets one INFO line instead), checked on the build's own files, with or without --copy:
  - every data file is there and reads; engine/neon holds nothing but the bundle;
  - no picture lacks its credit entry: a vehicle picture is named by vehicles.json (a model or one of its service builds)
    with the label of its source ('via GTA Wiki' / 'via XenoKing'; a source vehicles.json marks taken), has its row in
    pictures/CREDITS.txt in that source's table naming that same model (a GTA Wiki row with its File: page), and is
    pinned in engine/neon_catalog_pins.json with that label, that row and its sha256; a weapon picture has its
    pictures/weapons/index.json page on the GTABase rule, the same page and name in pictures/weapons/CREDITS.txt (which
    promises the "(c) GTABase.com" label), a weapon of weapons.json and its pin; every picture is a WebP of at most
    512 KiB; every picture the data names is there, and the withheld ones (bison4, bombora) are not;
  - the credit texts keep their promises (engine/neon/NOTICE.md and both CREDITS.txt: the labels and the Rockstar line;
    the root NOTICE.md: every credited source and the GPL source-code line);
  - no value of the four neon data files comes from a source outside SHIP_SOURCES (no SixStarMods text ever ships);
  - engine/tested.json is an object with the shapes the engine reads (switches true or false, tested entries an object or
    a list, limits positive whole numbers or null), and engine/gun_kits.json holds weapons;
  - (a build) the exe carries no Pillow: only neon_catalog.py's offline picture tools import PIL (--exclude-module PIL).
The same rule as engine/neon_catalog.py (which build_editor.ps1 also runs on its snapshot), written again here on purpose:
this script never runs code of the build or of the source.
--source <root>: the neon data check alone, on a source tree as update_app.ps1 will bundle it (files of engine/neon that
it does not bundle are named as left out, not failed).
The build kind is read without running anything from the exe: its build_kind module must be exactly one of the two
files build_editor.ps1 writes ("OWNER_BUILD = True" or "OWNER_BUILD = False", then "ASTRAXO_ONLY = True"). A build
straight from the tree (update_app.ps1, build.bat) has the tree's one-line file: it is named as such and never counts as
either kind.
Loose modules: nothing importable in a folder on the frozen sys.path (the exe's folder, any lib-dynload, and the data
folders engine, engine/workers and vendor) may carry the name of a module of the exe (its PYZ archive, base_library.zip,
the engine modules); in _internal itself, where the exe's archive is looked at first, an engine module's or
base_library.zip's name; and a lib-dynload folder must hold nothing importable at all.
INFO lines: the version in the exe (the constant the app module stores to VERSION, read with dis: nothing is run), the
version of the copy, the neon counts, what engine/tested.json releases, and the GPL source line of NOTICE.md while it is
still the placeholder.

Prints one 'CHECK <name>: ok|FAIL ...' line per check (details indented below it); exit code 0 only when all pass.
Adapted from the hotfix's compare_dist.py (2026-11-30).
"""
import argparse, ast, difflib, dis, hashlib, json, marshal, os, re, sys, types, zipfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from PyInstaller.archive.readers import CArchiveReader  # noqa: E402

EXE = 'GTA6SaveEditor.exe'
# what build_editor.ps1 writes into its snapshot (engine/test_build_kind.py checks the same bytes); the tree keeps TREE
KIND_SOURCE = {'owner': b'OWNER_BUILD = True\nASTRAXO_ONLY = True\n', 'user': b'OWNER_BUILD = False\nASTRAXO_ONLY = True\n',
               'free': b'OWNER_BUILD = False\nFREE_BUILD = True\nASTRAXO_ONLY = True\n'}   # 2026-12-06: the free edition (GitHub)
TREE_SOURCE = b'OWNER_BUILD = False\n'
NEON_MODULES = ('neon_catalog', 'neon_vehicles', 'neon_weapons', 'neon_outfits')     # 0.4.0; update_app.ps1 hidden-imports them
ENGINE_NAMES = ('main', 'app', 'money', 'garlic', 'axo_limits', 'build_kind', 'qr', 'sgpics') + NEON_MODULES     # never loose files in a build
IMPORTABLE = ('.py', '.pyw', '.pyc', '.pyd', '.so')
CODE_FIELDS = ('co_argcount', 'co_posonlyargcount', 'co_kwonlyargcount', 'co_nlocals', 'co_stacksize', 'co_flags',
               'co_firstlineno', 'co_code', 'co_names', 'co_varnames', 'co_freevars', 'co_cellvars', 'co_name',
               'co_qualname', 'co_linetable', 'co_exceptiontable')

# ---- 0.4.0 data (paths with '/', from a build's _internal or from a source root) ----
# What update_app.ps1 bundles of engine/neon: these files (paths in engine/neon), and every *.webp right in the two
# picture folders. Nothing else of engine/neon goes into a build: no tool, no test, no stray copy.
NEON_FILES = ('NOTICE.md', 'vehicles.json', 'weapons.json', 'garments.json', 'garments_extra.json', 'clothes_ids.json', 'outfit_presets.json',
              # 2026-12-08: the Save Garage data files (0.6.5, 0.8.4); no build before 0.8.4 carried them
              'police_variants.json', 'named_outfits.json', 'story_looks.json', 'garment_families.json', 'wardrobe_ps5.json', 'standouts.json',
              'car_parts.json', 'car_editor.json', 'car_looks.json',          # 0.8.9: the Car Studio's parts and the one-off cars' part lists
              'wraps.json',                                # 2026-12-16: Wraps & stickers (engine/wraps.py, Trial)
              'car_kept.json', 'car_geometry.json',        # 2026-12-16: the fit check's kept parts and measured cars (Trial)
              'car_own_more.json', 'car_places.json', 'car_names.json',   # 2026-12-16: all cars: own parts, places, part names
              'stance.json',                               # 2026-12-16: the height and wheel card (Trial)
              'LICENSE-Apache-2.0.txt',                    # the licence of the SaveRift rows in car_looks.json and standouts.json (NOTICE.md)
              'pictures/CREDITS.txt', 'pictures/weapons/CREDITS.txt', 'pictures/weapons/index.json')
NEON_PIC_DIRS = ('pictures/vehicles', 'pictures/weapons')
NEON_JSON = ('vehicles.json', 'weapons.json', 'garments.json', 'outfit_presets.json')
DATA_040 = ('engine/tested.json', 'engine/gun_kits.json', 'engine/neon_catalog_pins.json', 'engine/garment_names.json', 'engine/range_medals.json', 'NOTICE.md')   # beside them
# Credits. The only labels a picture may carry, the page rule of each source, and what each credit text promises.
GTA_WIKI, XENOKING, GTABASE = 'via GTA Wiki', 'via XenoKing', '(c) GTABase.com'
LABEL_OF_SOURCE = {'gtawiki': GTA_WIKI, 'xenoking': XENOKING}       # vehicles.json picture_source -> its label
WIKI_PAGE = re.compile(r"https://gta\.wiki/w/File:[A-Za-z0-9._'-]+\.(?:png|jpe?g|webp)")
GTABASE_PAGE = re.compile(r'https://www\.gtabase\.com/gta-6/weapons/[a-z0-9-]+')
MICS = 'via six.mics.dev'      # 2026-12-05: weapon pictures from six.mics.dev (Mic Scripts)
MICS_PAGE = re.compile(r'https://six\.mics\.dev/(?:weapons|props)(?:/[a-z0-9-]+|\?item=[a-z0-9_]+)')
PIC_NAME = re.compile(r'[a-z0-9_]{1,48}\.webp')
PIC_MAX = 512 * 1024
WITHHELD = ('pictures/vehicles/bison4.webp', 'pictures/vehicles/bombora.webp')   # SixStarMods thumbnails: no permission
PROMISES = (
    ('engine/neon/NOTICE.md', ('visible **"via GTA Wiki"** label', 'visible **"via XenoKing"** label', 'Rockstar Games')),
    ('engine/neon/pictures/CREDITS.txt', ('a "via GTA Wiki" label', 'a "via XenoKing" label', '(c) Rockstar Games')),
    ('engine/neon/pictures/weapons/CREDITS.txt', ('Every picture is shown with a "(c) GTABase.com" label',
                                                  '(c) Rockstar Games')),
    ('NOTICE.md', ('GPL-3.0', 'GarlicTransfer', 'Neon Tide', 'OnlyMoisties', 'DurtyFree', 'SaveRift', 'HTOS-web',
                   '"via GTA Wiki"', '"via XenoKing"', '"(c) GTABase.com"', 'Rockstar Games', 'Source code:',
                   'Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)', 'NOTICE-SaveGarage',
                   'not the official Save Garage')),
)
SOURCE_PLACEHOLDER = '<source: ask the owner>'     # NOTICE.md's GPL source line until the owner says where
# Source tags whose values a build may carry (owner, 2026-12-01: OnlyMoisties' names and DurtyFree's classes and cuts ship
# with credit; SixStarMods' text never). A tag 'a|b' needs both. engine/neon_catalog.py (NAME_SOURCES_OK,
# SHIP_ONLYMOISTIES) picks what the page shows; this is what a build may hold at all.
SHIP_SOURCES = frozenset({'neon', 'id', 'community', 'save', 'saverift', 'htos', 'onlymoisties', 'durtyfree'})
TESTED_FLAGS = ('trials_for_users', 'body_sets')                      # tested.json switches: true or false
TESTED_SETS = ('vehicles', 'placements', 'kits', 'parts', 'finishes', 'presets', 'garments')   # tested entries: object or list
ITEMS_RULES = ('new', 'all', 'warn')


def const_eq(x, y):
    if type(x) is not type(y):
        return False
    if isinstance(x, (float, complex)):
        return repr(x) == repr(y)
    if isinstance(x, tuple):
        return len(x) == len(y) and all(const_eq(a, b) for a, b in zip(x, y))
    if isinstance(x, types.CodeType):
        return not code_diff(x, y)
    return x == y


def code_diff(a, b, where='<module>', out=None, limit=40):
    out = [] if out is None else out
    for f in CODE_FIELDS:
        if getattr(a, f) != getattr(b, f):
            out.append('%s: %s differs' % (where, f))
    ca, cb = a.co_consts, b.co_consts
    if len(ca) != len(cb):
        out.append('%s: co_consts has %d vs %d entries' % (where, len(ca), len(cb)))
    for i, (x, y) in enumerate(zip(ca, cb)):
        if isinstance(x, types.CodeType) and isinstance(y, types.CodeType):
            code_diff(x, y, '%s > %s' % (where, x.co_qualname), out, limit)
        elif not const_eq(x, y):
            out.append('%s: const[%d] %.60r != %.60r' % (where, i, x, y))
        if len(out) >= limit:
            break
    return out


def compile_src(data, path):
    return compile(data, path, 'exec', dont_inherit=True, optimize=0)


def code_version(code):
    """The text a module's top-level code stores to VERSION (VERSION = '0.4.0'), read with dis: nothing is run."""
    prev = None
    for ins in dis.get_instructions(code):
        if ins.opname in ('STORE_NAME', 'STORE_GLOBAL') and ins.argval == 'VERSION':
            ok = prev is not None and prev.opname == 'LOAD_CONST' and isinstance(prev.argval, str)
            return prev.argval if ok else None
        prev = ins
    return None


def sha(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def walk(root, skip_dirs=('__pycache__',)):
    out = {}
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in skip_dirs]
        for f in files:
            full = os.path.join(d, f)
            out[os.path.relpath(full, root)] = full
    return out


def caches(root):
    found = []
    for d, dirs, files in os.walk(root):
        if os.path.basename(d) == '__pycache__':
            found += [os.path.relpath(os.path.join(d, f), root) for f in files]
    return sorted(found)


def text_diff(a_path, b_path, a_label, b_label, max_lines=40):
    try:
        a = open(a_path, encoding='utf-8').read().splitlines()
        b = open(b_path, encoding='utf-8').read().splitlines()
    except UnicodeDecodeError:
        return ['(binary file)']
    lines = list(difflib.unified_diff(a, b, a_label, b_label, lineterm='', n=1))
    return lines[:max_lines] + (['... (%d more diff lines)' % (len(lines) - max_lines)] if len(lines) > max_lines else [])


def package_modules(eng):
    """2026-12-11 review: the modules of the engine's packages (a folder with __init__.py: sgx, contrib), by the name the
    PYZ archive gives them ('sgx' for sgx/__init__.py, 'sgx.models3d') -> their source file."""
    out = {}
    for dp, dirs, files in os.walk(eng):
        dirs[:] = sorted(d for d in dirs if d != '__pycache__' and os.path.isfile(os.path.join(dp, d, '__init__.py')))
        if dp == eng:
            continue
        pkg = os.path.relpath(dp, eng).replace(os.sep, '.')
        for f in sorted(files):
            if f.endswith('.py'):
                out[pkg if f == '__init__.py' else pkg + '.' + f[:-3]] = os.path.join(dp, f)
    return out


def imported_modules(path, name):
    """2026-12-11 review: every dotted module name a source file (module name, 'sgx.models3d' style) may import anywhere,
    with the packages above it: 'import sgx.x', 'from sgx import x' (x may be a module), and relative imports inside a
    package ('from . import x', 'from .x import y'). Names that are no module of the engine are dropped by the caller."""
    pkg = name if os.path.basename(path) == '__init__.py' else name.rpartition('.')[0]
    names = set()
    for node in ast.walk(ast.parse(open(path, 'rb').read(), path)):
        if isinstance(node, ast.Import):
            mods = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ''
            if node.level:
                up = pkg.split('.') if pkg else []
                if not up or node.level - 1 >= len(up):
                    continue                    # a relative import outside any package of the engine
                base = '.'.join(up[:len(up) - (node.level - 1)] + ([node.module] if node.module else []))
            mods = [base] + [base + '.' + a.name for a in node.names if a.name != '*']
        else:
            continue
        for m in mods:
            parts = m.split('.')
            names.update('.'.join(parts[:i]) for i in range(1, len(parts) + 1))
    return names


def app_modules(eng, mods):
    """The engine modules the app runs: main and everything it imports from the engine folder, recursively.
    2026-12-11 review: also the modules of the engine's packages (sgx.models3d, contrib.x ...): stage3d and neon_outfits
    load them inside try/except, so a build without them only fails quietly at run time."""
    files = {m: os.path.join(eng, m + '.py') for m in mods}
    files.update(package_modules(eng))
    need, todo = set(), ['main']
    while todo:
        m = todo.pop()
        if m in need or m not in files:
            continue
        need.add(m)
        todo += sorted(imported_modules(files[m], m) & set(files))
    return need


# ================= 0.4.0: the neon data =================
def at(root, rel):
    """A '/'-path below root as a path of this system."""
    return os.path.join(root, *rel.split('/'))


def neon_split(root):
    """(bundle, other): the files of <root>/engine/neon as '/'-paths in it. bundle = what update_app.ps1 bundles (NEON_FILES
    and every *.webp right in NEON_PIC_DIRS; on Windows without regard to case, as PyInstaller's glob matches there),
    other = everything else (caches included)."""
    base = os.path.join(root, 'engine', 'neon')
    files, dirs = {f.lower() for f in NEON_FILES}, {d.lower() for d in NEON_PIC_DIRS}
    bundle, other = [], []
    if os.path.isdir(base):
        for rel in sorted(walk(base, skip_dirs=())):
            r = rel.replace(os.sep, '/')
            d, _, f = r.rpartition('/')
            (bundle if r.lower() in files or (d.lower() in dirs and f.lower().endswith('.webp')) else other).append(r)
    return bundle, other


def tags_outside(doc, allowed, name):
    """{tag: [where]} of the values (not null or empty) whose source tag ('<field>_src', 'a|b' = each part) is not in
    allowed."""
    out = {}

    def go(o, where):
        if isinstance(o, dict):
            for k, v in o.items():
                if k.endswith('_src') and isinstance(v, str) and o.get(k[:-4]) not in (None, '', [], {}):
                    for tag in v.split('|'):
                        if tag not in allowed:
                            out.setdefault(tag, []).append('%s.%s' % (where, k[:-4]))
                go(v, '%s.%s' % (where, k))
        elif isinstance(o, list):
            for i, x in enumerate(o):
                go(x, '%s[%d]' % (where, i))
    go(doc, name)
    return out


def tested_problems(t):
    """engine/tested.json against the shapes the engine reads. Unknown keys are allowed (new switches come with new
    features); a key the engine knows must have its type, or the engine would read it as 'nothing released'."""
    if not isinstance(t, dict):
        return ['engine/tested.json is not a JSON object']
    out = []
    num = lambda v: v is None or (type(v) is int and v > 0)
    rel = t.get('release')
    if 'release' in t and not (isinstance(rel, dict) and all(isinstance(v, bool) for v in rel.values())):
        out.append('engine/tested.json: release must give each kind true or false')
    for k in TESTED_FLAGS:
        if k in t and not isinstance(t[k], bool):
            out.append('engine/tested.json: %s must be true or false' % k)
    for k in TESTED_SETS:
        if k in t and not isinstance(t[k], (dict, list)):
            out.append('engine/tested.json: %s must be an object or a list' % k)
    if 'phone' in t:
        ph = t['phone']
        if not isinstance(ph, dict):
            out.append('engine/tested.json: phone must be an object')
        else:
            out += ['engine/tested.json: phone.%s must be a whole number above 0, or null' % k
                    for k in ('max_cars', 'max_rows', 'maxCars', 'maxRows') if k in ph and not num(ph[k])]
            if 'rule' in ph and ph['rule'] not in ('rows', 'cars'):
                out.append('engine/tested.json: phone.rule must be "rows" or "cars"')
    if 'phone_rule' in t and t['phone_rule'] not in ('rows', 'cars'):
        out.append('engine/tested.json: phone_rule must be "rows" or "cars"')
    if 'items' in t:
        it = t['items']
        if not isinstance(it, dict):
            out.append('engine/tested.json: items must be an object')
        else:
            if 'rule' in it and it['rule'] not in ITEMS_RULES:
                out.append('engine/tested.json: items.rule must be one of %s' % ', '.join(ITEMS_RULES))
            if 'max' in it and not num(it['max']):
                out.append('engine/tested.json: items.max must be a whole number above 0, or null')
    for k in ('preset_kinds', 'presetKinds'):
        if k in t and not (isinstance(t[k], list) and all(isinstance(x, str) for x in t[k])):
            out.append('engine/tested.json: %s must be a list of words' % k)
    if 'preset_slots' in t:
        ps = t['preset_slots']
        if not (isinstance(ps, dict) and all(isinstance(v, list) and all(isinstance(x, str) for x in v) for v in ps.values())):
            out.append('engine/tested.json: preset_slots must give each character a list of slot ids')
    return out


def tested_note(t):
    if not isinstance(t, dict):
        return 'engine/tested.json: unreadable'
    rel = t.get('release') if isinstance(t.get('release'), dict) else {}
    on = sorted(k for k, v in rel.items() if v is True)
    n = sum(len(t[k]) for k in TESTED_SETS if isinstance(t.get(k), (dict, list)))
    return 'engine/tested.json: released %s; trials for users %s; %d tested entries' % (
        ', '.join(on) if on else 'nothing new', 'on' if t.get('trials_for_users') is True else 'off', n)


def picture_problems(root, bundle, docs, texts, counts):
    """Every picture of the bundle against its credit entry, and every picture the data names against the bundle."""
    out = []
    neon = os.path.join(root, 'engine', 'neon')
    V, W = docs.get('engine/neon/vehicles.json'), docs.get('engine/neon/weapons.json')
    index, pins = docs.get('engine/neon/pictures/weapons/index.json'), docs.get('engine/neon_catalog_pins.json')
    vcred, wcred = texts.get('engine/neon/pictures/CREDITS.txt'), texts.get('engine/neon/pictures/weapons/CREDITS.txt')
    pics = [r for r in bundle if r.lower().endswith('.webp')]
    if None in (V, W, index, pins, vcred, wcred):
        return ['%d pictures, but their credit data is missing or unreadable, so none of them is credited' % len(pics)]
    taken = {k for k, v in V['_meta']['picture_sources'].items() if isinstance(v, dict) and v.get('taken') is True}
    named = {}                          # 'pictures/vehicles/x.webp' -> [(model or service build, label, source)]
    for m in V['models']:
        for q in [m] + list(m.get('service') or []):
            pic = q.get('picture')
            if not pic:
                if q.get('picture_credit'):
                    out.append('vehicles.json %s: label %r without a picture' % (m['id'], q['picture_credit']))
                continue
            ident = m['id'] if q is m else '%s_%s' % (m['id'], q['kind'])
            named.setdefault(str(pic), []).append((ident, q.get('picture_credit'), q.get('picture_source')))
    vrows, wrows = {}, {}
    for line in vcred.splitlines():     # GTA Wiki: picture, model, vehicle, file, page; XenoKing: picture, model, vehicle, source
        c = line.split('\t')
        if c[0].endswith('.webp') and len(c) in (4, 5):
            vrows[c[0]] = {'source': 'gtawiki' if len(c) == 5 else 'xenoking', 'model': c[1],
                           'page': c[4] if len(c) == 5 else None, 'row': line}
    for line in wcred.splitlines():     # picture, weapon, page
        c = line.split('\t')
        if len(c) == 3 and c[0].endswith('.webp'):
            wrows[c[0]] = {'name': c[1], 'page': c[2], 'row': line}
    promise = ('"%s" label' % GTABASE) in wcred
    promise_wiki = ('"%s" label' % GTA_WIKI) in wcred     # 2026-12-05: GTA Wiki weapon pictures
    promise_mics = ('"%s" label' % MICS) in wcred         # 2026-12-05: six.mics.dev weapon pictures
    wids = {str(x['id'])[len('weaponspec_'):] for x in W['weapons'] if str(x.get('id', '')).startswith('weaponspec_')}
    pinned = pins['pictures']
    labels = {}
    for r in pics:
        d, _, f = r.rpartition('/')
        why, label, row = None, None, None
        if not PIC_NAME.fullmatch(f):
            why = 'not a [a-z0-9_].webp name'
        elif d == 'pictures/vehicles':
            entries = named.get(r)
            if not entries:
                why = 'no vehicle of vehicles.json shows it, so it has no credit entry'
            for ident, lab, src in entries or ():
                vr = vrows.get(f)
                if lab not in (GTA_WIKI, XENOKING):
                    why = '%s shows it without a credit label (%r)' % (ident, lab)
                elif LABEL_OF_SOURCE.get(src) != lab:
                    why = 'label %r does not match its source %r' % (lab, src)
                elif src not in taken:
                    why = 'its source %r is withheld (vehicles.json _meta.picture_sources)' % src
                elif not vr:
                    why = 'no row in pictures/CREDITS.txt'
                elif vr['source'] != src:
                    why = 'its pictures/CREDITS.txt row is in the %s table, not %s' % (vr['source'], src)
                elif vr['model'] != ident:
                    why = 'its pictures/CREDITS.txt row names %r, not %r' % (vr['model'], ident)
                elif src == 'gtawiki' and not WIKI_PAGE.fullmatch(vr['page'] or ''):
                    why = 'its pictures/CREDITS.txt row has no GTA Wiki file page (the link back)'
                elif label not in (None, lab):
                    why = 'two vehicles show it with different labels'
                if why:
                    break
                label, row = lab, vr['row']
        elif d == 'pictures/weapons':
            wid, entry, wr = f[:-len('.webp')], index.get(f[:-len('.webp')]), wrows.get(f)
            pg = str(entry.get('page')) if isinstance(entry, dict) else ''
            wlab = GTA_WIKI if WIKI_PAGE.fullmatch(pg) else MICS if MICS_PAGE.fullmatch(pg) else GTABASE
            wiki = wlab != GTABASE                  # the label follows the credited page (as engine/neon_catalog.py)
            if not {GTA_WIKI: promise_wiki, MICS: promise_mics}.get(wlab, promise):
                why = 'pictures/weapons/CREDITS.txt does not promise the "%s" label' % wlab
            elif not isinstance(entry, dict):
                why = 'no entry in pictures/weapons/index.json'
            elif not (wiki or GTABASE_PAGE.fullmatch(str(entry.get('page')))):
                why = 'its index.json page is off the GTABase rule'
            elif not wr:
                why = 'no row in pictures/weapons/CREDITS.txt'
            elif wr['page'] != entry['page'] or wr['name'] != entry.get('name'):
                why = 'index.json and pictures/weapons/CREDITS.txt give it another page or name'
            elif wid not in wids:
                why = 'weapons.json has no weapon %s' % wid
            else:
                label, row = wlab, wr['row']
        else:
            why = 'not in a picture folder'
        if why is None:
            with open(at(neon, r), 'rb') as fh:
                data = fh.read(PIC_MAX + 1)
            pin = pinned.get(r[len('pictures/'):])
            if not 0 < len(data) <= PIC_MAX:
                why = 'empty or above 512 KiB'
            elif not (data[:4] == b'RIFF' and data[8:12] == b'WEBP'):
                why = 'not a WebP file'
            elif not isinstance(pin, dict):
                why = 'not pinned in engine/neon_catalog_pins.json (not reviewed)'
            elif pin.get('label') != label:
                why = 'pinned with the label %r, not %r' % (pin.get('label'), label)
            elif pin.get('row') != row:
                why = 'its credit row changed since it was pinned'
            elif pin.get('sha256') != hashlib.sha256(data).hexdigest():
                why = 'its bytes differ from the pinned picture'
        if why:
            out.append('engine/neon/%s: %s' % (r, why))
        else:
            labels[label] = labels.get(label, 0) + 1
            if r.startswith('pictures/weapons/') and label == GTA_WIKI:
                labels['weapon_wiki'] = labels.get('weapon_wiki', 0) + 1
            if r.startswith('pictures/weapons/') and label == MICS:
                labels['weapon_mics'] = labels.get('weapon_mics', 0) + 1
    there = {r.lower() for r in pics}
    for pic, entries in sorted(named.items()):
        if any(lab for _, lab, _ in entries) and pic.lower() not in there:
            out.append('engine/neon/%s: vehicles.json shows it (%s), but it is not there' % (pic, entries[0][0]))
    for wid in sorted(index):
        if ('pictures/weapons/%s.webp' % wid).lower() not in there:
            out.append('engine/neon/pictures/weapons/%s.webp: index.json lists it, but it is not there' % wid)
    out += ['engine/neon/%s: withheld (no permission), but it is there' % w for w in WITHHELD if w in there]
    counts['pictures'] = {k: labels.get(k, 0) for k in (GTA_WIKI, XENOKING, GTABASE)}
    counts['pictures'][GTA_WIKI] -= labels.get('weapon_wiki', 0)        # vehicles only; the weapons' own count below
    counts['pictures']['weapon_wiki'] = labels.get('weapon_wiki', 0)
    counts['pictures']['weapon_mics'] = labels.get('weapon_mics', 0)
    return out


def neon_check(root, source=False):
    """The 0.4.0 data under root: a build's _internal, or (source=True) a source tree as update_app.ps1 will bundle it.
    Returns (problems, notes, counts): a problem fails the check, a note is an INFO line."""
    problems, notes, counts = [], [], {}
    bundle, other = neon_split(root)
    if other and source:
        notes.append('left out of the build (update_app.ps1 bundles only the data and pictures): %s' %
                     ', '.join('engine/neon/' + r for r in other[:10]) + (' and %d more' % (len(other) - 10) if len(other) > 10 else ''))
    elif other:
        problems += ['engine/neon/%s: not part of the bundle (a build carries only the data and pictures)' % r for r in other]
    have = {r.lower() for r in bundle}
    problems += ['engine/neon/%s is missing' % f for f in NEON_FILES if f.lower() not in have]
    problems += ['%s is missing' % rel for rel in DATA_040 if not os.path.isfile(at(root, rel))]
    docs, texts = {}, {}
    for rel in ['engine/neon/' + f for f in NEON_JSON] + ['engine/neon/pictures/weapons/index.json',
                                                         'engine/neon_catalog_pins.json', 'engine/tested.json',
                                                         'engine/gun_kits.json']:
        if os.path.isfile(at(root, rel)):
            try:
                with open(at(root, rel), 'rb') as f:
                    raw = f.read()
                if raw[:3] == b'\xef\xbb\xbf':      # an editor's 'UTF-8 with BOM': the engine would read the file as missing
                    raise ValueError('it starts with a byte order mark; save it as UTF-8 without one')
                docs[rel] = json.loads(raw.decode('utf-8'))
            except (OSError, ValueError) as e:
                problems.append('%s does not read as JSON: %s' % (rel, e))
    for rel, words in PROMISES:
        if os.path.isfile(at(root, rel)):
            try:
                with open(at(root, rel), encoding='utf-8') as f:
                    texts[rel] = f.read()
            except (OSError, ValueError) as e:
                problems.append('%s does not read: %s' % (rel, e))
                continue
            missing = [w for w in words if w not in texts[rel]]
            if missing:
                problems.append('%s does not say: %s' % (rel, ' | '.join(missing)))
    if SOURCE_PLACEHOLDER in texts.get('NOTICE.md', ''):
        notes.append('gpl source: NOTICE.md still says "Source code: %s" (the owner names where users get the source)'
                     % SOURCE_PLACEHOLDER)
    try:
        problems += picture_problems(root, bundle, docs, texts, counts)
    except (KeyError, TypeError, ValueError, AttributeError, IndexError, OSError) as e:
        problems.append('the picture data is malformed, so no picture is credited: %s: %s' % (type(e).__name__, e))
    for f in NEON_JSON:
        for tag, where in sorted(tags_outside(docs.get('engine/neon/' + f), SHIP_SOURCES, f).items()):
            problems.append('engine/neon/%s: %d values from source %r, which may not ship (e.g. %s); run '
                            'tools/neon_extract.py with its ship filter' % (f, len(where), tag, ', '.join(where[:2])))
    if 'engine/tested.json' in docs:
        problems += tested_problems(docs['engine/tested.json'])
        notes.append(tested_note(docs['engine/tested.json']))
    gk = docs.get('engine/gun_kits.json')
    if 'engine/gun_kits.json' in docs and not (isinstance(gk, dict) and isinstance(gk.get('weapons'), dict) and gk['weapons']):
        problems.append('engine/gun_kits.json holds no weapons (tools/build_gun_kits.py writes {"weapons": {...}})')
    try:
        V, P = docs.get('engine/neon/vehicles.json'), docs.get('engine/neon/outfit_presets.json')
        W = docs.get('engine/neon/weapons.json')
        if V is not None:
            counts.update(models=len(V['models']), builds=sum(1 for m in V['models'] if m.get('build')),
                          offered=sum(1 for m in V['models'] if m.get('build') and not m.get('mod_rows')),
                          special_versions=sum(len(m.get('special_versions') or []) for m in V['models']))
        if W is not None:
            counts['weapons'] = len(W['weapons'])
        if P is not None:
            counts['presets'] = len(P['presets'])
    except (KeyError, TypeError, AttributeError) as e:
        problems.append('the neon data is malformed: %s: %s' % (type(e).__name__, e))
    return problems, notes, counts


def neon_summary(counts):
    pc = counts.get('pictures', {})
    return ('%s models, %s builds (%s offered), %d vehicle pictures (%d %s, %d %s), %d weapon pictures (%s, %d %s, %d %s), '
            '%s weapons, %s presets, %s special versions' % (
                counts.get('models', '?'), counts.get('builds', '?'), counts.get('offered', '?'),
                pc.get(GTA_WIKI, 0) + pc.get(XENOKING, 0), pc.get(GTA_WIKI, 0), GTA_WIKI, pc.get(XENOKING, 0), XENOKING,
                pc.get(GTABASE, 0) + pc.get('weapon_wiki', 0) + pc.get('weapon_mics', 0), GTABASE, pc.get('weapon_wiki', 0), GTA_WIKI,
                pc.get('weapon_mics', 0), MICS, counts.get('weapons', '?'), counts.get('presets', '?'),
                counts.get('special_versions', '?')))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--build', default=None, help='the app folder (GTA6SaveEditor.exe and _internal)')
    ap.add_argument('--copy', default=None, help='the source root it was built from (engine, ui, vendor, ...)')
    ap.add_argument('--kind', choices=('owner', 'user', 'free'), default=None, help='the build kind the exe must be')
    ap.add_argument('--source', default=None, help='a source root: only its neon data, as update_app.ps1 will bundle it')
    ap.add_argument('--json', default=None)
    a = ap.parse_args()
    if bool(a.build) == bool(a.source) or (a.source and (a.copy or a.kind)):
        ap.error('give --build <folder> [--copy <root>] [--kind owner|user], or --source <root>')

    checks = []
    report = {'build': a.build, 'copy': a.copy, 'kind_asked': a.kind, 'checks': checks, 'modules': {}, 'files': {}}

    def check(name, ok, summary, details=()):
        checks.append({'check': name, 'ok': bool(ok), 'summary': summary, 'details': list(details)[:60]})
        print('CHECK %-14s: %s%s' % (name, 'ok' if ok else 'FAIL', (' (%s)' % summary) if summary else ''))
        for line in list(details)[:60]:
            print('      ' + line)

    def finish():
        report['ok'] = all(c['ok'] for c in checks)
        if a.json:
            with open(a.json, 'w', encoding='utf-8') as f:
                json.dump(report, f, indent=1)
        return 0 if report['ok'] else 1

    def neon(root, source, extra=()):
        try:
            problems, notes, counts = neon_check(root, source)
        except Exception as e:      # never a crash here: check_kind.ps1 reads the lines above, and this must say FAIL
            problems, notes, counts = ['the check itself failed: %s: %s' % (type(e).__name__, e)], [], {}
        problems = list(extra) + problems
        report['neon'] = {'problems': problems, 'notes': notes, 'counts': counts}
        check('neon data', not problems, neon_summary(counts) if not problems else
              '%d problem(s): a build carries only credited pictures and shippable data' % len(problems), problems)
        for n in notes:
            print('INFO %-14s: %s' % ('neon data', n))

    if a.source:                        # build_editor.ps1 step 4: the snapshot's data, before anything is built
        report['source'] = a.source
        neon(a.source, True)
        return finish()

    # ---- the exe and its archives ----
    exe = os.path.join(a.build, EXE)
    internal = os.path.join(a.build, '_internal')
    try:
        car = CArchiveReader(exe)
        pyz_names = [n for n, e in car.toc.items() if e[-1] == 'z']
        scripts = [n for n, e in car.toc.items() if e[-1] == 's']
        if len(pyz_names) != 1 or 'main' not in scripts:
            raise ValueError('expected one PYZ and the entry script main, found PYZ %s, scripts %s' % (pyz_names, scripts))
        pyz = car.open_embedded_archive(pyz_names[0])
    except Exception as e:      # missing exe, not a PyInstaller exe, other layout
        check('exe', False, '%s: %s' % (exe, e))
        return finish()
    report['exe_sha256'] = sha(exe)
    check('exe', True, '%s, PYZ %d entries, entry script main' % (EXE, len(pyz.toc)))

    def build_code(mod):
        if mod == 'main':
            return marshal.loads(car.extract('main'))
        return pyz.extract(mod) if mod in pyz.toc else None

    # ---- engine modules: the code in the exe is the code of the source ----
    eng = os.path.join(a.copy, 'engine') if a.copy else None
    copy_mods = sorted(f[:-3] for f in os.listdir(eng) if f.endswith('.py')) if eng else []
    if a.copy:
        need = app_modules(eng, copy_mods)
        pkg_files = package_modules(eng)        # 2026-12-11 review: sgx.*, contrib.* are compared the same way
        bad, lines = [], []
        for mod in copy_mods + sorted(pkg_files):
            src = pkg_files.get(mod) or os.path.join(eng, mod + '.py')
            built = build_code(mod)
            if built is None:
                res = {'status': 'NOT IN BUILD' if mod in need else 'not built (nothing in the app imports it)'}
            else:
                d = code_diff(compile_src(open(src, 'rb').read(), src), built)
                res = {'status': 'identical' if not d else 'DIFFERS', 'details': d[:12]}
            res['sha256'] = sha(src)
            report['modules'][mod] = res
            if res['status'] in ('NOT IN BUILD', 'DIFFERS'):
                bad.append(mod)
            lines.append('%-10s %s' % (mod, res['status']))
            lines += ['    ' + x for x in res.get('details', [])]
        check('engine modules', not bad, '%d imported by the app, all in the exe and identical' % len(need) if not bad
              else 'not in the build or different: %s' % ', '.join(bad), lines)

    # ---- data files: byte for byte, both ways ----
    if a.copy:
        pairs = {}
        for sub in ('ui', 'vendor', os.path.join('engine', 'workers'), os.path.join('engine', 'rims'), os.path.join('engine', 'standouts')):     # rims: Car Studio, 2026-12-02; standouts: 0.8.4
            for rel, full in walk(os.path.join(a.copy, sub)).items():
                pairs.setdefault(os.path.join(sub, rel), [None, None])[0] = full
            for rel, full in walk(os.path.join(internal, sub)).items():
                pairs.setdefault(os.path.join(sub, rel), [None, None])[1] = full
        # 0.4.0: engine/neon as update_app.ps1 bundles it (the copy's other files there are left out on purpose); every
        # file of the build's engine/neon counts, caches too
        copy_bundle, copy_other = neon_split(a.copy)
        build_bundle, build_other = neon_split(internal)
        for side, root, rels in ((0, a.copy, copy_bundle), (1, internal, build_bundle + build_other)):
            for r in rels:
                pairs.setdefault(os.path.join('engine', 'neon', *r.split('/')), [None, None])[side] = at(root, 'engine/neon/' + r)
        for rel in (os.path.join('engine', 'unlocks.json'), 'LICENSE', 'NOTICE-SaveGarage', 'README.md', 'astraxo_only.flag'):
            c, b = os.path.join(a.copy, rel), os.path.join(internal, rel)
            if rel == 'NOTICE-SaveGarage' and not os.path.isfile(c) and not os.path.isfile(b):
                continue                # 0.7.3: a tree from before 0.7.3 has it on neither side
            pairs[rel] = [c if os.path.isfile(c) else None, b if os.path.isfile(b) else None]
        for r in DATA_040:              # a tree from before 0.4.0 has none of them, on either side
            c, b = at(a.copy, r), at(internal, r)
            if os.path.isfile(c) or os.path.isfile(b):
                pairs[os.path.join(*r.split('/'))] = [c if os.path.isfile(c) else None, b if os.path.isfile(b) else None]
        for rel, full in walk(os.path.join(internal, 'engine')).items():     # anything else in the build's engine folder
            pairs.setdefault(os.path.join('engine', rel), [None, full])
        counts, lines = {}, []
        for rel in sorted(pairs):
            c, b = pairs[rel]
            status = ('identical' if sha(c) == sha(b) else 'DIFFERS') if c and b else 'ONLY IN COPY' if c else 'ONLY IN BUILD'
            report['files'][rel] = status
            counts[status] = counts.get(status, 0) + 1
            if status != 'identical':
                lines.append('%-14s %s' % (status, rel))
                if status == 'DIFFERS':
                    lines += ['    ' + x for x in text_diff(b, c, 'build/' + rel, 'copy/' + rel)]
        report['file_counts'] = counts
        report['caches'] = {'build': caches(internal), 'copy': caches(a.copy)}
        report['neon_left_out'] = copy_other
        if copy_other:
            lines.append('left out on purpose (update_app.ps1 bundles only the data and pictures of engine/neon): %s'
                         % ', '.join('engine/neon/' + r for r in copy_other[:10]) + (' ...' if len(copy_other) > 10 else ''))
        lines.append('__pycache__ files (not compared): build %d, copy %d' % (len(report['caches']['build']), len(report['caches']['copy'])))
        check('data files', set(counts) == {'identical'}, ', '.join('%s %d' % kv for kv in sorted(counts.items())), lines)

    # ---- the Astra XO flag: the editor runs inside a signed-in Astra XO only ----
    flag = os.path.join(internal, 'astraxo_only.flag')
    check('astraxo flag', os.path.isfile(flag), '_internal\\astraxo_only.flag ' + ('present' if os.path.isfile(flag) else 'MISSING'))

    # ---- nothing loose that could stand in for one of the exe's own modules (main.py before 0.3.1 put the data folders
    # first on the path, and python3.13\lib-dynload comes before _internal). In _internal itself the exe's archive is
    # looked at first (PyInstaller also puts some packages' own .py files there, e.g. cryptography), so there only the
    # engine's names and base_library.zip's own count ----
    pyz_names = {n.split('.')[0] for n in pyz.toc}
    base_names = set()
    try:
        with zipfile.ZipFile(os.path.join(internal, 'base_library.zip')) as z:
            base_names = {re.split(r'[/.]', n)[0] for n in z.namelist()}
    except (OSError, zipfile.BadZipFile):
        pass
    engine_names = set(ENGINE_NAMES) | set(copy_mods)
    dynload = []                        # _internal\python3.13\lib-dynload is on the path, before _internal (none is made here)
    for top in [internal] + [os.path.join(internal, p) for p in os.listdir(internal) if p.lower().startswith('python')]:
        if os.path.isdir(os.path.join(top, 'lib-dynload')):
            dynload.append(os.path.relpath(os.path.join(top, 'lib-dynload'), internal))
    loose, looked = [], []
    for sub in ['..', '', 'engine', os.path.join('engine', 'workers'), 'vendor'] + dynload:
        d = os.path.normpath(os.path.join(internal, sub))
        if not os.path.isdir(d):
            continue
        looked.append(os.path.relpath(d, a.build))
        names = engine_names | (base_names - pyz_names) if sub == '' else engine_names | base_names | pyz_names
        for f in os.listdir(d):
            full, mod = os.path.join(d, f), f.split('.')[0]
            if os.path.isdir(full):
                is_pkg = any(os.path.isfile(os.path.join(full, '__init__' + s)) for s in IMPORTABLE)
                bad = is_pkg and (mod in names or sub in dynload)
            else:
                bad = os.path.splitext(f)[1].lower() in IMPORTABLE and (mod in names or sub in dynload)
            if bad:
                loose.append(os.path.relpath(full, a.build))
    check('loose modules', not loose, ('none in %s' % ', '.join(looked)) if not loose else
          'could stand in for a module of the exe: %s' % ', '.join(loose))

    # ---- the build kind, read from the exe without running it ----
    built = build_code('build_kind')
    found = None
    if built is not None:
        for kind, src in list(KIND_SOURCE.items()) + [('tree', TREE_SOURCE)]:
            if not code_diff(compile_src(src, 'build_kind.py'), built):
                found = kind
    report['kind_in_exe'] = found
    say = {'owner': 'OWNER_BUILD = True, ASTRAXO_ONLY = True: the owner build, no save limits',
           'user': 'OWNER_BUILD = False, ASTRAXO_ONLY = True: the user build, save limits on',
           'free': 'FREE_BUILD = True, ASTRAXO_ONLY = True: the free edition, no Astra XO account'}
    if built is None:
        check('build kind', False, 'no build_kind module in the exe (built from a tree before 0.3.1?)')
    elif found is None:
        check('build kind', False, 'build_kind in the exe is not one of the kind files tools\\build_editor.ps1 writes')
    elif found == 'tree':               # update_app.ps1 or build.bat straight from the tree: neither kind
        check('build kind', a.kind is None, 'OWNER_BUILD = False (the tree\'s file): built straight from the tree, not by '
              'tools\\build_editor.ps1; Astra XO only just through the flag file' + ('' if a.kind is None else
                                                                                      ', so not the %s build asked for' % a.kind))
    else:
        ok = a.kind is None or found == a.kind
        check('build kind', ok, say[found] + ('' if a.kind is None else ', as asked' if ok else ', but %s was asked' % a.kind))
    if a.copy and a.kind:
        p = os.path.join(eng, 'build_kind.py')
        ok = os.path.isfile(p) and open(p, 'rb').read() == KIND_SOURCE[a.kind]
        check('kind file', ok, 'engine\\build_kind.py of the source is exactly "%s"' % KIND_SOURCE[a.kind].decode().strip().replace('\n', '", "')
              if ok else 'engine\\build_kind.py of the source is not the %s kind file' % a.kind)

    # ---- 0.4.0: the neon data the build carries (after the kind, so a failure here never hides which kind it is) ----
    neon_mods = sorted(m for m in NEON_MODULES if m in pyz.toc)
    neon_files = [r for r in ('engine/neon',) + DATA_040[:-1] if os.path.exists(at(internal, r))]
    neon_copy = sorted(m for m in NEON_MODULES if m in copy_mods)
    report['neon_gate'] = {'exe': neon_mods, 'build': neon_files, 'copy': neon_copy}
    pil = sorted(n for n in pyz.toc if n.split('.')[0] == 'PIL')
    if neon_mods or neon_files or neon_copy:
        neon(internal, False, ['the exe carries Pillow (PIL, %d modules): only neon_catalog.py\'s offline picture tools use it, '
                               'and update_app.ps1 leaves it out (--exclude-module PIL)' % len(pil)] if pil else ())
    else:
        print('INFO %-14s: before 0.4.0 (no neon module in the exe, no neon data in the build): nothing to check' % 'neon data')

    # ---- the version it carries: read from the exe's app module (the copy's VERSION too, when given) ----
    try:
        app_code = build_code('app')
        report['version_in_exe'] = code_version(app_code) if app_code is not None else None
        said = report['version_in_exe'] or 'not found (no app module, or no VERSION = \'...\' line in it)'
    except Exception as e:              # information only
        report['version_in_exe'], said = None, 'cannot be read (%s)' % type(e).__name__
    print('INFO %-14s: %s' % ('version in exe', said))
    if a.copy:
        m = re.search(r"^VERSION = '([^']*)'", open(os.path.join(eng, 'app.py'), encoding='utf-8').read(), re.M)
        report['version'] = m.group(1) if m else None
        print('INFO version       : %s' % report['version'])
    return finish()


if __name__ == '__main__':
    sys.exit(main())
