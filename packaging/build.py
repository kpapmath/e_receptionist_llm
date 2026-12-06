#!/usr/bin/env python3
"""Build the installable desktop package for the current operating system.

    python packaging/build.py all         # runtimes + app + package (the usual command)
    python packaging/build.py runtimes    # portable llama-server and whisper-cli only
    python packaging/build.py app         # PyInstaller bundle only (needs the runtimes)
    python packaging/build.py package     # wrap the bundle: .deb, .dmg or Windows setup .exe

Run it on the system you are packaging for (PyInstaller does not cross-compile), from a
virtual environment with requirements.txt, requirements-desktop.txt and
packaging/requirements-build.txt installed. Outputs go to dist/; work files to build/.

    Ubuntu   dist/camping-louisa-guide_<version>_amd64.deb    (needs dpkg-deb)
    macOS    dist/Camping-Louisa-Guide-<version>-<arch>.dmg   (needs hdiutil, Xcode tools)
    Windows  dist/Camping-Louisa-Guide-<version>-setup.exe    (needs Inno Setup 6 / iscc)

The package holds the app, the catalog, photos and the language-model and speech runtimes.
Model weights (about 2.5 GB) are downloaded on first start into the user's data folder, or
copied there by hand for an offline install; see docs/installers.md.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "packaging"
BUILD = ROOT / "build"
DIST = ROOT / "dist"
RUNTIME_BIN = BUILD / "runtimes" / "bin"
STAGE = BUILD / "stage"  # generated files the PyInstaller spec picks up

APP_ID = "camping-louisa-guide"
APP_NAME = "Camping Louisa Guide"
WINDOWS = sys.platform == "win32"
MACOS = sys.platform == "darwin"
LINUX = sys.platform.startswith("linux")
EXE = ".exe" if WINDOWS else ""


def run(cmd: list, **kw) -> None:
    print("+", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], check=True, **kw)


def version() -> str:
    with open(ROOT / "pyproject.toml", "rb") as fh:
        return tomllib.load(fh)["project"]["version"]


def pins() -> dict[str, str]:
    """Read scripts/versions.env (shell syntax: NAME="${NAME:-value}" or NAME="value")."""
    out = {}
    for line in (ROOT / "scripts" / "versions.env").read_text(encoding="utf-8").splitlines():
        m = re.match(r'^([A-Z_]+)="(?:\$\{[A-Z_]+:-)?([^"}]*)\}?"', line.strip())
        if m:
            out[m[1]] = os.environ.get(m[1], m[2])
    return out


def arch() -> str:
    m = platform.machine().lower()
    return {"x86_64": "x86_64", "amd64": "x86_64", "arm64": "arm64", "aarch64": "arm64"}.get(m, m)


# ---------------------------------------------------------------- runtimes

def _source(name: str, url: str, tag: str) -> Path:
    """A checkout of `tag`: the developer's vendor/ copy if it is at that tag, else a fresh clone."""
    vendor = ROOT / "vendor" / name
    if (vendor / ".git").exists():
        r = subprocess.run(["git", "-C", str(vendor), "describe", "--tags", "--exact-match"],
                           capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip() == tag:
            return vendor
    src = BUILD / "src" / name
    if not (src / ".git").exists():
        src.parent.mkdir(parents=True, exist_ok=True)
        run(["git", "clone", "--depth", "1", "--branch", tag, url, src])
    return src


def _portable_flags() -> list[str]:
    """Static, CPU-portable builds: no OpenMP/CURL runtime libraries, no tuning for the build machine."""
    flags = ["-DCMAKE_BUILD_TYPE=Release", "-DBUILD_SHARED_LIBS=OFF", "-DGGML_NATIVE=OFF",
             "-DGGML_OPENMP=OFF", "-DGGML_CCACHE=OFF"]
    if arch() == "x86_64":
        # Any x86-64 CPU from about 2013 on (Intel Haswell, AMD Excavator / Zen).
        flags += ["-DGGML_AVX=ON", "-DGGML_AVX2=ON", "-DGGML_FMA=ON", "-DGGML_F16C=ON"]
        if MACOS:
            flags += ["-DGGML_METAL=OFF"]  # Intel Macs: CPU only, as in scripts/setup_macos.sh
    if MACOS:
        flags += [f"-DCMAKE_OSX_DEPLOYMENT_TARGET={os.environ.get('MACOSX_DEPLOYMENT_TARGET', '12.0')}"]
    if WINDOWS:
        flags += ["-DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded"]  # no VC++ redistributable needed
    return flags


def _build(src: Path, name: str, target: str, extra: list[str]) -> Path:
    out = BUILD / "runtimes" / name
    run(["cmake", "-S", src, "-B", out, *_portable_flags(), *extra])
    run(["cmake", "--build", out, "--config", "Release", "-j", str(os.cpu_count() or 2), "--target", target])
    for cand in (out / "bin" / f"{target}{EXE}", out / "bin" / "Release" / f"{target}{EXE}"):
        if cand.exists():
            return cand
    raise SystemExit(f"{target} was not produced under {out}")


def build_runtimes() -> None:
    p = pins()
    RUNTIME_BIN.mkdir(parents=True, exist_ok=True)
    llama = _source("llama.cpp", "https://github.com/ggml-org/llama.cpp", p["LLAMA_CPP_TAG"])
    server = _build(llama, "llama.cpp", "llama-server",
                    ["-DLLAMA_CURL=OFF", "-DLLAMA_OPENSSL=OFF", "-DLLAMA_USE_PREBUILT_UI=OFF",
                     "-DLLAMA_BUILD_TESTS=OFF", "-DLLAMA_BUILD_EXAMPLES=OFF"])
    whisper = _source("whisper.cpp", "https://github.com/ggml-org/whisper.cpp", p["WHISPER_CPP_TAG"])
    cli = _build(whisper, "whisper.cpp", "whisper-cli",
                 ["-DWHISPER_BUILD_TESTS=OFF", "-DWHISPER_SDL2=OFF", "-DWHISPER_CURL=OFF"])
    for f in (server, cli):
        shutil.copy2(f, RUNTIME_BIN / f.name)
    # Smoke test: both must start on this machine without the build tree.
    for f in ("llama-server", "whisper-cli"):
        r = subprocess.run([RUNTIME_BIN / f"{f}{EXE}", "--help"], capture_output=True, text=True)
        if r.returncode not in (0, 1):
            raise SystemExit(f"{f} --help failed ({r.returncode}): {r.stderr[-400:]}")
    if LINUX:
        run(["ldd", RUNTIME_BIN / "llama-server", RUNTIME_BIN / "whisper-cli"])
    print(f"Runtimes in {RUNTIME_BIN}")


# ---------------------------------------------------------------- app bundle

def stage_files() -> None:
    """Packaged settings, bundle manifest, catalog snapshot and icons for the PyInstaller spec."""
    if STAGE.exists():
        shutil.rmtree(STAGE)
    (STAGE / "config").mkdir(parents=True)
    p = pins()

    settings = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    settings["speech"]["stt"]["binary"] = f"bin/whisper-cli{EXE}"
    settings["speech"]["stt"]["model"] = f"models/whisper/ggml-{p['WHISPER_MODEL']}.bin"
    header = ("# Settings shipped with the installed app. To change them, copy this file to\n"
              "# <data folder>/config/settings.yaml and edit the copy: it takes precedence.\n"
              "# Relative paths are looked up in the data folder first, then in the app.\n")
    (STAGE / "config" / "settings.yaml").write_text(
        header + yaml.safe_dump(settings, allow_unicode=True, sort_keys=False), encoding="utf-8")

    manifest = {
        "version": version(),
        "llama_cpp": p["LLAMA_CPP_TAG"],
        "whisper_cpp": p["WHISPER_CPP_TAG"],
        "models": [
            {"path": f"models/llm/{p['LLM_FILE']}",
             "url": f"https://huggingface.co/{p['LLM_REPO']}/resolve/main/{p['LLM_FILE']}"},
            {"path": f"models/whisper/ggml-{p['WHISPER_MODEL']}.bin",
             "url": f"https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-{p['WHISPER_MODEL']}.bin"},
        ],
    }
    (STAGE / "config" / "bundle.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    catalog = ROOT / "data" / "catalog.sqlite"
    if not catalog.exists():
        run([sys.executable, ROOT / "scripts" / "build_catalog.py", ROOT / "data" / "seed" / "places.yaml",
             "--allow-unverified"])
    (STAGE / "data").mkdir()
    shutil.copy2(catalog, STAGE / "data" / "catalog.sqlite")

    from PIL import Image  # packaging/requirements-build.txt

    icon = Image.open(ROOT / "platania_guide" / "web" / "icon.png")
    icon.save(STAGE / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    if MACOS:
        icon.resize((512, 512), Image.LANCZOS).save(STAGE / "icon.icns")


def build_app() -> None:
    for f in ("llama-server", "whisper-cli"):
        if not (RUNTIME_BIN / f"{f}{EXE}").exists():
            raise SystemExit(f"{RUNTIME_BIN / f}{EXE} missing: run `python packaging/build.py runtimes` first")
    stage_files()
    env = {**os.environ, "GUIDE_VERSION": version()}
    run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--distpath", BUILD / "pyinstaller",
         "--workpath", BUILD / "pyinstaller-work", PKG / "guide.spec"], env=env)
    exe = (BUILD / "pyinstaller" / f"{APP_NAME}.app" / "Contents" / "MacOS" / APP_ID if MACOS
           else BUILD / "pyinstaller" / APP_ID / f"{APP_ID}{EXE}")
    # The frozen app must start its server and answer /health (no window).
    run([exe, "--check"], env={**os.environ, "PLATANIA_GUIDE_DATA": str(BUILD / "check-data")})


# ---------------------------------------------------------------- platform packages

def package_deb() -> Path:
    ver = version()
    root = BUILD / "deb" / APP_ID
    if root.parent.exists():
        shutil.rmtree(root.parent)
    opt = root / "opt" / APP_ID
    shutil.copytree(BUILD / "pyinstaller" / APP_ID, opt, symlinks=True)
    (root / "usr" / "bin").mkdir(parents=True)
    os.symlink(f"/opt/{APP_ID}/{APP_ID}", root / "usr" / "bin" / APP_ID)
    apps = root / "usr" / "share" / "applications"
    apps.mkdir(parents=True)
    for src in (PKG / "linux").glob("*.desktop"):
        shutil.copy2(src, apps / src.name)
    icons = root / "usr" / "share" / "icons" / "hicolor" / "256x256" / "apps"
    icons.mkdir(parents=True)
    shutil.copy2(ROOT / "platania_guide" / "web" / "icon.png", icons / f"{APP_ID}.png")
    debian = root / "DEBIAN"
    debian.mkdir()
    size_kb = sum(f.stat().st_size for f in root.rglob("*") if f.is_file() and not f.is_symlink()) // 1024
    control = (PKG / "linux" / "control").read_text(encoding="utf-8")
    control = control.replace("@VERSION@", ver).replace("@SIZE@", str(size_kb))
    (debian / "control").write_text(control, encoding="utf-8")
    for script in ("postinst", "postrm"):
        shutil.copy2(PKG / "linux" / script, debian / script)
        (debian / script).chmod(0o755)
    DIST.mkdir(exist_ok=True)
    out = DIST / f"{APP_ID}_{ver}_amd64.deb"
    run(["dpkg-deb", "--root-owner-group", "-Zxz", "--build", root, out])
    return out


def package_dmg() -> Path:
    ver = version()
    app = BUILD / "pyinstaller" / f"{APP_NAME}.app"
    # Ad-hoc signature: required on Apple silicon. Without a Developer ID it still needs
    # right-click > Open on first launch (see docs/installers.md).
    identity = os.environ.get("MACOS_SIGN_IDENTITY", "-")
    run(["codesign", "--force", "--deep", "--sign", identity, "--entitlements",
         PKG / "macos" / "entitlements.plist", "--options", "runtime", app])
    stage = BUILD / "dmg"
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)
    run(["ditto", app, stage / app.name])
    os.symlink("/Applications", stage / "Applications")
    DIST.mkdir(exist_ok=True)
    out = DIST / f"Camping-Louisa-Guide-{ver}-{arch()}.dmg"
    out.unlink(missing_ok=True)
    run(["hdiutil", "create", "-volname", APP_NAME, "-srcfolder", stage, "-ov", "-format", "UDZO", out])
    return out


def package_windows() -> Path:
    iscc = shutil.which("iscc") or next(
        (p for p in (Path(os.environ.get(v, "")) / "Inno Setup 6" / "ISCC.exe"
                     for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"))
         if p.exists()), None)
    if not iscc:
        raise SystemExit("Inno Setup 6 not found: install it (winget install JRSoftware.InnoSetup)")
    DIST.mkdir(exist_ok=True)
    run([iscc, f"/DAppVersion={version()}", f"/DSourceDir={BUILD / 'pyinstaller' / APP_ID}",
         f"/DIconFile={STAGE / 'icon.ico'}", f"/DOutputDir={DIST}", PKG / "windows" / "installer.iss"])
    return DIST / f"Camping-Louisa-Guide-{version()}-setup.exe"


def package() -> None:
    out = package_deb() if LINUX else package_dmg() if MACOS else package_windows()
    print(f"\nPackage: {out} ({out.stat().st_size / 1e6:.0f} MB)")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["all", "runtimes", "app", "package"])
    step = ap.parse_args().step
    if step in ("all", "runtimes"):
        build_runtimes()
    if step in ("all", "app"):
        build_app()
    if step in ("all", "package"):
        package()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
