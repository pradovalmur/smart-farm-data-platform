#!/usr/bin/env bash

set -euo pipefail

umask 077

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

REPORT_DIR="${REPORT_DIR:-$HOME/projects/smart-farm-generated-reports}"

if [[ $# -gt 1 ]]; then
    echo "Usage: $0 [YYYY-MM-DD]" >&2
    exit 2
fi

if [[ $# -eq 1 ]]; then
    REPORT_DATE="$1"
else
    REPORT_DATE="$(python3 -c '
from datetime import UTC, datetime, timedelta
print((datetime.now(UTC).date() - timedelta(days=1)).isoformat())
')"
fi

python3 - "$REPORT_DATE" <<'PY'
import re
import sys
from datetime import date

value = sys.argv[1]

try:
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value) is None:
        raise ValueError("Invalid date format")

    selected = date.fromisoformat(value)

    if not date(1, 1, 30) <= selected <= date(9999, 12, 30):
        raise ValueError("Date outside supported range")

except ValueError as error:
    print(error, file=sys.stderr)
    sys.exit(2)
PY

mkdir -p "$REPORT_DIR"

REPORT_DIR="$(cd "$REPORT_DIR" && pwd)"

LOCK_DIR="$REPORT_DIR/.report-generation.lock"

if ! mkdir "$LOCK_DIR" 2>/dev/null; then
    echo "[ERROR] Another reporting execution is active or lock unavailable" >&2
    exit 1
fi

TEMP_FILE=""

cleanup() {
    if [[ -n "$TEMP_FILE" ]]; then
        rm -f "$TEMP_FILE"
    fi

    rmdir "$LOCK_DIR"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

TEMP_FILE="$(mktemp "$REPORT_DIR/.report-XXXXXXXX")"

cd "$PROJECT_DIR"

echo "[INFO] Generating report for $REPORT_DATE" >&2

docker compose run --rm --no-deps -T api \
    smart-farm-report \
    --date "$REPORT_DATE" \
    --format json \
    > "$TEMP_FILE"

python3 - "$TEMP_FILE" "$REPORT_DATE" <<'PY'
import json
import sys
from pathlib import Path

report = json.loads(Path(sys.argv[1]).read_text())

if report["report_date"] != sys.argv[2]:
    raise RuntimeError("Unexpected reporting date")

if len(report["cows"]) != report["summary"]["eligible_cows"]:
    raise RuntimeError("Inconsistent report population")

print("[OK] Generated JSON report validated")
PY

DESTINATION="$REPORT_DIR/daily-report-$REPORT_DATE.json"

mv -f "$TEMP_FILE" "$DESTINATION"

echo "[OK] Report published: $DESTINATION"
