# PyInstaller spec for the desktop app. Run through packaging/build.py, which first builds the
# runtimes (build/runtimes/bin) and stages the packaged settings and catalog (build/stage).
# One-folder bundle: starts faster than one-file and leaves the runtimes as normal executables.
import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).parent  # noqa: F821 (defined by PyInstaller)
STAGE = ROOT / "build" / "stage"
RUNTIMES = ROOT / "build" / "runtimes" / "bin"
APP_ID = "camping-louisa-guide"
APP_NAME = "Camping Louisa Guide"
EXE_SUFFIX = ".exe" if sys.platform == "win32" else ""
VERSION = os.environ.get("GUIDE_VERSION", "0.0.0")

datas = [
    (str(ROOT / "platania_guide" / "web"), "platania_guide/web"),
    (str(ROOT / "platania_guide" / "locales"), "platania_guide/locales"),
    (str(ROOT / "platania_guide" / "catalog" / "migrations"), "platania_guide/catalog/migrations"),
    (str(ROOT / "data" / "photos"), "data/photos"),
    (str(STAGE / "data" / "catalog.sqlite"), "data"),
    (str(STAGE / "config" / "settings.yaml"), "config"),
    (str(STAGE / "config" / "bundle.json"), "config"),
]
binaries = [(str(RUNTIMES / f"llama-server{EXE_SUFFIX}"), "bin"), (str(RUNTIMES / f"whisper-cli{EXE_SUFFIX}"), "bin")]

# uvicorn loads the app from a string ("platania_guide.app:create_app"), which PyInstaller cannot follow.
hiddenimports = (collect_submodules("platania_guide") + collect_submodules("uvicorn")
                 + ["webview.platforms.qt", "qtpy", "PyQt6.QtWebEngineWidgets", "PyQt6.QtWebChannel"])

a = Analysis(  # noqa: F821
    [str(ROOT / "desktop.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    # Only the Qt backend of pywebview is used (desktop.py starts it with gui="qt").
    excludes=["webview.platforms.gtk", "webview.platforms.cocoa", "webview.platforms.winforms",
              "webview.platforms.edgechromium", "webview.platforms.mshtml", "webview.platforms.cef",
              "webview.platforms.android", "clr", "clr_loader", "pythonnet", "gi", "PyQt5", "PySide2", "PySide6",
              "tkinter", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)  # noqa: F821
exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_ID,
    console=False,
    icon=str(STAGE / ("icon.icns" if sys.platform == "darwin" else "icon.ico")),
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name=APP_ID, upx=False)  # noqa: F821

if sys.platform == "darwin":
    app = BUNDLE(  # noqa: F821
        coll,
        name=f"{APP_NAME}.app",
        icon=str(STAGE / "icon.icns"),
        bundle_identifier="io.github.kpapmath.camping-louisa-guide",
        version=VERSION,
        info_plist={
            "CFBundleName": APP_NAME,
            "CFBundleDisplayName": APP_NAME,
            "CFBundleShortVersionString": VERSION,
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "12.0",
            "NSMicrophoneUsageDescription": "The guide listens when you tap the microphone to ask a question.",
        },
    )
