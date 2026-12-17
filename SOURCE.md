# Source code of each release

The GTA app on the [Releases](https://github.com/jazzbuzz/astraxo-gta6-save-editor/releases) page carries the free
editor in its `editor` folder. This table says which source each one is built from. Build it yourself with
`tools/build_editor.ps1 -Kind free` (Windows, Python 3.13, PyInstaller); `tools/compare_build.py` checks a build
against its source.

| GTA app release | Free editor inside | Source (tag or commit) | Checked |
|---|---|---|---|
| v2.0.1 | 2.0.1 | tag `source-2.0.1` | built from it |
| v2.0.0 | 2.0.0 | tag `source-2.0.0` | built from it |
| v1.6.96 | 1.2.8 | tag `source-1.2.8` | built from it |
| v1.6.95 | 1.2.7 | tag `source-1.2.7` | built from it |
| v1.6.93 | 1.2.6 | tag `source-1.2.6` | built from it |
| v1.6.92 | 1.2.5 | tag `source-1.2.5` | built from it |
| v1.6.91 | 1.2.4 | tag `source-1.2.4` | built from it |
| v1.6.90 | 1.2.3 | tag `source-1.2.3` | built from it |
| v1.6.88 | 1.2.2 | tag `source-1.2.2` | built from it |
| v1.6.87 | 1.2.1 | tag `source-1.2.1` | built from it |
| v1.6.86 | 1.2.0 | tag `source-1.2.0` | built from it |
| v1.6.84 | 1.1.1 | tag `source-1.1.1` | built from it |
| v1.6.83 | 1.1.0 | tag `source-1.1.0` | built from it |
| v1.6.82 | 1.0.9 | tag `source-1.0.9` | built from it |
| v1.6.81 | 1.0.7 | tag `source-1.0.7` | built from it |
| v1.6.80 | 1.0.6 | tag `source-1.0.6` | built from it |
| v1.6.79 | 1.0.5 | tag `source-1.0.5` | built from it |
| v1.6.78 | 1.0.4 | tag `source-1.0.4` | built from it |
| v1.6.77 | 1.0.3 | tag `source-1.0.3` | built from it |
| v1.6.76 | 1.0.2 | tag `source-1.0.2` | built from it |
| v1.6.75 | 1.0.1 | tag `source-1.0.1` | built from it |
| v1.6.74 | 1.0.0 | tag `source-1.0.0` | built from it |
| v1.6.73 | 0.9.9 | tag `source-0.9.9` | built from it |
| v1.6.72 | 0.9.8 | tag `source-0.9.8` | built from it |
| v1.6.71 | 0.9.7 | tag `source-0.9.7` | built from it |
| v1.6.70 | 0.9.6 | tag `source-0.9.6` | built from it |
| v1.6.69 | 0.9.5 | tag `source-0.9.5` | built from it |
| v1.6.68 | 0.9.4 | tag `source-0.9.4` | built from it |
| v1.6.67 | 0.9.3 | tag `source-0.9.3` | built from it |
| v1.6.66 | 0.9.2 | tag `source-0.9.2` | built from it |
| v1.6.65 | 0.9.1 | tag `source-0.9.1` | built from it |
| v1.6.64 | 0.9.0 | tag `source-0.9.0` | built from it |
| v1.6.63 | 0.8.7 | tag `source-0.8.7` | built from it |
| v1.6.62 | 0.8.6 | tag `source-0.8.6` | built from it |
| v1.6.61 | 0.8.5 | tag `source-0.8.5` | built from it |
| v1.6.60 | 0.8.2 | tag `source-0.8.2` | built from it |
| v1.6.59 | 0.8.1 | tag `source-0.8.1` | built from it |
| v1.6.58 | 0.8.0 | tag `source-0.8.0` | built from it |
| v1.6.57 | 0.7.9 | tag `source-0.7.9` | built from it |
| v1.6.56 | 0.7.8 | tag `source-0.7.8` | built from it |
| v1.6.55 | 0.7.7 | tag `source-0.7.7` | built from it |
| v1.6.54 | 0.7.6 | tag `source-0.7.6` | built from it |
| v1.6.53 | 0.7.5 | tag `source-0.7.5` | built from it (same editor as v1.6.52) |
| v1.6.52 | 0.7.5 | tag `source-0.7.5` | built from it |
| v1.6.51 | 0.7.4 | tag `source-0.7.4` | built from it |
| v1.6.50 | 0.7.2 | tag `source-0.7.2` (commit 7a1109e) | every engine module and data file identical (`tools/compare_build.py`) |
| v1.6.49 | 0.7.1 | closest: tag `source-0.7.2` | see note 1 |
| v1.6.48 | 0.6.7 | commit ce1d68c | every engine module identical; 75 weapon pictures and `engine/rims/outfits.json` were added later, in 7a1109e |
| v1.6.46 | 0.6.7 | commit ce1d68c | same as v1.6.48 |
| v1.6.45 | 0.6.7 | commit ce1d68c | same as v1.6.48 |
| v1.6.44 | none (the app only) | | see note 2 |
| v1.6.42 | none (the app only) | | see note 2 |

1. v1.6.49 (editor 0.7.1) was replaced by v1.6.50 (editor 0.7.2) the same day. Two of its files (`engine/app.py` and
   `engine/community.py`) were not kept exactly as built; every other file is the same as in `source-0.7.2`. Please use
   v1.6.50 or later, whose source is complete.
2. v1.6.42 and v1.6.44 hold only the GTA app, no editor. The editor they downloaded after sign-in was
   Astra XO's account editor, built from the same code as this repository plus the account modules (save limits,
   members). Anyone who got it can ask for its full source on [Discord](https://discord.gg/vmpcVMerAN).

Save Garage material is used under GPL-3.0 with the additional terms in [NOTICE-SaveGarage](NOTICE-SaveGarage).
Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
