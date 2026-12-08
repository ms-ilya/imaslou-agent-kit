#!/usr/bin/env bash
# ABOUTME: Derives the task graph from task records and scoped questions in the plan and spec.
# ABOUTME: A status kept in two places is a status that falls behind in one of them.
#
# structured-plan-mode asks for the status in three places at once — the task
# file, the plan, and a native task list. That is three chances to update two.
# Here the task file owns it and the table is derived.
set -uo pipefail

usage() {
  cat <<'USAGE'
usage: make-progress.sh <plan-dir> [--spec <path>] [--check | --replan]

  Rewrites the ## Task graph table in <plan-dir>/plan.md from <plan-dir>/tasks/.
  Ordinary regeneration leaves all other sections and task files untouched.

  --replan  Record the first requirement baseline or compare it before updating a
            plan. Preserve previous results and conditions, flag affected work.
            Requires the saved spec and cannot be combined with --check.

  --spec    Resolve question scopes against this spec. Defaults to adjacent ../spec.md
            when present, otherwise uses the markers copied into the plan.
  --check   Report whether the table is current and change nothing.
            Exit 0 current · 1 stale.

Exit 0 written or current · 1 stale under --check · 2 could not run.
USAGE
}

DIR=""; SPEC=""; CHECK=0; REPLAN=0
while [ $# -gt 0 ]; do
  case "$1" in
    -h|--help) usage; exit 0 ;;
    --spec) [ $# -ge 2 ] || { echo "FAIL  --spec needs a path"; exit 2; }; SPEC="$2"; shift 2 ;;
    --replan) REPLAN=1; shift ;;
    --check) CHECK=1; shift ;;
    -*) echo "FAIL  unknown option: $1"; usage; exit 2 ;;
    *) [ -z "$DIR" ] || { echo "FAIL  unexpected extra argument: $1"; exit 2; }; DIR="$1"; shift ;;
  esac
done

[ -z "$DIR" ] && { usage; exit 2; }
[ -f "$DIR/plan.md" ] || { echo "FAIL  no plan.md in $DIR"; exit 2; }
[ -d "$DIR/tasks" ] || { echo "FAIL  no tasks/ directory in $DIR"; exit 2; }
command -v python3 >/dev/null 2>&1 || { echo "FAIL  python3 not found — make-progress.sh cannot run"; exit 2; }

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ -z "$SPEC" ] && [ -f "$DIR/../spec.md" ]; then SPEC="$DIR/../spec.md"; fi
if [ -n "$SPEC" ] && [ ! -f "$SPEC" ]; then echo "FAIL  spec not found: $SPEC"; exit 2; fi

if [ "$REPLAN" = 1 ] && { [ "$CHECK" = 1 ] || [ -z "$SPEC" ]; }; then
  echo "FAIL  --replan requires a spec and cannot run with --check"; exit 2
fi

python3 -I -S -B - "$HERE/lib" "$DIR" "$CHECK" "$SPEC" "$REPLAN" <<'PY'
import os, sys
sys.path.insert(0, sys.argv.pop(1))
from pathlib import Path
import shutil
from output import check_output, handle_interrupts, staged_outputs
from record import Plan, Spec, load_tasks, STATUSES
from availability import Availability
from replan import compare, replace_section

plandir, check = sys.argv[1], sys.argv[2] == '1'
planpath = os.path.join(plandir, 'plan.md')
original = text = open(planpath).read()
tasks = load_tasks(os.path.join(plandir, 'tasks'))

if not tasks:
    print("FAIL  no task files — nothing to generate the table from")
    sys.exit(2)

spec = Spec.load(sys.argv[3]) if sys.argv[3] else None
if spec:
    print(f"Spec SHA-256: {spec.revision}")
changed = []
if sys.argv[4] == '1':
    try:
        text, revised = compare(Plan(text), tasks, spec)
    except ValueError as exc:
        print(f"FAIL  cannot replan: {exc}")
        sys.exit(2)
    changed = [new for (_, old), (_, new) in zip(tasks, revised) if new.text != old.text]
    tasks = revised

availability = Availability(Plan(text), tasks, spec)
rows = ["| Task | Title | Covers | Depends on | Milestone | Status | Availability |",
        "|---|---|---|---|---|---|---|"]
for tid, t in tasks:
    st = t.status()
    if st not in STATUSES:
        print(f"FAIL  tasks/{tid}.md has status '{st}', which is not one of {', '.join(STATUSES)}")
        sys.exit(2)
    rows.append("| {} | {} | {} | {} | {} | {} | {} |".format(
        tid, (t.title() or '—').replace('|', '&#124;'),
        ', '.join(t.covers()) or '—',
        ', '.join(t.depends()) or '—',
        t.field('Milestone') or '—', st, availability.label(tid)))
table = "\n".join(rows)

try:
    new = replace_section(text, 'Task graph', table)
except ValueError:
    print("FAIL  plan.md has no ## Task graph section to regenerate")
    print("      expected: ## Task graph, followed by the table")
    sys.exit(2)

if new == original and not changed:
    print(f"ok    task graph is current ({len(tasks)} task(s))")
    sys.exit(0)
if check:
    print(f"stale task graph — {len(tasks)} task file(s) disagree with the table in plan.md")
    print("      run: make-progress.sh " + plandir)
    sys.exit(1)

updates = [(Path(task.path), task.text) for task in changed] + [(Path(planpath), new)]
handle_interrupts()
try:
    for dest, _ in updates:
        check_output(dest)
    with staged_outputs(plandir) as (work, staged):
        for dest, body in updates:
            source = work / dest.name
            source.write_text(body)
            shutil.copymode(dest, source)
            staged.append((source, dest))
except (OSError, KeyboardInterrupt) as error:
    print(f"FAIL  cannot save progress: {error or 'interrupted'}", file=sys.stderr)
    sys.exit(2)

for task in changed:
    print(f"{task.ident()} revalidation needed: {task.field('Revalidate')}")
done = sum(1 for _, t in tasks if t.status() == 'Done')
print(f"wrote {planpath}")
print(f"  {len(tasks)} task(s) · {done} done · "
      + " · ".join(f"{tid} {t.status()}" for tid, t in tasks))
PY
