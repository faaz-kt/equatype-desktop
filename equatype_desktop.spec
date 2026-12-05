# PyInstaller spec: Windows -> one-file dist/EquaType.exe ; Mac -> dist/EquaType.app
# Build:  pyinstaller equatype_desktop.spec   (from the repo root)
import sys

hidden = [
    "pynput.keyboard._win32", "pynput.mouse._win32",
    "pynput.keyboard._darwin", "pynput.mouse._darwin",
    "pynput.keyboard._xorg", "pynput.mouse._xorg",
    "pynput._util.win32", "pynput._util.win32_vks", "pynput._util.darwin",
]
if sys.platform == "darwin":
    hidden += ["AppKit", "HIServices", "Quartz"]     # front app, permission check (imported lazily)

a = Analysis(["run_equatype.py"], pathex=["."], datas=[("equatype_desktop/layer_map.json", "equatype_desktop")], hiddenimports=hidden,
             excludes=["pytest", "unittest"], noarchive=False)
pyz = PYZ(a.pure)

if sys.platform == "darwin":
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="EquaType", console=False)
    coll = COLLECT(exe, a.binaries, a.datas, name="EquaType")
    app = BUNDLE(coll, name="EquaType.app", bundle_identifier="com.faaz.equatype.desktop",
                 info_plist={"CFBundleName": "EquaType", "CFBundleDisplayName": "EquaType",
                             "CFBundleShortVersionString": "0.1", "NSHighResolutionCapable": True,
                             # Auto mode asks System Events which app is in front (osascript)
                             "NSAppleEventsUsageDescription":
                                 "EquaType checks which app is in front (Word or another app) to pick "
                                 "Word equations or plain text."})
else:
    exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name="EquaType", console=False)
