"""Exercise review handoffs through the CLI with synthetic decisions only."""

import json
import shutil
import sqlite3
import unittest

from test_workflow import PACKAGE, catalog, decision, unit


def forms(locale, substitution):
    if locale == "ru":
        labels = dict(one="файл", few="файла", many="файлов", other="файла")
        wrapper = "Показать %#@count@"
    else:
        labels = dict(one="file", other="files")
        wrapper = "Show %#@count@"
    plural = {"variations": {"plural": {k: unit("%lld " + v) for k, v in labels.items()}}}
    if substitution:
        return dict(unit(wrapper), substitutions={"count": dict(plural, argNum=1, formatSpecifier="lld")})
    return plural


def confirmed(draft, issued):
    """Echo the neutral handoff, never regenerate it from the supplied answer."""
    return dict(draft, review_id=issued["review_id"], isolation="confirmed")


class ReviewIntegrity(unittest.TestCase):
    def setUp(self):
        from test_workflow import Workflow
        self.app = app = Workflow()
        self.addCleanup(app.doCleanups)
        app.setUp()
        self.path = app.write("App.xcstrings", catalog({
            "open": {"localizations": {"ru": unit("Открыть файл"), "en": unit("Open item")}},
            "save": {"localizations": {"ru": unit("Сохранить"), "en": unit("Save")}},
            "files": {"localizations": {locale: forms(locale, False) for locale in ("ru", "en")}},
            "count": {"localizations": {locale: forms(locale, True) for locale in ("ru", "en")}},
        }, "ru"))

    def scan(self, *keys):
        self.app.call("scan", "--depth", "full", *(arg for k in keys for arg in ("--key", k)))
        return self.app.items()

    def candidates(self, *drafts):
        path = self.app.write(".mobile-localization/drafts.json", drafts)
        return self.app.call("packet", "--candidates", path)["items"]

    def record(self, *entries, status=0):
        path = self.app.write(".mobile-localization/answer.json", entries)
        return self.app.call("record", path, status=status)

    def test_equal_assessed_and_proposed_cannot_replace_the_issued_draft(self):
        row, = self.scan("open")
        draft = decision(row, "Open file")
        self.record(draft, status=2)
        issued, = self.candidates(draft)
        self.assertEqual(issued["candidate"], "Open file")
        self.assertFalse({"author", "reviewer", "checks", "current", "reason", "evidence",
                          "prior_decision", "pending_candidate", "fingerprint"} & issued.keys())
        self.record(decision(row, "Open"), status=2)
        self.record(confirmed(decision(row, "Open"), issued), status=2)
        self.assertEqual([row], self.app.items())
        self.record(confirmed(draft, issued))

    def test_returning_to_the_same_draft_needs_a_new_review(self):
        row, = self.scan("open")
        draft = decision(row, "Open file")
        original, = self.candidates(draft)
        revised, = self.candidates(decision(row, "Open"))
        self.record(confirmed(draft, original), status=2)
        self.record(confirmed(draft, revised), status=2)
        latest, = self.candidates(draft)
        self.record(confirmed(draft, original), status=2)
        self.record(confirmed(draft, latest))

    def test_return_to_previous_resource_text_cannot_restore_an_old_handoff(self):
        app = self.app
        row, = self.scan("open")
        first, = app.call("packet", "--blind")["items"]
        reply = confirmed(decision(row), first)
        original = self.path.read_text()
        self.path.write_text(original.replace("Open item", "Open file"))
        self.scan("open")
        app.call("packet", "--blind")
        self.path.write_text(original)
        self.scan("open")
        self.record(reply, status=2)
        self.assertEqual(app.call("report")["gate"], "incomplete")
        fresh, = app.call("packet", "--blind")["items"]
        self.assertNotEqual(first["review_id"], fresh["review_id"])
        self.scan("open")  # An uninterrupted handoff survives an identical scan.
        self.record(confirmed(decision(row), fresh))

    def test_identical_workspaces_require_separate_local_handoffs(self):
        from test_workflow import Workflow
        other = Workflow()
        self.addCleanup(other.doCleanups)
        other.setUp()
        other.write(self.path.name, self.path.read_text())
        first, = self.scan("open")
        other.call("scan", "--depth", "full", "--key", "open")
        second, = other.items()
        left, = self.app.call("packet", "--blind")["items"]
        right, = other.call("packet", "--blind")["items"]
        reply = confirmed(decision(first), left)
        other.record([reply], status=2)
        other.record([confirmed(decision(second), left)], status=2)
        self.assertNotEqual(left["review_id"], right["review_id"])
        self.assertEqual(other.call("report")["gate"], "incomplete")
        other.record([confirmed(decision(second), right)])

    def test_argument_names_are_not_review_metadata(self):
        app = self.app
        app.write("App.xcstrings", catalog({"writer": {"localizations": {
            "en": unit("By %(author)@"), "de": unit("Von %(author)@")}}}))
        app.write("mobile-localization.json", {"context": {"writer": {
            "variables": {"author": {"meaning": "Book author", "hint": "HIDDEN"}, "reviewer": "HIDDEN"},
            "samples": {"short": {"author": "Mary", "reviewer": "HIDDEN"}},
            "uses": [{"author": "HIDDEN"}]}}})
        row, = self.scan("writer")
        for result in (app.call("packet", "--blind")["items"], self.candidates(decision(row, "Von %(author)@"))):
            self.assertIn("Book author", str(result))
            self.assertIn("Mary", str(result))
            self.assertNotIn("HIDDEN", str(result))

    def test_blind_does_not_authorize_an_unseen_change(self):
        self.scan("open", "files", "count")
        issued = {item["id"]: item for item in self.app.call("packet", "--blind")["items"]}
        for row in self.app.items():
            with self.subTest(key=row["key"], variant=row["variant"]):
                item = issued[row["id"]]
                self.assertEqual(item["candidate"], row["current"])
                self.record(confirmed(decision(row, "New " + row["current"]), item), status=2)
        self.record(*(confirmed(decision(row), issued[row["id"]]) for row in self.app.items()))
        self.assertEqual(self.app.call("report")["counts"]["en"]["independent"], len(issued))

    def test_candidate_binding_for_plural_and_substitution_forms(self):
        rows = self.scan("files", "count")
        drafts = [decision(row, "New " + row["current"]) for row in rows]
        issued = {item["id"]: item for item in self.candidates(*drafts)}
        for row in rows:
            with self.subTest(key=row["key"], variant=row["variant"]):
                answer = decision(row, "Other " + row["current"])
                self.record(confirmed(answer, issued[row["id"]]), status=2)
        self.record(confirmed(drafts[0], issued[drafts[1]["id"]]), status=2)
        self.record(*(confirmed(d, issued[d["id"]]) for d in drafts))

    def test_substitution_answer_cannot_follow_a_revised_wrapper(self):
        wrapper, one, _ = self.scan("count")
        answer = decision(one, "%lld document")
        first = self.candidates(decision(wrapper, "Read %#@count@"), answer)
        second = self.candidates(decision(wrapper, "View %#@count@"), answer)
        self.assertNotEqual(first[1]["candidate_wrapper"], second[1]["candidate_wrapper"])
        self.record(confirmed(answer, first[1]), status=2)
        self.record(confirmed(answer, second[1]))

    def test_reissuing_only_the_wrapper_withdraws_an_earlier_form_handoff(self):
        wrapper, one, _ = self.scan("count")
        form = decision(one, "%lld document")
        _, issued = self.candidates(decision(wrapper, "Read %#@count@"), form)
        revised = decision(wrapper, "View %#@count@")
        receipt, = self.candidates(revised)
        self.assertIn("wrapper", self.record(confirmed(form, issued), status=2))
        self.record(confirmed(revised, receipt))
        fresh, = self.candidates(form)
        self.assertEqual(fresh["candidate_wrapper"], revised["proposed"])
        self.record(confirmed(form, fresh))

    def test_blind_packets_for_one_sentence_can_arrive_in_either_order(self):
        app = self.app
        app.call("scan", "--depth", "full", "--key", "count", "--batch-size", "1")
        replies = []
        for batch in ("2", "1", "3"):
            row, = app.call("packet", "--batch", batch)["items"]
            issued, = app.call("packet", "--batch", batch, "--blind")["items"]
            replies.append(confirmed(decision(row), issued))
        for reply in replies:
            self.record(reply)
        self.assertEqual(app.call("report")["gate"], "technical-and-linguistic-checks-passed")

    def test_return_to_original_wrapper_cannot_revive_a_withdrawn_form(self):
        wrapper, one, _ = self.scan("count")
        _, issued, _ = self.app.call("packet", "--blind")["items"]
        self.candidates(decision(wrapper, "Read %#@count@"))
        original, = self.candidates(decision(wrapper, wrapper["current"]))
        self.record(confirmed(decision(wrapper), original))
        self.record(confirmed(decision(one), issued), status=2)
        self.assertEqual(self.app.call("report")["counts"]["en"]["independent"], 1)

    def test_reissued_wrapper_rejects_stale_forms_in_any_response_order(self):
        wrapper, one, other = self.scan("count")
        draft = decision(wrapper, "Read %#@count@")
        changes = [decision(one, "%lld document"), decision(other, "%lld documents")]
        _, *receipts = self.candidates(draft, *changes)
        forms = [confirmed(d, r) for d, r in zip(changes, receipts)]
        self.candidates(decision(wrapper, "View %#@count@"))
        updated = confirmed(draft, self.candidates(draft)[0])
        for entries in ([updated, *forms], [*forms, updated]):
            self.record(*entries, status=2)
            self.assertEqual(self.app.items(), [wrapper, one, other])
        self.app.review([draft, *changes])
        self.app.call("report", status=1)
        self.assertEqual(self.app.call("apply", self.app.approve(), "--confirm")["applied"], 3)

    def test_defective_current_wrapper_does_not_hide_unrelated_blind_items(self):
        self.path.write_text(self.path.read_text().replace("Show %#@count@", "Show 3 %#@count@"))
        app = self.app
        app.call("scan", "--depth", "full", "--key", "count", "--key", "save", status=1)
        wrapper, one, other, save = app.items()
        issued = {r["id"]: r for r in app.call("packet", "--blind")["items"]}
        self.assertEqual(issued[save["id"]]["candidate"], "Save")
        self.assertEqual(issued[one["id"]]["candidate_wrapper"], wrapper["current"])
        self.record(confirmed(decision(one), issued[one["id"]]), status=2)
        self.record(confirmed(decision(save), issued[save["id"]]))
        self.assertEqual(app.call("report", status=1)["counts"]["en"]["independent"], 1)

    def test_atomic_record_replay_and_conflict(self):
        first, second = self.scan("open", "save")
        a, b = decision(first, "Open file"), decision(second, "Save file")
        issued_a, issued_b = self.candidates(a, b)
        a, b = confirmed(a, issued_a), confirmed(b, issued_b)
        self.record(a, confirmed(decision(second, "Save item"), issued_b), status=2)
        self.assertEqual([first, second], self.app.items())
        self.assertEqual(self.record(a, b)["recorded"], 2)
        self.assertEqual(self.record(a, b)["recorded"], 0)
        self.record(dict(a, severity="minor"), status=2)
        counts = self.app.call("report", status=1)["counts"]["en"]
        self.assertEqual(counts["independent_proposals"], 2)

    def test_return_to_original_text_after_self_recheck_still_withdraws_blind_reply(self):
        app = self.app
        initial = self.path.read_bytes()
        original, = self.scan("open")
        issued, = app.call("packet", "--blind")["items"]
        reply = confirmed(decision(original), issued)
        app.call("scan", "--key", "open", "--recheck")
        self.record(reply, status=2)
        self.record(decision(app.items()[0], "Open file", review="self"))
        app.call("report", status=1)
        app.call("apply", app.approve(), "--confirm")
        self.path.write_bytes(initial)
        self.scan("open")
        self.record(reply, status=2)
        self.assertEqual(app.call("report")["gate"], "incomplete")

    def test_partial_replay_cannot_mix_batches_or_modify_the_other_packet(self):
        app = self.app
        app.call("scan", "--batch-size", "2", "--key", "files", "--key", "save")
        one, other = app.items()
        save, = app.call("packet", "--batch", "2")["items"]
        first, second, third = [decision(r, review="self") for r in (one, other, save)]
        self.record(first)
        for mixed in ((first, third), (third, first)):
            self.assertIn("one open packet", self.record(*mixed, status=2))
        self.assertEqual(app.call("packet", "--batch", "2")["items"], [save])
        self.assertEqual(self.record(first, second)["recorded"], 1)
        self.assertEqual(self.record(first, second)["recorded"], 0)
        self.record(third)
        self.record(third, first, status=2)

    def test_decided_wrapper_supersedes_projected_context(self):
        wrapper, one, _ = self.scan("count")
        form = decision(one, "%lld document")
        _, issued = self.candidates(decision(wrapper, "View %#@count@"), form)
        revised = decision(wrapper, "Read %#@count@")
        self.record(confirmed(revised, self.candidates(revised)[0]))
        self.record(confirmed(form, issued), status=2)
        current, = self.candidates(form)
        self.assertEqual(current["candidate_wrapper"], revised["proposed"])
        self.record(confirmed(form, current))

    def test_new_translation_requires_a_sentence_for_its_forms(self):
        app = self.app
        data = catalog({"count": {"localizations": {"ru": forms("ru", True)}}}, "ru")
        app.write("App.xcstrings", data)
        app.call("scan", "--mode", "translate", "--target", "en", "--depth", "full", status=1)
        wrapper, one, other = app.items()
        branches = [decision(one, "%lld file"), decision(other, "%lld files")]
        path = app.write("drafts.json", branches)
        self.assertIn("wrapper", app.call("packet", "--candidates", path, status=2))
        self.record(decision(one, "%lld file", review="self"), status=2)
        drafts = [decision(wrapper, "Read %#@count@"), *branches]
        issued = self.candidates(*drafts)
        self.assertEqual(issued[1]["candidate_wrapper"], "Read %#@count@")
        self.record(*(confirmed(d, ticket) for d, ticket in zip(drafts, issued)))
        app.call("report", status=1)
        result = app.call("apply", app.approve(), "--confirm")
        self.assertEqual(result["counts"]["en"]["independent"], 3)

    def test_candidate_wrapper_must_actually_include_the_substitution(self):
        wrapper, one, _ = self.scan("count")
        for invalid in ("Read", "Read %%#@count@", "Read %#@other@", "Read %2$#@count@"):
            drafts = [decision(wrapper, invalid), decision(one, "%lld document")]
            path = self.app.write("candidates.json", drafts)
            self.assertIn("wrapper", self.app.call("packet", "--candidates", path, status=2))

    def test_hide_nested_editorial_history_in_both_handoffs(self):
        marker = "HIDDEN ADVICE"
        term = dict(id="action", source="Открыть", context="File", meaning="Open",
                    approved={"en-US": "Open"}, author=marker, history=[marker], reason=marker)
        self.app.write("mobile-localization.json", {
            "style": {"voice": "Plain", "history": marker}, "glossary": [term],
            "context": {"open": {"variables": {"count": {"examples": [1, 200], "hint": marker}},
                                 "uses": [{"before": "File list", "reviewer": marker, "assessed": marker,
                                           "pending_candidate": marker, "source_questions": [marker],
                                           "review_required": marker, "candidate_checks": [marker],
                                           "previous_proposal": marker, "proposed_wrapper": marker}]}}})
        row, = self.scan("open")
        for result in (self.app.call("packet", "--blind"), self.candidates(decision(row, "Open file"))):
            self.assertNotIn(marker, str(result))
            self.assertIn("File list", str(result))
            self.assertIn("200", str(result))

    def test_new_companion_table_invalidates_a_legacy_packet(self):
        app = self.app
        app.write("ru.lproj/A.strings", '"title"="Заголовок";')
        app.write("en.lproj/A.strings", '"title"="Title";')
        row, = self.scan("title")
        app.write("en.lproj/A.stringsdict", "Competing table")
        app.call("packet", status=2)
        self.record(decision(row, review="self"), status=2)

    def test_unknown_exposed_and_legacy_handoffs_need_fresh_assessment(self):
        rows = self.scan("open", "save", "files")
        issued = self.app.call("packet", "--blind")["items"]
        answers = [confirmed(decision(row), item) for row, item in zip(rows, issued)]
        answers[0]["isolation"] = "unknown"
        answers[1]["isolation"] = "exposed"
        del answers[2]["isolation"], answers[2]["review_id"]
        self.record(*answers)
        counts = self.app.call("report")["counts"]["en"]
        self.assertEqual((counts["independent"], counts["pending"]), (1, 3))
        result = {r["id"]: r for r in self.app.results()}
        for answer in answers[:3]:
            row = result[answer["id"]]
            self.assertEqual(row["status"], "pending")
            self.assertNotIn("approval", row)
            self.assertEqual(row["decision"]["isolation"], answer.get("isolation", "unknown"))
        reopened = self.scan("open", "save", "files")
        self.assertCountEqual([row["id"] for row in reopened], [a["id"] for a in answers[:3]])
        self.record(answers[0], status=2)
        clean = self.app.call("packet", "--blind")["items"]
        self.assertNotIn("exposed", str(clean))
        self.record(*(confirmed(decision(row), item) for row, item in zip(reopened, clean)))
        self.assertEqual(self.app.call("report")["counts"]["en"]["independent"], len(rows))

    def test_old_journal_decision_is_not_independent_evidence(self):
        row, = self.scan("open")
        issued, = self.app.call("packet", "--blind")["items"]
        self.record(confirmed(decision(row), issued))
        # Reproduce a 1.0.0 decision with a matching row fingerprint but no neutral handoff.
        db = sqlite3.connect(self.app.work / "run.sqlite")
        self.addCleanup(db.close)
        with db:
            data, = db.execute("SELECT data FROM decisions").fetchone()
            old = json.loads(data)
            del old["review_id"], old["isolation"]
            db.execute("UPDATE decisions SET data=?", (json.dumps(old),))
        reopened, = self.scan("open")
        self.assertEqual(reopened["id"], row["id"])
        self.assertEqual(self.app.call("report")["counts"]["en"]["independent"], 0)

    def test_packet_and_record_reject_stale_inputs_before_review(self):
        app = self.app
        package = app.root.parent / "Plugin"
        shutil.copytree(PACKAGE, package)
        app.cli = package / "scripts/localize.py"
        cfg = app.write("mobile-localization.json", {"context": {"open": {"evidence": ["Action.swift"]}}})
        caller = app.write("Action.swift", "openFile()")
        edits = {
            "source": (self.path, self.path.read_text().replace("Открыть", "Закрыть")),
            "target": (self.path, self.path.read_text().replace("Open item", "Close item")),
            "evidence": (caller, "deleteFile()"),
            "configuration": (cfg, json.dumps({"context": {"open": {"screen": "Settings"}}})),
            "rules": (package / "references/locales/en-US.md", "Revised language policy"),
        }
        for label, (path, changed) in edits.items():
            app.call("scan", "--depth", "full", "--key", "open", "--recheck")
            row, = app.items()
            issued, = app.call("packet", "--blind")["items"]
            answer = confirmed(decision(row), issued)
            original = path.read_bytes()
            try:
                path.write_text(changed)
                with self.subTest(label=label, operation="packet"):
                    app.call("packet", "--blind", status=2)
                with self.subTest(label=label, operation="record"):
                    self.record(answer, status=2)
            finally:
                path.write_bytes(original)
            self.assertEqual([row], app.items())


if __name__ == "__main__":
    unittest.main()
