# Release checklist

Record the app revision, exact model file, catalog snapshot date and schema, Valhalla image and routing graph build date, and platform for each release candidate. Run the automated tests and complete the manual checks with the real services on Ubuntu and macOS.

| Area | Verify |
| --- | --- |
| Location and routing | Check the Platania centre and the actual Camping Louisa entrance. Confirm that destinations 59.9 and 60.0 km away qualify and 60.1 km does not. Test the airport exception, alternate origins for regular directions, access-point routing, closures, and unavailable routes. |
| Catalog and beaches | Review a sourced beach establishment record, a linked restaurant within 300 m of the beach point, and the current-road-conditions notice for a beach with no listed establishments. Check dated menus, stale prices, timetables, sourced photos, and an active access notice. |
| Day trips | Start and finish at the campsite. Check one and multiple stops, a first-leg cap, the driving-distance choices, and walking without a driving-distance prompt. Verify that distances use routed legs and that visit, travel, and return time fit the budget. Retry a varied trip and confirm the same constraints. Confirm a missing route or ferry schedule is handled without invented times. |
| Conversation | Test topic questions, Previous back to the home boundary, keyboard opening and closing, paging, expanding a description, and changing preferences after an answer. Verify reduced-motion presentation and the desktop idle reset. |
| Extraction and scope | Check multilingual fixtures with `scripts/eval_extractor.py` and the keyword fallback. Try ambiguous names, mixed and unrelated requests, and out-of-area destinations. |
| Costs | Check per-person, shared and per-set charges, including the €21–€27 fixture. Verify that missing or stale prices produce the intended partial or unavailable estimate. |
| Languages and voice | Confirm template coverage for all configured languages. Test real microphone capture and editable transcripts. Check optional synthesis with installed voices, including local place names. |
| Operator and privacy | Verify password-protected settings and logs. Confirm raw guest-message logging is off in the guest configuration and that recorded audio is discarded after transcription. |

## Offline run

1. Install the optional runtimes, model files, configured system voices, Valhalla image and graph, and compatible SQLite catalog while online.
2. Disconnect internet access and cold-start the model, router, and browser or desktop app. Check [the health endpoint](http://127.0.0.1:8000/health) when using the standard browser server. Disabled optional components should match the release configuration.
3. Complete a recommendation, a walking and a driving route, a day trip, an available or partial cost estimate, and a refusal. Repeat with the kiosk and offline photos. Test models and speech only where configured. External Google Maps, image-search, and source pages require internet access.
4. Save warm and cold latency measurements with the release record. See [component diagnostics](quickstart.md#check-the-components) for the Greek and English fixture configuration and manual checks for other languages.

## Before guests use it

- [ ] Verify and record both location points in [settings.yaml](../config/settings.yaml). The shipped centre is still marked unverified.
- [ ] Build the guest catalog without `--allow-unverified` and retain a tested rollback snapshot.
- [ ] Retain compatible routing tiles and record the Valhalla image and graph build date.
- [ ] Record model, runtime, catalog, and asset licences and attribution. Include OpenStreetMap ODbL attribution, the model cards for the packaged Qwen3 and Whisper weights, and the actual terms for redistributed photos, ratings, menus, or documents.
- [ ] Confirm the app is reachable only over loopback on the guest device and that external links behave as expected.
