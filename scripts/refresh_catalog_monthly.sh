#!/usr/bin/env bash
# Research a temporary YAML copy and let the existing importer publish it.
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
project="$PWD"
codex_bin="${PLATANIA_CODEX_BIN:-codex}"
seed="$project/data/seed/places.yaml"
routes="$project/data/seed/routes.yaml"
completed_cycle="$project/data/.catalog-refresh-month"
export TZ=Europe/Amsterdam

exec 9>"$project/data/.catalog-refresh.lock"
if ! flock -n 9; then
    echo "A catalog refresh is already running."
    exit 0
fi

# Before 09:00 on the first, the most recent due run is still last month's.
read -r cycle day hour < <(date '+%Y-%m %d %H')
if [[ "$day" == 01 && "$hour" < 09 ]]; then
    cycle="$(date -d yesterday +%Y-%m)"
fi

if [[ "${1:-}" == --initialize ]]; then
    if [[ ! -e "$completed_cycle" ]]; then
        printf '%s\n' "$cycle" > "$completed_cycle"
    fi
    exit 0
fi
if [[ -f "$completed_cycle" && "$(< "$completed_cycle")" == "$cycle" ]]; then
    echo "The catalog refresh for $cycle has already completed."
    exit 0
fi

stage="$(mktemp -d "$project/data/.catalog-refresh.XXXXXXXX")"
trap 'rm -rf -- "$stage"' EXIT
cp -- "$seed" "$stage/original.yaml"
cp -- "$seed" "$stage/places.yaml"
cp -- "$routes" "$stage/routes.yaml"

{
    date -I
    cat "$project/scripts/monthly_catalog_research.txt"
    printf '\nProject research guide: %s/docs/data-refresh.md\n' "$project"
} | "$codex_bin" --search --ask-for-approval never exec --sandbox workspace-write \
    --skip-git-repo-check --ephemeral --cd "$stage" -

if [[ ! -f "$stage/places.yaml" || -L "$stage/places.yaml" ]]; then
    echo "Research did not produce a regular catalog file." >&2
    exit 1
fi
if [[ ! -f "$stage/research-complete" ]]; then
    echo "Research did not complete." >&2
    exit 1
fi
printf '%s\n' "$cycle" > "$stage/cycle"
if cmp -s -- "$stage/original.yaml" "$stage/places.yaml"; then
    mv -- "$stage/cycle" "$completed_cycle"
    echo "No catalog changes to publish."
    exit 0
fi
if ! cmp -s -- "$seed" "$stage/original.yaml" || ! cmp -s -- "$routes" "$stage/routes.yaml"; then
    echo "Catalog sources changed during research. No update was published." >&2
    exit 1
fi

"$project/.venv/bin/python" "$project/scripts/build_catalog.py" "$stage/places.yaml" --allow-unverified
mv -- "$stage/places.yaml" "$seed"
mv -- "$stage/cycle" "$completed_cycle"
