"""Camping Louisa guide as a standalone desktop app: python desktop.py

Runs the guide inside the app (on a private local port) and shows it in its own native window,
without a browser. Options:

    python desktop.py               # normal window
    python desktop.py --fullscreen  # kiosk: full screen, for a reception or guest screen
    python desktop.py --check       # start the guide, check it answers, exit (no window)
    python desktop.py --set-admin-password   # set the admin password in a dialog, then exit

In a source checkout the language model (llama-server) and routing (Valhalla) stay separate
services; if they are not running the app still works with its built-in fallbacks. The installed
app (packaging/build.py) downloads its model and starts llama-server itself (platania_guide/bundled.py).
"""

from __future__ import annotations

import argparse
import logging
import socket
import sys
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

import uvicorn

from platania_guide.config import DATA_ROOT, FROZEN, PROJECT_ROOT, get_settings

PROFILE_DIR = DATA_ROOT / "data" / "desktop-profile"  # remembers the guest's language between runs
ICON = PROJECT_ROOT / "platania_guide" / "web" / "icon.png"
MIN_PASSWORD = 8  # as scripts/set_admin_password.py
# Must match the launcher file name (scripts/install_desktop_launcher.sh): on Wayland the taskbar
# shows the icon of the .desktop file whose name equals the window's app id, not the window's icon.
APP_ID = "camping-louisa-guide"


class AppApi:
    """Called from the page (window.pywebview.api): outside pages in a pop-up window; closing the app (admin)."""

    def __init__(self, base_url: str = ""):
        self.base_url = base_url

    def quit_app(self, token: str) -> bool:
        """Close every window (ending the app) if `token` is a valid admin session on the built-in guide."""
        import webview

        if not isinstance(token, str) or not token:
            return False
        req = urllib.request.Request(f"{self.base_url}/api/admin/settings",
                                     headers={"Authorization": f"Bearer {token}"})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                if r.status != 200:
                    return False
        except OSError:  # 401 for a wrong or expired token, or the guide is not answering
            return False
        for w in list(webview.windows):
            w.destroy()
        return True

    popup = None
    close_label = "✕ Close"
    idle_minutes = 5.0
    photo_labels: dict = {}

    def open_popup(self, url: str, title: str = "", close_label: str = "", idle_minutes: float = 5,
                   photo_labels: dict | None = None) -> bool:
        """Show an outside page (photos, Google Maps, sources) in a pop-up window over the guide.

        One pop-up is reused: the next link loads in it. Its "✕ Close" button and Esc close it.
        A Google Images search opens on its first HD photo, filling the window (see PHOTO_JS)."""
        import webview

        if not isinstance(url, str) or not url.startswith(("https://", "http://")):
            return False
        self.close_label = (close_label or "✕ Close")[:60]
        self.idle_minutes = float(idle_minutes or 0)
        labels = photo_labels if isinstance(photo_labels, dict) else {}
        self.photo_labels = {k: str(labels.get(k) or default)[:60] for k, default in
                             (("loading", "Loading photo…"), ("more", "▦ More photos"))}
        title = (title or "")[:80] or "Camping Louisa Guide"
        if self.popup is not None:
            self.popup.load_url(url)
            self.popup.set_title(title)
            self.popup.show()
            return True
        screen = webview.screens[0] if webview.screens else None
        width = int(screen.width * 0.85) if screen else 1000
        height = int(screen.height * 0.85) if screen else 760
        self.popup = webview.create_window(title, url, width=width, height=height, on_top=True, js_api=self)
        self.popup.events.closed += self._popup_closed
        attach_overlay(self.popup, self, self.base_url)
        return True

    def _popup_closed(self, *_args) -> None:
        self.popup = None

    def close_popup(self) -> None:
        if self.popup is not None:
            popup, self.popup = self.popup, None
            popup.destroy()


# Injected into every outside page (Google Images, Maps, sources) shown in the pop-up: a large
# "✕ Close" button, Esc to close, and the kiosk idle timeout. DOM calls only (Google pages
# enforce Trusted Types, which forbids innerHTML).
OVERLAY_JS = """
(function () {
  if (document.getElementById('guide-back-btn')) return;
  var base = %(base)s, label = %(label)s, idleMs = %(idle)s;
  function back() { location.href = base + '/_close_popup'; }
  var b = document.createElement('button');
  b.id = 'guide-back-btn';
  b.textContent = label;
  b.setAttribute('style', 'position:fixed;top:12px;right:12px;z-index:2147483647;padding:14px 22px;' +
    'font:600 18px system-ui,sans-serif;color:#fff;background:#1d6b72;border:0;border-radius:999px;' +
    'box-shadow:0 2px 10px rgba(0,0,0,.35);cursor:pointer');
  b.addEventListener('click', back);
  (document.body || document.documentElement).appendChild(b);
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') back(); }, true);
  if (idleMs > 0) {
    var last = Date.now();
    ['pointerdown', 'keydown', 'wheel', 'touchstart'].forEach(function (ev) {
      document.addEventListener(ev, function () { last = Date.now(); }, {passive: true, capture: true});
    });
    setInterval(function () { if (Date.now() - last > idleMs) back(); }, 15000);
  }
})();
"""


# Injected into a Google Images results page in the pop-up: show the first HD photo (long side at
# least 1280 px, short side at least 720 px, measured after it loads) over the whole window; if
# none of the first results is HD, the first photo that loads. The photo addresses come from the
# data Google embeds in the page ([url, height, width] lists), which survives layout changes
# better than CSS classes; if none are found, it clicks the first result and takes the large
# preview Google opens. If both fail, the overlay goes away and the results stay. "More photos"
# shows the results. DOM calls only (Trusted Types).
PHOTO_JS = r"""
(function () {
  if (window.__guidePhoto) return;
  window.__guidePhoto = true;
  var L = __LABELS__;
  var MIN_LONG = 1280, MIN_SHORT = 720;
  var started = Date.now();
  var ov = document.createElement('div');
  ov.id = 'guide-photo';
  ov.setAttribute('style', 'position:fixed;inset:0;z-index:2147483646;background:#000;display:flex;' +
    'align-items:center;justify-content:center;flex-direction:column');
  var msg = document.createElement('div');
  msg.textContent = L.loading;
  msg.setAttribute('style', 'color:#ddd;font:500 22px system-ui,sans-serif');
  ov.appendChild(msg);
  (document.body || document.documentElement).appendChild(ov);

  function dismiss() { ov.remove(); }
  function isHd(w, h) { return Math.max(w, h) >= MIN_LONG && Math.min(w, h) >= MIN_SHORT; }
  function isGoogle(u) { return /encrypted-tbn|gstatic\.com|^https?:\/\/([^\/]*\.)?google\.[a-z.]+\//.test(u); }

  function fromPageData() {
    var text = '';
    for (var i = 0; i < document.scripts.length; i++) text += document.scripts[i].textContent + '\n';
    var re = /\["(https?:\/\/[^"]{8,2000}?)",\s*(\d{2,5}),\s*(\d{2,5})\]/g, m, seen = {}, out = [];
    while ((m = re.exec(text)) && out.length < 60) {
      var src = m[1];
      try { src = JSON.parse('"' + src + '"'); } catch (e) { continue; }
      if (isGoogle(src) || seen[src]) continue;
      seen[src] = true;
      out.push({src: src, w: +m[3], h: +m[2]});
    }
    return out;
  }

  function load(src) {
    return new Promise(function (resolve) {
      var img = new Image(), done = false;
      function finish(v) { if (!done) { done = true; resolve(v); } }
      img.onload = function () { finish(img.naturalWidth ? {src: src, w: img.naturalWidth, h: img.naturalHeight} : null); };
      img.onerror = function () { finish(null); };
      setTimeout(function () { finish(null); }, 6000);
      img.referrerPolicy = 'no-referrer';
      img.src = src;
    });
  }

  async function pick(cands) {
    var first = null;
    var hd = cands.filter(function (c) { return isHd(c.w, c.h); }).slice(0, 8);
    for (var i = 0; i < hd.length; i++) {
      var r = await load(hd[i].src);
      if (r && isHd(r.w, r.h)) return r;
      if (r && !first) first = r;
    }
    for (var j = 0; j < Math.min(cands.length, 5) && !first; j++) first = await load(cands[j].src);
    return first;
  }

  function show(r) {
    while (ov.firstChild) ov.removeChild(ov.firstChild);
    var img = document.createElement('img');
    img.referrerPolicy = 'no-referrer';
    img.src = r.src;
    img.alt = '';
    img.setAttribute('style', 'flex:1;min-height:0;width:100%;object-fit:contain');
    var bar = document.createElement('div');
    bar.setAttribute('style', 'display:flex;gap:16px;align-items:center;justify-content:space-between;' +
      'width:100%;box-sizing:border-box;padding:10px 16px;color:#bbb;font:14px system-ui,sans-serif');
    var cap = document.createElement('span');
    var host = '';
    try { host = new URL(r.src).hostname.replace(/^www\./, ''); } catch (e) { /* keep empty */ }
    cap.textContent = host + ' · ' + r.w + '×' + r.h;
    var more = document.createElement('button');
    more.textContent = L.more;
    more.setAttribute('style', 'padding:10px 18px;font:600 16px system-ui,sans-serif;color:#fff;' +
      'background:#333;border:0;border-radius:999px;cursor:pointer');
    more.addEventListener('click', dismiss);
    bar.append(cap, more);
    ov.append(img, bar);
  }

  function firstThumb() {
    var root = document.querySelector('#search, #islrg, [role="main"]') || document.body;
    var imgs = root.querySelectorAll('img');
    for (var i = 0; i < imgs.length; i++) {
      var im = imgs[i], s = im.currentSrc || im.src || '';
      if (ov.contains(im)) continue;
      if ((s.indexOf('data:image/') === 0 || /encrypted-tbn/.test(s)) && im.getBoundingClientRect().width >= 60) return im;
    }
    return null;
  }

  function largePreview() {
    var best = null;
    for (var i = 0; i < document.images.length; i++) {
      var im = document.images[i], s = im.currentSrc || im.src || '';
      if (ov.contains(im) || !/^https?:/.test(s) || isGoogle(s) || im.naturalWidth < 300) continue;
      if (!best || im.naturalWidth * im.naturalHeight > best.w * best.h) best = {src: s, w: im.naturalWidth, h: im.naturalHeight};
    }
    return best;
  }

  function byClicking() {
    var thumb = firstThumb();
    if (!thumb) {
      if (Date.now() - started < 10000) { setTimeout(byClicking, 400); return; }
      dismiss(); return;
    }
    thumb.click();
    var until = Date.now() + 7000;
    (function wait() {
      var r = largePreview();
      if (r) { show(r); return; }
      if (Date.now() < until) setTimeout(wait, 300); else dismiss();
    })();
  }

  (function poll() {
    var cands = fromPageData();
    if (cands.length) {
      pick(cands).then(function (r) { if (r) show(r); else byClicking(); });
      return;
    }
    if (Date.now() - started < 4000) setTimeout(poll, 400); else byClicking();
  })();
})();
"""


def is_image_search(url: str) -> bool:
    """True for a Google Images results page (the guide's photo links; Google turns tbm=isch into udm=2)."""
    try:
        u = urllib.parse.urlsplit(url)
    except ValueError:
        return False
    host = (u.hostname or "").lower()
    if not (host.startswith(("www.google.", "google.")) and u.path == "/search"):
        return False
    q = urllib.parse.parse_qs(u.query)
    return q.get("udm") == ["2"] or q.get("tbm") == ["isch"]


def photo_js(labels: dict) -> str:
    import json

    return PHOTO_JS.replace("__LABELS__", json.dumps(labels, ensure_ascii=False))


def attach_overlay(window, api: AppApi, base_url: str) -> None:
    """Add the Close button to every outside page in the pop-up, and close it when the button is used."""
    import json

    def on_loaded(*_args) -> None:
        url = window.get_current_url() or ""
        if url.startswith(f"{base_url}/_close_popup"):
            api.close_popup()
            return
        if url.startswith(base_url):
            return
        # run_js, not evaluate_js: evaluate_js wraps the code in eval(), which strict pages (Google's consent
        # page) forbid; run_js hands it to the browser engine directly, so the button always appears.
        window.run_js(OVERLAY_JS % {"base": json.dumps(base_url), "label": json.dumps(api.close_label),
                                    "idle": int(api.idle_minutes * 60000)})
        if is_image_search(url):
            window.run_js(photo_js(api.photo_labels or {"loading": "Loading photo…", "more": "▦ More photos"}))

    window.events.loaded += on_loaded


def share_web_profile() -> None:
    """Make every app window use one browser profile, so the pop-up shows its page.

    pywebview's Qt backend creates a new QWebEngineProfile('pywebview') for each window, all on the
    same storage folder. Qt WebEngine cannot open one folder with two profiles in one process: the
    second window (the pop-up) hangs and stays blank. Handing out a single profile per name fixes it,
    and the pop-up also shares the guide's cookies (e.g. a Google consent already given)."""
    from webview.platforms import qt

    if getattr(qt, "_guide_shared_profile", False):
        return
    original = qt.QWebEngineProfile
    profiles: dict[str, object] = {}

    def profile(*args):
        if not args:  # private mode: an off-the-record profile per window is fine
            return original()
        if args[0] not in profiles:
            profiles[args[0]] = original(*args)
        return profiles[args[0]]

    qt.QWebEngineProfile = profile
    qt._guide_shared_profile = True


def ask_admin_password(store, first_run: bool = False) -> bool:
    """Ask for a new admin password in dialogs and save its hash. False if cancelled."""
    from qtpy.QtWidgets import QApplication, QInputDialog, QLineEdit, QMessageBox

    app = QApplication.instance() or QApplication(sys.argv[:1])  # noqa: F841 (keeps the application alive)
    title = "Camping Louisa Guide"
    intro = ("No admin password is set yet. The admin panel (⚙) needs one.\n\n" if first_run else "")
    while True:
        first, ok = QInputDialog.getText(None, title, f"{intro}New admin password (at least {MIN_PASSWORD} characters):",
                                         QLineEdit.EchoMode.Password)
        if not ok:
            return False
        if len(first) < MIN_PASSWORD:
            QMessageBox.warning(None, title, f"Use at least {MIN_PASSWORD} characters.")
            continue
        again, ok = QInputDialog.getText(None, title, "Repeat the password:", QLineEdit.EchoMode.Password)
        if not ok:
            return False
        if again != first:
            QMessageBox.warning(None, title, "The passwords do not match.")
            continue
        store.set_password(first)
        QMessageBox.information(None, title, "Admin password saved.")
        return True


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_guide(port: int) -> tuple[uvicorn.Server, threading.Thread]:
    config = uvicorn.Config("platania_guide.app:create_app", factory=True, host="127.0.0.1", port=port,
                            access_log=False, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, name="guide-server", daemon=True)
    thread.start()
    return server, thread


def wait_ready(url: str, timeout_s: float = 60.0) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{url}/health", timeout=2) as r:
                if r.status == 200:
                    return True
        except OSError:
            time.sleep(0.3)
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Camping Louisa guide (desktop app)")
    parser.add_argument("--fullscreen", "--kiosk", action="store_true",
                        help="kiosk mode: fill the screen without a title bar (links open in pop-ups on top)")
    parser.add_argument("--port", type=int, default=0, help="local port for the built-in guide (default: any free)")
    parser.add_argument("--check", action="store_true", help="start the guide, check it answers, then exit")
    parser.add_argument("--set-admin-password", action="store_true", help="set the admin password, then exit")
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    for h in logging.getLogger().handlers:
        h.setLevel(logging.WARNING)  # console stays quiet; step logs go to the admin panel and data/logs

    settings = get_settings()
    if args.set_admin_password:
        from platania_guide.admin import AdminStore

        return 0 if ask_admin_password(AdminStore(settings.resolve_path(settings.admin.path))) else 1
    title = settings.guide.name.get("en", "Camping Louisa") + " Guide"
    port = args.port or free_port()
    url = f"http://127.0.0.1:{port}"
    server, thread = start_guide(port)
    services = None
    try:
        if not wait_ready(url):
            print("The guide did not start. Run `python main.py` to see the error.", file=sys.stderr)
            return 1
        if args.check:
            print(f"Guide is answering at {url}")
            return 0

        import webview  # imported here so --check works without the desktop extras

        from platania_guide import bundled

        info = bundled.manifest()
        if info is not None:  # installed app: download the model if needed and run llama-server
            services = bundled.BundledServices(settings, info)
            services.start()
        if FROZEN:
            from platania_guide.admin import AdminStore

            store = AdminStore(settings.resolve_path(settings.admin.path))
            if not store.password_set():
                ask_admin_password(store, first_run=True)

        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = False  # every link opens inside the app window
        PROFILE_DIR.mkdir(parents=True, exist_ok=True)
        share_web_profile()
        from qtpy.QtGui import QGuiApplication

        QGuiApplication.setDesktopFileName(APP_ID)  # taskbar: use the launcher's name and icon, not "python"
        api = AppApi(url)
        # Kiosk: maximized without a title bar rather than true full screen, because a full-screen window
        # cannot have pop-ups (photos, maps) shown above it on Wayland desktops.
        webview.create_window(title, url, width=1100, height=860, min_size=(420, 600), maximized=args.fullscreen,
                              frameless=args.fullscreen, easy_drag=False, text_select=True, js_api=api)
        webview.start(gui="qt", private_mode=False, storage_path=str(PROFILE_DIR),
                      icon=str(ICON) if ICON.exists() else None)
        return 0
    finally:
        if services is not None:
            services.stop()
        server.should_exit = True
        thread.join(timeout=10)


if __name__ == "__main__":
    raise SystemExit(main())
