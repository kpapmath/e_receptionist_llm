# 10 · Desktop kiosk

```text
Build desktop.py: a standalone desktop app around the same FastAPI app, using pywebview with the
Qt backend (PyQt6 + WebEngine).

- Start uvicorn on a free loopback port in a background thread, wait for /health, open the main
  window (--fullscreen for kiosk mode; --check tests startup without opening Qt).
- Persistent storage in data/desktop-profile. IMPORTANT: Qt WebEngine cannot run two profiles on
  the same storage folder, and pywebview creates a profile per window — so install one shared
  profile factory before windows open (share_web_profile()), otherwise the second window is blank.
- External links open in ONE reusable pop-up window (about 85% of the screen) with a "✕ Close"
  button; Esc and the kiosk idle timeout close it (/_close_popup endpoint).
- Photo viewer: when the pop-up opens a Google Images search (tbm=isch or udm=2), inject a script
  that reads full-size image URLs from the results page and shows the first one that actually loads
  at HD size (≥1280 px long side and ≥720 px short side, checked after load), else the first that
  loads; fallback: click the first result and use its large preview. Black overlay, image fitted to
  the window, source site and size at the bottom, "▦ More photos" button to reveal the results,
  "Loading photo…" text in ten languages. If everything fails, remove the overlay. Do not try to get
  past Google consent or captcha pages; the guest handles them.
- Taskbar icon: set the app id camping-louisa-guide (QGuiApplication.setDesktopFileName) before the
  window opens; GNOME/Wayland matches it to the .desktop launcher's StartupWMClass.
  The icon (web/icon.svg + 256 px PNG): a white map pin holding a Pelion sea-and-sun view plus a
  yellow speech bubble, teal background; no SVG clipPath (some renderers ignore it); legible at 48 px.
- scripts/install_desktop_launcher.sh writes ~/.local/share/applications/camping-louisa-guide.desktop
  (KIOSK=1 adds --fullscreen) with StartupWMClass=camping-louisa-guide.

ACCEPTANCE
- tests/test_desktop.py: image-search URL detection, photo script generation, --check startup.
- Manual: main window and pop-up both show content; photo opens full-size; dock shows the icon.
```
