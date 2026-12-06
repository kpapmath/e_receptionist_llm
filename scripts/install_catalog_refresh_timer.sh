#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
codex_bin="$(command -v codex)"
unit_dir="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
mkdir -p -- "$unit_dir"

cat > "$unit_dir/platania-catalog-refresh.service" <<UNIT
[Unit]
Description=Research and refresh the Platania guide catalog

[Service]
Type=oneshot
Environment="PLATANIA_CODEX_BIN=$codex_bin"
ExecStart=/bin/bash "$PWD/scripts/refresh_catalog_monthly.sh"
TimeoutStartSec=45min
UNIT

cat > "$unit_dir/platania-catalog-refresh.timer" <<'UNIT'
[Unit]
Description=Refresh the Platania guide catalog monthly

[Timer]
OnCalendar=*-*-01 09:00:00 Europe/Amsterdam
Persistent=true

[Install]
WantedBy=timers.target
UNIT

bash scripts/refresh_catalog_monthly.sh --initialize
systemctl --user daemon-reload
systemctl --user enable --now platania-catalog-refresh.timer
systemctl --user list-timers --all platania-catalog-refresh.timer
