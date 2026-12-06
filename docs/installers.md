# Installers

The desktop app can be packaged as a normal installer for Ubuntu, macOS and Windows. Guests and staff then install it like any other app: no Python, terminal or build tools on the guide computer.

| System | Package | Installs to | Data folder |
| --- | --- | --- | --- |
| Ubuntu 24.04+ (x86-64) | `camping-louisa-guide_<version>_amd64.deb` | `/opt/camping-louisa-guide` | `~/.local/share/camping-louisa-guide` |
| macOS 12+ (Apple silicon) | `Camping-Louisa-Guide-<version>-arm64.dmg` | `/Applications/Camping Louisa Guide.app` | `~/Library/Application Support/Camping Louisa Guide` |
| Windows 10/11 (x64) | `Camping-Louisa-Guide-<version>-setup.exe` | `%LOCALAPPDATA%\Programs\Camping Louisa Guide` (or Program Files for all users) | `%LOCALAPPDATA%\Camping Louisa Guide` |

## What a package contains

- The desktop app (`desktop.py`) with its own Python, Qt and web engine.
- The catalog snapshot (`data/catalog.sqlite`) and photos from the build machine.
- Settings from `config/settings.yaml`, adjusted for the installed layout.
- Portable `llama-server` and `whisper-cli` builds at the tags pinned in `scripts/versions.env` (CPU with AVX2 on x86-64; Metal on Apple silicon).

The package does not contain:

- **Model weights** (Qwen3 4B and Whisper base, about 2.5 GB). On first start the app downloads them into the data folder, in the background. The download resumes if it is interrupted. Until it finishes, the guide answers with its keyword extractor and the microphone stays off. For an offline machine, copy `models/llm/Qwen3-4B-Q4_K_M.gguf` and `models/whisper/ggml-base.bin` from a set-up checkout into the same paths under the data folder. Set `PLATANIA_GUIDE_NO_DOWNLOAD=1` to stop it from trying to download.
- **Routing (Valhalla).** Journeys from the camp are precomputed in the catalog. Routed directions between other places and timed legs need a Valhalla server on `127.0.0.1:8002`, for example `scripts/valhalla.sh serve` with Docker. Without one, the guide shows labelled straight-line distances.

## First start

1. Install the package:
   - Ubuntu: `sudo apt install ./camping-louisa-guide_<version>_amd64.deb`
   - macOS: open the `.dmg` and drag the app to Applications
   - Windows: run the setup
2. Start **Camping Louisa Guide**. The first time, the app asks for an admin password, which the ⚙ panel needs. You can cancel; it asks again on the next start.
3. Leave the app open until the model download finishes. Check progress in ⚙ → Logs, or in `data/logs/guide.log` under the data folder.

To change the admin password later:

- Ubuntu: right-click the launcher and choose **Set admin password**
- Windows: use the Start menu entry **Set admin password**
- macOS: run `"/Applications/Camping Louisa Guide.app/Contents/MacOS/camping-louisa-guide" --set-admin-password` in Terminal

### Guest kiosk

- Ubuntu: use the **Camping Louisa Guide (kiosk)** launcher.
- Windows: use the **Camping Louisa Guide (kiosk)** Start menu entry. The setup can also add it to sign-in startup.
- macOS: run the app with `--fullscreen`.

### Unsigned builds

The packages are not signed with a publisher certificate.

- **macOS:** the first time, right-click the app, choose **Open**, then confirm. Or allow it in System Settings → Privacy & Security. To sign with a Developer ID, set `MACOS_SIGN_IDENTITY` before building, then notarize the `.dmg` with `xcrun notarytool`.
- **Windows:** SmartScreen may warn about an unknown publisher. Choose **More info** → **Run anyway**.

### Changing settings or the catalog on an installed machine

Files in the data folder take precedence over the app's own copies with the same relative path.

- **Settings:** copy the app's `config/settings.yaml` to `<data folder>/config/settings.yaml` and edit the copy. The installed app's own copy is in `_internal/config/` (Linux and Windows) or `Contents/Resources/config/` (macOS).
- **Catalog:** put a newer `catalog.sqlite` in `<data folder>/data/`.

Restart the app after either change.

## Build the packages

Build each package on its own system. PyInstaller cannot cross-compile.

### With GitHub Actions (all three)

`.github/workflows/installers.yml` builds on Ubuntu 24.04, macOS 15 (Apple silicon) and Windows Server 2025.

- To build: in the GitHub repository, open **Actions → installers → Run workflow**. Download the packages from the run's artifacts.
- To publish a release: push a tag such as `v0.2.0`. The workflow attaches the packages to the GitHub release of that tag.

The Actions build uses the development seed catalog. For a reviewed catalog, build locally or commit the reviewed snapshot workflow first. [Catalog workflow](data-refresh.md)

### On one machine

You need:

- Python 3.12+ with the app's requirements
- Git, CMake and a C++ compiler:
  - Ubuntu: `build-essential cmake`
  - macOS: Xcode command line tools plus `brew install cmake`
  - Windows: Visual Studio 2022 Build Tools with "Desktop development with C++"
- On Windows, also Inno Setup 6: `winget install JRSoftware.InnoSetup`

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -r requirements-desktop.txt -r packaging/requirements-build.txt
.venv/bin/python packaging/build.py all
```

On Windows, use `.venv\Scripts\python` instead.

The script runs three steps. You can run any of them on its own:

| Step | Command | Output |
| --- | --- | --- |
| Runtimes | `packaging/build.py runtimes` | `build/runtimes/bin/` |
| App bundle | `packaging/build.py app` | `build/pyinstaller/`. Ends by running the frozen app's `--check`. |
| Package | `packaging/build.py package` | `dist/` |

The runtimes step reuses `vendor/llama.cpp` and `vendor/whisper.cpp` when they are checked out at the pinned tags. It builds them separately, so your development builds are left alone.

The build uses the catalog in `data/catalog.sqlite` and the photos in `data/photos/`. Rebuild or publish the reviewed catalog before packaging. The version number comes from `pyproject.toml`.

**Ubuntu compatibility:** a `.deb` runs on the Ubuntu release it was built on and on later releases, because of the glibc version. To support older releases, build on the oldest one.

### Licences

- The packages bundle PyQt6 and Qt WebEngine. PyQt6 is GPL v3 unless you hold a commercial licence, so the distributed app falls under GPL v3 terms.
- llama.cpp and whisper.cpp are MIT.
- The downloaded Qwen3 weights are Apache 2.0, and Whisper's are MIT.
- Record these in the [release checklist](release-checklist.md) together with the catalog and photo terms.
