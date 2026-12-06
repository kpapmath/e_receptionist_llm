"use strict";

// UI strings for the interface chrome. Guide replies are localized on the server.
const UI = {
  en: {
    welcomeHello: "Welcome!", welcomeGo: "Let's explore",
    language: "Language", send: "Send", listen: "▶ Listen", sources: "Sources",
    placeholder: "Ask about beaches, villages, food, directions or costs…", auto: "Auto-detect",
    mic: "Click to record, click again to stop", recording: "Recording… click the microphone to stop.",
    transcribing: "Transcribing…", checkTranscript: "Check the transcript, edit it if needed, then press Send.",
    thinking: "Thinking…", noVoice: "Voice input is not available on this installation.",
    micDenied: "Microphone access was denied.", error: "Something went wrong. Please try again.",
    checked: "checked", maps: "Directions in Google Maps", photo: "Photo",
    previous: "← Previous", skip: "Skip", next: "Next →", topics: "Topics", step: "Question {n} of {total}",
    newStart: "⟲ New start",
    quitApp: "⏻ Close app", logs: "Logs", logAll: "All", logInfo: "Info", logWarnings: "Warnings",
    logErrors: "Errors", logPause: "Pause", logCopy: "Copy", logCopied: "Copied.",
    admin: "Admin", adminPassword: "Admin password", login: "Log in", close: "Close", save: "Save",
    adminShowAll: "Show all answers (keep the whole conversation on screen)", saved: "Saved.",
    wrongPassword: "Wrong password.", tooMany: "Too many attempts. Wait a minute and try again.",
    noPassword: "No admin password is set. Run scripts/set_admin_password.py on the guide computer.",
    personalise: "Personalise this answer", apply: "Apply", photosOf: "📷 Photos: {name}",
    backToGuide: "← Back to the guide", closePopup: "✕ Close", photoLoading: "Loading photo…", morePhotos: "▦ More photos",
    insecure: "The browser only allows the microphone on http://127.0.0.1, http://localhost or HTTPS.",
    noMic: "No microphone was found. Connect one and check the system sound settings.",
    emptyAudio: "I didn't hear anything. Check the microphone and try again.",
  },
  el: {
    welcomeHello: "Καλώς ήρθατε!", welcomeGo: "Ας ξεκινήσουμε",
    language: "Γλώσσα", send: "Αποστολή", listen: "▶ Ακρόαση", sources: "Πηγές",
    placeholder: "Ρωτήστε για παραλίες, χωριά, φαγητό, διαδρομές ή κόστος…", auto: "Αυτόματη ανίχνευση",
    mic: "Πατήστε για ηχογράφηση, ξανά για διακοπή", recording: "Ηχογράφηση… πατήστε το μικρόφωνο για διακοπή.",
    transcribing: "Μεταγραφή…", checkTranscript: "Ελέγξτε το κείμενο, διορθώστε αν χρειάζεται και πατήστε Αποστολή.",
    thinking: "Σκέφτομαι…", noVoice: "Η φωνητική εισαγωγή δεν είναι διαθέσιμη σε αυτή την εγκατάσταση.",
    micDenied: "Δεν επιτράπηκε η πρόσβαση στο μικρόφωνο.", error: "Κάτι πήγε στραβά. Δοκιμάστε ξανά.",
    checked: "έλεγχος", maps: "Οδηγίες στο Google Maps", photo: "Φωτογραφία",
    previous: "← Προηγούμενο", skip: "Παράλειψη", next: "Επόμενο →", topics: "Θέματα", step: "Ερώτηση {n} από {total}",
    newStart: "⟲ Από την αρχή",
    quitApp: "⏻ Κλείσιμο εφαρμογής", logs: "Καταγραφές", logAll: "Όλα", logInfo: "Πληροφορίες", logWarnings: "Προειδοποιήσεις",
    logErrors: "Σφάλματα", logPause: "Παύση", logCopy: "Αντιγραφή", logCopied: "Αντιγράφηκε.",
    admin: "Διαχείριση", adminPassword: "Κωδικός διαχειριστή", login: "Σύνδεση", close: "Κλείσιμο", save: "Αποθήκευση",
    adminShowAll: "Εμφάνιση όλων των απαντήσεων (όλη η συζήτηση στην οθόνη)", saved: "Αποθηκεύτηκε.",
    wrongPassword: "Λάθος κωδικός.", tooMany: "Πολλές προσπάθειες. Περιμένετε ένα λεπτό και ξαναδοκιμάστε.",
    noPassword: "Δεν έχει οριστεί κωδικός διαχειριστή. Εκτελέστε scripts/set_admin_password.py στον υπολογιστή του οδηγού.",
    personalise: "Εξατομικεύστε την απάντηση", apply: "Εφαρμογή", photosOf: "📷 Φωτογραφίες: {name}",
    backToGuide: "← Πίσω στον οδηγό", closePopup: "✕ Κλείσιμο", photoLoading: "Φόρτωση φωτογραφίας…", morePhotos: "▦ Περισσότερες φωτογραφίες",
    insecure: "Ο browser επιτρέπει το μικρόφωνο μόνο σε http://127.0.0.1, http://localhost ή HTTPS.",
    noMic: "Δεν βρέθηκε μικρόφωνο. Συνδέστε ένα και ελέγξτε τις ρυθμίσεις ήχου.",
    emptyAudio: "Δεν άκουσα τίποτα. Ελέγξτε το μικρόφωνο και δοκιμάστε ξανά.",
  },
};
if (typeof UI_EXTRA !== "undefined") Object.assign(UI, UI_EXTRA);
const LANG_NAMES = { el: "Ελληνικά", en: "English", de: "Deutsch", fr: "Français", it: "Italiano", nl: "Nederlands",
  pl: "Polski", ro: "Română", bg: "Български", sr: "Srpski" };

const $ = (id) => document.getElementById(id);
const state = { config: null, context: {}, uiLang: "en", viaVoice: false, recorder: null, showAll: false,
  lastMessage: "", history: [], historyStart: 0 };

function ui(key) { return (UI[state.uiLang] || UI.en)[key] || UI.en[key]; }

function applyUi() {
  document.documentElement.lang = state.uiLang;
  updateKeyboardLanguage(state.uiLang);
  document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = ui(el.dataset.i18n); });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => { el.placeholder = ui(el.dataset.i18nPlaceholder); });
  document.querySelectorAll("[data-i18n-title]").forEach((el) => { el.title = ui(el.dataset.i18nTitle); });
  const cfg = state.config;
  if (!cfg) return;
  const pick = (obj) => obj[state.uiLang] || obj.en;
  $("guide-name").textContent = pick(cfg.guide.name);
  $("guide-area").textContent = pick(cfg.guide.area_label);
  document.title = pick(cfg.guide.name);
  $("language").options[0].textContent = ui("auto");
}

function setStatus(text) { $("status").textContent = text || ""; }

// --- Start screen: topic tiles, quick questions, then the answer. ---
const wizard = { topic: null, step: 0, answers: {} };

async function loadStart() {
  try {
    const data = await (await fetch(`/api/start?lang=${encodeURIComponent(state.uiLang)}`)).json();
    state.start = data;
    renderFlags();
    $("start-title").textContent = data.title;
    const grid = $("start-topics");
    grid.replaceChildren();
    // Always two rows across the full width, however many topics there are.
    grid.style.setProperty("--topic-cols", String(Math.max(1, Math.ceil(data.topics.length / 2))));
    data.topics.forEach((tp) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "topic";
      const icon = document.createElement("span");
      icon.className = "topic-icon";
      icon.textContent = tp.icon;
      icon.setAttribute("aria-hidden", "true");
      const label = document.createElement("span");
      label.className = "topic-label";
      label.textContent = tp.label;
      b.append(icon, label);
      b.addEventListener("click", () => startTopic(tp));
      grid.appendChild(b);
    });
  } catch (_) { /* the text box still works */ }
}

// --- Language flags on the start page ---
function renderFlags() {
  const box = $("welcome-flags");
  box.replaceChildren();
  (state.config ? state.config.languages : []).forEach((code) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "flag";
    b.lang = code;
    b.setAttribute("aria-pressed", String(code === state.uiLang));
    const img = document.createElement("img");
    img.src = `/static/flags/${code}.svg`;
    img.alt = "";
    const name = document.createElement("span");
    name.textContent = LANG_NAMES[code] || code;
    b.append(img, name);
    b.addEventListener("click", () => setLanguage(code));
    box.appendChild(b);
  });
}

function setLanguage(code) {
  $("language").value = code;
  try { localStorage.setItem("guide.lang", code); } catch (_) { /* storage unavailable */ }
  state.uiLang = code;
  applyUi();
  loadStart().then(replayWelcomeText);
}

// --- First screen (flags, e-receptionist, one button) and the guide behind it ---
function showWelcome(show) {
  $("welcome").hidden = !show;
  document.body.classList.toggle("welcome-mode", show);
  if (show) { replayWelcomeText(); window.scrollTo(0, 0); }
}

function replayWelcomeText() {
  const box = document.querySelector(".welcome-text");
  box.classList.remove("play");
  void box.offsetWidth;  // restart the CSS animation
  box.classList.add("play");
}

function enterGuide() {
  showWelcome(false);
  showStart(true);
  window.scrollTo(0, 0);
}

// --- New start: clears the conversation for the next guest (button, or automatically when idle) ---
function resetGuide() {
  state.history = [];
  state.historyStart = 0;
  try { sessionStorage.removeItem("guide.restore"); } catch (_) { /* storage unavailable */ }
  state.context = {};
  state.lastMessage = "";
  $("log").replaceChildren();
  $("message").value = "";
  setStatus("");
  if ($("admin-dialog").open) $("admin-dialog").close();
  adminState.token = null;
  $("language").value = "auto";
  try { localStorage.removeItem("guide.lang"); } catch (_) { /* storage unavailable */ }
  state.uiLang = (navigator.language || "en").slice(0, 2) === "el" ? "el" : "en";
  applyUi();
  loadStart().then(replayWelcomeText);
  showStart(true);
  showWelcome(true);
}

const idle = { last: Date.now() };
["pointerdown", "keydown", "touchstart", "wheel"].forEach((ev) =>
  document.addEventListener(ev, () => { idle.last = Date.now(); }, { passive: true }));
setInterval(() => {
  const minutes = state.config && state.config.ui ? state.config.ui.idle_reset_minutes : 3;
  if (!minutes || Date.now() - idle.last < minutes * 60000) return;
  idle.last = Date.now();
  // Idle anywhere but the first screen (or there with a language picked): back to the first screen.
  if ($("welcome").hidden || $("language").value !== "auto") resetGuide();
}, 15000);

function showStart(show) {
  $("start").hidden = !show;
  $("log").hidden = show;
  if (!show) requestAnimationFrame(fitLatestReply);
  if (show) {
    $("start-topics").hidden = false;
    $("start-wizard").hidden = true;
  }
  updatePrevious();
}

function updatePrevious() {
  const atTopics = !$("start").hidden && !$("start-topics").hidden;
  $("previous").disabled = atTopics || $("send").disabled;
}

function openWizard() {
  $("start").hidden = false;
  $("log").hidden = true;
  $("start-topics").hidden = true;
  $("start-wizard").hidden = false;
  renderStep();
  updatePrevious();
}

function startTopic(tp) {
  Object.assign(wizard, { topic: tp, step: 0, answers: {} });
  if (!tp.questions.length) { finishTopic(); return; }
  openWizard();
}

function wizardQuestions() {
  const walking = wizard.answers.outing_mode?.[0] === "walking";
  return wizard.topic.questions.filter((q) => !walking || q.id !== "outing_distance");
}

function renderStep() {
  const tp = wizard.topic;
  const questions = wizardQuestions();
  const q = questions[wizard.step];
  $("wizard-topic").textContent = `${tp.icon} ${tp.label}`;
  $("wizard-step").textContent = ui("step").replace("{n}", wizard.step + 1).replace("{total}", questions.length);
  $("wizard-progress").max = questions.length;
  $("wizard-progress").value = wizard.step + 1;
  $("wizard-question").textContent = q.question;
  const box = $("wizard-options");
  box.replaceChildren();
  $("wizard-next").hidden = !q.multi;
  q.options.forEach((o) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "chip big";
    b.textContent = o.label;
    b.dataset.option = o.id;
    b.setAttribute("aria-pressed", String((wizard.answers[q.id] || []).includes(o.id)));
    b.addEventListener("click", () => {
      if (q.multi) {
        b.setAttribute("aria-pressed", String(b.getAttribute("aria-pressed") !== "true"));
        return;
      }
      nextStep([o.id]);
    });
    box.appendChild(b);
  });
  box.querySelector(".chip").focus();
}

function nextStep(selected) {
  const q = wizardQuestions()[wizard.step];
  wizard.answers[q.id] = selected;
  if (wizard.step + 1 < wizardQuestions().length) {
    wizard.step += 1;
    renderStep();
  } else {
    finishTopic();
  }
}

function finishTopic() {
  if ($("send").disabled) return;
  const prefs = {};
  let message = wizard.topic.message;
  for (const q of wizardQuestions()) {
    const selected = wizard.answers[q.id] || [];
    const destination = q.options.find((o) => o.message && selected.includes(o.id));
    if (destination) message = destination.message;
    else if (selected.length) prefs[q.id] = selected;
  }
  state.context = state.context || {};
  const savedPrefs = { ...state.context.prefs };
  if (wizard.topic.id === "outing") {
    for (const q of wizard.topic.questions) delete savedPrefs[q.id];
    if (!prefs.outing_distance) prefs.outing_distance = ["any"];
  }
  state.context = { ...state.context, prefs: { ...savedPrefs, ...prefs } };
  state.lastMessage = message;
  const previousWizard = wizard.topic.questions.length ? { ...wizard, answers: { ...wizard.answers } } : null;
  const request = wizard.topic.id === "outing" ? {
    ...chatPayload(message, true), origin_id: homeOrigin(),
  } : null;
  showStart(false);
  postChat(message, `${wizard.topic.icon} ${wizard.topic.label}`, true, request, previousWizard);
}

function goPrevious() {
  if ($("previous").disabled) return;
  if (!$("start-wizard").hidden && !$("start").hidden) {
    if (wizard.step > 0) {
      wizard.step -= 1;
      renderStep();
      return;
    }
    showStart(true);
    return;
  }

  const log = $("log");
  if (state.history.at(-1)?.r) {
    state.history.pop();
    log.lastElementChild?.remove();
  }
  const guest = state.history.pop();
  log.lastElementChild?.remove();
  const previous = state.history.slice(state.historyStart).reverse().find((entry) => entry.r);
  state.context = previous?.r.context || {};
  state.lastMessage = previous?.request?.message || "";
  setStatus("");
  if (guest?.previousWizard) {
    Object.assign(wizard, guest.previousWizard);
    openWizard();
  } else if (state.history.length > state.historyStart) {
    applyHistoryMode();
    log.lastElementChild?.scrollIntoView({ block: "end" });
  } else {
    showStart(true);
  }
}
// Only the latest question and answer are visible unless the admin setting "show all answers" is on.
function applyHistoryMode() {
  const msgs = [...$("log").children];
  const lastGuest = msgs.map((m) => m.classList.contains("guest")).lastIndexOf(true);
  msgs.forEach((m, i) => {
    // An answer is replaced once its refinement has arrived (until then it stays on screen).
    const replaced = m.classList.contains("guide") && msgs[i + 1]?.classList.contains("refine") && !!msgs[i + 2];
    m.hidden = m.classList.contains("refine") || replaced || (!state.showAll && lastGuest >= 0 && i < lastGuest);
  });
  // Latest-answer-only mode: the answer fills the page in two columns (see .paged in style.css).
  $("log").classList.toggle("paged", !state.showAll);
  $("log").querySelectorAll(".msg.guide").forEach((m) => fitReply(m));
}

async function loadConfig() {
  const cfg = await (await fetch("/api/config")).json();
  state.config = cfg;
  const lang = $("language");
  lang.add(new Option("Auto", "auto"));
  cfg.languages.forEach((l) => lang.add(new Option(LANG_NAMES[l] || l, l)));
  try { lang.value = localStorage.getItem("guide.lang") || "auto"; } catch (_) { lang.value = "auto"; }
  state.uiLang = lang.value !== "auto" ? lang.value : (navigator.language || "en").slice(0, 2) === "el" ? "el" : "en";
  state.showAll = !!(cfg.ui && cfg.ui.show_all_answers);
  applyHistoryMode();
  await loadStart();
  restoreAfterOutside();
  applyUi();
  const micProblem = !cfg.voice_input ? "noVoice" : !window.isSecureContext || !navigator.mediaDevices ? "insecure" : null;
  if (micProblem) { $("mic").disabled = true; $("mic").dataset.i18nTitle = micProblem; $("mic").title = ui(micProblem); }
}

// `refine`: the click only refines the answer on screen (more results, a preference…). It is kept in the
// history as a hidden marker so "Previous" still steps back, but no new question row is shown and the
// refreshed answer takes the place of the old one.
function addGuest(text, replay = false, previousWizard = null, refine = false) {
  if (!replay) state.history.push({ g: text, previousWizard, refine });
  const el = document.createElement("article");
  el.className = refine ? "msg refine" : "msg guest";
  el.textContent = text;
  $("log").appendChild(el);
  applyHistoryMode();
  if (!refine) el.scrollIntoView({ behavior: "smooth", block: "end" });
}

function addReply(resp, replay = false, request = null) {
  if (!replay) state.history.push({ r: resp, request });
  const node = $("reply-tpl").content.firstElementChild.cloneNode(true);
  node.lang = resp.language;
  node.querySelector(".text").textContent = resp.text;
  const photos = node.querySelector(".photos");
  (resp.places || []).filter((p) => p.photo).forEach((p) => photos.appendChild(photoFigure(p)));
  if (!photos.children.length) photos.remove();
  const notes = node.querySelector(".notes");
  (resp.notes || []).forEach((n) => { const li = document.createElement("li"); li.textContent = n; notes.appendChild(li); });
  const src = node.querySelector(".sources");
  if (resp.sources && resp.sources.length) {
    const ul = src.querySelector("ul");
    resp.sources.forEach((s) => {
      const li = document.createElement("li");
      const a = document.createElement("a");
      a.href = s.url; a.textContent = s.title; a.target = "_blank"; a.rel = "noopener noreferrer";
      li.append(a, ` (${ui("checked")} ${s.checked_on})`);
      ul.appendChild(li);
    });
  } else { src.remove(); }
  const maps = node.querySelector(".maps");
  (resp.maps || []).forEach((m) => {
    const a = document.createElement("a");
    a.href = m.url; a.target = "_blank"; a.rel = "noopener noreferrer";
    a.textContent = `📍 ${m.label}`;
    a.title = ui("maps");
    maps.appendChild(a);
  });
  if (!maps.children.length) maps.remove();
  const pl = node.querySelector(".photo-links");
  (resp.places || []).filter((p) => p.photos_url).forEach((p) => {
    const a = document.createElement("a");
    a.href = p.photos_url;
    a.textContent = ui("photosOf").replace("{name}", p.name);
    pl.appendChild(a);
  });
  if (!pl.children.length) pl.remove();
  const facebook = node.querySelector(".facebook-review-links");
  const reviewSearches = [
    ...(resp.facebook_review_searches || []),
    ...(resp.places || []).map((p) => p.facebook_review_search).filter(Boolean),
  ];
  new Map(reviewSearches.map((link) => [link.url, link])).forEach((link) => {
    const a = document.createElement("a");
    a.href = link.url;
    a.textContent = link.label;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    facebook.appendChild(a);
  });
  if (!facebook.children.length) facebook.remove();
  const fu = node.querySelector(".followups");
  if (resp.followups && resp.followups.length) {
    const previous = request && { ...request, context: resp.context, language: resp.language };
    if (previous && resp.followups.some((g) => g.id === "outing_first_stop")) {
      previous.origin_id = homeOrigin();
    }
    renderFollowups(fu, resp.followups, previous);
  }
  else fu.closest(".side").remove();
  const listen = node.querySelector(".listen");
  if (state.config.voice_output && resp.id) {
    listen.addEventListener("click", () => playReply(resp.id, listen));
  } else { listen.remove(); }
  node.querySelectorAll(".photos img").forEach((img) => img.addEventListener("load", () => fitReply(node)));
  $("log").appendChild(node);
  applyHistoryMode();
  requestAnimationFrame(() => fitReply(node));
  node.scrollIntoView({ behavior: "smooth", block: "end" });
}

// One-page answers: each column of the latest answer is scaled down (CSS zoom) just enough to fit the
// space on screen, so nothing has to be scrolled. Below MIN_FIT the column scrolls instead of shrinking
// further, so the text never becomes unreadable.
const MIN_FIT = 0.6;
function fitReply(node) {
  if (!node || !node.isConnected) return;
  const paged = $("log").classList.contains("paged");
  node.querySelectorAll(".reply-col").forEach((col) => {
    const inner = col.firstElementChild;
    inner.style.zoom = "";
    col.classList.remove("scroll");
    if (!paged || node.hidden) return;
    const room = col.clientHeight;
    const fits = (z) => { inner.style.zoom = String(z); return inner.getBoundingClientRect().height <= room + 1; };
    if (!room || fits(1)) { inner.style.zoom = ""; return; }
    if (!fits(MIN_FIT)) { col.classList.add("scroll"); return; }
    let lo = MIN_FIT, hi = 1;
    for (let i = 0; i < 7; i++) { const mid = (lo + hi) / 2; if (fits(mid)) lo = mid; else hi = mid; }
    inner.style.zoom = String(lo);
  });
}
function fitLatestReply() {
  const replies = $("log").querySelectorAll(".msg.guide:not([hidden])");
  fitReply(replies[replies.length - 1]);
}

function photoFigure(place) {
  const fig = document.createElement("figure");
  const link = document.createElement("a");
  link.href = place.photo.url; link.target = "_blank"; link.rel = "noopener noreferrer";
  const img = document.createElement("img");
  img.src = place.photo.url; img.loading = "lazy"; img.alt = `${ui("photo")}: ${place.name}`;
  img.addEventListener("error", () => fig.remove());   // a missing file must not leave a broken image
  link.appendChild(img);
  const cap = document.createElement("figcaption");
  const name = document.createElement("strong");
  name.textContent = place.name;
  const credit = document.createElement(place.photo.source_url ? "a" : "span");
  credit.className = "credit";
  credit.textContent = `© ${place.photo.credit} · ${place.photo.license}`;
  if (place.photo.source_url) { credit.href = place.photo.source_url; credit.target = "_blank"; credit.rel = "noopener noreferrer"; }
  cap.append(name, credit);
  fig.append(link, cap);
  return fig;
}

// In the desktop app every outside link (photos, Google Maps, sources) opens inside the app window,
// with a "back to the guide" button added on top; what was on screen is restored on return.
// In a browser, outside links open in a new tab.
function openInApp(url, title = "") {
  const api = window.pywebview && window.pywebview.api;
  const idleMin = state.config && state.config.ui ? state.config.ui.idle_reset_minutes : 5;
  if (api && api.open_popup) {   // desktop app: a pop-up window over the guide
    api.open_popup(url, title, ui("closePopup"), idleMin,
      { loading: ui("photoLoading"), more: ui("morePhotos") }).then((ok) => { if (!ok) setStatus(ui("error")); });
    return;
  }
  if (!api || !api.prepare_external) { window.open(url, "_blank", "noopener"); return; }
  try {
    const firstSaved = Math.max(0, state.history.length - 40);
    sessionStorage.setItem("guide.restore", JSON.stringify({
      history: state.history.slice(firstSaved), historyStart: Math.max(0, state.historyStart - firstSaved),
      context: state.context, lastMessage: state.lastMessage,
      lang: $("language").value, startHidden: $("start").hidden }));
  } catch (_) { /* storage unavailable: the guide simply starts fresh on return */ }
  const idle = state.config && state.config.ui ? state.config.ui.idle_reset_minutes : 5;
  api.prepare_external(ui("backToGuide"), idle).then(() => { location.href = url; });
}

function restoreAfterOutside() {
  const params = new URLSearchParams(location.search);
  if (!params.has("restore") && !params.has("reset")) return;
  history.replaceState(null, "", "/");
  let saved = null;
  try { saved = JSON.parse(sessionStorage.getItem("guide.restore") || "null"); sessionStorage.removeItem("guide.restore"); }
  catch (_) { saved = null; }
  if (params.has("reset") || !saved) { resetGuide(); return; }
  if (saved.lang) { $("language").value = saved.lang; if (saved.lang !== "auto") { state.uiLang = saved.lang; applyUi(); loadStart(); } }
  state.context = saved.context || {};
  state.lastMessage = saved.lastMessage || "";
  state.history = saved.history || [];
  state.historyStart = saved.historyStart || 0;
  state.history.forEach((h) => (h.g !== undefined ? addGuest(h.g, true, null, h.refine) : addReply(h.r, true, h.request)));
  showWelcome(false);
  showStart(!saved.startHidden);
  const last = $("log").lastElementChild;
  if (last) last.scrollIntoView({ block: "end" });
}

// Every outside link in the guide goes through openInApp (desktop: inside the app window).
document.addEventListener("click", (ev) => {
  const a = ev.target.closest && ev.target.closest("a[href]");
  if (!a) return;
  const u = new URL(a.href, location.href);
  if (u.origin === location.origin || !/^https?:$/.test(u.protocol)) return;
  ev.preventDefault();
  openInApp(a.href, a.textContent.replace(/^[^\p{L}\p{N}]+/u, "").trim());
});

// Multiple-choice follow-ups: a click records the choice in the context and refreshes the answer.
function renderFollowups(box, groups, previous) {
  const title = document.createElement("p");
  title.className = "fu-title";
  title.textContent = ui("personalise");
  box.appendChild(title);
  groups.forEach((g) => {
    const wrap = document.createElement("div");
    wrap.className = "fu-group";
    wrap.setAttribute("role", "group");
    wrap.setAttribute("aria-label", g.question);
    const q = document.createElement("p");
    q.className = "fu-question";
    q.textContent = g.question;
    wrap.append(q);
    const chips = document.createElement("div");
    chips.className = "fu-chips";
    g.options.forEach((o) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "chip";
      b.textContent = o.label;
      b.dataset.option = o.id;
      if (o.browse && previous) {
        b.classList.add("next");
        b.addEventListener("click", () => postChat(previous.message, o.label, true, {
          ...previous, browse: o.browse, via_voice: false,
        }, null, true));
        chips.appendChild(b);
        return;
      }
      if (o.send) {
        // Next-step chip: sends a ready-made question as the guest's next message.
        b.classList.add("next");
        b.addEventListener("click", () => { state.lastMessage = o.send; postChat(o.send, o.label, true); });
        chips.appendChild(b);
        return;
      }
      b.setAttribute("aria-pressed", String(!!o.selected));
      b.addEventListener("click", () => {
        if (g.multi) {
          b.setAttribute("aria-pressed", String(b.getAttribute("aria-pressed") !== "true"));
          const apply = chips.querySelector(".apply");
          if (apply) { apply.classList.add("ready"); apply.disabled = false; }
        } else {
          chips.querySelectorAll(".chip").forEach((c) => c.setAttribute("aria-pressed", String(c === b)));
          choose(g.id, [o.id], [o.label], previous);
        }
      });
      chips.appendChild(b);
    });
    wrap.appendChild(chips);
    if (g.multi) {
      // Apply sits on the same row, right after the last choice; it lights up once a choice changes.
      const apply = document.createElement("button");
      apply.type = "button";
      apply.className = "apply";
      apply.textContent = `✓ ${ui("apply")}`;
      apply.disabled = true;
      apply.addEventListener("click", () => {
        const on = [...chips.querySelectorAll('.chip[aria-pressed="true"]')];
        choose(g.id, on.map((c) => c.dataset.option), on.map((c) => c.textContent), previous);
      });
      chips.appendChild(apply);
    }
    box.appendChild(wrap);
  });
}

function choose(group, ids, labels, previous) {
  const message = previous ? previous.message : state.lastMessage;
  if (!message || $("send").disabled) return;
  const context = (previous ? previous.context : state.context) || {};
  const updated = { ...context, prefs: { ...(context.prefs || {}), [group]: ids } };
  const label = labels.length ? `✓ ${labels.join(", ")}` : "✓";
  if (previous) {
    const wide = previous.browse?.wide && !["distance", "outing_distance", "outing_mode", "trail_start"].includes(group);
    postChat(message, label, true, { ...previous, context: updated, browse: wide ? { wide } : null,
      via_voice: false }, null, true);
  } else {
    state.context = updated;
    postChat(message, label, true, null, null, true);
  }
}

async function playReply(id, button) {
  button.disabled = true;
  try {
    const r = await fetch("/speak", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ response_id: id }) });
    if (!r.ok) throw new Error(r.status);
    const url = URL.createObjectURL(await r.blob());
    const audio = new Audio(url);
    audio.onended = () => URL.revokeObjectURL(url);
    await audio.play();
  } catch (_) { setStatus(ui("error")); }
  finally { button.disabled = false; }
}

async function send(ev) {
  ev.preventDefault();
  if ($("send").disabled) return;
  const message = $("message").value.trim();
  if (!message) return;
  $("message").value = "";
  state.lastMessage = message;
  const previousWizard = !$("start").hidden && !$("start-wizard").hidden
    ? { ...wizard, answers: { ...wizard.answers } } : null;
  showStart(false);
  await postChat(message, message, false, null, previousWizard);
}

// Sends `message` with the current context; `shown` is what appears as the guest's bubble
// (the question itself, or "✓ Fish & seafood" when a follow-up choice refreshes the answer).
// Every route, distance and connection starts at Camping Louisa (the server's default origin, listed first).
function homeOrigin() { return state.config.origins[0].id; }

function chatPayload(message, fromChip) {
  return { message, origin_id: homeOrigin(),
    language: fromChip && $("language").value === "auto" ? state.uiLang : $("language").value,
    context: state.context, via_voice: state.viaVoice };
}

async function postChat(message, shown, fromChip = false, request = null, previousWizard = null, refine = false) {
  if ($("send").disabled) return;
  const history = state.history;
  const payload = request || chatPayload(message, fromChip);
  addGuest(shown, false, previousWizard, refine);
  $("send").disabled = true;
  updatePrevious();
  setStatus(ui("thinking"));
  try {
    const r = await fetch("/chat", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload) });
    if (!r.ok) throw new Error(r.status);
    const resp = await r.json();
    if (history !== state.history) return;
    state.context = resp.context || {};
    if ($("language").value === "auto" && UI[resp.language] && resp.language !== state.uiLang) {
      state.uiLang = resp.language; applyUi(); loadStart();
    }
    addReply(resp, false, payload);
    setStatus("");
  } catch (_) {
    if (history === state.history) setStatus(ui("error"));
  }
  finally {
    $("send").disabled = false;
    state.viaVoice = false;
    updatePrevious();
    $("message").focus();
  }
}

// --- Voice input: record 16 kHz mono PCM WAV in the browser (no server-side conversion needed).
function encodeWav(samples, rate) {
  const buf = new ArrayBuffer(44 + samples.length * 2);
  const v = new DataView(buf);
  const str = (o, s) => [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  str(0, "RIFF"); v.setUint32(4, 36 + samples.length * 2, true); str(8, "WAVE"); str(12, "fmt ");
  v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, rate, true);
  v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); str(36, "data");
  v.setUint32(40, samples.length * 2, true);
  for (let i = 0; i < samples.length; i++) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    v.setInt16(44 + i * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  return new Blob([buf], { type: "audio/wav" });
}

function downsample(chunks, fromRate, toRate) {
  const total = chunks.reduce((n, c) => n + c.length, 0);
  const all = new Float32Array(total);
  let off = 0;
  chunks.forEach((c) => { all.set(c, off); off += c.length; });
  const ratio = fromRate / toRate;
  const out = new Float32Array(Math.floor(total / ratio));
  for (let i = 0; i < out.length; i++) {
    const start = Math.floor(i * ratio), end = Math.min(total, Math.floor((i + 1) * ratio));
    let sum = 0;
    for (let j = start; j < end; j++) sum += all[j];
    out[i] = sum / Math.max(1, end - start);
  }
  return out;
}

async function startRecording() {
  let stream;
  if (!navigator.mediaDevices) { setStatus(ui("insecure")); return; }
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1 } }); }
  catch (e) { setStatus(ui(e && e.name === "NotFoundError" ? "noMic" : "micDenied")); return; }
  const ctx = new AudioContext();
  const source = ctx.createMediaStreamSource(stream);
  const proc = ctx.createScriptProcessor(4096, 1, 1);
  const chunks = [];
  proc.onaudioprocess = (e) => chunks.push(new Float32Array(e.inputBuffer.getChannelData(0)));
  source.connect(proc); proc.connect(ctx.destination);
  state.recorder = { stream, ctx, proc, source, chunks };
  $("mic").setAttribute("aria-pressed", "true");
  setStatus(ui("recording"));
}

async function stopRecording() {
  const rec = state.recorder;
  state.recorder = null;
  $("mic").setAttribute("aria-pressed", "false");
  rec.source.disconnect(); rec.proc.disconnect();
  rec.stream.getTracks().forEach((t) => t.stop());
  const wav = encodeWav(downsample(rec.chunks, rec.ctx.sampleRate, 16000), 16000);
  await rec.ctx.close();
  rec.chunks.length = 0;
  setStatus(ui("transcribing"));
  const form = new FormData();
  form.append("audio", wav, "speech.wav");
  form.append("language", $("language").value);
  try {
    const r = await fetch("/transcribe", { method: "POST", body: form });
    if (!r.ok) throw new Error(r.status);
    const { text } = await r.json();
    if (!text || !text.trim()) { setStatus(ui("emptyAudio")); return; }
    $("message").value = text;          // editable transcript: the visitor confirms before sending
    state.viaVoice = true;
    $("message").focus();
    setStatus(ui("checkTranscript"));
  } catch (_) { setStatus(ui("noVoice")); }
}

// --- Admin (password-protected settings; the token lives only in memory for this page) ---
const adminState = { token: null };
function openAdmin() {
  $("admin-error").textContent = ""; $("admin-saved").textContent = "";
  const api = window.pywebview && window.pywebview.api;
  $("admin-quit").hidden = !(api && api.quit_app);   // only in the desktop app
  $("admin-login").hidden = !!adminState.token; $("admin-settings").hidden = !adminState.token;
  $("admin-show-all").checked = state.showAll;
  if (!$("admin-dialog").open) $("admin-dialog").showModal();
  if (adminState.token) startLogs();
  (adminState.token ? $("admin-show-all") : $("admin-password")).focus();
}
$("admin-open").addEventListener("click", openAdmin);

// --- Live log view (admin): polls /api/admin/logs every 3 s while the panel is open ---
const logView = { last: 0, timer: null, lines: 0 };
const LOG_MAX_LINES = 1500;
function logLine(r) {
  const span = document.createElement("span");
  span.className = `log-${r.level.toLowerCase()}`;
  span.textContent = `${r.time.slice(11, 23)} ${r.level.padEnd(7)} [${r.rid}] ${r.logger.replace("platania_guide.", "")}: ${r.message}\n`;
  return span;
}
async function pollLogs(reset = false) {
  if (!adminState.token || !$("admin-dialog").open || $("admin-settings").hidden) return;
  if (reset) { logView.last = 0; logView.lines = 0; $("admin-log").replaceChildren(); }
  if ($("log-pause").checked && !reset) return;
  const lvl = $("log-level").value;
  const r = await fetch(`/api/admin/logs?since=${logView.last}&level=${encodeURIComponent(lvl)}&limit=500`,
    { headers: { Authorization: `Bearer ${adminState.token}` } });
  if (r.status === 401) { adminState.token = null; openAdmin(); return; }
  if (!r.ok) return;
  const data = await r.json();
  const box = $("admin-log");
  const atBottom = box.scrollTop + box.clientHeight >= box.scrollHeight - 20;
  data.items.forEach((it) => { box.appendChild(logLine(it)); logView.lines += 1; });
  while (logView.lines > LOG_MAX_LINES && box.firstChild) { box.removeChild(box.firstChild); logView.lines -= 1; }
  logView.last = data.items.length ? data.items[data.items.length - 1].seq : Math.max(logView.last, 0);
  if (atBottom) box.scrollTop = box.scrollHeight;
}
function startLogs() {
  clearInterval(logView.timer);
  pollLogs(true);
  logView.timer = setInterval(() => pollLogs(false), 3000);
}
$("admin-dialog").addEventListener("close", () => clearInterval(logView.timer));
$("log-level").addEventListener("change", () => pollLogs(true));
$("log-copy").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText($("admin-log").textContent); $("admin-saved").textContent = ui("logCopied"); }
  catch (_) { /* clipboard unavailable */ }
});
$("admin-quit").addEventListener("click", async () => {
  const api = window.pywebview && window.pywebview.api;
  if (!api || !api.quit_app) return;
  const ok = await api.quit_app(adminState.token);
  if (!ok) { adminState.token = null; openAdmin(); }   // session expired: log in again
});
document.querySelectorAll(".admin-cancel").forEach((b) => b.addEventListener("click", () => $("admin-dialog").close()));
$("admin-login").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const r = await fetch("/api/admin/login", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ password: $("admin-password").value }) });
  $("admin-password").value = "";
  if (!r.ok) {
    $("admin-error").textContent = ui(r.status === 503 ? "noPassword" : r.status === 429 ? "tooMany" : "wrongPassword");
    return;
  }
  const data = await r.json();
  adminState.token = data.token;
  state.showAll = !!data.settings.show_all_answers;
  openAdmin();
});
$("admin-settings").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const r = await fetch("/api/admin/settings", { method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${adminState.token}` },
    body: JSON.stringify({ show_all_answers: $("admin-show-all").checked }) });
  if (r.status === 401) { adminState.token = null; openAdmin(); return; }
  const settings = await r.json();
  state.showAll = !!settings.show_all_answers;
  applyHistoryMode();
  $("admin-saved").textContent = ui("saved");
});
$("wizard-next").addEventListener("click", () => {
  const choices = $("wizard-options").querySelectorAll('.chip[aria-pressed="true"]');
  nextStep([...choices].map((c) => c.dataset.option));
});
$("wizard-skip").addEventListener("click", () => nextStep([]));
$("previous").addEventListener("click", goPrevious);
$("reset").addEventListener("click", resetGuide);
$("welcome-go").addEventListener("click", enterGuide);
$("home").addEventListener("click", () => {
  if ($("send").disabled) return;
  state.historyStart = state.history.length;
  setStatus("");
  showStart(true);
  $("start").scrollIntoView({ behavior: "smooth" });
});
$("mic").addEventListener("click", () => (state.recorder ? stopRecording() : startRecording()));
$("ask").addEventListener("submit", send);
$("message").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("ask").requestSubmit(); }
});
$("language").addEventListener("change", () => {
  const v = $("language").value;
  try { localStorage.setItem("guide.lang", v); } catch (_) { /* storage unavailable */ }
  if (v !== "auto") { state.uiLang = v; applyUi(); loadStart(); }
});
loadConfig().catch(() => setStatus(UI.en.error));

// Keep the latest answer in view when the space for the conversation changes, e.g. when the on-screen
// keyboard opens or closes (only if the guest was already at the bottom, not reading further up).
{
  const main = document.querySelector("main");
  let pinned = true;
  main.addEventListener("scroll", () => { pinned = main.scrollTop + main.clientHeight >= main.scrollHeight - 40; });
  new ResizeObserver(() => {
    fitLatestReply();
    if (pinned && $("start").hidden) main.scrollTop = main.scrollHeight;
  }).observe(main);
}
