# Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
# GPL-3.0 with the additional terms in NOTICE.md: whoever copies this keeps these two lines.
"""Our name and Discord stand on everything we made, and the credit of others stays above it (2026-12-16, the owner:
"anything is done by us, always put like under our name ... they have to mention us, and they have to put our Discord").
Reads the source files only: no save, PS5 or network.  Run: python -I -X utf8 engine/test_our_name.py"""
import ast, os, re, subprocess, sys, shutil, tempfile

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import our_name as N

LINE = 'Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN'
n = bad = 0
def check(ok, what):
    global n, bad
    n += 1
    if not ok: bad += 1; print('FAIL', what)
def read(name):
    with open(os.path.join(ROOT, name), 'rb') as f: return f.read()
def text(name): return read(name).decode('utf-8', 'replace')
def head(name, lines=N.HEAD): return '\n'.join(text(name).splitlines()[:lines])

check(N.LINE == LINE, 'the line is the one the owner chose')

# 1. every own source file has the line, others' files never
files = N.own(ROOT)
check(len(files) > 150, 'the own source files are found (%d)' % len(files))
for f in files:
    h = head(f); check(LINE in h, '%s: our line in its first lines (run: python -I -X utf8 tools/our_name.py)' % f)
    at = h.find(LINE)
    if at < 0: continue
    if f in N.BASE: check(0 <= h.find('gta6-save-editor by CoreyLyu76') < at, '%s: the maker of the first version stands above us' % f)
    if f in N.WRITTEN: check(0 <= h.find('Written by lm3dptfy') < at, '%s: its writer stands above us' % f)
    m = re.search(r'(?m)^(?:#|//|/\*|\s+)\s*Contains material adapted from', h)
    if m: check(m.start() < at, '%s: the credit of the adapted code stays first' % f)
    if re.search(r'NotHGM|Neon ?Tide|Whiteshark|lm3dptfy|CoreyLyu76', h): check('every other credit in this file' in h or 'keeps these lines' in h, '%s: the line asks to keep the credits of others too' % f)
for top in ('engine/sgx', 'engine/sgx161', 'engine/sgx163', 'engine/contrib', 'engine/neon', 'vendor', 'ui/vendor', 'ui/sg3d'):
    for where, dirs, names in os.walk(os.path.join(ROOT, top)):
        dirs[:] = [d for d in dirs if d != '__pycache__']
        for f in names:
            if f.endswith(N.EXT): check(LINE not in head(os.path.relpath(os.path.join(where, f), ROOT)), '%s/%s: made by others, not under our name' % (top, f))
for f in list(N.BASE) + list(N.WRITTEN): check(f in files, '%s: still there (our_name.py names it)' % f)

# 2. the papers: the terms, the README, GitHub's citation file
notice = text('NOTICE.md')
check(notice.count(LINE) == 2 and 'Copyright (C) 2026 JazzBuzz (Astra XO)' in notice, 'NOTICE.md: our line at the top and in the terms, our copyright')
for term in ('section 7(b)', 'section 7(c)', 'section 7(e)'): check(term in notice, 'NOTICE.md: the term of %s' % term)
check('CoreyLyu76/gta6-save-editor' in notice and 'Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)' in notice, 'NOTICE.md: the first version and Save Garage are credited')
if os.path.isfile(os.path.join(ROOT, 'README.md')):
    readme = text('README.md')
    check(LINE in readme and 'Using our code' in readme and 'CoreyLyu76/gta6-save-editor' in readme, 'README.md: how to use our code, our line, the first version')
if os.path.isfile(os.path.join(ROOT, 'CITATION.cff')):
    cff = text('CITATION.cff')
    check(LINE in cff and 'cff-version: 1.2.0' in cff and 'https://discord.gg/vmpcVMerAN' in cff, 'CITATION.cff: our line')

# 3. the app: the same line on About & credits, the same invite behind the Discord buttons
page = text('ui/app.js')
check(page.count("'%s'" % LINE) == 1 and 'US_LINE)' in page, 'ui/app.js: the line is on About & credits')
check("DISCORD_INVITE = 'https://discord.gg/vmpcVMerAN'" in text('engine/app.py'), 'engine/app.py: the same invite')

# 4. the tool: right place, right comment, each file's own line ends, twice = once
def put(name, t): return N.named(name, t.encode('utf-8')).decode('utf-8')
T = {'a.py': '"""Doc."""\nimport os\n', 'b.py': '#!/usr/bin/env python3\n# -*- coding: utf-8 -*-\nx = 1\n', 'c.css': '@charset "UTF-8";\n.a{color:red}\n',
     'd.html': '<!doctype html>\n<html></html>\n', 'e.bat': '@echo off\r\necho hi\r\n', 'f.sh': '#!/bin/sh\necho hi\n', 'g.js': "'use strict';\nlet a = 1;\n",
     'k.js': "'use strict';\n// Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM\n// 2026-12-10 The story of this file\nlet a = 1;\n",
     'h.ps1': 'param([string]$A)\r\nWrite-Host $A\r\n', 'i.py': '# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM\n# more of it\nx = 1\n'}
for name, t in T.items():
    out = put(name, t)
    check(LINE in out and put(name, out) == out, '%s: the line goes in once' % name)
    check(('\r\n' in t) == ('\r\n' in out) and out.count('\n') - out.count('\r\n') == (0 if '\r\n' in t else out.count('\n')), '%s: its own line ends' % name)
    check([x for x in out.splitlines() if x in t.splitlines()] == t.splitlines(), '%s: nothing else changed' % name)
check(ast.get_docstring(ast.parse(put('a.py', T['a.py']))) == 'Doc.', 'a Python file keeps its docstring')
check(put('b.py', T['b.py']).startswith('#!/usr/bin/env python3\n# -*- coding: utf-8 -*-\n# Astra'), 'the shell line and the coding line stay first')
check(put('c.css', T['c.css']).startswith('@charset "UTF-8";\n/* Astra') and put('d.html', T['d.html']).startswith('<!doctype html>\n<!-- Astra'), '@charset and the doctype stay first')
check(put('e.bat', T['e.bat']).startswith('@echo off\r\nrem Astra'), '@echo off stays first')
i = put('i.py', T['i.py']); check(i.index('NotHGM') < i.index(LINE) < i.index('x = 1') and 'every other credit in this file' in i, "another's credit stays above ours")
k = put('k.js', T['k.js']); check(k.index('NotHGM') < k.index(LINE) < k.index('2026-12-10'), 'between the credit and the story of the file')
b = N.named('ui/app.js', b"'use strict';\n").decode(); check(b.index('CoreyLyu76') < b.index(LINE), 'a file of the first version says so')
bom = N.named('j.py', b'\xef\xbb\xbfx = 1\n'); check(bom.startswith(b'\xef\xbb\xbf# Astra') and bom.count(b'\xef\xbb\xbf') == 1, 'a byte order mark stays first')
node = shutil.which('node')
if node:
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'g.js')
        with open(p, 'w', encoding='utf-8', newline='') as f: f.write(put('g.js', T['g.js']) + 'undefinedName = 1;\n')
        r = subprocess.run([node, p], capture_output=True, text=True)
        check('undefinedName is not defined' in r.stderr, "a script's 'use strict' still works under our lines")
print('%d checks, %d failed' % (n, bad)); print('OUR NAME: ' + ('OK' if not bad else 'FAILED'))
sys.exit(1 if bad else 0)
