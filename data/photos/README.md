# Place photos

Images shown in the guide's replies. Each file is referenced from a place in the
catalog YAML and is served at `/photos/<file>`; a place without a photo here simply
shows no picture.

```yaml
  - id: milina
    ...
    photos:
      - file: milina-waterfront.jpg          # file name in this folder
        credit: Jane Doe                     # author, exactly as the licence asks
        license: CC BY-SA 4.0                # or "used with permission"
        source_url: https://commons.wikimedia.org/wiki/File:...
        checked_on: 2026-12-06
```

Rules:

- Use only photos you may reuse: your own or the campsite's, the business's with
  written permission, or openly licensed ones (Wikimedia Commons CC BY / CC BY-SA / CC0).
  Do not copy photos from Google Maps, Tripadvisor or booking sites.
- File names: letters, digits, `.`, `_`, `-`; `.jpg`, `.jpeg`, `.png` or `.webp`.
- Keep them small for the offline kiosk: about 1200 px on the long side, under 300 KB.
- The first photo listed is the one shown. `build_catalog.py` warns about missing files.
