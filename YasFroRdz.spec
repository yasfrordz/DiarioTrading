# -*- mode: python ; coding: utf-8 -*-
"""Especificación PyInstaller onefile para YasFroRdz v0.19.7 (Windows 11)."""
from pathlib import Path

block_cipher = None
ROOT = Path(SPECPATH)

datas = [
    (str(ROOT / "web"), "web"),
    (str(ROOT / "YasFroRdz.ico"), "."),
    (str(ROOT / "VERSION.txt"), "."),
]

hiddenimports = ["mt5_sync"]
try:
    from PyInstaller.utils.hooks import collect_submodules
except Exception:
    collect_submodules = None

for optional_mod in ("webview", "MetaTrader5"):
    try:
        __import__(optional_mod)
        hiddenimports.append(optional_mod)
        if collect_submodules is not None:
            hiddenimports.extend(collect_submodules(optional_mod))
    except Exception:
        pass

binaries = []
# MetaTrader5 importa numpy desde codigo compilado (.pyd): PyInstaller no lo detecta solo.
try:
    __import__("MetaTrader5")
    from PyInstaller.utils.hooks import collect_all

    for pkg in ("MetaTrader5", "numpy"):
        pkg_datas, pkg_binaries, pkg_hidden = collect_all(pkg)
        datas += pkg_datas
        binaries += pkg_binaries
        hiddenimports += pkg_hidden
except ImportError:
    print("AVISO: MetaTrader5 no instalado; el .exe no podra sincronizar.")

hiddenimports = sorted(set(hiddenimports))

a = Analysis(
    [str(ROOT / "server.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="YasFroRdz",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT / "YasFroRdz.ico"),
)
