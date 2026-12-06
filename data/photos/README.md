# Place photos

These are offline images for catalog places. Reference each file from the catalog
YAML. The app serves it under `/photos/<file>`. The front-page e-receptionist is a
bundled UI asset in `platania_guide/web/`.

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
- The guide shows the first listed image whose file exists, with its credit and licence.
  `build_catalog.py` warns about missing files. Rebuild and restart after changing catalog references.
- `scripts/commons_photos.py` and `scripts/openverse_photos.py` can help find candidates
  while online. Review the match and licence before using `--write`.

The additional-photo link opens an online image search independently of the local photo.
[Catalog review and publishing](../../docs/data-refresh.md#photos)
