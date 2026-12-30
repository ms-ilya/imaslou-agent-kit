"""Public CLI checks, including relocation, incremental review and safe write-back."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

PACKAGE = Path(__file__).resolve().parents[2] / "plugins/mobile-localization"
sys.path.insert(0, str(PACKAGE / "scripts"))
import workflow


def unit(value):
    return {"stringUnit": {"state": "translated", "value": value}}


def catalog(strings, language="en"):
    return {"sourceLanguage": language, "strings": strings, "version": "1.0"}


def decision(row, value=None, review="independent"):
    return dict(id=row["id"], fingerprint=row["fingerprint"], verdict="change" if value else "keep",
                proposed=value, category="meaning", severity="major" if value else "none",
                reason="The label matches the observed action.", review=review,
                assessed=None if review == "pending" else value or row["current"],
                evidence="Fixture caller opens a specific document.", risk="routine",
                **({"author": "fixture", "reviewer": "QA"} if review == "independent" else {}))


class Workflow(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Mobile Kit ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "App Files"
        self.root.mkdir()
        self.work = self.root / ".mobile-localization"
        self.cli = PACKAGE / "scripts/localize.py"

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data if isinstance(data, str) else json.dumps(data, ensure_ascii=False))
        return path

    def call(self, cmd, *args, status=0, stdin=None):
        env = os.environ.copy()
        env.pop("CLAUDE_PLUGIN_ROOT", None)
        proc = subprocess.run([sys.executable, "-B", self.cli, cmd, self.root, *args], cwd=self.root,
                              env=env, text=True, input=stdin, capture_output=True)
        self.assertEqual(proc.returncode, status, proc.stdout + proc.stderr)
        if status == 2:
            self.assertNotIn("Traceback", proc.stderr)
            return proc.stderr
        return json.loads(proc.stdout)

    def items(self):
        return self.call("packet")["items"]

    def results(self):
        return [json.loads(line) for line in (self.work / "results.jsonl").read_text().splitlines()]

    def record(self, entries, status=0):
        return self.call("record", self.write(".mobile-localization/review.json", entries), status=status)

    def review(self, entries, *, batch=None, issued=None, status=0):
        """Simulate the complete independent handoff for a disposable fixture."""
        if issued is None:
            drafts = [dict(e, proposed=e["proposed"] or e["assessed"]) for e in entries]
            args = ("--batch", batch) if batch else ()
            path = self.write(".mobile-localization/neutral.json", drafts)
            issued = self.call("packet", *args, "--candidates", path)["items"]
        receipts = {item["id"]: item["review_id"] for item in issued}
        return self.record([dict(e, review_id=receipts[e["id"]], isolation="confirmed")
                            for e in entries], status=status)

    def approve(self):
        return self.write(".mobile-localization/approved.json",
                          [{k: r[k] for k in ("id", "approval")} for r in self.results() if "approval" in r])

    def setup_pair(self):
        source = self.write("en.lproj/App.strings", '/* Document */ "doc.open" = "Open";\n"doc.save" = "Save";')
        target = self.write("ru.lproj/App.strings", '/* Keep me */ "doc.open" = "Открыто";\n"doc.save" = "Сохранить";')
        return source, target

    def test_out_of_range_batch_is_an_input_error(self):
        self.setup_pair()
        self.call("scan", "--source", "en")
        before = self.items()
        for number in ("0", "-1", str(2 ** 63), str(-(2 ** 63) - 1)):
            with self.subTest(number=number):
                self.assertIn("batch", self.call("packet", "--batch", number, status=2))
        self.assertEqual(self.items(), before)

    def test_project_symlink_loop_is_an_input_error(self):
        loop = self.root / "Loop"
        loop.symlink_to(loop.name)
        proc = subprocess.run([sys.executable, "-B", self.cli, "scan", loop], cwd=self.root,
                              text=True, capture_output=True)
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn("Loop", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_partial_resume_idempotent_apply_and_source_delta(self):
        source, dest = self.setup_pair()
        originals = source.read_bytes(), dest.read_bytes()
        self.call("scan", "--source", "en")
        opened, saved = self.items()
        self.review([decision(saved)])
        self.assertEqual([opened], self.items())
        self.call("scan", "--source", "en")
        self.assertEqual([opened], self.items())
        self.review([decision(opened, "Открыть")])
        self.call("report", status=1)
        self.assertEqual(originals, (source.read_bytes(), dest.read_bytes()))
        selection = self.approve()
        self.call("apply", selection, status=2)
        result = self.call("apply", selection, "--confirm")
        self.assertEqual(result["applied"], 1)
        self.assertEqual(originals[1].decode().replace("Открыто", "Открыть"), dest.read_text())
        self.assertEqual(originals[0], source.read_bytes())
        self.assertEqual(self.call("scan", "--source", "en")["counts"]["ru"]["reviewed"], 2)
        self.assertEqual(self.items(), [])
        self.call("apply", selection, "--confirm", status=2)
        source.write_text(source.read_text().replace("Save", "Save as"))
        self.call("scan", "--source", "en")
        self.assertEqual([r["key"] for r in self.items()], ["doc.save"])
        self.record([decision(saved)], status=2)

    def test_relocated_package_catalog_and_new_table(self):
        package = Path(self.root.parent) / "Installed Plugin"
        shutil.copytree(PACKAGE, package)
        self.cli = package / "scripts/localize.py"
        self.write("de.lproj/Other.strings", '"document" = "Öffnen";')
        path = self.write("Test.xcstrings", catalog({"Öffnen": {"comment": "Open a file"},
                                                     "Product": {"shouldTranslate": False},
                                                     "old": {"extractionState": "stale"}}, "de"))
        self.call("scan", "--target", "fr", "--mode", "translate", status=1)
        for _ in range(2):
            rows = self.items()
            self.assertEqual(len(rows), 1)
            self.review([decision(rows[0], "Ouvrir")])
        self.call("report", status=1)
        self.call("apply", self.approve(), "--confirm")
        stored = json.loads(path.read_text())["strings"]["Öffnen"]
        self.assertEqual(stored["localizations"]["fr"]["stringUnit"]["value"], "Ouvrir")
        self.assertEqual(stored["comment"], "Open a file")
        self.assertEqual(self.items(), [])
        self.assertEqual((self.root / "fr.lproj/Other.strings").read_text(), '"document" = "Ouvrir";\n')

    def test_reject_approval_after_concurrent_changes(self):
        source, target = self.setup_pair()
        self.call("scan", "--source", "en")
        row = self.items()[0]
        self.review([decision(row, "Открыть")])
        self.call("report", status=1)
        selection = self.approve()
        original = target.read_bytes()
        source.write_text(source.read_text().replace("Document", "Shop"))
        self.assertIn("Rescan", self.call("apply", selection, "--confirm", status=2))
        self.assertEqual(original, target.read_bytes())
        self.call("scan", "--source", "en")
        self.call("apply", selection, "--confirm", status=2)
        self.assertEqual(original, target.read_bytes())
        self.review([decision(self.items()[0], "Открыть")])
        self.call("report", status=1)
        selection = self.approve()
        changed = original + b"\n// Concurrent change"
        target.write_bytes(changed)
        self.call("apply", selection, "--confirm", status=2)
        self.assertEqual(changed, target.read_bytes())

    def test_evidence_terms_and_rules_invalidate_review(self):
        package = Path(self.root.parent) / "Installed"
        shutil.copytree(PACKAGE, package)
        self.cli = package / "scripts/localize.py"
        self.setup_pair()
        caller = self.write("Screen.swift", "openDocument()")
        cfg = {"source": "en", "context": {"doc.open": {"evidence": ["Screen.swift"]}}}
        self.write("mobile-localization.json", cfg)
        self.call("scan")
        self.review([decision(r) for r in self.items()])
        caller.write_text("openSettings()")
        self.call("scan")
        self.assertEqual([r["key"] for r in self.items()], ["doc.open"])
        self.review([decision(self.items()[0])])
        cfg["glossary"] = [{"id": "save", "source": "Save", "meaning": "Persist", "context": "Editor",
                            "approved": {"ru-RU": "Записать"}, "forbidden": {"ru-RU": ["Сохранить"]}}]
        self.write("mobile-localization.json", cfg)
        self.call("scan", status=1)
        self.assertEqual(len(self.items()), 2)
        self.assertIn("forbidden-term", [f["category"] for f in self.items()[1]["checks"]])
        self.review([decision(self.items()[0])])
        (package / "references/locales/ru-RU.md").write_text("Revised locale policy")
        self.call("scan", status=1)
        self.assertEqual(len(self.items()), 2)

    def test_atomic_packet_exact_candidate_and_pending(self):
        self.setup_pair()
        self.call("scan", "--source", "en")
        a, b = self.items()
        self.review([decision(a), dict(decision(b, "Записать"), assessed="Иной текст")], status=2)
        self.assertEqual(len(self.items()), 2)
        self.assertIn("placeholder", self.record([decision(a, "Открыть %@")], status=2))
        self.record([decision(a, "Открыть", "pending"), dict(decision(b, review="pending"),
                     assessed=None, severity="major", verdict="hold", category="context")])
        self.assertEqual(self.items(), [])
        self.call("report", status=1)
        self.assertTrue(all("approval" not in row for row in self.results()))
        self.call("scan", "--source", "en", status=1)
        self.assertEqual(self.items()[0]["pending_candidate"], "Открыть")
        self.assertEqual(len(self.items()), 2)

    def test_full_requires_independent_coverage_and_recheck(self):
        self.setup_pair()
        args = ("--source", "en", "--depth", "full")
        self.call("scan", "--source", "en", "--depth", "quick")
        quick = [decision(r) for r in self.items()]
        self.record([decision(r, review="self") for r in self.items()])
        self.call("scan", *args)
        self.assertIn("Stale review fingerprint", self.record(quick, status=2))
        self.assertEqual(len(self.items()), 2)
        self.record([decision(r, review="self") for r in self.items()])
        self.assertEqual(self.call("report")["gate"], "incomplete")
        self.call("scan", *args)
        full = [decision(r) for r in self.items()]
        self.review(full)
        self.assertEqual(self.call("report")["gate"], "technical-and-linguistic-checks-passed")
        self.call("scan", *args, "--key", "doc.save", "--recheck")
        self.assertEqual([r["key"] for r in self.items()], ["doc.save"])
        self.assertIn("Stale review fingerprint", self.record([full[1]], status=2))
        self.call("scan", *args)
        self.assertIn("Stale review fingerprint", self.record([full[1]], status=2))

    def test_blind_packets_and_independence_on_high_impact_copy(self):
        self.setup_pair()
        self.write("mobile-localization.json", {
            "source": "en", "context": {"doc.open": {"screen": "Files", "reason": "Pick B", "risk": "high"}}})
        self.call("scan")
        row = self.items()[0]
        existing = self.call("packet", "--blind")["items"][0]
        self.assertEqual(existing["candidate"], "Открыто")
        draft = dict(decision(row, "Открыть"), reason="Our favorite")
        path = self.write("draft.json", [draft])
        blind = self.call("packet", "--candidates", path)["items"]
        self.assertEqual(len(blind), 1)
        self.assertEqual(blind[0]["candidate"], "Открыть")
        self.assertEqual(blind[0]["context"], {"screen": "Files"})
        self.assertFalse({"checks", "current", "assessed", "reason", "state", "fingerprint", "reviewer"} & blind[0].keys())
        self.assertIn("project risk", self.record([draft], status=2))
        self.assertIn("distinct author", self.record([dict(draft, risk="high", reviewer="fixture")], status=2))
        self.record([dict(decision(row, "Открыть", "self"), risk="high")])
        self.call("report", status=1)
        self.assertNotIn("approval", self.results()[0])
        self.call("scan", status=1)
        self.assertIn("Stale review fingerprint", self.record([dict(draft, risk="high")], status=2))
        self.review([dict(draft, risk="high", fingerprint=self.items()[0]["fingerprint"])])
        self.call("report", status=1)
        self.assertIn("approval", self.results()[0])

    def test_partial_apply_rechecks_context_before_next_file(self):
        self.setup_pair()
        caller = self.write("Caller.swift", "save()")
        other = self.write("de.lproj/App.strings", '"doc.open" = "Offen"; "doc.save" = "Speichern";')
        self.write("mobile-localization.json", {
            "source": "en", "context": {"doc.open": {"evidence": ["Caller.swift"]}}})
        self.call("scan")
        self.review([decision(self.items()[0], "Öffnen")])
        russian = self.call("packet", "--batch", "2")["items"][0]
        self.assertEqual((russian["locale"], russian["key"]), ("ru", "doc.open"))
        self.review([decision(russian, "Открыть")], batch="2")
        self.call("report", status=1)
        selection = self.approve()
        self.assertEqual(len(json.loads(selection.read_text())), 2)
        original = workflow.write_resource

        def intervene(*args):
            original(*args)
            caller.write_text("changed()")

        with workflow.workspace(self.root.resolve()) as db, patch.object(workflow, "write_resource", intervene):
            with self.assertRaisesRegex(ValueError, "Evidence changed.*de.lproj"):
                workflow.apply(db, self.root.resolve(), selection)
        self.assertIn("Öffnen", other.read_text())
        self.assertIn("Открыто", (self.root / "ru.lproj/App.strings").read_text())
        self.call("apply", selection, "--confirm", status=2)
        self.call("scan")
        self.assertFalse(any("approval" in row for row in self.results()))

    def test_conflicting_glossary_is_rejected(self):
        self.setup_pair()
        term = {"id": "save", "source": "Save", "meaning": "Persist", "context": "Editor",
                "approved": {"ru-RU": "Сохранить"}}
        for terms in ([term, dict(term, id="save2")], [dict(term, locked=True)],
                      [dict(term, forbidden={"ru-RU": ["сохранить"]})]):
            self.write("mobile-localization.json", {"source": "en", "glossary": terms})
            self.call("scan", status=2)

    def test_validate_only_exceptions_and_invalid_resources(self):
        self.write("fr.lproj/Kit.strings", '"brand" = "Orbit";"empty" = "OK";"gone" = "Already gone";')
        self.write("es.lproj/Kit.strings", '"brand" = "Orbit";"empty" = "";"extra" = "Abrir";')
        cfg = {"source": "fr", "exceptions": [
            dict(file="es.lproj/Kit.strings", locale="es", key=k, check=c, reason="Intentional fixture")
            for k, c in [("brand", "identical"), ("gone", "missing"), ("extra", "extra")]]}
        self.write("mobile-localization.json", cfg)
        self.call("scan", "--mode", "validate", "--pseudo", status=1)
        rows = self.results()
        self.assertEqual(len(rows), 2)
        self.assertEqual([f["category"] for row in rows for f in row["findings"]], ["empty"])
        self.assertTrue(rows[0]["pseudo"].startswith("⟦"))
        self.assertEqual([], self.items())
        self.write("es.lproj/Bad.strings", '"dup"="x";"dup"="y";')
        self.call("scan", status=1)
        self.assertIn("Duplicate", (self.work / "report.md").read_text())

    def test_language_scope_and_link_protection(self):
        _, b = self.setup_pair()
        self.call("scan", status=2)
        self.call("scan", "--source", "en", "--target", "pt-PT", status=2)
        self.call("scan", "--source", "en", "--target", "../de", status=2)
        self.call("scan", "--source", "en", "--mode", "ux-review")
        self.assertEqual(self.items()[0]["current"], "Open")
        self.review([decision(self.items()[0], "Open file")])
        self.call("report", status=1)
        self.assertFalse(any("approval" in row for row in self.results()))
        (self.root / "en.lproj/Link.strings").symlink_to(b)
        self.call("scan", "--source", "en", status=2)
        linked = self.root.parent / "Linked"
        linked.mkdir()
        (linked / ".mobile-localization").symlink_to(self.work)
        self.root = linked
        self.assertIn("Linked work directory", self.call("scan", status=2))

    def test_russian_plural_coverage_and_target_only_variation(self):
        node = {"variations": {"plural": {"one": unit("%d файл"), "other": unit("%d файла")}}}
        self.write("App.xcstrings", catalog({
            "files": {"localizations": {"ru": node, "en": unit("%d files")}}}))
        self.call("scan", status=1)
        rows = self.items()
        self.assertEqual({r["variant"][-1] for r in rows}, {"few", "one", "many", "other"})
        self.assertEqual([r["variant"][-1] for r in rows if r["current"] is None], ["few", "many"])
        self.review([decision(r, "%d файла" if r["variant"][-1] == "few" else "%d файлов")
                     for r in rows if r["current"] is None])
        self.call("report", status=1)
        selection = self.approve()
        original = (self.root / "App.xcstrings").read_bytes()
        partial = self.write("partial.json", json.loads(selection.read_text())[:1])
        self.call("apply", partial, "--confirm", status=2)
        self.assertEqual((self.root / "App.xcstrings").read_bytes(), original)
        self.call("apply", selection, "--confirm")
        self.assertEqual(len(self.items()), 2)

    def test_russian_one_can_restore_a_count_and_sibling_changes_reopen_review(self):
        english = {"one": unit("One file left"), "other": unit("%d files left")}
        russian = {"one": unit("Остался один файл"), "few": unit("Осталось %d файла"),
                   "many": unit("Осталось %d файлов"), "other": unit("Осталось %d файла")}
        entry = {"files": {"localizations": {"ru": {"variations": {"plural": russian}},
                                             "en": {"variations": {"plural": english}}}}}
        self.write("App.xcstrings", catalog(entry))
        self.call("scan")
        one = next(row for row in self.items() if row["variant"][-1] == "one")
        self.assertEqual(one["plural_siblings"]["other"], "%d files left")
        self.review([decision(one, "Остался %d файл")])
        self.call("report", status=1)
        self.call("apply", self.approve(), "--confirm")
        self.assertEqual(len(self.items()), 3)
        russian["one"] = unit("Остался %d файл")
        self.write("App.xcstrings", catalog(entry, "ru"))
        self.call("scan")
        english_rows = self.items()
        self.assertEqual(len(english_rows), 2)
        self.assertEqual(english_rows[0]["plural_siblings"]["few"], "Осталось %d файла")
        self.review([decision(r) for r in english_rows])
        russian["few"] = unit("Ещё %d файла")
        self.write("App.xcstrings", catalog(entry, "ru"))
        self.call("scan")
        self.assertEqual(len(self.items()), 2)

    def test_validate_source_only_forms_and_mismatched_target_type(self):
        def plural(**mapping):
            return {"variations": {"plural": {k: unit(v) for k, v in mapping.items()}}}

        source = plural(one="One file", other="%lld files")
        target = plural(one="%f Datei", other="%lld Dateien")
        entry = {"files": {"localizations": {"de": target, "en": source}}}
        self.write("App.xcstrings", catalog(entry))
        self.call("scan", "--depth", "full", status=1)
        first = self.items()[0]
        self.assertTrue(any(f["severity"] == "blocker" for f in first["checks"]))
        self.assertIn("Invalid proposal", self.record([decision(first, "%2$lld Datei")], status=2))
        self.review([decision(first, "%lld Datei")])
        target["variations"]["plural"]["one"] = unit("Eine Datei")
        del source["variations"]["plural"]["one"]
        self.write("App.xcstrings", catalog(entry))
        self.call("scan", "--mode", "validate", status=1)
        self.assertIn("source-plural", (self.work / "report.json").read_text())
        russian = plural(one="%lld файл", few="%@ {broken", many="%f файлов", other="%lld файла")
        self.write("App.xcstrings", catalog({"files": {"localizations": {"de": target, "ru": russian}}}, "ru"))
        self.call("scan", "--mode", "validate", status=1)
        report = json.loads((self.work / "report.json").read_text())
        self.assertTrue(any("few" in f["reason"] for f in report["errors"]))
        self.assertTrue(any("many" in f["reason"] for f in report["errors"]))

    def test_locked_term_requires_exact_words_and_case(self):
        self.write("en.lproj/App.strings", '"a" = "Install ORBIT"; "b" = "Orbit";')
        self.write("fr.lproj/App.strings", '"a" = "Installer"; "b" = "Orbite";')
        self.write("mobile-localization.json", {
            "source": "en", "glossary": [{"id": "orbit", "source": "Orbit", "meaning": "Brand",
                                          "context": "All screens", "locked": True}]})
        self.call("scan", status=1)
        self.assertEqual([f["category"] for row in self.results() for f in row["findings"]],
                         ["locked-term", "locked-term"])
        self.assertIn("locked-term", self.record([decision(self.items()[0], "Installer Orbit")], status=2))
        self.review([decision(self.items()[0], "Installer ORBIT")])

    def test_batch_boundaries_and_screen_grouping(self):
        entries = {f"{screen}.{i:03d}": {"localizations": {"en": unit("Title"), "de": unit("Titel")}}
                   for screen in ("account", "feed") for i in range(89)}
        self.write("Test.xcstrings", catalog(entries))
        group = self.call("scan", "--batch-size", "20")
        self.assertEqual(group["counts"]["de"]["units"], 178)
        report = json.loads((self.work / "report.json").read_text())
        self.assertEqual(max(report["pending_batches"].values()), 20)
        self.assertEqual(len(report["pending_batches"]), 10)
        before = self.call("packet", "--batch", "6")["items"]
        self.assertTrue(all(item["key"].startswith("feed.") for item in before))
        self.call("scan", "--batch-size", "20")
        self.assertEqual(before, self.call("packet", "--batch", "6")["items"])


if __name__ == "__main__":
    unittest.main()
