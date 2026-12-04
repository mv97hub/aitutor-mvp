#!/usr/bin/env bash
# Idempotently create GitHub Issues (and optionally attach them to a GitHub Project)
# for DFA-01 through DFA-12 directly from docs/duolingo-for-anything-tdd-tasks.md.
#
# Usage:
#   bash scripts/create_duolingo_for_anything_issues.sh
#   bash scripts/create_duolingo_for_anything_issues.sh --project 1 --owner mv97hub
#   bash scripts/create_duolingo_for_anything_issues.sh --dry-run

set -euo pipefail

REPO="mv97hub/aitutor-mvp"
PROJECT_NUM=""
PROJECT_OWNER="mv97hub"
DRY_RUN=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --repo) REPO="$2"; shift 2 ;;
    --project) PROJECT_NUM="$2"; shift 2 ;;
    --owner) PROJECT_OWNER="$2"; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    *) echo "Unknown flag: $1" >&2; exit 1 ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
TASKS_MD="$ROOT_DIR/docs/duolingo-for-anything-tdd-tasks.md"

if [[ ! -f "$TASKS_MD" ]]; then
  echo "Missing $TASKS_MD" >&2
  exit 1
fi

if [[ "$DRY_RUN" -eq 0 ]]; then
  gh auth status >/dev/null
  for lbl in "duolingo-for-anything:1D4ED8:Duolingo for Anything roadmap" \
             "tdd-e2e:0F766E:Strict Red-Green-Verify E2E TDD slice" \
             "phase:P0:B91C1C:Phase P0 surgical UX & fence fixes" \
             "phase:P1:2563EB:Phase P1 Winding Path & Unit Guidebooks" \
             "phase:P2:7C3AED:Phase P2 <100ms Stage Studio & 4-Rung Cards" \
             "phase:P3:D97706:Phase P3 CURR Habit Engine & Celebrations"; do
    IFS=":" read -r name color desc <<< "$lbl"
    gh label create "$name" --repo "$REPO" --color "$color" --description "$desc" --force >/dev/null
  done
fi

python3 - "$TASKS_MD" "$REPO" "$PROJECT_NUM" "$PROJECT_OWNER" "$DRY_RUN" <<'PY'
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

tasks_md = Path(sys.argv[1]).read_text(encoding="utf-8")
repo, project_num, project_owner, dry_run = sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5])

pattern = re.compile(
    r"^### `(DFA-\d+)` \(`(P\d)`\): (.+?)\n\n(.*?)(?=\n---\n|\Z)",
    re.M | re.S,
)
matches = list(pattern.finditer(tasks_md))
if len(matches) != 12:
    raise SystemExit(f"Expected 12 DFA tasks, parsed {len(matches)}")

existing_titles: set[str] = set()
if not dry_run:
    res = subprocess.run(
        ["gh", "issue", "list", "--repo", repo, "--state", "all", "--limit", "200", "--json", "title"],
        capture_output=True,
        text=True,
        check=True,
    )
    existing_titles = {row["title"] for row in json.loads(res.stdout)}

for m in matches:
    dfa_id, phase, short_title, section_body = m.group(1), m.group(2), m.group(3).strip(), m.group(4).strip()
    issue_title = f"[{dfa_id}][{phase}] {short_title}"
    body = (
        f"**Spec Source:** [`docs/duolingo-for-anything-tdd-tasks.md`](https://github.com/{repo}/blob/main/docs/duolingo-for-anything-tdd-tasks.md) · "
        f"**Architecture Blueprint:** [`docs/duolingo-for-anything-blueprint.md`](https://github.com/{repo}/blob/main/docs/duolingo-for-anything-blueprint.md)\n\n"
        f"> **Mandatory E2E TDD Workflow:** Write failing backend (`pytest`) + connected UI/E2E (`Vitest`/`Playwright`) tests **first** (`RED`), record the failing command/output in the PR, implement the minimal vertical slice (`GREEN`), and verify all linked `DFA-GATE-*` invariants before merge.\n\n"
        f"{section_body}\n"
    )
    labels = f"duolingo-for-anything,tdd-e2e,phase:{phase}"

    if any(t.startswith(f"[{dfa_id}]") for t in existing_titles):
        print(f"SKIP (already exists): {issue_title}")
        continue

    if dry_run:
        print(f"[DRY-RUN] Would create: {issue_title} (labels: {labels}, body={len(body)} chars)")
        continue

    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as tf:
        tf.write(body)
        body_path = tf.name

    out = subprocess.run(
        [
            "gh", "issue", "create",
            "--repo", repo,
            "--title", issue_title,
            "--label", labels,
            "--body-file", body_path,
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    issue_url = out.stdout.strip().splitlines()[-1]
    print(f"CREATED: {issue_title} -> {issue_url}")

    if project_num:
        subprocess.run(
            ["gh", "project", "item-add", project_num, "--owner", project_owner, "--url", issue_url],
            check=True,
        )
        print(f"  Added to project #{project_num} ({project_owner})")
PY
