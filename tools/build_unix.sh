#!/bin/sh
# Builds the editor as an app from this source tree, on macOS or Linux (build_mac.sh and build_linux.sh call this file).
#
#   macOS   build_out/dist/GTA6SaveEditor.app  and  build_out/dist/GTA6SaveEditor-mac.zip
#   Linux   build_out/dist/GTA6SaveEditor/     and  build_out/dist/GTA6SaveEditor-linux-<cpu>.tar.gz
#
# The app is built for the system and CPU of the computer that builds it. A built app does not update itself:
# start.sh / start.command (run from source) do.
#
# DATA, HIDDEN and EXCLUDE below are the Windows build's lists (update_app.ps1), written with / and : instead of \ and ;.
# engine/test_platforms.py fails when the two differ, so a new data file can not be left out of the Mac and Linux apps.
set -eu
cd "$(dirname "$0")/.."
ROOT=$PWD
OS=$(uname -s)

DATA='
vendor:vendor
ui:ui
engine/workers:engine/workers
engine/unlocks.json:engine
LICENSE:.
NOTICE-SaveGarage:.
README.md:.
engine/neon/NOTICE.md:engine/neon
engine/neon/vehicles.json:engine/neon
engine/neon/weapons.json:engine/neon
engine/neon/garments.json:engine/neon
engine/neon/garments_extra.json:engine/neon
engine/neon/clothes_ids.json:engine/neon
engine/neon/outfit_presets.json:engine/neon
engine/neon/police_variants.json:engine/neon
engine/neon/named_outfits.json:engine/neon
engine/neon/story_looks.json:engine/neon
engine/neon/garment_families.json:engine/neon
engine/neon/wardrobe_ps5.json:engine/neon
engine/neon/standouts.json:engine/neon
engine/neon/car_parts.json:engine/neon
engine/neon/car_editor.json:engine/neon
engine/neon/car_looks.json:engine/neon
engine/neon/wraps.json:engine/neon
engine/neon/car_kept.json:engine/neon
engine/neon/car_geometry.json:engine/neon
engine/neon/car_own_more.json:engine/neon
engine/neon/car_places.json:engine/neon
engine/neon/car_names.json:engine/neon
engine/neon/stance.json:engine/neon
engine/neon/LICENSE-Apache-2.0.txt:engine/neon
engine/neon/pictures/CREDITS.txt:engine/neon/pictures
engine/neon/pictures/vehicles/*.webp:engine/neon/pictures/vehicles
engine/neon/pictures/weapons/CREDITS.txt:engine/neon/pictures/weapons
engine/neon/pictures/weapons/index.json:engine/neon/pictures/weapons
engine/neon/pictures/weapons/*.webp:engine/neon/pictures/weapons
engine/rims/rims.json:engine/rims
engine/rims/mods.json:engine/rims
engine/rims/thumbs/*.webp:engine/rims/thumbs
engine/rims/cars.json:engine/rims
engine/rims/cars/*.webp:engine/rims/cars
engine/rims/modpics.json:engine/rims
engine/rims/mods/*.webp:engine/rims/mods
engine/rims/clothes.json:engine/rims
engine/rims/clothes_items.json:engine/rims
engine/rims/clothes/*.webp:engine/rims/clothes
engine/rims/outfits.json:engine/rims
engine/rims/wear_proof.json:engine/rims
engine/rims/outfits/*.webp:engine/rims/outfits
engine/rims/tattoos.json:engine/rims
engine/rims/tattoos/CREDITS.txt:engine/rims/tattoos
engine/rims/tattoos/*.webp:engine/rims/tattoos
engine/rims/hair.json:engine/rims
engine/rims/hair/CREDITS.txt:engine/rims/hair
engine/rims/hair/*.webp:engine/rims/hair
engine/rims/shared_builds.json:engine/rims
engine/rims/shared/*.webp:engine/rims/shared
engine/standouts/CREDITS.txt:engine/standouts
engine/standouts/*.webp:engine/standouts
engine/neon_catalog_pins.json:engine
engine/tested.json:engine
engine/gun_kits.json:engine
engine/garment_names.json:engine
engine/range_medals.json:engine
NOTICE.md:.
'
HIDDEN='app money garlic qr sqlite3 ipaddress select uuid dataclasses tempfile argparse contextlib stat zipfile psutil neon_catalog neon_vehicles neon_weapons neon_outfits save_doctor sgpics'
EXCLUDE='PIL'

if [ "$OS" = "Linux" ] && ! command -v objdump >/dev/null 2>&1; then
  echo "BUILD FAILED: PyInstaller needs the program objdump. Install the package binutils (sudo apt install binutils), then build again."
  exit 1
fi

# The build installs into .venv and writes the app new. An editor that runs meanwhile (from this folder, or the app that
# was built here before) would get new files under it, so it has to be stopped first. It is looked for on the usual
# port (or GSE_PORT) and on the port that a running editor noted: in data/ here, and where a built app keeps its data.
# Any editor that answers there stops the build, also one from another folder. Without curl nothing is looked for.
ports=${GSE_PORT:-46606}
for f in data/running.json "${HOME:-}/GTA6SaveEditor/running.json" "${HOME:-}/Library/Application Support/GTA6SaveEditor/running.json"; do
  ports="$ports $(sed -n 's/.*"port": *\([0-9][0-9]*\).*/\1/p' "$f" 2>/dev/null | head -n 1)"
done
for p in $ports; do
  if command -v curl >/dev/null 2>&1 && curl -fsS -m 2 --noproxy '*' "http://127.0.0.1:$p/api/ping" 2>/dev/null | grep -q 'gta6-save-editor'; then
    echo "BUILD FAILED: the editor is running. Stop it (Ctrl + C in its window, or quit the app), then build again."
    exit 1
  fi
done

# Python 3.11 or newer, as start.sh asks: PYTHON=/path/to/python3 names one, else the first that is new enough.
new_enough() { "$1" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' >/dev/null 2>&1; }
if [ ! -x .venv/bin/python ]; then
  PY=${PYTHON:-}
  if [ -z "$PY" ]; then
    for c in python3 python3.15 python3.14 python3.13 python3.12 python3.11; do
      if command -v "$c" >/dev/null 2>&1 && new_enough "$c"; then PY=$c; break; fi
    done
  fi
  [ -n "$PY" ] || { echo "BUILD FAILED: Python 3.11 or newer was not found (PYTHON=/path/to/python3 names one)"; exit 1; }
  rm -rf .venv        # a .venv whose Python is gone (a system upgrade took it away) is made new, not patched up
  "$PY" -m venv .venv
elif [ -n "${PYTHON:-}" ]; then
  echo "Note: PYTHON is not used, because the .venv folder is there already. Delete .venv to build with another Python."
fi
new_enough .venv/bin/python || { echo "BUILD FAILED: the Python in .venv is older than 3.11. Delete the .venv folder and build again."; exit 1; }
.venv/bin/python -c 'import pip' >/dev/null 2>&1 || { echo "BUILD FAILED: the .venv folder is broken (its Python finds no pip). Delete the .venv folder and build again."; exit 1; }
.venv/bin/python -m pip install -q --disable-pip-version-check -r requirements.txt pyinstaller

set -f      # the * in DATA is for PyInstaller, not for this shell
set -- engine/main.py --name GTA6SaveEditor --windowed --onedir --noconfirm --clean \
  --distpath build_out/dist --workpath build_out/work --specpath build_out --paths "$ROOT/engine"
for d in $DATA; do
  src=${d%%:*}
  case "$src" in
    *\**) ;;
    *) [ -e "$ROOT/$src" ] || { echo "BUILD FAILED: $src is missing"; exit 1; } ;;
  esac
  set -- "$@" --add-data "$ROOT/$src:${d#*:}"
done
for m in $HIDDEN; do
  set -- "$@" --hidden-import "$m"
done
for m in $EXCLUDE; do
  set -- "$@" --exclude-module "$m"
done
set -- "$@" --collect-all cryptography
if [ "$OS" = "Darwin" ]; then
  set -- "$@" --osx-bundle-identifier io.github.coreylyu76.gta6saveeditor
fi
set +f
.venv/bin/python -m PyInstaller "$@"

if [ "$OS" = "Darwin" ]; then
  APP=build_out/dist/GTA6SaveEditor.app
  PLIST="$APP/Contents/Info.plist"
  # 界面在浏览器里，App 本身不进 Dock；再次双击会重新打开页面
  # The page is in the browser, so the app stays out of the Dock; a second double-click opens the page again.
  plutil -replace LSUIElement -bool true "$PLIST"
  plutil -replace NSLocalNetworkUsageDescription -string "Finds your PS5 and moves your save over your home network." "$PLIST"
  codesign --force --deep --sign - "$APP"
  rm -f build_out/dist/GTA6SaveEditor-mac.zip
  ditto -c -k --keepParent "$APP" build_out/dist/GTA6SaveEditor-mac.zip
  echo "Built $APP and build_out/dist/GTA6SaveEditor-mac.zip"
else
  OUT="build_out/dist/GTA6SaveEditor-linux-$(uname -m).tar.gz"
  rm -f "$OUT"
  tar -czf "$OUT" -C build_out/dist GTA6SaveEditor
  echo "Built build_out/dist/GTA6SaveEditor/ and $OUT"
fi
