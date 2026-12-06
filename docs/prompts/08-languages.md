# 8 · Languages

```text
All guest-facing text is rendered from templates, in ten languages: el, en, de, fr, it, nl, pl,
ro, bg, sr.

- platania_guide/i18n.py: TEMPLATES for en and el inline; other languages in
  platania_guide/locales/<lang>.json (loaded into TEMPLATES at import). t(lang, key, **values)
  formats a template and falls back to the English template when a language lacks a key, so add
  every new key to all ten languages in the same change.
- fmt_km and fmt_rating use a decimal comma in Greek (0,6 km) and a point elsewhere.
- Place names: show the name in the reply language plus the Greek (or Latin) form, e.g.
  "Platania Beach (Παραλία Πλατανιά)".
- UI strings (buttons, wizard, keyboard labels, loading texts) in platania_guide/web/ui-i18n.js.
- Valhalla direction languages come from settings.languages.route_locales (Serbian uses English).
- On-screen keyboard layouts for Latin, Greek and Cyrillic scripts.

ACCEPTANCE
- Every locale file is valid JSON; tests cover Greek and English replies. Recommended: a test that
  every released language has every English key with the same format placeholders.
- Write natural, short, friendly translations; keep units, numbers and place names intact.
```
