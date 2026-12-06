# Release checklist

The automated checks run with `.venv/bin/python -m pytest` on every change. The manual checks are done on each platform with the real runtimes before a release. Record results with the exact model file, catalog `snapshot_date` and Valhalla extract date.

| Test | Automated (pytest) | Manual on macOS and Ubuntu |
| --- | --- | --- |
| Geography and routing | 59.9 / 60.0 / 60.1 km included / included / excluded. The default origin is the campsite. An alternate origin leaves the circle centred on Platania. Routes end at access points | Walking and driving routes from the real campsite entrance end at the right parking area or entrance |
| Recommendations and freshness | Closed, unknown, stale and unverified records give the right messages. A missing route gives no invented steps | Category searches return sensible places |
| Web source extraction | An active closure overrides routing. An outdated menu can't supply an estimate | One real municipal notice and one real menu imported with sources and dates |
| Costs | €21–€27 fixture, shared and per-set allocation, party-size question, partial estimate | Spot-check against a real menu |
| Guardrails | Unrelated, mixed and override attempts, model output pointing outside the radius, browser context pointing outside the radius | Try the same with the real model (`scripts/eval_extractor.py`) |
| Languages and voice | Greek and English golden questions, template parity, `/transcribe` → `/chat` → `/speak` with fakes | Mic capture, playback, and Greek place-name recognition and pronunciation checked with a local speaker |
| Offline operation | n/a | See below |

## Offline run (each platform)

1. Clean setup with the internet connected: `scripts/setup_*.sh`, `scripts/valhalla.sh build`.
2. Disconnect from the network (turn Wi-Fi off or unplug the cable).
3. Cold-start `scripts/run_llama_server.sh`, `scripts/valhalla.sh serve` and `main.py`. Confirm that `/health` reports every component as available.
4. In the browser, complete each of these: a walking route, a driving route, a category search, a cost estimate, a refusal, and a voice round trip (speak, check the transcript, send, press Listen).
5. Run `scripts/check_components.py --json docs/bench-<platform>-<date>.json` to record warm latency. Restart the services and repeat to record cold latency.

## Before guests use it

- [ ] `region.center.verified` and `origin.default.verified` are `true`
- [ ] The catalog was built without `--allow-unverified`
- [ ] Licences and attribution recorded (see `docs/architecture.md`)
- [ ] Previous catalog snapshot and routing tiles kept for rollback
