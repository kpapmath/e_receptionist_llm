# 9 · Web UI and admin panel

```text
Build the guest interface in platania_guide/web/ (index.html, style.css, app.js, keyboard.js,
ui-i18n.js, icon.svg/png, flags, e-receptionist.gif/png). No framework, no build step; works in a
touch-screen kiosk and a normal browser.

START SCREEN
- Language flags (ten languages + Auto), welcome text "digital reception", a waving e-receptionist
  GIF with a still PNG for prefers-reduced-motion.
- Topic tiles from GET /api/start (beaches, food, cafés, bars, trails, villages, sights, islands,
  activities, events, rentals, transport, medical, ATMs, plan your day). A topic opens a short
  wizard: one follow-up question per step ("Question n of total"), Skip / Next / Previous; then
  sends the question with the chosen prefs.

CONVERSATION
- Messages log with answer cards: text, place list with photos, details buttons, map links,
  source links with check dates, notes, follow-up chips (single or multi choice; "send" chips send
  a next question; "browse" chips page or open details). Selected chips are highlighted.
- Previous steps back through questions and answers; the topics page is the boundary.
  "New start" clears the session.
- Text box opens a full-width on-screen keyboard (keyboard.js) for the current script.
- Microphone button records audio → POST /transcribe → editable transcript before sending.
- Optional Listen button when speech output is enabled.
- Kiosk idle reset: after idle_reset_minutes without a tap or key, clear conversation, choices and
  language and return to the start screen.
- External links (maps, photos, sources) open in the desktop pop-up (stage 10) or a new tab.

ADMIN (platania_guide/admin.py)
- ⚙ button → password sign-in (POST /api/admin/login; salted hash in data/admin.json written by
  scripts/set_admin_password.py; lockout after 5 failed attempts). Settings such as "show all answers"; live logs
  (GET /api/admin/logs) from the monitoring ring buffer.

ACCEPTANCE
- Works at 1920×1080 and on a 10-inch touch screen; keyboard usable; reduced motion respected;
  every visible string translated; tests for admin login, settings and logs endpoints.
```

WELCOME PAGE: first screen with only the language flags, the e-receptionist (gentle float/sway, pulsing
halo, entrance pop; reduced-motion: still image, no animation), a large gradient serif greeting
(welcomeHello) with the start title, and one big "Let's explore" button (welcomeGo) that reveals the guide
page (topics, text box, header controls). Header and input bar are hidden on the welcome page. After
kiosk.idle_reset_minutes (3) without input on any other page, reset and return to the welcome page.

