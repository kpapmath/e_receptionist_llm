"use strict";

// UI strings for the interface chrome. Guide replies are localized on the server.
const UI = {
  en: {
    language: "Language", origin: "Start from", send: "Send", listen: "▶ Listen", sources: "Sources",
    placeholder: "Ask about beaches, villages, food, directions or costs…", auto: "Auto-detect",
    mic: "Click to record, click again to stop", recording: "Recording… click the microphone to stop.",
    transcribing: "Transcribing…", checkTranscript: "Check the transcript, edit it if needed, then press Send.",
    thinking: "Thinking…", noVoice: "Voice input is not available on this installation.",
    micDenied: "Microphone access was denied.", error: "Something went wrong. Please try again.",
    checked: "checked",
  },
  el: {
    language: "Γλώσσα", origin: "Αφετηρία", send: "Αποστολή", listen: "▶ Ακρόαση", sources: "Πηγές",
    placeholder: "Ρωτήστε για παραλίες, χωριά, φαγητό, διαδρομές ή κόστος…", auto: "Αυτόματη ανίχνευση",
    mic: "Πατήστε για ηχογράφηση, ξανά για διακοπή", recording: "Ηχογράφηση… πατήστε το μικρόφωνο για διακοπή.",
    transcribing: "Μεταγραφή…", checkTranscript: "Ελέγξτε το κείμενο, διορθώστε αν χρειάζεται και πατήστε Αποστολή.",
    thinking: "Σκέφτομαι…", noVoice: "Η φωνητική εισαγωγή δεν είναι διαθέσιμη σε αυτή την εγκατάσταση.",
    micDenied: "Δεν επιτράπηκε η πρόσβαση στο μικρόφωνο.", error: "Κάτι πήγε στραβά. Δοκιμάστε ξανά.",
    checked: "έλεγχος",
  },
};
const LANG_NAMES = { el: "Ελληνικά", en: "English", fr: "Français", de: "Deutsch", it: "Italiano" };

const $ = (id) => document.getElementById(id);
const state = { config: null, context: {}, uiLang: "en", viaVoice: false, recorder: null };

function ui(key) { return (UI[state.uiLang] || UI.en)[key] || UI.en[key]; }

function applyUi() {
  document.documentElement.lang = state.uiLang;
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
  [...$("origin").options].forEach((opt, i) => { opt.textContent = pick(cfg.origins[i].name); });
}

function setStatus(text) { $("status").textContent = text || ""; }

async function loadConfig() {
  const cfg = await (await fetch("/api/config")).json();
  state.config = cfg;
  const lang = $("language");
  lang.add(new Option("Auto", "auto"));
  cfg.languages.forEach((l) => lang.add(new Option(LANG_NAMES[l] || l, l)));
  try { lang.value = localStorage.getItem("guide.lang") || "auto"; } catch (_) { lang.value = "auto"; }
  cfg.origins.forEach((o) => $("origin").add(new Option(o.name.en, o.id)));
  state.uiLang = lang.value !== "auto" ? lang.value : (navigator.language || "en").slice(0, 2) === "el" ? "el" : "en";
  if (!cfg.voice_input) { $("mic").disabled = true; $("mic").title = ui("noVoice"); }
  applyUi();
}

function addGuest(text) {
  const el = document.createElement("article");
  el.className = "msg guest";
  el.textContent = text;
  $("log").appendChild(el);
  el.scrollIntoView({ behavior: "smooth", block: "end" });
}

function addReply(resp) {
  const node = $("reply-tpl").content.firstElementChild.cloneNode(true);
  node.lang = resp.language;
  node.querySelector(".text").textContent = resp.text;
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
  const listen = node.querySelector(".listen");
  if (state.config.voice_output && resp.id) {
    listen.addEventListener("click", () => playReply(resp.id, listen));
  } else { listen.remove(); }
  $("log").appendChild(node);
  node.scrollIntoView({ behavior: "smooth", block: "end" });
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
  const message = $("message").value.trim();
  if (!message) return;
  addGuest(message);
  $("message").value = "";
  $("send").disabled = true;
  setStatus(ui("thinking"));
  try {
    const r = await fetch("/chat", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, language: $("language").value, origin_id: $("origin").value,
        context: state.context, via_voice: state.viaVoice }) });
    if (!r.ok) throw new Error(r.status);
    const resp = await r.json();
    state.context = resp.context || {};
    if ($("language").value === "auto" && UI[resp.language]) { state.uiLang = resp.language; applyUi(); }
    addReply(resp);
    setStatus("");
  } catch (_) { setStatus(ui("error")); }
  finally { $("send").disabled = false; state.viaVoice = false; $("message").focus(); }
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
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1 } }); }
  catch (_) { setStatus(ui("micDenied")); return; }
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
    $("message").value = text;          // editable transcript: the visitor confirms before sending
    state.viaVoice = true;
    $("message").focus();
    setStatus(ui("checkTranscript"));
  } catch (_) { setStatus(ui("noVoice")); }
}

$("mic").addEventListener("click", () => (state.recorder ? stopRecording() : startRecording()));
$("ask").addEventListener("submit", send);
$("message").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("ask").requestSubmit(); }
});
$("language").addEventListener("change", () => {
  const v = $("language").value;
  try { localStorage.setItem("guide.lang", v); } catch (_) { /* storage unavailable */ }
  if (v !== "auto") { state.uiLang = v; applyUi(); }
});
loadConfig().catch(() => setStatus(UI.en.error));
