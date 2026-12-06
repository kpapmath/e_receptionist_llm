#!/usr/bin/env bash
# Local Valhalla router in Docker, with tiles stored under data/valhalla/.
#
#   scripts/valhalla.sh build   # download the OSM extract and build tiles (internet, ~30+ min)
#   scripts/valhalla.sh serve   # serve existing tiles on 127.0.0.1:8002 (offline)
#   scripts/valhalla.sh stop
#
# The Greece extract covers the 60 km circle plus a wide buffer, so road detours
# that cross the boundary still route. Record the extract date in data/valhalla/EXTRACT_DATE.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
source scripts/versions.env
DATA="$ROOT/data/valhalla"
NAME=platania-valhalla
mkdir -p "$DATA"

case "${1:-}" in
  build)
    docker rm -f "$NAME" >/dev/null 2>&1 || true
    docker run --rm --name "$NAME-build" -v "$DATA:/custom_files" \
      -e tile_urls="$OSM_EXTRACT_URL" -e serve_tiles=False -e build_admins=True -e build_time_zones=True \
      -e force_rebuild=True "$VALHALLA_IMAGE"
    date -u +%F > "$DATA/EXTRACT_DATE"
    echo "Tiles built in $DATA (extract $(cat "$DATA/EXTRACT_DATE"), image $VALHALLA_IMAGE)"
    ;;
  serve)
    [ -n "$(ls -A "$DATA" 2>/dev/null)" ] || { echo "no tiles; run: $0 build" >&2; exit 1; }
    docker rm -f "$NAME" >/dev/null 2>&1 || true
    docker run -d --name "$NAME" -p 127.0.0.1:8002:8002 -v "$DATA:/custom_files" \
      -e use_tiles_ignore_pbf=True -e build_tar=False -e serve_tiles=True "$VALHALLA_IMAGE"
    echo "Valhalla starting on http://127.0.0.1:8002 (check: curl -s 127.0.0.1:8002/status)"
    ;;
  stop)
    docker rm -f "$NAME"
    ;;
  *)
    echo "usage: $0 build|serve|stop" >&2; exit 2 ;;
esac
