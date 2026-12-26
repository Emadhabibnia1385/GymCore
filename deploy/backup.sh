#!/usr/bin/env bash
# ============================================================================
# GymCore database backup.
#
#   sudo bash /opt/gymcore/deploy/backup.sh [--once] [label]
#
# Snapshots the database named by DATABASE_URL in /opt/gymcore/.env into
# /var/backups/gymcore — root-only and gzipped — keeping the newest BACKUP_KEEP
# (default 30) of the daily ones and as many of the others. install.sh runs it
# before it changes anything, so every install and auto-update, and with them
# every migration, starts from a fresh copy; gymcore-backup.timer runs it every
# night with the label «daily».
#
# The uploaded files (receipts, body photos, programs) are kept beside it as one
# mirror, uploads/, so only what is new is copied. A file deleted in the panel
# moves to uploads-removed/ and is gone from there after 30 days. When the disk
# has no room for them the database is still backed up and a warning is printed.
#
# The time of the last good backup is left in <uploads>/.last-backup, where the
# panel's «وضعیت سیستم» reads it.
#
# SQLite goes through SQLite's online backup API, which stays consistent while
# the bots write, and the copy is integrity-checked. PostgreSQL uses pg_dump,
# with credentials passed in the environment, never on the command line (other
# users on a shared server can read command lines).
#
# --once   skip if a backup with this label was made in the last 24 hours, so a
#          retried update keeps its first backup instead of rotating it out.
#
# Exits 0 when there is nothing to back up yet (no .env, or no database file),
# and non-zero when a backup was needed but could not be made.
# ============================================================================
set -euo pipefail

APP_DIR=${GYMCORE_APP_DIR:-/opt/gymcore}
BACKUP_DIR=${GYMCORE_BACKUP_DIR:-/var/backups/gymcore}
ENV_FILE="$APP_DIR/.env"

say() { printf 'backup: %s\n' "$1"; }
die() { printf 'backup: %s\n' "$1" >&2; exit 1; }

read_env() {
  grep -E "^$1=" "$ENV_FILE" 2>/dev/null | tail -n 1 | cut -d= -f2- \
    | sed -E "s/^\"(.*)\"\$/\\1/; s/^'(.*)'\$/\\1/" || true
}

ONCE=false
if [[ "${1:-}" == "--once" ]]; then
  ONCE=true
  shift
fi
LABEL=$(printf '%s' "${1:-manual}" | tr -c 'A-Za-z0-9._-' '_' | cut -c1-60)

[[ -f "$ENV_FILE" ]] || { say "no $ENV_FILE yet — nothing to back up"; exit 0; }

URL=$(read_env DATABASE_URL)
URL=${URL:-sqlite:///./gymcore.db}
KEEP=$(read_env BACKUP_KEEP)
[[ "$KEEP" =~ ^[1-9][0-9]*$ ]] || KEEP=30

if $ONCE; then
  recent=$(find "$BACKUP_DIR" -maxdepth 1 -name "gymcore-*-$LABEL.*.gz" -mmin -1440 \
    2>/dev/null | head -n 1 || true)
  if [[ -n "$recent" ]]; then
    say "already have a backup for $LABEL from the last 24h — keeping it: $recent"
    exit 0
  fi
fi

umask 077
mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
BASE="$BACKUP_DIR/gymcore-$(date -u +%Y%m%dT%H%M%SZ)-$LABEL"

case "$URL" in
  sqlite:///*)
    DB=${URL#sqlite:///}
    DB=${DB%%\?*}
    [[ "$DB" == /* ]] || DB="$APP_DIR/${DB#./}"
    [[ -f "$DB" ]] || { say "no database file at $DB yet — nothing to back up"; exit 0; }
    OUT="$BASE.db"
    # With many coaches there is a file for each beside it (gymcore-ws_7.db) and one for the
    # platform. All of them go into one .tar, or a restore would bring back only the first coach.
    PLATFORM_DB="${DB%.*}-platform.${DB##*.}"
    [[ -f "$PLATFORM_DB" ]] && OUT="$BASE.tar"
    python3 - "$DB" "$OUT" <<'PY' || { rm -rf "$OUT" "$OUT.parts"; die "SQLite backup of $DB failed"; }
import shutil
import sqlite3
import sys
import tarfile
from pathlib import Path


def copy(path, to):
    source = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    target = sqlite3.connect(to)
    try:
        source.backup(target)
        result = target.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        target.close()
        source.close()
    if result != "ok":
        sys.exit(f"integrity check of the copy of {path.name} failed: {result}")


main, out = Path(sys.argv[1]), Path(sys.argv[2])
if out.suffix != ".tar":
    copy(main, out)
else:
    parts = Path(f"{out}.parts")
    parts.mkdir()
    own = sorted(main.parent.glob(f"{main.stem}-ws_*{main.suffix}"))
    with tarfile.open(out, "w") as archive:
        for path in [main, main.with_name(f"{main.stem}-platform{main.suffix}"), *own]:
            copy(path, parts / path.name)
            archive.add(parts / path.name, path.name)
            (parts / path.name).unlink()
    shutil.rmtree(parts)
PY
    ;;
  sqlite:*)
    say "in-memory SQLite — nothing to back up"
    exit 0
    ;;
  postgresql*|postgres:*)
    command -v pg_dump >/dev/null 2>&1 \
      || die "pg_dump not found — install postgresql-client, or set BACKUP_BEFORE_UPDATE=false"
    OUT="$BASE.sql"
    python3 - "$URL" "$OUT" <<'PY' || { rm -f "$OUT"; die "pg_dump failed"; }
import os
import subprocess
import sys
from urllib.parse import parse_qs, unquote, urlsplit

url = urlsplit(sys.argv[1])
env = dict(os.environ)
for key, value in (
    ("PGHOST", url.hostname),
    ("PGPORT", url.port),
    ("PGUSER", url.username),
    ("PGPASSWORD", url.password),
    ("PGDATABASE", url.path.lstrip("/")),
):
    if value:
        env[key] = unquote(str(value))
sslmode = parse_qs(url.query).get("sslmode")
if sslmode:
    env["PGSSLMODE"] = sslmode[0]
with open(sys.argv[2], "wb") as out:
    subprocess.run(["pg_dump", "--no-owner"], stdout=out, env=env, check=True)
PY
    ;;
  *)
    die "unsupported DATABASE_URL scheme '${URL%%:*}'"
    ;;
esac

gzip -9 -f "$OUT"
chmod 600 "$OUT.gz"

# Keep only the newest $KEEP daily backups, and the newest $KEEP of the others: a day
# with many updates must not push last week's copies out.
prune() { tail -n +"$((KEEP + 1))" | while IFS= read -r old; do rm -f -- "$old"; done; }
ls -1t "$BACKUP_DIR"/gymcore-*.gz 2>/dev/null | grep -- '-daily\.' | prune || true
ls -1t "$BACKUP_DIR"/gymcore-*.gz 2>/dev/null | grep -v -- '-daily\.' | prune || true

UPLOADS=$(read_env UPLOAD_DIR)
UPLOADS=${UPLOADS:-uploads}
[[ "$UPLOADS" == /* ]] || UPLOADS="$APP_DIR/${UPLOADS#./}"
FILES=""
if [[ -d "$UPLOADS" ]]; then
  python3 - "$UPLOADS" "$BACKUP_DIR" <<'PY' || { FILES=" no-files"; say "WARNING: the uploaded files were not copied"; }
import os
import shutil
import sys
import time
from pathlib import Path

source, target = Path(sys.argv[1]), Path(sys.argv[2]) / "uploads"
removed = target.with_name("uploads-removed")
target.mkdir(exist_ok=True)


def files(root):
    return {p.relative_to(root) for p in root.rglob("*") if p.is_file() and not p.is_symlink()}


def changed(name):
    old, new = target / name, source / name
    if not old.exists():
        return True
    a, b = old.stat(), new.stat()
    return a.st_size != b.st_size or a.st_mtime_ns != b.st_mtime_ns


now = files(source) - {Path(".last-backup")}
for name in files(target) - now:
    (removed / name).parent.mkdir(parents=True, exist_ok=True)
    os.replace(target / name, removed / name)
    os.utime(removed / name)
if removed.exists():
    for name in files(removed):
        if time.time() - (removed / name).stat().st_mtime > 30 * 86400:
            (removed / name).unlink()

new = [name for name in now if changed(name)]
size = sum((source / name).stat().st_size for name in new)
if size + 500 * 2**20 > shutil.disk_usage(target).free:
    sys.exit("backup: not enough room on the disk for the uploaded files")
for name in new:
    (target / name).parent.mkdir(parents=True, exist_ok=True)
    part = target / name.with_name(name.name + ".part")
    shutil.copy2(source / name, part)
    os.replace(part, target / name)
PY
  # Readable by the panel; it says when, never where or what.
  echo "$(date -u +%Y-%m-%dT%H:%M:%S+00:00)$FILES" > "$UPLOADS/.last-backup.new"
  chmod 644 "$UPLOADS/.last-backup.new"
  mv -f "$UPLOADS/.last-backup.new" "$UPLOADS/.last-backup"
fi

say "saved $OUT.gz ($(du -h "$OUT.gz" | cut -f1))"
