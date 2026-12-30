"""Lifecycle checks through separate CLI processes with a shared project."""

import fcntl
import json
import sqlite3
import unittest
from contextlib import closing
from unittest.mock import patch

import test_workflow

from test_workflow import catalog, decision, unit
from workflow import report, workspace


class Artifacts(unittest.TestCase):
    def setUp(self):
        self.app = test_workflow.Workflow()
        self.addCleanup(self.app.doCleanups)
        self.app.setUp()
        self.work = self.app.work
        self.source = self.app.write("App.xcstrings", catalog({
            "open": {"localizations": {"en": unit("Open"), "de": unit("Öffnen")}}
        }))
        self.task = ("--task", "first")

    def cli(self, action, *args, data=None, status=0):
        payload = json.dumps(data, ensure_ascii=False) if data is not None else None
        return self.app.call(action, *args, *self.task, stdin=payload, status=status)

    def review(self, value=None):
        row, = self.cli("packet")["items"]
        answer = decision(row, value)
        issued, = self.cli("packet", "--candidates", "-", data=[
            dict(answer, proposed=value or row["current"])])["items"]
        response = [dict(answer, review_id=issued["review_id"], isolation="confirmed")]
        self.assertEqual(self.cli("record", "-", data=response)["recorded"], 1)
        return response

    def test_inline_previews_and_inputs_keep_only_the_final_workspace(self):
        before = self.source.read_bytes()
        preview = self.cli("scan", "--preview", "--inline")
        self.assertEqual(preview["resources"], ["App.xcstrings"])
        self.assertFalse(self.work.exists())
        self.cli("scan", "--depth", "full")
        response = self.review()
        self.assertEqual(self.cli("record", "-", data=response)["recorded"], 0)
        final = self.cli("report")
        self.assertTrue(final["finished"])
        self.assertEqual(final["gate"], "technical-and-linguistic-checks-passed")
        self.assertEqual({p.name for p in self.work.iterdir()},
                         {"owner", "run.sqlite", "results.jsonl", "report.json", "report.md"})
        self.assertEqual(self.source.read_bytes(), before)
        self.assertEqual(final["storage"], json.loads((self.work / "report.json").read_bytes())["storage"])
        self.assertEqual(final["storage"]["remaining_bytes"], sum(p.stat().st_size for p in self.work.iterdir()))
        self.assertEqual(self.cli("report")["storage"], final["storage"])
        self.assertEqual(self.cli("record", "-", data=response)["recorded"], 0)
        with closing(sqlite3.connect(self.work / "run.sqlite")) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM candidate_wrappers").fetchone()[0], 0)
        self.assertEqual(self.cli("scan", "--depth", "full")["next_batch"], None)
        self.assertEqual(self.cli("report")["gate"], final["gate"])

    def test_interruption_retains_preview_and_closed_decisions_until_success(self):
        self.cli("scan", "--preview")
        self.cli("scan")
        preview = {p: p.read_bytes() for p in self.work.glob("preview-*")}
        self.assertEqual(len(preview), 3)
        self.assertFalse(self.cli("report")["finished"])
        self.cli("record", "-", data=[{"id": "bad"}], status=2)
        original = self.source.read_bytes()
        self.source.write_bytes(original + b" ")
        self.cli("report", status=2)
        self.assertEqual({p: p.read_bytes() for p in self.work.glob("preview-*")}, preview)
        self.source.write_bytes(original)
        self.review()
        self.assertFalse(self.cli("report", "--progress")["finished"])
        self.assertEqual({p: p.read_bytes() for p in self.work.glob("preview-*")}, preview)
        final = self.cli("report")
        self.assertTrue(final["finished"])
        self.assertFalse(any(p.exists() for p in preview))
        storage = final["storage"]
        self.assertGreaterEqual(storage["removed_bytes"], sum(map(len, preview.values())))
        self.assertEqual(storage["created_bytes"] - storage["removed_bytes"], storage["remaining_bytes"])
        self.assertEqual(storage["remaining_bytes"], sum(p.stat().st_size for p in self.work.iterdir()))
        self.assertEqual(self.cli("report")["storage"], storage)

    def test_other_dialog_and_lock_cannot_replace_or_collect_active_files(self):
        self.cli("scan", "--preview")
        self.cli("scan")
        other = ("--task", "second")
        self.app.call("scan", *other, status=2)
        self.app.call("report", *other, status=2)
        self.app.call("scan", status=2)
        check = self.app.call("scan", "--mode", "validate", "--preview", "--inline", *other)
        self.assertEqual(check["results"][0]["current"], "Öffnen")
        other_preview = self.app.call("scan", "--preview", *other)
        self.assertNotEqual(other_preview["report"], str(self.work.resolve() / "preview-report.md"))
        self.review()
        with (self.work / "owner").open() as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.cli("report", status=2)
        self.assertTrue((self.work / "preview-report.md").exists())
        self.cli("report")
        self.assertTrue((self.work / "preview-localization-report.md").exists())
        self.app.call("scan", *other)
        self.app.call("report", *other)
        self.assertFalse((self.work / "preview-localization-report.md").exists())

    def test_foreign_and_modified_files_are_preserved(self):
        self.cli("scan", "--preview")
        self.cli("scan")
        user = self.app.write(".mobile-localization/preview-report.md", "My notes")
        copy = self.work / "preview-report.json"
        original = copy.read_bytes()
        replacement = self.app.write(".mobile-localization/notes", original.decode())
        replacement.replace(copy)
        self.app.write(".mobile-localization/tmp123", "Unrelated")
        self.app.write(".mobile-localization/response.json", "User input")
        self.review()
        self.cli("report")
        self.assertEqual(user.read_text(), "My notes")
        self.assertEqual(copy.read_bytes(), original)
        self.assertEqual((self.work / "tmp123").read_text(), "Unrelated")
        self.assertEqual((self.work / "response.json").read_text(), "User input")
        self.assertFalse((self.work / "preview-results.jsonl").exists())
        self.assertEqual(self.cli("report")["storage"]["remaining_bytes"],
                         sum(p.stat().st_size for p in self.work.iterdir()
                             if p.name not in {user.name, copy.name, "tmp123", "response.json"}))

    def test_failed_summary_keeps_previews_and_can_be_retried(self):
        self.cli("scan", "--preview")
        self.cli("scan")
        self.review()
        with workspace(self.app.root.resolve(), task="first") as db:
            with patch("workflow._report_markdown", side_effect=OSError("disk full")):
                with self.assertRaisesRegex(OSError, "disk full"):
                    report(db, self.app.root.resolve(), final=True)
        self.assertEqual(len(list(self.work.glob("preview-*"))), 3)
        self.assertTrue(self.cli("report")["finished"])
        self.assertFalse(list(self.work.glob("preview-*")))
        self.assertEqual(len(list(self.work.iterdir())), 5)

    def test_other_scope_retains_issued_review_and_revision_never_repeats(self):
        self.cli("scan")
        issued, = self.cli("packet", "--blind")["items"]
        self.cli("report", "--handoff")
        self.app.call("scan", "--mode", "validate", "--task", "second")
        self.cli("scan")
        row, = self.cli("packet")["items"]
        answer = dict(decision(row), review_id=issued["review_id"], isolation="confirmed")
        self.assertEqual(self.cli("record", "-", data=[answer])["recorded"], 1)
        self.cli("report")
        self.cli("scan", "--key", "open", "--recheck")
        fresh, = self.cli("packet", "--blind")["items"]
        self.assertNotEqual(fresh["review_id"], issued["review_id"])
        row, = self.cli("packet")["items"]
        self.assertIn("Stale review ID", self.cli("record", "-", data=[
            dict(answer, fingerprint=row["fingerprint"])], status=2))

    def test_pending_translation_survives_handoff_and_apply(self):
        self.cli("scan", "--preview")
        self.cli("scan")
        self.review("Datei öffnen")
        final = self.cli("report", "--handoff", status=1)
        self.assertFalse(final["finished"])
        self.assertTrue((self.work / "preview-report.md").exists())
        entry, = self.app.results()
        selection = [{k: entry[k] for k in ("id", "approval")}]
        preview = self.cli("apply", "-", "--preview", data=selection)
        self.assertTrue((self.work / "preview-report.md").exists())
        result = self.cli("apply", "-", "--confirm", "--expect", preview["selection_digest"], data=selection)
        self.assertTrue(result["finished"])
        self.assertFalse((self.work / "preview-report.md").exists())
        self.assertEqual(self.app.results()[0]["current"], "Datei öffnen")
        with closing(sqlite3.connect(self.work / "run.sqlite")) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM log WHERE event='decision'").fetchone()[0], 2)


if __name__ == "__main__":
    unittest.main()
