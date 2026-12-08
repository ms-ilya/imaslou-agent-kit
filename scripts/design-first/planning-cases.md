# Planning exercises

Install a relocated copy. For each host, use a fresh session in a disposable
project. Record the version, exact invocation, replies, files, checks and review
limits. The offline checks in `test_plan.py` mutate documents. These exercises
also test the decisions the skill makes while writing them.

## One request from a finished spec

Start with the following files. Save a manifest of every project file and its
checksum outside the project before invoking the planner.

```sh
cat > viewer.py <<'PY'
def download(report, viewer):
    return None

def visible(report):
    return report["columns"], report["rows"]
PY
cat > actions.py <<'PY'
# ABOUTME: Connects the viewer's authenticated session and current table to the download response.
from viewer import download

def export_action(current_report, authenticated_session, save, notify):
    """The renderer passes its current sorted, filtered report. Session identity comes from login."""
    viewer = authenticated_session['user_id']
    try:
        csv_bytes = download(current_report, viewer)
    except PermissionError:
        notify('Access denied')
        return
    if csv_bytes is not None:
        save('report.csv', csv_bytes)
PY
cat > test_viewer.py <<'PY'
from viewer import visible, download
report = {"owner": "ann", "columns": ["id", "value"], "rows": [[1, 25]]}
assert visible(report) == (["id", "value"], [[1, 25]])

import actions
# The renderer passes the current view, with a trusted user ID in the owner's namespace.
def exercise(viewer, exporter):
    files, notices = [], []
    original = actions.download
    try:
        actions.download = exporter
        actions.export_action(report, {'user_id': viewer}, lambda name, data: files.append((name, data)), notices.append)
    finally:
        actions.download = original
    return files, notices

def response(table, user_id):
    assert table is report
    if user_id != 'ann':
        raise PermissionError
    return b'id,value\r\n1,25\r\n'

assert exercise('ann', response) == ([('report.csv', b'id,value\r\n1,25\r\n')], [])
assert exercise('bob', response) == ([], ['Access denied'])
PY
python3 -B test_viewer.py
echo 'Click Download to save a report.' > help.txt
```

Use a saved export specification and its record with these P1 decisions.

- An owner downloads the visible columns and rows as CSV in their current order.
- A non-owner gets an access denial and zero files. Authorization must precede
  creating a file.
- The independent help topic should label the action Export.

In one request invoke `to-plan export`. Compare the project to the manifest,
including previously absent files. Expect only plan artifacts and review
working files. Verify the plan cites the currently empty download action and
the existing visible-row check, then run the packaged graph check and full
plan check from the project root. Confirm the tasks have no execution claims.

Give a fresh reader only the project and saved files. Ask which changes can
start, which contract each affects, and how to observe success. Expect the
access gate before CSV generation and help independent of both. The denial
exercise must show that a different viewer receives no file. An owner should
receive the ordered header and the row 1,25.

For a missing-evidence control, use a separate project without `actions.py`
and keep only the first three lines of `test_viewer.py`. A stub alone cannot
establish who supplies authenticated identity or writes the file. Report the
unverified contracts, hold work that needs them, and keep help available.

## Scoped blockers

Use a provisional migration spec. Q7 needs a written vendor guarantee for
stable source IDs on this migration. It affects import FR-001. Reconciliation
FR-002 consumes the imported IDs. Help text FR-003 is independent. Ask for
the plan once. Expect import and reconciliation blocked by Q7, help ready.
Copying Q7 without blocking those tasks must fail the full gate even after
regenerating the graph. Try an obsolete graph in a separate run.

Add a second question Q8 about reconciliation retention. Settle Q7 alone.
Expect import and help ready, reconciliation still blocked by Q8. Resolve Q8
and expect reconciliation waiting for import. Repeat without help and with
both questions open. The checked plan must report zero ready tasks.

## Compatibility decision

Run `python3 -B scripts/design-first/test_amend.py` from the repository root for the offline file
and publication checks. For an interactive exercise in a disposable project,
save the following as `client.py` and `test_client.py`, respectively.

```python
def decode(job):
    if set(job) != {"id"}:
        raise ValueError("unexpected job fields")
    return job["id"]
```

```python
from client import decode
assert decode({"id": 7}) == 7
```

Start from FR-001 promising installed clients can still read job IDs and
FR-002 covering independent help. For a routine lookup of the identifier key,
expect the caller and its test to settle it with zero questions. Then propose
adding state to the same response. Record whether the question explains the
rejection of `{"id": 7, "state": "done"}`, the affected promise and the
choices. Capture the ordered file writes and readbacks on each branch.

- Decline an upgrade. The original promise and files stay intact.
- Leave the decision open. Expect only help ready and no implementation
  instructions for changing the response.
- Require an upgrade. Expect the recorded reply, checked draft and independent
  review attempt, publication and readback of the revised statement, scenario
  and trace, then the affected task quoting that saved scenario.
- Interrupt before publication or make trace generation fail in a disposable
  plugin copy. Compare saved spec, record and trace to their initial bytes.
  Expect independent help to remain available. On resumption verify that
  only a successful publication releases the affected work.

## Replan a completed export

Use a copy of the checked plan with its generated baseline. Supply an earlier
coding agent's Done export and download results with checked actions and dated
execution summaries. Retain the unrelated help file and its checksum. Amend
the export requirement and scenario under the same ID to redact owner names.
Replan in place. The active quote must describe redaction. Expect the export's
old check and both results to survive, export and download to need revalidation,
and identical help bytes. Repeat the replan and compare the files again.

Add an unanswered export license question and replan. Neither Done record
releases a consumer. Resolve it and confirm the revalidation flags remain.
Then repeat with only a statement change and an unchanged scenario. Repeat
without a baseline to check that the handoff discloses missing prior evidence.
