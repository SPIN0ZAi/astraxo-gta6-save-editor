"""Neon Tide catalog for the 0.4.0 page: compact page data (cars with their Garage copies photos, guns, clothes,
outfits), the safe picture lookup behind GET /neon/pictures/<file>, and the credit pages that stay engine-side.

Reads engine/neon (vehicles.json, weapons.json, garments.json, outfit_presets.json, pictures/) and, beside it:
engine/neon_catalog_pins.json (the reviewed pictures: sha256, label and credit row of each), engine/unlocks.json (the
Garage copies list), and engine/tested.json and engine/gun_kits.json when present. The engine writes nothing. Two
build steps write: `--pin` (engine/neon_catalog_pins.json) and the offline experiment `--small <folder>` (never inside
engine/neon). Pillow is imported only by the offline steps (make_small, provenance), never by the engine.

    catalog(kind=None)      page data: a NEW dict on every call (a deep copy; the cache stays private). kind: None
                            (all), 'vehicles' (with the Garage copies rows), 'weapons', 'garments', 'presets'
    catalog_bytes(kind)     the same as compact UTF-8 JSON (what the page receives)
    summary()               {'ok', 'version', counts} for /api/state
    version()               8 hex digits: sha256 over every input file, the switches and the bytes of every credited
                            picture; the ?v= of the picture URLs
    picture(name)           Picture(name, data, ctype, size, etag) or None; name like 'vehicles/akane.webp'
    picture_for_path(path)  the same for a URL path '/neon/pictures/vehicles/akane.webp?v=...'
    headers(pic)            the answer headers for a picture (type, length, long cache, ETag, nosniff)
    credit_page(name)       the picture's source page (an https URL), or None. Engine-side only: never in catalog()
    allowed()               {name: label}: what the route serves = exactly the pictures some page row labels
    credited()              {name: label}: every picture whose label, credit row, pin and bytes all check out
    gun_trials(gun, nth)    one gun's trial flags for character nth (kit, parts, finishes): for job_patch
    problems()              every broken credit promise or data error (empty list = all good): the build check
    measure()               bytes and pixel size of every picture file
    pin_doc() / write_pins()  the pins of the pictures as they are now (`python neon_catalog.py --pin`)
    provenance(nt, extra)   re-encodes Neon Tide's sources as the extractors do and compares bytes and credit pages
    make_small(out) / check_small(out)  offline experiment only: smaller copies OUTSIDE engine/neon, with a manifest

Our own code, written new. Ideas taken from Neon Tide 0.5.18 (GPL-3.0-or-later, neon-save-editor/src), for NOTICE.md:
- ui.rs CATALOG_GROUPS and fn catalog: vehicle groups made of classes, search over name, id and class, sort by name
  without its leading non-letters, and the trial badge rule (build not sure: AIRCRAFT when air, SHARED when donor,
  else TRIAL). Our search keys and police rule are our own (see POLICE_TRIAL).
- ui.rs fn weapon_catalog: a weapon whose stock kit was not seen in a save the game wrote is a trial. Here that is only
  the fallback: a gun's kit and trials come from the writer's own rule (engine/neon_weapons.py kit_for and part_options:
  kits the game wrote, engine/gun_kits.json, first), so the page shows exactly what the editor writes.
- ui.rs fn weapon_picture and struct WeaponPicture: a picture carries its source as a label drawn on it. Neon Tide
  leaves it off thumbnails; our credit terms ask for it on every picture, so the label goes with every picture here.
- wardrobe_ui.rs group_of, group_rank and fn grouped: garment groups come from the slot table, in its order.
- wardrobe_ui.rs fn outfit_summary: an unnamed outfit is described by its first three named garments in group order;
  more than 12 garments is a "full set" (our body-set rule).
- wardrobe_ui.rs fn outfit_presets: outfit search over name and detail.
- assets.rs fn find: a picture is looked up by name in one fixed folder, never by a path the caller builds.
"""
import hashlib, json, os, re, sys, unicodedata
from collections import namedtuple

FORMAT = 2                                  # bump when the catalog's shape changes (the page checks it). 2: guns per
                                            # character with the writer's kits, Garage copies rows, no small copies
ROUTE = '/neon/pictures/'                   # GET route of the pictures; the catalog gives the page ROUTE without '/'
KINDS = ('vehicles', 'weapons', 'garments', 'presets')
WHO = ('Lucia', 'Jason')                    # outfit_presets.json character_index 0 / 1; garments.json 'character'

# ---- credits ---------------------------------------------------------------------------------------------------------
# The only labels a picture may carry. vehicles.json picture_credit / NOTICE.md / pictures/CREDITS.txt promise the first
# two; pictures/weapons/CREDITS.txt promises the third ('Every picture is shown with a "(c) GTABase.com" label').
GTA_WIKI, XENOKING, GTABASE = 'via GTA Wiki', 'via XenoKing', '(c) GTABase.com'
MICS = 'via six.mics.dev'     # 2026-12-05: weapon pictures (3D renders) from GTA VI Explorer by Mic Scripts, with their permission
LABELS = (GTA_WIKI, XENOKING, GTABASE, MICS)
LABEL_OF_SOURCE = {'gtawiki': GTA_WIKI, 'xenoking': XENOKING}        # vehicles.json picture_source -> its label
PAGE_RULES = {                                                       # a credit page must fullmatch its source's rule
    GTA_WIKI: re.compile(r"https://gta\.wiki/w/File:[A-Za-z0-9._'-]+\.(?:png|jpe?g|webp)"),
    GTABASE: re.compile(r'https://www\.gtabase\.com/gta-6/weapons/[a-z0-9-]+'),
    MICS: re.compile(r'https://six\.mics\.dev/(?:weapons|props)(?:/[a-z0-9-]+|\?item=[a-z0-9_]+)'),
    XENOKING: re.compile(r'https://www\.xenoverse2saveeditor\.fun/'),
}
# XenoKing's pictures have no page of their own (CREDITS.txt holds only raw asset addresses). Owner question: open the
# site's front page ('https://www.xenoverse2saveeditor.fun/'), or nothing (None, the default).
XENOKING_PAGE = None

# ---- trials and offers (owner decisions; each one is a single switch) ------------------------------------------------
# Owner, 2026-12-01: "a trial badge on aircraft, police and shared cars until they are tested in game". Neon Tide
# (ui.rs fn catalog) badges only builds that are not sure, so its montagne_police (police-built, sure) has none; True
# badges it too (81 trials), False gives Neon Tide's and the draft plan's 80.
POLICE_TRIAL = True
# The 6 body sets (48-56 garments: another player's body, tattoos and hair) stay out unless the owner says yes.
OFFER_BODY_SETS = False
BODY_SET_MIN = 13                           # Neon Tide outfit_summary: more than 12 garments is a "Full set"
# NOTICE.md: "Ship a name only when its source allows it." The owner decided on 2026-12-01 to ship OnlyMoisties' names
# with credit (plan, licensing_credits 4). False falls back to names of free sources (label, id words), and leaves out
# every garment, because each garment's code (its id) is tagged 'community|onlymoisties' (the stricter counts).
SHIP_ONLYMOISTIES = True
# Sources whose words ship. DurtyFree's licence (vehicle classes, garment cuts) is still an owner question: its words
# here are plain facts of the game data (Super, Sports, slim fit ...).
# allcars (2026-12-16): 'game' = the game's own text and vehicle data (tools/vehicle_names.py: Save Garage's game-text
# tables, gta6-hash-database by NotHGM, MIT): facts of the game, as 'save'
NAME_SOURCES_OK = {'neon', 'id', 'community', 'save', 'durtyfree', 'game'}
# Guns: the kit sources and which of them carry a Trial badge are the writer's (neon_weapons KIT_SOURCES, TRIAL_SOURCES,
# kit_for, part_options, finishes_of): one rule for what the editor builds and what the page calls a trial.

# ---- pictures --------------------------------------------------------------------------------------------------------
PIC_TYPES = {'webp': 'image/webp'}          # extension -> Content-Type; add 'png': 'image/png' etc. with a MAGIC entry
MAGIC = {'webp': lambda b: len(b) >= 16 and b[:4] == b'RIFF' and b[8:12] == b'WEBP'}
PIC_NAME = re.compile(r'(vehicles|weapons)/([a-z0-9_]{1,48})\.(%s)' % '|'.join(sorted(PIC_TYPES)))
PIC_MAX = 512 * 1024                        # the largest picture today is 17,748 bytes
# Any picture file. engine/neon ships whole, so problems() reports every such file in it that is not credited.
PIC_FILE = re.compile(r'.+\.(?:webp|png|jpe?g|gif|bmp|avif|heic|tiff?|ico|svg)', re.I)
CACHE_CONTROL = 'private, max-age=31536000, immutable'   # the page asks with ?v=<version>: new bytes, new URL
PINS_FILE = 'neon_catalog_pins.json'        # beside engine/neon (engine/neon itself is generated; never edited by hand)
SHA256 = re.compile(r'[0-9a-f]{64}')
SMALL_WIDTH, SMALL_QUALITY = 360, 80        # the offline make_small experiment only; nothing serves its copies

# Display order of the vehicle classes (vehicles.json 'class', DurtyFree's data). Classes not listed go last, by name.
CLASS_ORDER = ('Super', 'Sports', 'Sports classic', 'Muscle', 'Coupe', 'Sedan', 'Compact', 'SUV', 'Off-road', 'Pickup',
               'Van', 'Motorcycle', 'Bicycle', 'Plane', 'Helicopter', 'Emergency', 'Police', 'Military', 'Industrial',
               'Utility', 'Commercial', 'Service', 'Boat', 'Rail')
# weapons.json kind -> the page's kind id (page research gunKind); unknown kinds get their own slug
WEAPON_KIND_IDS = {'Pistol': 'pistol', 'Revolver': 'revolver', 'SMG': 'smg', 'Assault rifle': 'assault',
                   'Tactical rifle': 'tactical', 'Sporting rifle': 'sporting', 'Shotgun': 'shotgun',
                   'Sniper rifle': 'sniper', 'Machine gun': 'mg', 'Thrown': 'thrown', 'Launcher': 'launcher',
                   'Melee': 'melee', 'Tool': 'tool', 'Sports': 'sports', 'Unarmed': 'other', 'Weapon': 'other'}

Picture = namedtuple('Picture', 'name data ctype size etag')
DATA_ERRORS = (KeyError, TypeError, ValueError, IndexError, AttributeError)   # a malformed field: fail closed


def _read_file(path, limit=-1):
    with open(path, 'rb') as f:
        return f.read(limit)


def _engine_dir():
    base = getattr(sys, '_MEIPASS', None)   # frozen build: data lives under _MEIPASS/engine (money.unlocks() pattern)
    return os.path.join(base, 'engine') if base else os.path.dirname(os.path.abspath(__file__))


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def _inside(path, folder):
    """True when `path` is `folder` or below it (real paths, so a link out of it is not inside)."""
    p, f = os.path.normcase(os.path.realpath(path)), os.path.normcase(os.path.realpath(folder))
    return p == f or p.startswith(f.rstrip(os.sep) + os.sep)


# ---- text helpers ----------------------------------------------------------------------------------------------------
def fold(text):
    """NFD, combining marks dropped, lower case: 'Übermacht' -> 'ubermacht'."""
    s = unicodedata.normalize('NFD', text or '')
    return ''.join(c for c in s if not unicodedata.combining(c)).lower()


def norm(text):
    """Search text: fold(), then every run of characters other than a-z and 0-9 becomes one space.
    The page must normalise what the user types the same way:
        s.normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim()"""
    return ' '.join(re.findall(r'[a-z0-9]+', fold(text)))


def search_key(*parts):
    """The words of every part, normalised, each word once, in first-seen order."""
    out, seen = [], set()
    for p in parts:
        for w in norm(p).split():
            if w not in seen:
                seen.add(w)
                out.append(w)
    return ' '.join(out)


def _sort_name(name):
    """Neon Tide ui.rs fn catalog: by name, leading non-letters ('95, '07 ...) ignored, case ignored."""
    s = fold(name)
    i = 0
    while i < len(s) and not s[i].isalpha():
        i += 1
    return s[i:]


def _slug(text):
    return re.sub(r'[^a-z0-9]', '', fold(text))


def _hex(n):
    return '%08x' % (int(n) & 0xffffffff)


def _may_ship(src):
    """A name may ship when every tag of its source allows it. 'a|b' = Neon Tide does not say which: the stricter."""
    if not src:
        return True
    for tag in str(src).split('|'):
        if tag == 'onlymoisties':
            if not SHIP_ONLYMOISTIES:
                return False
        elif tag not in NAME_SOURCES_OK:
            return False
    return True


def _id_words(ident, drop=('weaponspec', 'weaponkit', 'default')):
    words = [w for w in ident.split('_') if w and w not in drop]
    return ' '.join(w[:1].upper() + w[1:] for w in words) or ident


def _short(wid):
    return wid[len('weaponspec_'):] if wid.startswith('weaponspec_') else wid


class _Legend:
    """A table of repeated values; rows hold the index. Index 0 is always null ('none')."""

    def __init__(self):
        self.rows, self._at = [None], {}

    def add(self, key, row=None):
        if key is None:
            return 0
        if key not in self._at:
            self._at[key] = len(self.rows)
            self.rows.append(key if row is None else row)
        return self._at[key]


class Neon:
    """One engine/neon folder. The module functions below use the default one; tests make their own. The files beside
    the folder (tested.json, gun_kits.json, unlocks.json, neon_catalog_pins.json) can be given another path each."""

    def __init__(self, root=None, tested=None, gun_kits=None, unlocks=None, pins=None):
        self.root = os.path.abspath(root or os.path.join(_engine_dir(), 'neon'))
        self.pictures = os.path.join(self.root, 'pictures')
        side = os.path.dirname(self.root)
        self.tested_path = tested if tested is not None else os.path.join(side, 'tested.json')
        self.gun_kits_path = gun_kits if gun_kits is not None else os.path.join(side, 'gun_kits.json')
        self.unlocks_path = unlocks if unlocks is not None else os.path.join(side, 'unlocks.json')
        self.pins_path = pins if pins is not None else os.path.join(side, PINS_FILE)
        self._data = None
        self._cache = {}

    # ---- loading (fails closed) --------------------------------------------------------------------------------------
    def data(self):
        if self._data is None:
            self._data = self._load()
        return self._data

    def ok(self):
        return self.data()['ok']

    def _broken(self, where, e):
        """A field the code needs is missing or malformed: everything fails closed from here on."""
        d = self.data()
        d['ok'] = False
        d['errors'].append('%s: %s: %s' % (where, type(e).__name__, e))
        self._cache.clear()

    def _load(self):
        d = {'ok': False, 'raw': {}, 'errors': []}
        try:
            for f in ('vehicles.json', 'weapons.json', 'garments.json', 'outfit_presets.json'):
                raw = _read_file(os.path.join(self.root, f))
                d['raw'][f] = raw
                d[f.split('.')[0]] = json.loads(raw.decode('utf-8'))
            for f, k in (('vehicles', 'models'), ('weapons', 'weapons'), ('garments', 'garments'),
                         ('outfit_presets', 'presets')):
                if not isinstance(d[f][k], list):
                    raise ValueError('%s.json: %s is not a list' % (f, k))
        except (OSError, ValueError, KeyError, TypeError) as e:
            d['errors'].append('data: %s: %s' % (type(e).__name__, e))
            return d
        d['vcredits'], d['wcredits'], d['windex'], d['pins'] = {}, {}, {}, {}
        d['wpromise'] = d['wpromise_wiki'] = d['wpromise_mics'] = False
        try:                                # pictures/CREDITS.txt: one row per vehicle picture, in its source's table
            raw = _read_file(os.path.join(self.pictures, 'CREDITS.txt'))
            d['raw']['pictures/CREDITS.txt'] = raw
            for line in raw.decode('utf-8').splitlines():
                cols = line.split('\t')
                if not cols[0].endswith('.webp'):
                    continue                # prose, headers and the 'Not used' table (its first column is a model)
                if len(cols) == 5:          # picture, model, vehicle, file on GTA Wiki, page
                    d['vcredits'][cols[0]] = {'source': 'gtawiki', 'model': cols[1], 'page': cols[4], 'row': line}
                elif len(cols) == 4:        # picture, model, vehicle, source (XenoKing: a raw asset address)
                    d['vcredits'][cols[0]] = {'source': 'xenoking', 'model': cols[1], 'page': None, 'row': line}
        except (OSError, ValueError) as e:
            d['errors'].append('pictures/CREDITS.txt: %s' % e)
        try:                                # pictures/weapons/: CREDITS.txt (the terms) and index.json (the pages)
            raw = _read_file(os.path.join(self.pictures, 'weapons', 'CREDITS.txt'))
            d['raw']['pictures/weapons/CREDITS.txt'] = raw
            text = raw.decode('utf-8')
            d['wpromise'] = ('"%s" label' % GTABASE) in text
            d['wpromise_wiki'] = ('"%s" label' % GTA_WIKI) in text   # 2026-12-05: GTA Wiki weapon pictures (owner's permission)
            d['wpromise_mics'] = ('"%s" label' % MICS) in text       # 2026-12-05: six.mics.dev weapon pictures (Mic Scripts)
            for line in text.splitlines():
                cols = line.split('\t')
                if len(cols) == 3 and cols[0].endswith('.webp'):
                    d['wcredits'][cols[0]] = {'name': cols[1], 'page': cols[2], 'row': line}
            raw = _read_file(os.path.join(self.pictures, 'weapons', 'index.json'))
            d['raw']['pictures/weapons/index.json'] = raw
            d['windex'] = {k: v for k, v in json.loads(raw.decode('utf-8')).items() if isinstance(v, dict)}
        except (OSError, ValueError, AttributeError) as e:
            d['errors'].append('pictures/weapons: %s' % e)
        try:                                # the reviewed pictures (write_pins); none = no picture is served
            raw = _read_file(self.pins_path)
            d['raw'][PINS_FILE] = raw
            doc = json.loads(raw.decode('utf-8'))
            for k, v in doc['pictures'].items():
                if isinstance(v, dict) and SHA256.fullmatch(str(v.get('sha256'))) and v.get('label') in LABELS \
                        and isinstance(v.get('row'), str):
                    d['pins'][k] = v
                else:
                    d['errors'].append('%s: the pin of %s is malformed' % (PINS_FILE, k))
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            d['errors'].append('%s missing or broken, so no picture is served: %s: %s' % (PINS_FILE, type(e).__name__, e))
        d['gun_kits'] = None                # absent = none: neon_weapons.game_kits does the same
        try:
            raw = _read_file(self.gun_kits_path)
            d['raw']['gun_kits.json'] = raw
            doc = json.loads(raw.decode('utf-8'))
            if not isinstance(doc, dict) or not isinstance(doc.get('weapons'), dict):
                raise ValueError('no "weapons" table')
            d['gun_kits'] = doc
        except OSError:
            pass
        except (ValueError, AttributeError) as e:
            d['errors'].append('gun_kits.json is broken, so guns use Neon Tide\'s kits (as the writer does): %s' % e)
        d['garage'] = []
        try:
            raw = _read_file(self.unlocks_path)
            d['raw']['unlocks.json'] = raw
            cars = json.loads(raw.decode('utf-8')).get('cars') or []
            d['garage'] = [c for c in cars if isinstance(c, dict)] if isinstance(cars, list) else []
        except (OSError, ValueError, AttributeError) as e:
            d['errors'].append('unlocks.json missing or broken, so the Garage copies rows are empty: %s' % e)
        d['tested'] = self._tested(d)
        d['ok'] = True
        return d

    def _tested(self, d):
        """engine/tested.json (hand-written after the owner's PS5 tests; plan format). Missing or broken: nothing is
        tested, so every trial badge stays (the safe side)."""
        t = {k: set() for k in ('vehicles', 'kits', 'parts', 'finishes', 'presets')}
        d['tested_doc'] = {}                # the document as read, for neon_weapons.tested_data (guns)
        try:
            raw = _read_file(self.tested_path)
            j = json.loads(raw.decode('utf-8'))
            d['tested_doc'] = j if isinstance(j, dict) else {}
            for k in t:
                v = j.get(k) or {}
                if isinstance(v, (dict, list)):
                    t[k] = set(str(x) for x in v)
            d['raw']['tested.json'] = raw
        except (OSError, ValueError, AttributeError):
            pass
        return t

    # ---- the pictures: each one checked against its label, credit row, pin and bytes ---------------------------------
    def _pictures(self):
        """{'entries': one per picture the data names, 'good': {name: entry} for the credited ones}. An entry: who, name,
        label, id (the model, service build or weapon it shows), row (its credit row), page, why (the first broken
        promise, or None), meta_ok / read_ok (for pin_doc), and data / ctype / sha for a credited picture."""
        if 'pics' in self._cache:
            return self._cache['pics']
        d = self.data()
        if not d['ok']:
            return {'entries': [], 'good': {}}
        try:
            entries = self._entries(d)
        except DATA_ERRORS as e:
            self._broken('pictures', e)
            return {'entries': [], 'good': {}}
        good = {}
        for e in entries:                   # two entries may name one picture (montagne's police build and the model
            e['meta_ok'] = e['why'] is None     # montagne_police): both passed the row's model check, so they agree
            e['read_ok'] = False
            if e['why'] is None:
                data, ctype, e['why'] = self._read(e['name'])
                e['read_ok'] = e['why'] is None
                if e['why'] is None:
                    e['data'], e['ctype'], e['sha'] = data, ctype, _sha(data)
            if e['why'] is None:
                pin = d['pins'].get(e['name'])
                if not pin:
                    e['why'] = '%s is not pinned (review it, then python neon_catalog.py --pin)' % e['name']
                elif pin['label'] != e['label']:
                    e['why'] = '%s was pinned with the label %r' % (e['name'], pin['label'])
                elif pin['row'] != e['row']:
                    e['why'] = 'the credit row of %s changed since it was pinned' % e['name']
                elif pin['sha256'] != e['sha']:
                    e['why'] = 'the bytes of %s differ from the pinned picture' % e['name']
            if e['why'] is None:
                good.setdefault(e['name'], e)
        self._cache['pics'] = {'entries': entries, 'good': dict(sorted(good.items()))}
        return self._cache['pics']

    def _entries(self, d):
        """The metadata checks of every picture the data names (models, their service builds, index.json weapons)."""
        out = []
        taken = {k for k, v in d['vehicles'].get('_meta', {}).get('picture_sources', {}).items()
                 if isinstance(v, dict) and v.get('taken')}
        for m in d['vehicles']['models']:
            for p in [m] + list(m.get('service') or []):
                pic, src, label = p.get('picture'), p.get('picture_source'), p.get('picture_credit')
                if not pic:
                    continue
                ident = m['id'] if p is m else '%s_%s' % (m['id'], p['kind'])
                e = {'who': m['id'] if p is m else '%s/%s' % (m['id'], p['kind']), 'label': label, 'id': ident,
                     'row': None, 'page': None, 'why': None, 'kind': 'vehicles'}
                name = pic[len('pictures/'):] if isinstance(pic, str) and pic.startswith('pictures/') else str(pic)
                e['name'] = name
                if not (isinstance(pic, str) and pic.startswith('pictures/') and PIC_NAME.fullmatch(name)
                        and name.startswith('vehicles/')):
                    e['why'] = 'picture %r is not a pictures/vehicles/<id>.webp name' % (pic,)
                elif label not in LABELS:
                    e['why'] = 'picture %s has no credit label (%r)' % (name, label)
                elif LABEL_OF_SOURCE.get(src) != label:
                    e['why'] = 'label %r does not match source %r' % (label, src)
                elif src not in taken:
                    e['why'] = 'source %r is not taken (vehicles.json _meta.picture_sources): %s withheld' % (src, name)
                else:
                    row = d['vcredits'].get(name[len('vehicles/'):])
                    if not row:
                        e['why'] = '%s lacks its CREDITS.txt row' % name
                    elif row['source'] != src:
                        e['why'] = 'the CREDITS.txt row of %s is in the %s table, not %s' % (name, row['source'], src)
                    elif row['model'] != ident:     # the row must name the model the data shows with this picture
                        e['why'] = 'the CREDITS.txt row of %s names model %r, not %r' % (name, row['model'], ident)
                    elif src == 'gtawiki' and not (isinstance(row['page'], str)
                                                   and PAGE_RULES[GTA_WIKI].fullmatch(row['page'])):
                        e['why'] = '%s: its CREDITS.txt row has no valid GTA Wiki file page (the link back)' % name
                    else:
                        e['row'], e['page'] = row['row'], row['page']
                out.append(e)
        wids = {_short(x['id']) for x in d['weapons']['weapons']}
        for wid, entry in sorted(d['windex'].items()):
            name = 'weapons/%s.webp' % wid
            page, row = entry.get('page'), d['wcredits'].get('%s.webp' % wid)
            lab = weapon_label(page)        # the label follows the credited page (2026-12-05)
            wiki = lab != GTABASE
            e = {'who': name, 'name': name, 'label': lab, 'id': wid, 'row': None, 'page': None, 'why': None,
                 'kind': 'weapons'}
            if not PIC_NAME.fullmatch(name):
                e['why'] = 'not a weapons/<id>.webp name'
            elif wid not in wids:
                e['why'] = 'weapons.json has no weapon %s' % wid
            elif not d[{GTA_WIKI: 'wpromise_wiki', MICS: 'wpromise_mics'}.get(lab, 'wpromise')]:
                e['why'] = 'pictures/weapons/CREDITS.txt does not promise the %r label' % lab
            elif not row:
                e['why'] = 'no row in pictures/weapons/CREDITS.txt'
            elif not (wiki or isinstance(page, str) and PAGE_RULES[GTABASE].fullmatch(page)):
                e['why'] = 'its index.json page is off the GTABase rule (%r)' % (page,)
            elif row['page'] != page:
                e['why'] = 'its index.json page differs from its CREDITS.txt row'
            elif row['name'] != entry.get('name'):
                e['why'] = 'its index.json name differs from its CREDITS.txt row'
            else:
                e['row'], e['page'] = row['row'], page
            out.append(e)
        return out

    def _read(self, name):
        """(bytes, content type, None) of pictures/<name>, or (None, None, why). Never a path the caller built: the
        name has passed PIC_NAME, and the real path must stay inside pictures/ (a link or junction out is refused)."""
        ext = name.rsplit('.', 1)[-1]
        path = os.path.join(self.pictures, *name.split('/'))
        if not _inside(path, self.pictures):
            return None, None, '%s leads out of pictures/ (a link or junction)' % name
        if not os.path.isfile(path):
            return None, None, '%s is missing' % name
        try:
            if not 0 < os.path.getsize(path) <= PIC_MAX:
                return None, None, '%s is empty or above %d bytes' % (name, PIC_MAX)
            with open(path, 'rb') as f:
                data = f.read(PIC_MAX + 1)
        except OSError as e:
            return None, None, '%s cannot be read (%s)' % (name, e)
        if not 0 < len(data) <= PIC_MAX:
            return None, None, '%s is empty or above %d bytes' % (name, PIC_MAX)
        if not MAGIC[ext](data):
            return None, None, '%s is not a %s file' % (name, ext.upper())
        return data, PIC_TYPES[ext], None

    def credited(self):
        """{picture name: label}: label, source, credit row (naming the same model or weapon), page, pin and bytes
        all check out. No label, no credit row or a changed picture means no picture (fail closed)."""
        return {n: e['label'] for n, e in self._pictures()['good'].items()}

    def allowed(self):
        """{picture name: label}: the pictures the route serves, exactly those some row of the page data labels
        (phone list, Garage copies, weapons). A credited picture no page row shows is not served."""
        if 'allowed' not in self._cache:
            c, out = self._catalog(None), {}
            if c.get('ok'):
                v, w = c['vehicles'], c['weapons']
                for sec, picdir in ((v, v['picdir']), (v['garage'], v['picdir']), (w, w['picdir'])):
                    pc, cc = sec['cols'].index('pic'), sec['cols'].index('credit')
                    for r in sec['items']:
                        if r[pc]:
                            out[picdir + r[pc]] = c['credits'][r[cc]]
                # 2026-12-02: the phone list's police versions ('<id>_police', neon_vehicles._police_version) show their
                # police service build's own credited picture: served too, only when it passes the same credit checks
                for m in self.data()['vehicles']['models']:
                    pb = m.get('police_build')
                    if not (m.get('buildable') and m.get('build') and isinstance(pb, dict) and pb.get('parts')):
                        continue
                    for s in m.get('service') or []:
                        pic = s.get('picture')
                        if s.get('kind') == 'police' and s.get('spec') == pb.get('spec') and isinstance(pic, str) \
                                and pic.startswith('pictures/'):
                            stem, credit = self._credit(pic[len('pictures/'):], '%s_police' % m['id'])
                            if credit:
                                out[v['picdir'] + stem] = LABELS[credit - 1]
                # 2026-12-02: models the phone list offers from a build learned in the owner's saves (learned_build): their
                # own credited picture, served when it passes the same credit checks
                for m in self.data()['vehicles']['models']:
                    pic = m.get('picture')
                    if not m.get('build') and isinstance(m.get('learned_build'), dict) and m.get('class') != 'Boat' \
                            and isinstance(pic, str) and pic.startswith('pictures/'):
                        stem, credit = self._credit(pic[len('pictures/'):], m['id'])
                        if credit:
                            out[v['picdir'] + stem] = LABELS[credit - 1]
            if not self.ok():
                return {}
            self._cache['allowed'] = dict(sorted(out.items()))
        return self._cache['allowed']

    # ---- the version (?v= of every picture URL, and the key of every cache) --------------------------------------------
    def version(self):
        if 'version' not in self._cache:
            h = hashlib.sha256(json.dumps([FORMAT, ROUTE, LABELS, POLICE_TRIAL, OFFER_BODY_SETS, BODY_SET_MIN,
                                           SHIP_ONLYMOISTIES, sorted(NAME_SOURCES_OK), XENOKING_PAGE]).encode())
            d = self.data()
            for k in sorted(d['raw']):
                h.update(k.encode() + b'\0' + hashlib.sha256(d['raw'][k]).digest())
            for name, e in self._pictures()['good'].items():     # the bytes served: new bytes, new URL
                h.update(('%s|%s\n' % (name, e['sha'])).encode())
            self._cache['version'] = h.hexdigest()[:8]
        return self._cache['version']

    # ---- credit pages (engine-side; the page sends the picture name, never a URL) ----------------------------------------
    def credit_page(self, name):
        if not isinstance(name, str) or name not in self.allowed():
            return None
        e = self._pictures()['good'].get(name)
        if not e:
            return None
        page = XENOKING_PAGE if e['label'] == XENOKING else e['page']
        return page if isinstance(page, str) and PAGE_RULES[e['label']].fullmatch(page) else None

    # ---- the picture lookup behind GET /neon/pictures/<name> --------------------------------------------------------
    def picture(self, name):
        """Only a name like 'vehicles/akane.webp' that a page row labels and whose bytes match its pin; served from the
        bytes read and checked once. '..', drive letters, absolute paths, back slashes, ':' streams, '%' escapes, upper
        case and other extensions all fail the name rule. There is no other folder: pictures-small is never read."""
        if not isinstance(name, str) or len(name) > 80 or not PIC_NAME.fullmatch(name) or name not in self.allowed():
            return None
        e = self._pictures()['good'].get(name)
        if not e:
            return None
        return Picture(name, e['data'], e['ctype'], len(e['data']), '"%s"' % e['sha'][:16])

    def picture_for_path(self, path):
        if not isinstance(path, str):
            return None
        path = path.split('?', 1)[0]
        return self.picture(path[len(ROUTE):]) if path.startswith(ROUTE) else None

    # ---- the page data -------------------------------------------------------------------------------------------------
    def _catalog(self, kind=None):
        """The cached page data. Private: the callers get catalog() (a deep copy) or catalog_bytes()."""
        if kind not in (None,) + KINDS:
            raise ValueError('kind must be None or one of %s' % (KINDS,))
        if not self.ok():
            return {'format': FORMAT, 'ok': False}
        key = ('catalog', kind)
        if key not in self._cache:
            try:
                out = {'format': FORMAT, 'ok': True, 'version': self.version(), 'route': ROUTE.lstrip('/'),
                       'credits': [None] + list(LABELS)}
                for k in (KINDS if kind is None else (kind,)):
                    out[k] = getattr(self, '_' + k)()
                out['counts'] = {k: out[k]['counts'] for k in KINDS if k in out}
            except DATA_ERRORS + (ImportError,) as e:
                self._broken('catalog', e)
                return {'format': FORMAT, 'ok': False}
            if not self.ok():           # a broken field was found while this was built
                return {'format': FORMAT, 'ok': False}
            self._cache[key] = out
        return self._cache[key]

    def catalog(self, kind=None):
        """The page data (see notes/catalog.md for the format): a new dict on every call, so a caller may add per-save
        flags to it without touching what anyone else gets. /api/catalog sends catalog_bytes(kind) as it is, and
        per-save facts (owned ...) as separate arrays keyed by row index."""
        return json.loads(self.catalog_bytes(kind).decode('utf-8'))

    def catalog_bytes(self, kind=None):
        key = ('bytes', kind)
        c = self._catalog(kind)
        if not c.get('ok'):
            return json.dumps(c, separators=(',', ':')).encode('utf-8')
        if key not in self._cache:
            self._cache[key] = json.dumps(c, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
        return self._cache[key]

    def summary(self):
        c = self._catalog()
        if not c['ok']:
            return {'ok': False}
        c = c['counts']
        return {'ok': True, 'version': self.version(), 'vehicles': c['vehicles']['items'],
                'weapons': c['weapons']['items'], 'garments': c['garments']['items'], 'presets': c['presets']['items']}

    def _credit(self, name, ident):
        """(file name, credits index) of a credited picture that shows `ident`, else (None, 0)."""
        e = self._pictures()['good'].get(name)
        if not e or e['id'] != ident:
            return None, 0
        return name.split('/', 1)[1], LABELS.index(e['label']) + 1

    # vehicles: the buildable models (the phone list offer), with groups -> classes (sub-categories) from the data, and
    # the Garage copies list (unlocks.json 'cars') with the photo, label and Neon Tide name of each car it can show
    def _vehicles(self):
        d = self.data()
        v, tested = d['vehicles'], d['tested']
        groups = [g for g in v.get('catalog_groups', []) if g.get('classes')]          # Neon Tide's, minus "All"
        group_of = {c: i for i, g in enumerate(groups) for c in g['classes']}
        models = [m for m in v['models'] if m.get('buildable') and m.get('build')]
        order = {c: i for i, c in enumerate(CLASS_ORDER)}
        present = sorted({m['class'] for m in models},
                         key=lambda c: (group_of.get(c, len(groups)), order.get(c, len(order)), c))
        cls_ix = {c: i + 1 for i, c in enumerate(present)}
        trials, makers = _Legend(), _Legend()
        for t in ('aircraft', 'police', 'shared', 'untried'):
            trials.add(t)
        items, n_cls, t_cls, credits = [], {}, {}, {}
        for m in sorted(models, key=lambda m: (_sort_name(self._vname(m)), m['id'])):
            name, maker = self._vname(m), (m.get('maker') if _may_ship(m.get('maker_src')) else None)
            pic, credit = self._credit(m['picture'][len('pictures/'):], m['id']) if m.get('picture') else (None, 0)
            trial = self._vtrial(m, tested)
            c = m['class']
            n_cls[c] = n_cls.get(c, 0) + 1
            t_cls[c] = t_cls.get(c, 0) + (1 if trial else 0)
            if credit:
                credits[LABELS[credit - 1]] = credits.get(LABELS[credit - 1], 0) + 1
            gname = groups[group_of[c]]['name'] if c in group_of else 'Other'
            items.append([m['id'], name, makers.add(maker), cls_ix[c], pic, credit, trials.add(trial),
                          search_key(name, maker, m['id'], c, gname)])
        gcount = [0] * (len(groups) + 1)
        gtrial = [0] * (len(groups) + 1)
        for c in present:
            gcount[group_of.get(c, len(groups))] += n_cls[c]
            gtrial[group_of.get(c, len(groups))] += t_cls[c]
        glist = [None] + [[_slug(g['name']), g['name'], gcount[i], gtrial[i]] for i, g in enumerate(groups)]
        if gcount[-1]:
            glist.append(['other', 'Other', gcount[-1], gtrial[-1]])     # a class in no group (none today)
        tcount = {}
        for row in items:
            if row[6]:
                tcount[trials.rows[row[6]]] = tcount.get(trials.rows[row[6]], 0) + 1
        garage = self._garage(d)
        return {
            'cols': ['id', 'name', 'maker', 'cls', 'pic', 'credit', 'trial', 'key'],
            'picdir': 'vehicles/',
            'groups': glist,                                       # [id, label, cars, trials]
            'classes': [None] + [[_slug(c), c, group_of.get(c, len(groups)) + 1, n_cls[c], t_cls[c]]
                                 for c in present],                # [id, label, group, cars, trials]
            'makers': makers.rows,
            'trials': trials.rows,
            'items': items,
            'garage': garage,
            'counts': {'items': len(items), 'pictures': sum(1 for r in items if r[4]),
                       'credits': dict(sorted(credits.items())), 'trial': sum(tcount.values()),
                       'trials': {k: tcount.get(k, 0) for k in trials.rows[1:]},
                       'garage': {'items': len(garage['items']), 'models': sum(1 for r in garage['items'] if r[2]),
                                  'pictures': sum(1 for r in garage['items'] if r[4])}},
        }

    def _garage(self, d):
        """One row per Garage copies car (engine/unlocks.json 'cars', in its order): [i, model, id, name, pic, credit].
        i and model are the card's own index and name; id is the vehicles.json model it is, found by its id or, for the
        'Unnamed car' entries, by its item (the build item or joaat('vehiclespec_<id>_base_spec_item'), when exactly one
        model has it); name is that model's name (as on the phone list), pic and credit its photo and label."""
        import money                        # our save code: joaat() names the build items
        models = {m['id']: m for m in d['vehicles']['models']}
        by_item = {}
        for m in d['vehicles']['models']:
            b = m.get('build') or {}
            items = {money.joaat('vehiclespec_%s_base_spec_item' % m['id']) & 0xffffffff}
            if isinstance(b.get('item'), int):
                items.add(b['item'] & 0xffffffff)
            for it in items:
                by_item.setdefault(it, set()).add(m['id'])
        rows = []
        for i, c in enumerate(d['garage']):
            model = c.get('model') if isinstance(c.get('model'), str) else None
            mid = model if model in models else None
            if mid is None and isinstance(c.get('item'), int) and not isinstance(c.get('item'), bool):
                found = by_item.get(c['item'] & 0xffffffff, set())
                mid = next(iter(found)) if len(found) == 1 else None
            m = models.get(mid)
            pic, credit = self._credit(m['picture'][len('pictures/'):], m['id']) if m and m.get('picture') else (None, 0)
            rows.append([i, model, mid, self._vname(m) if m else None, pic, credit])
        return {'cols': ['i', 'model', 'id', 'name', 'pic', 'credit'], 'items': rows}

    @staticmethod
    def _vname(m):
        for key in ('name', 'label'):
            if m.get(key) and _may_ship(m.get(key + '_src')):
                return m[key]
        return m['id']

    @staticmethod
    def _vtrial(m, tested):
        if m['id'] in tested['vehicles']:
            return None
        b = m.get('build') or {}
        if b.get('air'):
            return 'aircraft'               # NT AIRCRAFT: listed on the phone under a made-up name
        if POLICE_TRIAL and m.get('police_built'):
            return 'police'
        if b.get('donor'):
            return 'shared'                 # NT SHARED: a car another player shared
        if not b.get('sure'):
            return 'untried'                # NT TRIAL
        return None

    # weapons: all 114, kinds as categories, picture + label, and per character (Lucia, Jason) the kit the writer builds
    # the gun from with its trial, the parts it may be built with (stock part + options per slot, trial flags) and the
    # finishes, all by the writer's own functions over engine/gun_kits.json (neon_weapons kit_for, part_options,
    # finishes_of, tested_data, KIT_SOURCES, TRIAL_SOURCES), in neon_weapons.offer's layout and trial rule
    def _weapons(self):
        import neon_weapons as nw           # the writer: one rule for what is built and what the page calls a trial
        d = self.data()
        w = d['weapons']
        wcat = nw._load_catalog(self.root)  # the writer's view of this folder's weapons.json (its fixes applied)
        gk = nw.game_kits({})               # no gun_kits.json: Neon Tide's kits only (and the writer adds nothing)
        if d['gun_kits']:
            try:
                gk = nw.game_kits(d['gun_kits'])
            except DATA_ERRORS as e:        # the writer reads a malformed gun_kits.json as none too (game_kits)
                msg = 'gun_kits.json is malformed, so guns use Neon Tide\'s kits (as the writer does): %r' % (e,)
                if msg not in d['errors']:
                    d['errors'].append(msg)
        td = nw.tested_data(d['tested_doc'])
        part_tested = lambda ww, part: part in td['parts'] or (ww['hash'], part) in td['weapon_parts']
        kit_sources = tuple(getattr(nw, 'KIT_SOURCES', ('game', 'game_other', 'seen', 'trial')))
        trial_sources = getattr(nw, 'TRIAL_SOURCES', frozenset(('game_other', 'trial')))
        name_src = {}                       # finish kit or part -> the source tag of its name in weapons.json
        for x in w['weapons']:
            for f in x.get('finishes') or []:
                name_src[('fin', f['kit'] & 0xffffffff)] = (f.get('name_src'), f.get('kit_id'))
            for m in x.get('mods') or []:
                name_src[('part', m['part'] & 0xffffffff)] = (m.get('name_src'), None)
        kinds = _Legend()                   # keyed by our kind id: Unarmed and Weapon share 'other'
        kid = lambda kind: WEAPON_KIND_IDS.get(kind, _slug(kind))
        klabel = lambda kind: 'Other' if kid(kind) == 'other' else kind
        for k in w.get('kinds', []):
            kinds.add(kid(k['kind']), [kid(k['kind']), klabel(k['kind']), 0])
        slots, parts, sources, trials = _Legend(), _Legend(), _Legend(), _Legend()
        for s in kit_sources:
            sources.add(s)
        for t in sorted(trial_sources):
            trials.add(t)
        named = []
        for x in w['weapons']:
            wid = _short(x['id'])
            named.append((wid, x['name'] if _may_ship(x.get('name_src')) else _id_words(wid), x))
        same = {}
        for wid, name, x in named:
            same.setdefault(name, []).append(wid)
        items, credits = [], {}
        n = {k: [0, 0] for k in ('trial', 'noKit', 'parts', 'partTrials')}
        n_src = {s: [0, 0] for s in kit_sources}
        n_hidden = sum(1 for x in w['weapons'] for f in x.get('finishes') or [] if f.get('paid_edition'))
        for wid, name, x in sorted(named, key=lambda t: (_sort_name(t[1]), t[0])):
            k = kinds.add(kid(x['kind']), [kid(x['kind']), klabel(x['kind']), 0])
            kinds.rows[k][2] += 1
            variant = sorted(same[name]).index(wid) + 1 if len(same[name]) > 1 else 0
            pic, credit = self._credit('weapons/%s.webp' % wid, wid)
            if credit:
                credits[LABELS[credit - 1]] = credits.get(LABELS[credit - 1], 0) + 1
            ww = wcat['weapons'].get(wcat['ids'].get(x['id']))
            if ww is None:
                raise ValueError('the writer does not know weapon %s' % x['id'])
            kit_col, trial_col, part_col = [], [], []
            for nth in (0, 1):
                kit = nw.kit_for(ww, nth, gk)
                src = kit['source'] if kit else None
                is_trial = bool(kit) and kit.get('trial', src in trial_sources) and ww['hash'] not in td['kits']
                kit_col.append(sources.add(src))
                trial_col.append(trials.add(src if is_trial else None))
                n['trial'][nth] += 1 if is_trial else 0
                n['noKit'][nth] += 0 if kit else 1
                if src in n_src:
                    n_src[src][nth] += 1
                stock = {s: p for p, s in (kit['parts'] if kit else [])}
                opts = nw.part_options(ww, nth, gk)
                plist = []                  # neon_weapons.offer's layout: slots by name, the stock part apart
                for slot in sorted(opts, key=lambda s: (wcat['slots'].get(s) or '~', s)):
                    o = []
                    for part, v in opts[slot].items():
                        if part == stock.get(slot):
                            continue
                        ok_name = _may_ship(name_src.get(('part', part), ('neon', None))[0])
                        t = 1 if v['trial'] and not part_tested(ww, part) else 0
                        o.append([_hex(part), parts.add(v['name'] if v['name'] and ok_name else None), t])
                        n['parts'][nth] += 1
                        n['partTrials'][nth] += t
                    if o:
                        o.sort(key=lambda r: (fold(parts.rows[r[1]] or '~'), r[0]))
                        plist.append([_hex(slot), slots.add(wcat['slots'].get(slot)),
                                      _hex(stock[slot]) if slot in stock else None, o])
                part_col.append(plist)
            flist = []                      # neon_weapons.finishes_of: never a paid edition; the game's rows decide
            for kit, f in sorted(nw.finishes_of(ww, gk).items()):
                src_tag, kit_id = name_src.get(('fin', kit), (None, f.get('id')))
                fname = f['name'] if f.get('name') and _may_ship(src_tag) else _id_words(
                    str(kit_id or f.get('id') or _hex(kit)).replace('weaponkit_', '', 1).replace(
                        wid.rsplit('_', 1)[0] + '_', '', 1))
                flist.append([_hex(kit), fname, 0 if kit in td['finishes'] else 1, 1 if f.get('game') else 0])
            key = search_key(name, x['kind'], ' '.join(t for t in wid.split('_') if t != 'default'))
            items.append([wid, name, variant, k, pic, credit, kit_col, trial_col, key, part_col, flist])
        return {
            'cols': ['id', 'name', 'variant', 'kind', 'pic', 'credit', 'kit', 'trial', 'key', 'parts', 'finishes'],
            'who': list(WHO),               # kit, trial and parts hold [Lucia's, Jason's]
            'kitCols': 'kit: [Lucia, Jason] index into kitSources; trial: [Lucia, Jason] index into trials (the kit '
                       'source that makes adding the gun a trial)',
            'partCols': ['slot', 'slotName', 'stock', 'options: [part, name, trial]'],
            'finishCols': ['kit', 'name', 'trial', 'game'],
            'picdir': 'weapons/',
            'kinds': kinds.rows,                                    # [id, label, weapons]
            'kitSources': sources.rows,                             # neon_weapons.KIT_SOURCES (kit_for 'source')
            'slots': slots.rows,
            'parts': parts.rows,
            'trials': trials.rows,                                  # neon_weapons.TRIAL_SOURCES
            'items': items,
            'counts': {'items': len(items), 'pictures': sum(1 for r in items if r[4]), 'credits': credits,
                       'kits': n_src, 'trial': n['trial'], 'noKit': n['noKit'], 'parts': n['parts'],
                       'partTrials': n['partTrials'], 'finishes': sum(len(r[10]) for r in items),
                       'finishTrials': sum(1 for r in items for f in r[10] if f[2]), 'finishesHidden': n_hidden,
                       'gameKits': bool(gk)},
        }

    def gun_trials(self, gun, nth):
        """The trial flags of one gun for character nth (0 Lucia, 1 Jason), as the catalog rows give them (the writer's
        kit and parts rule, minus engine/tested.json): {'kit': its kit source or None, 'trial': that source when adding
        the gun is a trial (neon_weapons.TRIAL_SOURCES), else None, 'parts': {(slot, part)} hex pairs that are trials,
        'finishes': {finish kit hex} that are trials}; None for a gun the catalog does not list. For job_patch."""
        c = self._catalog('weapons')
        if not c.get('ok') or nth not in (0, 1) or not isinstance(gun, str):
            return None
        w = c['weapons']
        row = next((r for r in w['items'] if r[0] == _short(gun)), None)
        if row is None:
            return None
        return {'kit': w['kitSources'][row[6][nth]], 'trial': w['trials'][row[7][nth]],
                'parts': {(s[0], o[0]) for s in row[9][nth] for o in s[3] if o[2]},
                'finishes': {f[0] for f in row[10] if f[2]}}

    # garments: names by type, 13 groups (from the slot table), cuts; one row per garment, per character. A row holds no
    # id of its own: the garment's code is <type code>_<body>_<style, 3 digits>_<colour, 3 digits> (garments.json notes;
    # checked on every garment by the test) and its item in a save is joaat('garment_s01_' + code), which the engine
    # keeps. Only garments whose code may ship are listed: every code is tagged 'community|onlymoisties' today, so with
    # SHIP_ONLYMOISTIES False the section is empty (codes, bodies and type codes would let the page rebuild them).
    def _garments(self):
        g = self.data()['garments']
        keep = [x for x in g['garments'] if _may_ship(x.get('code_src'))]
        groups = _Legend()
        for name in g.get('groups', []):
            groups.add(name, [_slug(name), name, 0, 0])
        types, cuts = _Legend(), _Legend()
        shown = {x['type'] for x in keep}
        tname = {t['code']: (t['name'] if _may_ship(t.get('name_src')) else t['code']) for t in g.get('types', [])
                 if t['code'] in shown}
        tgroups, tcuts = {}, {}
        for x in keep:
            tgroups.setdefault(x['type'], set()).add(x['group'] or 'Other')
            if x.get('cut'):
                tcuts.setdefault(x['type'], set()).add(x['cut'])
        for code in sorted(tname, key=lambda c: (_sort_name(tname[c]), c)):
            types.add(code, [code, tname[code], search_key(tname[code], *sorted(tgroups.get(code, ())),
                                                           *sorted(tcuts.get(code, ())))])
        for c in sorted({x['cut'] for x in keep if x.get('cut')}):
            cuts.add(c)
        rows, body = [[], []], [None, None]
        for x in keep:                      # data order: by code
            who = WHO.index(x['character'])
            body[who] = body[who] or x['body']
            gi = groups.add(x['group'] or 'Other', [_slug(x['group'] or 'Other'), x['group'] or 'Other', 0, 0])
            groups.rows[gi][2 + who] += 1
            rows[who].append([types.add(x['type'], [x['type'], x['type'], search_key(x['type'])]),
                              x['style'], x['colour'], cuts.add(x.get('cut')), gi])
        return {
            'cols': ['type', 'style', 'colour', 'cut', 'group'],
            'code': '{type}_{body}_{style:03d}_{colour:03d}' if keep else None,   # Python format: the garment's code
            'who': list(WHO),
            'body': body,                                           # fr1 Lucia, mr1 Jason
            'groups': groups.rows,                                  # [id, label, Lucia's, Jason's]
            'types': types.rows,                                    # [code, name, key]
            'cuts': cuts.rows,
            'items': rows,                                          # [Lucia's rows, Jason's rows]
            'counts': {'items': sum(len(r) for r in rows), 'who': [len(r) for r in rows],
                       'types': len(types.rows) - 1, 'groups': len(groups.rows) - 1, 'trial': 0,
                       'withheld': len(g['garments']) - len(keep)},
        }

    # outfit presets: whole outfits the game saved, per character; all trials until the owner's test passes
    def _presets(self):
        d = self.data()
        p, tested = d['outfit_presets'], d['tested']
        gar = {x['item']: x for x in d['garments']['garments']}
        rank = {name: i for i, name in enumerate(d['garments'].get('groups', []))}
        trials = _Legend()
        trials.add('outfit')
        rows, left_out, named = [[], []], 0, 0
        for x in sorted(p['presets'], key=lambda x: x['index']):
            kits = x.get('kits') or []
            if len(kits) >= BODY_SET_MIN and not OFFER_BODY_SETS:
                left_out += 1
                continue
            name = x['name'] if x.get('name') and _may_ship(x.get('name_src')) else None
            detail = x['detail'] if x.get('detail') and _may_ship(x.get('detail_src')) else None
            if not name and not detail:
                detail = self._outfit_words(kits, gar, rank)
            named += 1 if name else 0
            trial = None if str(x['index']) in tested['presets'] else 'outfit'
            who = x['character_index'] if x.get('character_index') in (0, 1) else WHO.index(x['character'])
            rows[who].append([x['index'], name, detail, len(kits), trials.add(trial), search_key(name, detail)])
        n = sum(len(r) for r in rows)
        return {
            'cols': ['i', 'name', 'detail', 'pieces', 'trial', 'key'],
            'who': list(WHO),
            'trials': trials.rows,
            'items': rows,
            'counts': {'items': n, 'who': [len(r) for r in rows], 'named': named, 'bodySetsLeftOut': left_out,
                       'trial': sum(1 for r in rows for x in r if x[4])},
        }

    @staticmethod
    def _outfit_words(kits, gar, rank):
        """Neon Tide wardrobe_ui.rs outfit_summary: the first three named garments, in group order."""
        found = []
        for k in kits:
            x = gar.get(k.get('item'))
            if x and x.get('name') and _may_ship(x.get('name_src')):
                found.append((rank.get(x['group'], len(rank)), x['name']))
        words = []
        for _, name in sorted(found):
            if name not in words:
                words.append(name)
        return ', '.join(words[:3]) or None

    # ---- checks ------------------------------------------------------------------------------------------------------
    def problems(self):
        """Every broken promise or data error: a picture without a label, a label that does not match its source, a
        credit row that is missing or names another model, a page off its rule, a picture that changed since it was
        pinned, a picture file in engine/neon that is not credited (a withheld picture, a stale copy: the build ships
        the whole folder), a pictures-small folder, a class in no group, http text in the catalog."""
        try:
            return self._problems()
        except DATA_ERRORS as e:
            self._broken('problems', e)
            return ['catalog data missing or broken: %s' % '; '.join(self.data()['errors'])]

    def _problems(self):
        self._catalog()                 # a broken field found while building it shows below
        d = self.data()
        if not d['ok']:
            return ['catalog data missing or broken: %s' % '; '.join(d['errors'])]
        out = list(d['errors'])
        pics = self._pictures()
        named = set()
        for e in pics['entries']:
            named.add(e['name'])
            if e['why']:
                out.append('%s: %s' % (e['who'], e['why']))
        for m in d['vehicles']['models']:
            for p in [m] + list(m.get('service') or []):
                if not p.get('picture') and p.get('picture_credit'):
                    out.append('%s: label %r without a picture' % (m['id'], p['picture_credit']))
        for name in sorted(set(d['pins']) - named):
            out.append('%s pins %s, which the data does not name' % (PINS_FILE, name))
        good = pics['good']
        for dirpath, dirs, files in os.walk(self.root):
            dirs.sort()
            for f in sorted(files):
                if PIC_FILE.fullmatch(f):
                    path = os.path.join(dirpath, f)
                    rel = os.path.relpath(path, self.pictures).replace(os.sep, '/')
                    if rel not in good:
                        out.append('%s: a picture file that is not credited (withheld, changed, stale or not named) '
                                   'would ship with engine/neon' % os.path.relpath(path, self.root).replace(os.sep, '/'))
        if os.path.exists(os.path.join(self.root, 'pictures-small')):
            out.append('engine/neon/pictures-small exists: nothing reads it, but the build would ship it; delete it')
        groups = {c for g in d['vehicles'].get('catalog_groups', []) for c in g.get('classes', [])}
        for m in d['vehicles']['models']:
            if m.get('buildable') and m['class'] not in groups:
                out.append('%s: class %r is in no group' % (m['id'], m['class']))
        cb = self.catalog_bytes()
        if b'http' in cb or b'://' in cb or b'www.' in cb:
            out.append('the catalog holds http text')   # the page may not hold any: link targets stay engine-side
        return out

    def measure(self):
        """[(name, bytes, width, height)] for every picture file in pictures/vehicles and pictures/weapons. Pixel sizes
        are read from the WebP header (VP8 / VP8L / VP8X), so no image library is needed."""
        out = []
        for sub in ('vehicles', 'weapons'):
            folder = os.path.join(self.pictures, sub)
            for f in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
                if f.endswith('.webp'):
                    a = os.path.join(folder, f)
                    w, h = webp_size(_read_file(a, 64))
                    out.append(('%s/%s' % (sub, f), os.path.getsize(a), w, h))
        return out


def webp_size(head):
    """(width, height) of a WebP from its first bytes, or (None, None)."""
    if len(head) < 30 or head[:4] != b'RIFF' or head[8:12] != b'WEBP':
        return None, None
    chunk = head[12:16]
    if chunk == b'VP8 ' and head[23:26] == b'\x9d\x01\x2a':
        return int.from_bytes(head[26:28], 'little') & 0x3fff, int.from_bytes(head[28:30], 'little') & 0x3fff
    if chunk == b'VP8L' and head[20] == 0x2f:
        bits = int.from_bytes(head[21:25], 'little')
        return (bits & 0x3fff) + 1, ((bits >> 14) & 0x3fff) + 1
    if chunk == b'VP8X':
        return int.from_bytes(head[24:27], 'little') + 1, int.from_bytes(head[27:30], 'little') + 1
    return None, None


# ---- pins: the reviewed pictures (build step) --------------------------------------------------------------------------
def _pinnable(neon):
    """{name: entry} of every picture whose label, credit row and page check out and whose file is a sound WebP inside
    pictures/, pinned or not (what pin_doc pins and provenance re-proves)."""
    out = {}
    for e in neon._pictures()['entries']:
        if e['meta_ok'] and e['read_ok'] and e['name'] not in out:
            out[e['name']] = e
    return dict(sorted(out.items()))


def pin_doc(neon=None):
    """The pins of the pictures as they are now: every picture whose label, credit row (naming its own model or weapon)
    and page check out and whose file is a sound WebP inside pictures/: {name: {sha256, bytes, label, row}}. Review the
    pictures first (provenance() re-proves them from Neon Tide's sources), then write_pins()."""
    pics = {name: {'sha256': e['sha'], 'bytes': len(e['data']), 'label': e['label'], 'row': e['row']}
            for name, e in _pinnable(neon or default()).items()}
    return {'format': 1,
            'what': 'the reviewed Neon Tide pictures: the sha256, label and credit row of each picture that may be '
                    'served. neon_catalog serves a picture only when all three still match (written by python '
                    'engine/neon_catalog.py --pin after a review; never by hand)',
            'pictures': dict(sorted(pics.items()))}


def write_pins(neon=None, path=None):
    """Writes the pins (pin_doc) to engine/neon_catalog_pins.json (or `path`). -> (added, removed, changed) names."""
    neon = neon or default()
    path = path or neon.pins_path
    new = pin_doc(neon)
    try:
        old = json.loads(_read_file(path).decode('utf-8'))['pictures']
    except (OSError, ValueError, KeyError, TypeError):
        old = {}
    raw = (json.dumps(new, indent=1, ensure_ascii=False, sort_keys=True) + '\n').encode('utf-8')
    with open(path, 'wb') as f:
        f.write(raw)
    a, b = set(new['pictures']), set(old)
    return (sorted(a - b), sorted(b - a), sorted(n for n in a & b if new['pictures'][n] != old[n]))


# ---- offline review and experiments (Pillow; never called by the engine) -------------------------------------------------
WEAPON_SIZE, WEAPON_QUALITY = (360, 202), 82    # 2026-12-05 the owner: weapon pictures "very clear, very neat, premium"


def _weapon_backdrop(size):
    """The one dark backdrop every weapon picture sits on: near-black with a soft lighter middle (no randomness)."""
    from PIL import Image, ImageDraw, ImageFilter
    w, h = size
    g = Image.new('L', size, 0)
    d = ImageDraw.Draw(g)
    for i in range(60, 0, -1):
        r = i / 60
        d.ellipse([w / 2 - r * w * 0.75, h / 2 - r * h * 0.9, w / 2 + r * w * 0.75, h / 2 + r * h * 0.9],
                  fill=int(38 * (1 - r) ** 1.2))
    g = g.filter(ImageFilter.GaussianBlur(14))
    return Image.composite(Image.new('RGB', size, (42, 46, 60)), Image.new('RGB', size, (10, 11, 16)), g)


def _weapon_look(im):
    """A weapon photo (RGB) made neat and alike (2026-12-05): its own background colour is the median of its border.
    On a dark photo the weapon is cut out softly, cropped tight, scaled to fill 86% x 80% and centred on the one dark
    backdrop; on a light photo (the game's light-wall shots: glass and shadows cannot be cut out cleanly) the photo is
    cropped to a 16:9 frame around the item instead. Then resized (LANCZOS) to WEAPON_SIZE and lightly sharpened."""
    from PIL import Image, ImageChops, ImageFilter
    W, H = WEAPON_SIZE
    px, (w, h) = im.load(), im.size
    border = [px[x, y] for x in range(0, w, 4) for y in (0, 1, h - 2, h - 1)] + \
             [px[x, y] for y in range(0, h, 4) for x in (0, 1, w - 2, w - 1)]
    bgc = tuple(sorted(c[i] for c in border)[len(border) // 2] for i in range(3))
    diff = ImageChops.difference(im, Image.new('RGB', im.size, bgc)).convert('L')
    light = sum(bgc) / 3 > 90
    t0, t1 = (30, 70) if light else (12, 36)
    box = diff.point(lambda v: 255 if v > t1 else 0).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(7)).getbbox()
    box = box or (0, 0, w, h)
    lanczos = Image.Resampling.LANCZOS
    if light:
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        bw = min(max((box[2] - box[0]) * 1.22, (box[3] - box[1]) * 1.30 * W / H, w * 0.35), w)
        if bw > h * W / H:                   # a long item (pool cue): the whole width, the photo's background above/below
            x0 = min(max(0, cx - bw / 2), w - bw)
            part = im.crop((round(x0), 0, round(x0 + bw), h))
            ph = max(1, round(part.height * W / part.width))
            out = Image.new('RGB', (W, H), bgc)
            out.paste(part.resize((W, ph), lanczos), (0, (H - ph) // 2))
            return out.filter(ImageFilter.UnsharpMask(1.0, 50, 2))
        bh = bw * H / W
        x0 = min(max(0, cx - bw / 2), w - bw)
        y0 = min(max(0, cy - bh / 2), h - bh)
        out = im.crop((round(x0), round(y0), round(x0 + bw), round(y0 + bh))).resize((W, H), lanczos)
        return out.filter(ImageFilter.UnsharpMask(1.0, 50, 2))
    pad = 6
    box = (max(0, box[0] - pad), max(0, box[1] - pad), min(w, box[2] + pad), min(h, box[3] + pad))
    gun, m = im.crop(box), diff.crop(box)
    if gun.height > gun.width * 1.6:         # a tall tool (shovel, hammer): turned to lie like the guns, head to the right
        gun, m = gun.rotate(-90, expand=True), m.rotate(-90, expand=True)
    alpha = m.point(lambda v: 0 if v < t0 else 255 if v > t1 else int((v - t0) * 255 / (t1 - t0))).filter(
        ImageFilter.GaussianBlur(1.0))
    k = min(W * 0.86 / gun.width, H * 0.80 / gun.height)
    size = (max(1, round(gun.width * k)), max(1, round(gun.height * k)))
    gun = gun.resize(size, lanczos).filter(ImageFilter.UnsharpMask(1.0, 60, 2))
    out = _weapon_backdrop((W, H))
    out.paste(gun, ((W - size[0]) // 2, (H - size[1]) // 2), alpha.resize(size, lanczos))
    return out


def _encode(path, width, quality, weapon=False):
    """tools/neon_extract.py pictures() and tools/neon_weapon_pictures.py main(): RGB, at most `width` px wide (LANCZOS,
    never enlarged), no metadata, WebP `quality`, method 6. A see-through picture (an extra GTABase PNG, 2026-12-05) is
    put on black first, like the other weapon pictures; a picture without see-through parts is unchanged by that.
    weapon=True (tools/neon_weapon_pictures.py, 2026-12-05): _weapon_look instead of the plain resize, WEAPON_SIZE."""
    import io
    from PIL import Image
    with Image.open(path) as im:
        if 'A' in im.getbands() or im.mode == 'P' and 'transparency' in im.info:
            im = im.convert('RGBA')
            bg = Image.new('RGBA', im.size, (0, 0, 0, 255))
            bg.alpha_composite(im)
            im = bg
        im = im.convert('RGB')
        if weapon:
            im = _weapon_look(im)
        elif im.width > width:
            im = im.resize((width, max(1, round(im.height * width / im.width))), Image.Resampling.LANCZOS)
        im.info = {}
        buf = io.BytesIO()
        im.save(buf, 'WEBP', quality=quality, method=6)
    return buf.getvalue()


def weapon_label(page):
    """A weapon picture's label from its credited page: a GTA Wiki File: page = "via GTA Wiki", a six.mics.dev page =
    "via six.mics.dev", anything else GTABase's (whose page rule is then checked). neon_weapons and compare_build agree."""
    if isinstance(page, str):
        for lab in (GTA_WIKI, MICS):
            if PAGE_RULES[lab].fullmatch(page):
                return lab
    return GTABASE


def _source_lines(path):
    """Neon Tide's (or tools/neon_extra's) _credits.txt: {model or weapon id: [its rows' columns]}."""
    out = {}
    try:
        text = _read_file(path).decode('utf-8')
    except OSError:
        return out
    for line in text.splitlines():
        cols = line.split('\t')
        if len(cols) >= 3 and cols[0] and cols[0] not in ('model', 'weapon id'):
            out.setdefault(cols[0], []).append(cols)
    return out


def provenance(nt, extra=None, neon=None, width=360, quality=72, wextra=None):
    """Re-proves every credited picture from its source, offline: Neon Tide's assets/vehicles|weapons/<id>.jpg (for
    vehicles, tools/neon_extra/vehicles/<id>.png|.jpg first, as tools/neon_extract.py reads them), re-encoded as the
    extractors do, must give the same bytes; and the credit row's page or source must be that source's own line in its
    _credits.txt. Run it on the pictures before pinning them: it checks every picture pin_doc would pin. `wextra`:
    tools/neon_extra/weapons (extra GTABase pictures of weapons Neon Tide has none of; its rows give the page in
    column 4), read before Neon Tide's (a newer GTABase picture of the same weapon wins).
    -> {name: 'ok' | why}. Byte equality needs the Pillow version the extractors ran (13.0.0 here)."""
    neon = neon or default()
    lines = {'vehicles': _source_lines(os.path.join(nt, 'assets', 'vehicles', '_credits.txt')),
             'weapons': _source_lines(os.path.join(nt, 'assets', 'weapons', '_credits.txt'))}
    extra_lines = _source_lines(os.path.join(extra, '_credits.txt')) if extra else {}
    wextra_lines = _source_lines(os.path.join(wextra, '_credits.txt')) if wextra else {}
    out = {}
    for name, e in _pinnable(neon).items():
        sub, stem = name[:-len('.webp')].split('/')
        cands = [os.path.join(extra, stem + x) for x in ('.png', '.jpg')] if extra and sub == 'vehicles' else []
        if wextra and sub == 'weapons':           # this editor's own GTABase pictures come first (newer, same source)
            cands += [os.path.join(wextra, stem + x) for x in ('.jpg', '.png', '.webp')]
        cands += [os.path.join(nt, 'assets', sub, stem + x) for x in ('.jpg', '.png')]
        src = next((c for c in cands if os.path.isfile(c)), None)
        if not src:
            out[name] = 'no source picture'
            continue
        if (_encode(src, width, WEAPON_QUALITY, weapon=True) if sub == 'weapons' else _encode(src, width, quality)) != e['data']:
            out[name] = 'bytes differ from %s re-encoded' % src
            continue
        want = e['page'] if e['label'] != XENOKING else e['row'].split('\t')[3]
        if wextra and os.path.dirname(src) == wextra:   # weapon id, weapon, GTABase.com, page, picture file
            rows = wextra_lines.get(stem, [])
            out[name] = 'ok' if any(len(r) == 5 and r[2] in ('GTABase.com', 'GTA Wiki', 'six.mics.dev') and r[3] == want for r in rows) else \
                'its page is not in tools/neon_extra/weapons/_credits.txt'
            continue
        rows = (extra_lines if extra and os.path.dirname(src) == extra else lines[sub]).get(stem, [])
        out[name] = 'ok' if any(r[-1] == want for r in rows) else 'its page or source is not in the source\'s _credits.txt'
    return out


def make_small(out, neon=None, width=SMALL_WIDTH, quality=SMALL_QUALITY):
    """Offline experiment (Pillow): smaller copies of the credited pictures in `out`, which may NOT be inside
    engine/neon (the build ships that folder whole, and nothing serves the copies). Each picture is resized to at most
    `width` px wide and encoded as WebP at `quality`; where that is not smaller and the original is already a WebP no
    wider than `width`, the original's bytes are kept. Writes MANIFEST.json {name: {original, copy (sha256), how}} so
    check_small() finds a stale or extra copy. Returns [(name, original, re-encoded, written, how)]."""
    import io
    from PIL import Image
    neon = neon or default()
    out = os.path.abspath(out)
    if _inside(out, neon.root):
        raise ValueError('make_small writes outside engine/neon only: the build ships that folder whole')
    rows, manifest = [], {}
    for name, e in neon._pictures()['good'].items():
        orig = e['data']
        with Image.open(io.BytesIO(orig)) as im:
            im.load()
            w0, fmt = im.width, im.format
            im = im.convert('RGBA' if 'A' in im.getbands() else 'RGB')
            if im.width > width:
                im = im.resize((width, max(1, round(im.height * width / im.width))), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, 'WEBP', quality=quality, method=6)
        new = buf.getvalue()
        keep = fmt == 'WEBP' and w0 <= width and len(new) >= len(orig)
        data = orig if keep else new
        path = os.path.join(out, *name.split('/'))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if not os.path.isfile(path) or _read_file(path) != data:
            with open(path, 'wb') as fh:
                fh.write(data)
        how = 'original kept' if keep else 're-encoded'
        manifest[name] = {'original': e['sha'], 'copy': _sha(data), 'how': how}
        rows.append((name, len(orig), len(new), len(data), how))
    for dirpath, dirs, files in os.walk(out):           # a picture dropped from the data goes from the copies too
        for f in files:
            rel = os.path.relpath(os.path.join(dirpath, f), out).replace(os.sep, '/')
            if PIC_FILE.fullmatch(f) and rel not in manifest:
                os.remove(os.path.join(dirpath, f))
    for rel in ('CREDITS.txt', 'weapons/CREDITS.txt', 'weapons/index.json'):
        raw = _read_file(os.path.join(neon.pictures, *rel.split('/')))
        path = os.path.join(out, *rel.split('/'))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if not os.path.isfile(path) or _read_file(path) != raw:
            with open(path, 'wb') as fh:
                fh.write(raw)
    doc = {'format': 1, 'width': width, 'quality': quality, 'pictures': manifest}
    with open(os.path.join(out, 'MANIFEST.json'), 'wb') as fh:
        fh.write((json.dumps(doc, indent=1, sort_keys=True) + '\n').encode('utf-8'))
    return rows


def check_small(out, neon=None):
    """Problems of a make_small folder: no manifest; a copy missing, changed or extra (a withheld or stale file); a
    copy whose original changed or is no longer credited; credit files that differ. [] = the copies are sound."""
    neon = neon or default()
    try:
        man = json.loads(_read_file(os.path.join(out, 'MANIFEST.json')).decode('utf-8'))['pictures']
    except (OSError, ValueError, KeyError, TypeError) as e:
        return ['MANIFEST.json missing or broken: %s' % e]
    good, probs, seen = neon._pictures()['good'], [], set()
    for dirpath, dirs, files in os.walk(out):
        dirs.sort()
        for f in sorted(files):
            rel = os.path.relpath(os.path.join(dirpath, f), out).replace(os.sep, '/')
            if not PIC_FILE.fullmatch(f):
                continue
            seen.add(rel)
            m = man.get(rel)
            if not isinstance(m, dict):
                probs.append('%s: not in the manifest (a withheld or stray file)' % rel)
            elif _sha(_read_file(os.path.join(dirpath, f))) != m.get('copy'):
                probs.append('%s: changed since make_small wrote it' % rel)
            elif rel not in good or good[rel]['sha'] != m.get('original'):
                probs.append('%s: its original changed or is no longer credited: the copy is stale' % rel)
    for name in sorted(set(good) - seen):
        probs.append('%s: no copy' % name)
    for rel in ('CREDITS.txt', 'weapons/CREDITS.txt', 'weapons/index.json'):
        try:
            if _read_file(os.path.join(out, *rel.split('/'))) != _read_file(os.path.join(neon.pictures, *rel.split('/'))):
                probs.append('%s differs from the original' % rel)
        except OSError:
            probs.append('%s is missing' % rel)
    return probs


# ---- module functions on the default engine/neon ---------------------------------------------------------------------
_DEFAULT = []


def default():
    if not _DEFAULT:
        _DEFAULT.append(Neon())
    return _DEFAULT[0]


def reload():
    """Forget everything read (after the data, the pins or the pictures change)."""
    _DEFAULT.clear()


def ok():
    return default().ok()


def version():
    return default().version()


def catalog(kind=None):
    return default().catalog(kind)


def catalog_bytes(kind=None):
    return default().catalog_bytes(kind)


def summary():
    return default().summary()


def picture(name):
    return default().picture(name)


def picture_for_path(path):
    return default().picture_for_path(path)


def credit_page(name):
    return default().credit_page(name)


def allowed():
    return default().allowed()


def credited():
    return default().credited()


def gun_trials(gun, nth):
    return default().gun_trials(gun, nth)


def problems():
    return default().problems()


def headers(pic):
    """The headers of a 200 answer with this picture (app.py H.do_GET sends them, then pic.data)."""
    return [('Content-Type', pic.ctype), ('Content-Length', str(pic.size)), ('Cache-Control', CACHE_CONTROL),
            ('ETag', pic.etag), ('X-Content-Type-Options', 'nosniff')]


if __name__ == '__main__':
    args = sys.argv[1:]
    if args[:1] == ['--pin']:
        added, removed, changed = write_pins()
        print('pins written to %s: %d pictures; added %d, removed %d, changed %d' % (
            default().pins_path, len(pin_doc()['pictures']), len(added), len(removed), len(changed)))
        for what, names in (('added', added), ('removed', removed), ('changed', changed)):
            for n in names:
                print(' ', what, n)
    elif args[:1] == ['--provenance'] and len(args) >= 2:
        res = provenance(args[1], args[2] if len(args) > 2 else None)
        bad = {k: v for k, v in res.items() if v != 'ok'}
        print('provenance: %d pictures, %d ok' % (len(res), len(res) - len(bad)))
        for k, v in sorted(bad.items()):
            print(' ', k, v)
    elif args[:1] == ['--small'] and len(args) == 2:
        rows = make_small(args[1])
        a, b, c = sum(r[1] for r in rows), sum(r[2] for r in rows), sum(r[3] for r in rows)
        print('pictures %d: originals %d B, all re-encoded (q%d) %d B, written %d B; check: %s' % (
            len(rows), a, SMALL_QUALITY, b, c, check_small(args[1]) or 'sound'))
    elif args[:1] == ['--json']:
        sys.stdout.buffer.write(catalog_bytes(args[1] if len(args) > 1 else None))
    else:
        n = default()
        print('ok', n.ok(), 'version', n.version())
        for k in (None,) + KINDS:
            print('%-9s %7d B' % (k or 'all', len(n.catalog_bytes(k))))
        print(json.dumps(n.catalog()['counts'], indent=1))
        print('problems', n.problems())
