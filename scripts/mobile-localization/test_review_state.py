"""CLI regressions for risk, hold history and reviews of the same source."""

import json
import plistlib
import sqlite3
import unittest

from test_workflow import catalog, decision, unit


def hold(row):
    return dict(decision(row, review="pending"), verdict="hold", severity="blocker",
                risk="high", reason="Confirm whether this action shares the document.")


class ReviewState(unittest.TestCase):
    def setUp(self):
        # Keep the fixture class out of module-level unittest discovery.
        from test_workflow import Workflow
        self.app = Workflow()
        self.addCleanup(self.app.doCleanups)
        self.app.setUp()
        self.source, self.target = self.app.setup_pair()
        self.scope = ("--source", "en", "--key", "doc.open")

    def test_file_context_preserves_key_risk_and_caller_evidence(self):
        app = self.app
        caller = app.write("Caller.swift", "openDocument()")
        app.write("Screen.swift", "DocumentView()")
        app.write("mobile-localization.json", {"context": {
            "doc.open": {"risk": "high", "evidence": ["Caller.swift"]},
            "en.lproj/App.strings#doc.open": {"screen": "Files", "evidence": ["Screen.swift"]},
        }})
        app.call("scan", *self.scope)
        row, = app.items()
        self.assertEqual(row["context"]["screen"], "Files")
        self.assertEqual(row["context"]["risk"], "high")
        self.assertCountEqual(row["context"]["evidence"], ["Caller.swift", "Screen.swift"])
        app.record([decision(row, "Открыть", "self")], status=2)
        app.review([dict(decision(row, "Открыть"), risk="high")])
        app.call("report", status=1)
        approved = app.approve()
        self.assertIn("approval", app.results()[0])
        before = self.target.read_bytes()
        caller.write_text("shareDocument()")
        app.call("apply", approved, "--confirm", status=2)
        self.assertEqual(self.target.read_bytes(), before)
        app.call("scan", *self.scope)
        self.assertNotEqual(app.items()[0]["fingerprint"], row["fingerprint"])

    def test_resume_rejects_replayed_review_and_keeps_high_risk_through_recheck(self):
        app = self.app
        app.call("scan", *self.scope)
        original, = app.items()
        prior = hold(original)
        app.record([prior])
        app.call("scan", *self.scope, status=1)
        resumed, = app.items()
        stale = decision(original, "Открыть", "self")
        self.assertIn("Stale review fingerprint", app.record([stale], status=2))
        for field in ("risk", "reason", "verdict"):
            self.assertEqual(resumed["prior_decision"][field], prior[field])
        blind, = app.call("packet", "--blind")["items"]
        self.assertNotIn("prior_decision", blind)
        self.assertNotIn(prior["reason"], str(blind))
        app.record([decision(resumed, "Открыть", "self")], status=2)
        app.call("scan", *self.scope, "--recheck", status=1)
        reopened, = app.items()
        self.assertEqual(reopened["prior_decision"]["risk"], "high")
        app.record([decision(reopened, "Открыть", "self")], status=2)
        app.review([dict(decision(reopened, "Открыть"), risk="high")])
        app.call("report", status=1)
        self.assertIn("approval", app.results()[0])

    def test_upgrading_a_legacy_journal_cannot_downgrade_a_high_risk_hold(self):
        app = self.app
        app.call("scan", *self.scope)
        question = hold(app.items()[0])
        app.record([question])
        db = sqlite3.connect(app.work / "run.sqlite")
        self.addCleanup(db.close)
        with db:
            # Recreate the 1.0.0 records with no per-input hashes or neutral receipt.
            meta = json.loads(db.execute("SELECT data FROM run").fetchone()[0])
            for key in ("inputs", "journal_id", "schema_version", "plugin_version", "project_id"):
                del meta[key]
            del meta["options"]["resource"]
            meta["snapshot"] = "previous plugin snapshot"
            db.execute("UPDATE run SET data=?", (json.dumps(meta),))
            old = json.loads(db.execute("SELECT data FROM decisions").fetchone()[0])
            for key in ("response", "binding", "project_id"):
                del old[key]
            old["fingerprint"] = "previous plugin fingerprint"
            db.execute("UPDATE decisions SET data=?", (json.dumps(old),))
            db.execute("UPDATE log SET data=? WHERE event='decision'", (json.dumps(old),))
        for action in ("packet", "report"):
            self.assertIn("Rescan", app.call(action, status=2))
        for args in ((), ("--recheck",), ()):
            report = app.call("scan", *self.scope, *args, status=1)
            self.assertEqual(report["gate"], "blocked")
            self.assertEqual(report["counts"]["ru"]["pending"], 1)
            self.assertEqual(app.results()[0]["findings"][-1]["reason"], question["reason"])
            row, = app.items()
            self.assertEqual(row["recheck_reasons"], ["legacy review"])
            self.assertEqual(row["prior_decision"]["reason"], question["reason"])
            self.assertNotIn(question["reason"], str(app.call("packet", "--blind")))
            app.record([decision(row, "Открыть", "self")], status=2)
            self.assertNotIn("approval", app.results()[0])
        app.review([dict(decision(row, "Открыть"), risk="high")])
        app.call("report", status=1)
        self.assertIn("approval", app.results()[0])

    def test_reverting_translation_does_not_remove_high_risk_of_same_source(self):
        app = self.app
        initial = self.target.read_bytes()
        app.call("scan", *self.scope)
        app.record([hold(app.items()[0])])
        app.call("scan", *self.scope, "--recheck", status=1)
        app.review([dict(decision(app.items()[0], "Открыть"), risk="high")])
        app.call("report", status=1)
        app.call("apply", app.approve(), "--confirm")
        self.target.write_bytes(initial)
        app.call("scan", *self.scope)
        row, = app.items()
        app.record([decision(row, "Открыть", "self")], status=2)
        self.assertEqual(row["prior_decision"]["risk"], "high")
        app.review([dict(decision(row, "Открыть"), risk="high")])
        app.call("report", status=1)
        self.assertIn("approval", app.results()[0])

    def test_ux_hold_blocks_full_audit_until_source_changes(self):
        app = self.app
        scope = ("--source", "en", "--key", "doc.save")
        app.call("scan", *scope, "--depth", "full")
        app.review([decision(app.items()[0])])
        self.assertEqual(app.call("report")["gate"], "technical-and-linguistic-checks-passed")
        app.call("scan", *scope, "--mode", "ux-review")
        app.record([hold(app.items()[0])])
        audit = app.call("scan", *scope, "--depth", "full", status=1)
        self.assertEqual(audit["gate"], "blocked")
        self.source.write_text(self.source.read_text().replace("Save", "Save file"))
        app.call("scan", *scope, "--depth", "full")
        row, = app.items()
        self.assertEqual(row["source"], "Save file")
        app.review([decision(row)])
        self.assertEqual(app.call("report")["gate"], "technical-and-linguistic-checks-passed")

    def test_ux_hold_withdraws_existing_target_approval(self):
        app = self.app
        app.call("scan", *self.scope)
        app.review([decision(app.items()[0], "Открыть")])
        app.call("report", status=1)
        self.assertIn("approval", app.results()[0])
        approved = app.approve()
        before = self.target.read_bytes()
        app.call("scan", *self.scope, "--mode", "ux-review")
        app.record([hold(app.items()[0])])
        app.call("scan", *self.scope, status=1)
        self.assertNotIn("approval", app.results()[0])
        app.call("apply", approved, "--confirm", status=2)
        self.assertEqual(self.target.read_bytes(), before)

    def test_resolved_source_requires_fresh_target_review_and_carries_risk(self):
        app = self.app
        app.call("scan", *self.scope)
        app.review([decision(app.items()[0], "Открыть")])
        app.call("report", status=1)
        old = app.approve()
        ux = (*self.scope, "--mode", "ux-review")
        app.call("scan", *ux)
        app.record([hold(app.items()[0])])
        app.call("scan", *ux, "--recheck", status=1)
        app.record([decision(app.items()[0], review="self")], status=2)
        app.review([dict(decision(app.items()[0]), risk="high")])
        app.call("scan", *self.scope)
        row, = app.items()
        self.assertEqual(row["context"]["risk"], "high")
        app.call("apply", old, "--confirm", status=2)
        app.review([dict(decision(row, "Открыть"), risk="high")])
        app.call("report", status=1)
        updated = app.approve()
        app.call("apply", updated, "--confirm")
        self.assertEqual(app.items(), [])

    def test_interrupted_ux_recheck_withdraws_target_approval_until_reassessed(self):
        app = self.app
        scope = (*self.scope, "--depth", "full")
        ux = (*scope, "--mode", "ux-review")
        app.call("scan", *ux)
        app.review([dict(decision(app.items()[0]), risk="high")])
        app.call("scan", *scope)
        app.review([dict(decision(app.items()[0], "Открыть"), risk="high")])
        app.call("report", status=1)
        selection = app.approve()
        before = self.target.read_bytes()

        # Switch scopes before recording any new source verdict.
        app.call("scan", *ux, "--recheck")
        report = app.call("scan", *scope, status=1)
        self.assertEqual(report["gate"], "blocked")
        self.assertEqual(app.items(), [])
        row, = app.results()
        self.assertNotIn("approval", row)
        self.assertIn("source-review", {f["category"] for f in row["findings"]})
        app.call("apply", selection, "--confirm", status=2)
        self.assertEqual(self.target.read_bytes(), before)

        app.call("scan", *ux)
        row, = app.items()
        self.assertEqual(row["context"]["risk"], "high")
        app.review([dict(decision(row), risk="high")])
        app.call("scan", *scope)
        self.assertEqual(len(app.items()), 1)
        app.call("apply", selection, "--confirm", status=2)
        self.assertEqual(self.target.read_bytes(), before)

    def test_reopened_source_blocks_only_its_key_even_without_a_previous_ux_record(self):
        app = self.app
        app.call("scan", "--source", "en", "--depth", "full")
        app.review([decision(r) for r in app.items()])
        app.call("scan", *self.scope, "--mode", "ux-review", "--recheck")
        app.call("scan", "--source", "en", "--depth", "full", status=1)
        self.assertEqual({r["key"]: r["status"] for r in app.results()},
                         {"doc.open": "blocked", "doc.save": "keep"})

    def test_reviewed_draft_is_not_current_coverage(self):
        app = self.app
        scope = (*self.scope, "--depth", "full")
        app.call("scan", *scope, "--mode", "translate")
        app.review([decision(app.items()[0], "Открыть")])
        counts = app.call("report", status=1)["counts"]["ru"]
        self.assertEqual((counts["independent"], counts["reviewed"], counts["unconfirmed"]), (0, 0, 1))
        self.assertEqual((counts["reviewed_proposals"], counts["independent_proposals"]), (1, 1))
        selection = app.approve()
        app.call("scan", *scope, "--mode", "audit", status=1)
        self.assertNotIn("approval", app.results()[0])
        app.call("apply", selection, "--confirm", status=2)
        shipped, = app.call("packet", "--blind")["items"]
        self.assertEqual(shipped["candidate"], "Открыто")
        self.assertNotIn("Открыть", str(shipped))
        app.review([decision(app.items()[0], "Открыть")])
        app.call("scan", *scope, status=1)
        self.assertEqual(app.items(), [])
        result = app.call("apply", app.approve(), "--confirm")
        self.assertEqual(result["counts"]["ru"]["independent"], 1)
        self.assertEqual(result["gate"], "technical-and-linguistic-checks-passed")

    def test_empty_and_invisible_text_cannot_be_approved(self):
        app = self.app
        self.target.write_text('"doc.open" = "\u200b\u2060";')
        app.call("scan", *self.scope, status=1)
        self.assertEqual(app.call("packet", "--blind")["items"], [])
        row, = app.items()
        self.assertIn("defective or missing", app.record([decision(row)], status=2))
        self.assertIn("distinct proposed text", app.record([decision(row, "\u200d")], status=2))
        self.source.write_text('"doc.open" = "";')
        app.call("scan", *self.scope, status=1)
        self.assertIn("Resolve source", app.record([decision(app.items()[0], "Открыть")], status=2))

    def test_missing_xml_definition_is_reported_before_approval(self):
        app = self.app
        self.target.write_bytes(plistlib.dumps({"doc.save": "Сохранить"}))
        app.call("scan", *self.scope, status=1)
        row, = app.items()
        self.assertIn("native-authoring", {f["category"] for f in row["checks"]})
        self.assertIn("native authoring", app.record([decision(row, "Открыть")], status=2))
        app.record([hold(row)])

    def test_substitution_branches_follow_both_wrappers(self):
        from test_apple import reordered_catalog
        app = self.app
        path = app.write("App.xcstrings", reordered_catalog().decode())
        scope = ("--key", "photos", "--target", "de")
        app.call("scan", *scope)
        shipped = app.call("packet", "--blind")["items"]
        self.assertEqual(shipped[1]["candidate_wrapper"], shipped[0]["candidate"])
        drafts = [decision(r, "Neu " + r["current"]) for r in app.items()]
        proposed = app.call("packet", "--candidates", app.write("drafts.json", drafts))["items"]
        self.assertEqual(proposed[1]["candidate_wrapper"], proposed[0]["candidate"])
        isolated = app.call("packet", "--candidates", app.write("drafts.json", drafts[1:]))["items"]
        self.assertEqual(isolated[0]["candidate_wrapper"], shipped[0]["candidate"])
        app.review([decision(r) for r in app.items()])
        for before, after in (("has", "found"), ("für", "von")):
            path.write_text(path.read_text().replace(before, after))
            app.call("scan", *scope)
            rows = app.items()
            self.assertEqual(len(rows), 3)
            self.assertIn("found", rows[1]["source_wrapper"])
            app.review([decision(r) for r in rows])
        path.write_text(path.read_text().replace("%lld photos", "%lld albums").replace("%lld Fotos", "%lld Alben"))
        app.call("scan", *scope)
        self.assertIn([], [r["variant"] for r in app.items()])

    def substitution_fixture(self, *options):
        def language(fmt, one, other):
            forms = {"one": unit(one), "other": unit(other)}
            return dict(unit(fmt), substitutions={"files": {
                "argNum": 1, "formatSpecifier": "lld", "variations": {"plural": forms}}})

        app = self.app
        path = app.write("App.xcstrings", catalog({"delete": {"localizations": {
            "en": language("Delete %#@files@", "one file", "%lld files"),
            "de": language("Löschen von %#@files@", "einer Datei", "%lld Dateien"),
        }}}))
        scope = ("--key", "delete", "--target", "de", "--depth", "full", *options)
        app.call("scan", *scope)
        return path, scope

    def test_apply_requires_the_assessed_wrapper_and_forms_together(self):
        app = self.app
        path, scope = self.substitution_fixture()
        original = path.read_bytes()
        wrapper, one, other = app.items()
        drafts = [decision(wrapper, "%#@files@ löschen"), decision(one, "Eine Datei")]
        inputs = drafts + [decision(other, other["current"])]
        shown = app.call("packet", "--candidates", app.write("drafts.json", inputs))["items"]
        self.assertEqual(shown[1]["candidate_wrapper"], drafts[0]["proposed"])
        # A partial record, followed by a rescan, retains the projected wrapper.
        app.call("scan", *scope)
        app.review([decision(one, "Die Datei")], issued=shown, status=2)
        app.review(drafts[1:], issued=shown)
        app.call("report", status=1)
        app.call("apply", app.approve(), "--confirm", status=2)
        self.assertEqual(path.read_bytes(), original)
        app.review([decision(other), drafts[0]], issued=shown)
        app.call("report", status=1)
        selected = json.loads(app.approve().read_text())
        self.assertEqual(len(selected), 2)
        for entry in selected:
            app.call("apply", app.write("part.json", [entry]), "--confirm", status=2)
            self.assertEqual(path.read_bytes(), original)
        result = app.call("apply", app.approve(), "--confirm")
        self.assertEqual(result["applied"], 2)
        self.assertEqual(result["gate"], "technical-and-linguistic-checks-passed")
        self.assertEqual(app.items(), [])
        self.assertIn("Eine Datei", path.read_text())

    def test_changed_wrapper_requires_new_review_of_retained_forms_across_packets(self):
        app = self.app
        path, scope = self.substitution_fixture("--batch-size", "1")
        original = path.read_bytes()
        wrapper, = app.items()
        for batch in ("2", "3"):
            form, = app.call("packet", "--batch", batch)["items"]
            app.review([decision(form)], batch=batch)
        updated = "Endgültiges Löschen von %#@files@"
        app.review([decision(wrapper, updated)])
        app.call("report", status=1)
        failure = app.call("apply", app.approve(), "--confirm", status=2)
        self.assertIn("--recheck", failure)
        self.assertEqual(path.read_bytes(), original)

        app.call("scan", *scope, "--recheck", status=1)
        app.review([decision(app.items()[0], updated)])
        app.call("scan", *scope, status=1)
        for _ in range(2):
            row, = app.items()
            draft = app.write("draft.json", [decision(row, row["current"])])
            candidate, = app.call("packet", "--candidates", draft)["items"]
            self.assertEqual(candidate["candidate_wrapper"], updated)
            app.review([decision(row)], issued=[candidate])
        app.call("report", status=1)
        approved = app.approve()
        self.assertEqual(len(json.loads(approved.read_text())), 1)
        result = app.call("apply", approved, "--confirm")
        self.assertEqual(result["gate"], "technical-and-linguistic-checks-passed")
        self.assertEqual(result["applied"], 1)
        self.assertEqual(app.call("scan", *scope)["next_batch"], None)
        self.assertIn(updated, path.read_text())

    def test_substitution_candidate_cannot_be_applied_with_a_later_different_wrapper(self):
        app = self.app
        path, _ = self.substitution_fixture()
        original = path.read_bytes()
        wrapper, one, other = app.items()
        draft = [decision(wrapper, "%#@files@ löschen"), decision(one, "Eine Datei")]
        shown = app.call("packet", "--candidates", app.write("draft.json", draft))["items"]
        changed = decision(wrapper, "Löschen der %#@files@")
        app.review([changed, draft[1]], issued=shown, status=2)
        app.review(draft[1:], issued=shown)
        app.review([changed, decision(other)])
        app.call("report", status=1)
        app.call("apply", app.approve(), "--confirm", status=2)
        self.assertEqual(path.read_bytes(), original)

    def test_blind_assessment_of_existing_forms_does_not_cover_a_new_wrapper(self):
        app = self.app
        path, scope = self.substitution_fixture()
        original = path.read_bytes()
        blind = app.call("packet", "--blind")["items"]
        wrapper, one, other = app.items()
        updated = "Endgültiges Löschen von %#@files@"
        app.review([decision(wrapper, updated), decision(one), decision(other)], issued=blind, status=2)
        app.review([decision(one), decision(other)], issued=blind)
        app.review([decision(wrapper, updated)])
        app.call("report", status=1)
        app.call("apply", app.approve(), "--confirm", status=2)
        self.assertEqual(path.read_bytes(), original)
        app.call("scan", *scope, "--recheck", status=1)
        wrapper, one, other = app.items()
        drafts = [decision(wrapper, updated), decision(one, one["current"]), decision(other, other["current"])]
        issued = app.call("packet", "--candidates", app.write("draft.json", drafts))["items"]
        app.review([decision(wrapper), decision(one), decision(other)], issued=issued, status=2)
        app.review([decision(wrapper, updated), decision(one), decision(other)], issued=issued)
        app.call("report", status=1)
        result = app.call("apply", app.approve(), "--confirm")
        self.assertEqual(result["gate"], "technical-and-linguistic-checks-passed")

    def test_waived_missing_plural_does_not_count_as_a_review(self):
        app = self.app
        plural = {"variations": {"plural": {"one": unit("One document"), "other": unit("%lld documents")}}}
        app.write("App.xcstrings", catalog({"docs": {"localizations": {"en": plural}}}))
        app.write("mobile-localization.json", {"exceptions": [{
            "file": "App.xcstrings", "locale": "fr", "key": "docs", "check": "missing", "reason": "Not shipped"
        }]})
        report = app.call("scan", "--target", "fr", "--key", "docs", "--depth", "full", status=1)
        self.assertEqual(report["gate"], "blocked")
        self.assertEqual(report["counts"], {})
        self.assertEqual(app.items(), [])

    def test_entirely_excluded_target_does_not_pass_full_audit(self):
        app = self.app
        app.write("mobile-localization.json", {"exceptions": [{
            "file": "fr.lproj/App.strings", "locale": "fr", "key": "doc.open",
            "check": "missing", "reason": "Not shipped"
        }]})
        app.call("scan", *self.scope, "--target", "fr", "--target", "ru", "--depth", "full")
        app.review([decision(app.items()[0])])
        self.assertEqual(app.call("report")["gate"], "incomplete")
        self.assertIn("no reviewable units for fr", (app.work / "report.md").read_text())

    def test_unicode_separators_round_trip_in_one_record(self):
        app = self.app
        text = "First\u2028Second\u2029Third\u0085Fourth"
        self.source.write_text('"doc.open" = "' + text + '";')
        self.target.write_text('"doc.open" = "' + text + '";')
        app.call("scan", *self.scope)
        row, = app.results()
        self.assertEqual(row["source"], text)
        self.assertEqual(row["current"], text)

    def test_high_source_question_survives_evidence_change(self):
        app = self.app
        caller = app.write("Caller.swift", "share()")
        app.write("mobile-localization.json", {"context": {"doc.open": {"evidence": ["Caller.swift"]}}})
        ux = (*self.scope, "--mode", "ux-review")
        app.call("scan", *ux)
        question = hold(app.items()[0])
        app.record([question])
        caller.write_text("openDocument()")
        app.call("scan", *ux)
        row, = app.items()
        self.assertIn(question["reason"], row["source_questions"])
        self.assertNotIn(question["reason"], str(app.call("packet", "--blind")))
        app.record([decision(row, review="self")], status=2)
        app.call("scan", *self.scope, status=1)
        self.assertEqual(app.items(), [])

    def test_source_plural_types_disagree_even_if_other_uses_words(self):
        app = self.app
        source = {"one": unit("%d файл"), "few": unit("%lld файла"),
                  "many": unit("Много файлов"), "other": unit("Файлы")}
        app.write("App.xcstrings", catalog({"files": {"localizations": {
            "ru": {"variations": {"plural": source}}, "en": unit("Files")}}}, "ru"))
        app.call("scan", "--mode", "validate", "--key", "files", status=1)
        report = json.loads((app.work / "report.json").read_text())
        self.assertIn("source-plural-type", {f["category"] for f in report["errors"]})

    def test_preflight_rejects_writes_that_invalidate_review_evidence(self):
        app = self.app
        german = app.write("de.lproj/App.strings", '"doc.open" = "Öffnen"; "doc.save" = "Gespeichert";')
        app.write("mobile-localization.json", {
            "source": "en", "context": {"doc.open": {"evidence": ["de.lproj/App.strings"]}}})
        app.call("scan")
        save = next(row for row in app.items() if row["key"] == "doc.save")
        second = app.call("packet", "--batch", "2")["items"]
        opened = next(row for row in second if row["key"] == "doc.open")
        app.review([decision(save, "Speichern")])
        app.review([decision(opened, "Открыть")], batch="2")
        app.call("report", status=1)
        self.assertEqual([r["locale"] for r in app.results() if "approval" in r], ["de", "ru"])
        before = german.read_bytes(), self.target.read_bytes()
        app.call("apply", app.approve(), "--confirm", status=2)
        self.assertEqual((german.read_bytes(), self.target.read_bytes()), before)

    def test_forbidden_form_conflicts_with_implicit_locked_spelling(self):
        app = self.app
        app.write("mobile-localization.json", {"source": "en", "glossary": [{
            "id": "orbit", "source": "Orbit", "meaning": "Product name", "context": "All screens",
            "locked": True, "forbidden": {"ru-RU": ["orbit"]},
        }]})
        app.call("scan", status=2)


if __name__ == "__main__":
    unittest.main()
