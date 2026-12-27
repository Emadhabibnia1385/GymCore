#!/usr/bin/env bash
# ============================================================================
# GymCore installer for Debian/Ubuntu.
#
#   git clone https://github.com/Emadhabibnia1385/GymCore.git
#   cd GymCore && sudo bash install.sh
#
# Safe by design: installs into a dedicated user + directory, binds the API to
# loopback on a configurable non-privileged port, and touches ONLY GymCore's own
# systemd services. It never edits nginx, firewall rules, ports 80/443, Docker,
# or any other application on this server.
# ============================================================================
set -euo pipefail

APP_USER=gymcore
APP_DIR=/opt/gymcore
DEFAULT_PORT=8815
SRC_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_URL="https://github.com/Emadhabibnia1385/GymCore.git"
SRC_REPO=/opt/gymcore-src   # source clone the auto-updater pulls into

green() { printf '\033[0;32m%s\033[0m\n' "$1"; }
warn()  { printf '\033[0;33m%s\033[0m\n' "$1"; }
err()   { printf '\033[0;31m%s\033[0m\n' "$1" >&2; }

# Unit files + the runner's exec bit. Re-run on EVERY install so an existing
# timer keeps working: the runner lives under deploy/, which rsync syncs, and
# a stale unit pointing at an older path is corrected here.
install_autoupdate_units() {
  chmod 0755 "$APP_DIR/deploy/autoupdate.sh"
  install -m 0644 "$APP_DIR/deploy/systemd/gymcore-update.service" /etc/systemd/system/
  install -m 0644 "$APP_DIR/deploy/systemd/gymcore-update.timer"   /etc/systemd/system/
  rm -f "$APP_DIR/autoupdate.sh"   # legacy copy that rsync --delete used to eat
  systemctl daemon-reload
}

setup_autoupdate() {
  green "==> Enabling auto-update (checks GitHub every minute)..."
  command -v git >/dev/null 2>&1 || apt-get install -y git
  [ -d "$SRC_REPO/.git" ] || git clone --depth 20 "$REPO_URL" "$SRC_REPO"
  install_autoupdate_units
  systemctl enable --now gymcore-update.timer
  green "==> Auto-update ON.  status: systemctl status gymcore-update.timer"
}

disable_autoupdate() {
  systemctl disable --now gymcore-update.timer >/dev/null 2>&1 || true
  green "==> Auto-update OFF."
}

[[ $EUID -eq 0 ]] || { err "Run as root:  sudo bash install.sh"; exit 1; }
command -v apt-get >/dev/null 2>&1 || { err "This installer supports Debian/Ubuntu (apt)."; exit 1; }

green "==> GymCore installer"

# --- 0. back up the database before anything changes (existing installs) ---
# Every install and every auto-update passes through here first, so no
# migration ever runs without a fresh copy. If the backup fails, stop — nothing
# on this server has been touched yet. `--once` keeps the first backup of an
# update that gets retried rather than rotating it out with later copies.
if [[ -f "$APP_DIR/.env" ]]; then
  backup_setting=$(grep -E '^BACKUP_BEFORE_UPDATE=' "$APP_DIR/.env" | cut -d= -f2- | tr 'A-Z' 'a-z' || true)
  if [[ "$backup_setting" == "false" ]]; then
    warn "==> BACKUP_BEFORE_UPDATE=false — installing WITHOUT a database backup."
  else
    green "==> Backing up the database..."
    target=$(git -C "$SRC_DIR" rev-parse --short HEAD 2>/dev/null || echo unknown)
    label="${GYMCORE_PREVIOUS_COMMIT:+${GYMCORE_PREVIOUS_COMMIT}-to-}${target}"
    if ! GYMCORE_APP_DIR="$APP_DIR" bash "$SRC_DIR/deploy/backup.sh" --once "$label"; then
      err "!! Database backup failed — installation stopped before changing anything."
      exit 1
    fi
  fi
fi

# --- 1. system packages (only what we need) ---
green "==> Installing system packages (python3, venv, pip, rsync)..."
apt-get update -y
apt-get install -y --no-install-recommends python3 python3-venv python3-pip rsync

# --- 2. dedicated system user ---
if ! id "$APP_USER" >/dev/null 2>&1; then
  green "==> Creating system user '$APP_USER'..."
  useradd --system --home "$APP_DIR" --shell /usr/sbin/nologin "$APP_USER"
fi

# --- 3. install application files ---
green "==> Installing application to $APP_DIR..."
mkdir -p "$APP_DIR"
rsync -a --delete \
  --exclude '.git' --exclude '.venv' --exclude '.env' \
  --exclude '__pycache__' --exclude '*.db' --exclude 'uploads' \
  --exclude 'web/node_modules' \
  "$SRC_DIR"/ "$APP_DIR"/

# --- 4. virtualenv + pinned dependencies ---
green "==> Creating virtualenv and installing dependencies..."
python3 -m venv "$APP_DIR/.venv"
"$APP_DIR/.venv/bin/pip" install --upgrade pip -q
"$APP_DIR/.venv/bin/pip" install -q -r "$APP_DIR/requirements.txt"

# --- 5. environment file (secrets never printed) ---
if [[ ! -f "$APP_DIR/.env" ]]; then
  green "==> Creating .env from template..."
  cp "$APP_DIR/.env.example" "$APP_DIR/.env"
  SECRET=$(head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n')
  sed -i "s|^SECRET_KEY=.*|SECRET_KEY=${SECRET}|" "$APP_DIR/.env"
  warn ""
  warn "!! Now set these in $APP_DIR/.env (values are never shown by this script):"
  warn "     TELEGRAM_BOT_TOKEN, TELEGRAM_OWNER_IDS"
  warn "     BALE_BOT_TOKEN,     BALE_OWNER_IDS"
  warn "     DATABASE_URL   (keep the SQLite default for a simple setup)"
  warn "     APP_PORT       (default ${DEFAULT_PORT})"
  read -r -p "Press Enter to edit .env now..." _ || true
  "${EDITOR:-nano}" "$APP_DIR/.env" || true
fi
chmod 600 "$APP_DIR/.env"
chown -R "$APP_USER":"$APP_USER" "$APP_DIR"

# --- 6. port safety check (never kills the occupant) ---
read_env() { grep -E "^$1=" "$APP_DIR/.env" 2>/dev/null | cut -d= -f2- || true; }
APP_HOST=$(read_env APP_HOST); APP_HOST=${APP_HOST:-127.0.0.1}
APP_PORT=$(read_env APP_PORT); APP_PORT=${APP_PORT:-$DEFAULT_PORT}
if ss -tulpn 2>/dev/null | grep -q ":${APP_PORT} "; then
  # If OUR own api service holds the port, this is a re-install/update — fine.
  if systemctl is-active --quiet gymcore-api 2>/dev/null; then
    green "==> Port ${APP_PORT} is held by GymCore's own api service (re-install) — OK."
  else
    err ""
    err "!! Port ${APP_PORT} is already in use by another service on this server."
    err "   Set a free APP_PORT in $APP_DIR/.env and run install.sh again."
    err "   Installation stopped — nothing else on this server was changed."
    exit 1
  fi
else
  green "==> Port ${APP_PORT} on ${APP_HOST} is free."
fi

# --- 7. database migrations ---
green "==> Applying database migrations (alembic upgrade head)..."
sudo -u "$APP_USER" bash -c "cd '$APP_DIR' && '$APP_DIR/.venv/bin/alembic' upgrade head"
# Every coach of the platform has a database of their own; does nothing without PLATFORM_DOMAIN.
sudo -u "$APP_USER" bash -c "cd '$APP_DIR' && '$APP_DIR/.venv/bin/python' -m app.platform.provision"

# --- 8. systemd services (GymCore-only, clearly named) ---
green "==> Installing systemd services..."
install -m 0644 "$APP_DIR/deploy/systemd/gymcore-api.service"    /etc/systemd/system/
install -m 0644 "$APP_DIR/deploy/systemd/gymcore-worker.service" /etc/systemd/system/

TELEGRAM_TOKEN=$(read_env TELEGRAM_BOT_TOKEN)
BALE_TOKEN=$(read_env BALE_BOT_TOKEN)
# With many coaches both services run: each coach connects their own bots from their panel.
PLATFORM=$(read_env PLATFORM_DOMAIN)
SERVICES=(gymcore-api gymcore-worker)
if [[ -n "$TELEGRAM_TOKEN$PLATFORM" ]]; then
  install -m 0644 "$APP_DIR/deploy/systemd/gymcore-telegram.service" /etc/systemd/system/
  SERVICES+=(gymcore-telegram)
else
  warn "   (TELEGRAM_BOT_TOKEN empty — Telegram bot service not started)"
fi
if [[ -n "$BALE_TOKEN$PLATFORM" ]]; then
  install -m 0644 "$APP_DIR/deploy/systemd/gymcore-bale.service" /etc/systemd/system/
  SERVICES+=(gymcore-bale)
else
  warn "   (BALE_BOT_TOKEN empty — Bale bot service not started)"
fi

# The nightly backup. BACKUP_DAILY=false in .env leaves it off (a server with its own backups).
install -m 0644 "$APP_DIR/deploy/systemd/gymcore-backup.service" /etc/systemd/system/
install -m 0644 "$APP_DIR/deploy/systemd/gymcore-backup.timer"   /etc/systemd/system/

systemctl daemon-reload
if [[ "$(read_env BACKUP_DAILY | tr 'A-Z' 'a-z')" == "false" ]]; then
  systemctl disable --now gymcore-backup.timer >/dev/null 2>&1 || true
  warn "==> BACKUP_DAILY=false — no nightly backup."
else
  systemctl enable --now gymcore-backup.timer
  green "==> Nightly backup is ON (04:00 Tehran, /var/backups/gymcore)."
fi
green "==> Starting GymCore services: ${SERVICES[*]}"
for svc in "${SERVICES[@]}"; do
  systemctl enable "$svc" >/dev/null 2>&1 || true
  systemctl restart "$svc"
done

# A platform of its own beside this panel (deploy/platform.sh) runs the same code: it follows here.
if [[ -f /etc/systemd/system/gymcore-platform-api.service ]]; then
  bash "$APP_DIR/deploy/platform.sh" update || warn "!! The platform did not restart: journalctl -u gymcore-platform-api"
fi

# --- management command: `sudo gymcore` opens the menu anytime ---
if [[ -f "$SRC_DIR/gymcore.sh" ]]; then
  install -m 0755 "$SRC_DIR/gymcore.sh" /usr/local/bin/gymcore
  green "==> Installed the 'gymcore' command — run 'sudo gymcore' for the menu."
fi

# --- auto-update (interactive only; the auto-update run itself has no tty) ---
if systemctl is-enabled --quiet gymcore-update.timer 2>/dev/null; then
  install_autoupdate_units   # self-heal: keep the enabled timer pointing at the runner
  green "==> Auto-update is already ON."
elif [ -t 0 ]; then
  read -r -p "Enable auto-update? (check GitHub every minute & apply) [y/N] " au || true
  [[ "${au:-N}" =~ ^[Yy]$ ]] && setup_autoupdate
fi

# --- 9. summary ---
green ""
green "==> GymCore is installed and running."
for svc in "${SERVICES[@]}"; do
  systemctl --no-pager --lines=0 status "$svc" 2>/dev/null || true
done
green ""
green "Manage the services:"
green "  systemctl status gymcore-api"
green "  systemctl restart gymcore-telegram"
green "  journalctl -u gymcore-bale -f"
green "  journalctl -u gymcore-worker -f"
green ""
green "Health check:  curl http://${APP_HOST}:${APP_PORT}/health"
green "The bots use long polling — no public web endpoint or open port is required."
