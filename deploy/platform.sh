#!/usr/bin/env bash
# ============================================================================
# A GymCore platform beside a panel that is already here: the landing page, the
# owner's income and customers, and every coach who orders a panel.
#
#   sudo bash /opt/gymcore/deploy/platform.sh install gymcore.example [port]
#   sudo bash /opt/gymcore/deploy/platform.sh owner "name" [--month 999000]
#   sudo bash /opt/gymcore/deploy/platform.sh backup [label]
#
# It uses the code of /opt/gymcore and nothing else of it: the settings, the
# secret key, the databases and the files are in /var/lib/gymcore-platform and the
# backups in /var/backups/gymcore-platform. install.sh restarts it after each update,
# and it backs up and migrates its databases as it starts.
#
# Like install.sh it touches only its own services, never the web server.
# ============================================================================
set -euo pipefail

CODE=/opt/gymcore
HOME_DIR=/var/lib/gymcore-platform
BACKUPS=/var/backups/gymcore-platform
RUN_AS=gymcore
SERVICES=(gymcore-platform-api gymcore-platform-worker gymcore-platform-telegram gymcore-platform-bale)

say() { printf '==> %s\n' "$1"; }
die() { printf '!! %s\n' "$1" >&2; exit 1; }

[[ $EUID -eq 0 ]] || die "Run as root: sudo bash $0 ..."

start() {
  local unit
  for unit in "${SERVICES[@]/%/.service}" gymcore-platform-backup.service gymcore-platform-backup.timer; do
    install -m 0644 "$CODE/deploy/systemd/$unit" /etc/systemd/system/
  done
  systemctl daemon-reload
  systemctl enable --quiet "${SERVICES[@]}"
  systemctl enable --quiet --now gymcore-platform-backup.timer
  systemctl restart "${SERVICES[@]}"
  say "Running: ${SERVICES[*]}"
}

case "${1:-}" in
  install)
    domain=${2:-}
    port=${3:-8825}
    [[ "$domain" =~ ^[a-z0-9.-]+\.[a-z]{2,}$ ]] || die "Which domain? platform.sh install gymcore.example [port]"
    [[ "$port" =~ ^[0-9]{4,5}$ ]] || die "Not a port: $port"
    [[ -x "$CODE/.venv/bin/python" ]] || die "Run install.sh first: there is no $CODE/.venv"
    if [[ ! -f "$HOME_DIR/.env" ]]; then
      ! ss -tln | grep -q ":$port " || die "Port $port is in use; give another one"
      install -d -m 0750 -o "$RUN_AS" -g "$RUN_AS" "$HOME_DIR"
      # Made under another name first: a half-written .env is never taken for a finished one.
      ( umask 077; cat > "$HOME_DIR/.env.new" <<ENV
APP_ENV=production
APP_HOST=127.0.0.1
APP_PORT=$port
APP_BASE_URL=https://$domain
PLATFORM_DOMAIN=$domain
PLATFORM_ONLY=true
SECRET_KEY=$(head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n')
DATABASE_URL=sqlite:///$HOME_DIR/gymcore.db
UPLOAD_DIR=$HOME_DIR/uploads
TIMEZONE=Asia/Tehran
LOG_LEVEL=INFO
# The owner's own bots, for news of orders and payments. Optional; restart after filling them in.
TELEGRAM_BOT_TOKEN=
TELEGRAM_OWNER_IDS=
BALE_BOT_TOKEN=
BALE_OWNER_IDS=
ENV
      )
      chown "$RUN_AS:$RUN_AS" "$HOME_DIR/.env.new"
      mv "$HOME_DIR/.env.new" "$HOME_DIR/.env"
      say "Settings are in $HOME_DIR/.env. Keep a copy of its SECRET_KEY apart from the backups."
    fi
    install -d -m 0750 -o "$RUN_AS" -g "$RUN_AS" "$HOME_DIR/uploads"
    start
    say "Next: the web server (deploy/nginx/gymcore-platform.conf), then: platform.sh owner \"name\" --month 999000"
    ;;
  update)
    [[ -f "$HOME_DIR/.env" ]] || die "Not installed here"
    start
    ;;
  owner)
    shift
    cd "$HOME_DIR"
    runuser -u "$RUN_AS" -- env PYTHONPATH="$CODE" "$CODE/.venv/bin/python" -m app.platform.owner "$@"
    ;;
  backup)
    export GYMCORE_APP_DIR=$HOME_DIR GYMCORE_BACKUP_DIR=$BACKUPS
    if [[ -n "${2:-}" ]]; then
      exec bash "$CODE/deploy/backup.sh" "$2"
    fi
    # As it starts: one copy for each set of migrations, not one for each restart.
    exec bash "$CODE/deploy/backup.sh" --once \
      "before-$(printf "%s\n" "$CODE"/migrations/versions/*.py "$CODE"/migrations_platform/versions/*.py | cksum | cut -d' ' -f1)"
    ;;
  *) die "platform.sh install <domain> [port] | owner <name> [--month TOMAN] | update | backup [label]" ;;
esac
