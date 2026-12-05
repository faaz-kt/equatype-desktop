# PyInstaller spec: Windows -> one-file dist/EquaType.exe ; Mac -> dist/EquaType.app
# Build:  pyinstaller equatype_desktop.spec   (from the repo root)
import sys

hidden = [
    "pynput.keyboard._win32", "pynput.mouse._win32",
    "pynput.keyboard._darwin", "pynput.mouse._darwin",
    "pynput.keyboard._xorg", "pynput.mouse._xorg",
]

a = Analysis(["run_equatype.py"], pathex=["."], datas=[("equatype_desktop/layer_map.json", "equatype_desktop")], hiddenimports=hidden,
             excludes=["pytest", "unittest"], noarchive=False)
pyz = PYZ(a.pure)

if sys.platform == "darwin":
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="EquaType", console=False)
    coll = COLLECT(exe, a.binaries, a.datas, name="EquaType")
    app = BUNDLE(coll, name="EquaType.app", bundle_identifier="com.faaz.equatype.desktop",
                 info_plist={"CFBundleName": "EquaType", "NSHighResolutionCapable": True})
else:
    exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name="EquaType", console=False)
