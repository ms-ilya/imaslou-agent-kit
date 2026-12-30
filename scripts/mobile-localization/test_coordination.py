"""Portable decisions, scope and exact, locally authorised writes on disposable data."""

import json
import shutil
import unittest
from unittest.mock import patch

from test_workflow import PACKAGE, catalog, decision, unit
import workflow


def fixture():
    return catalog({key: {"localizations": {"en": unit(source), "de": unit(german), "fr": unit(french)}}
                    for key, source, german, french in (("open", "Open", "Offen", "Ouvert"),
                                                        ("save", "Save", "Speichern", "Enregistrer"))})


class Coordination(unittest.TestCase):
    def make(self):
        from test_workflow import Workflow
        app = Workflow()
        self.addCleanup(app.doCleanups)
        app.setUp()
        app.write("App.xcstrings", fixture())
        return app

    def setUp(self):
        self.app = self.make()

    def test_scope_and_non_destructive_technical_run(self):
        a = self.app
        for n in range(58):
            a.write(f".copies/{n}.xcstrings", fixture())
        a.write(".gitignore", ".copies/")
        self.assertEqual(a.call("scan", "--target", "de")["counts"]["de"]["units"], 118)
        self.assertEqual(len(a.call("scan", "--preview", "--resource", ".copies")["resources"]), 58)
        a.write("View.swift", "openFile()")
        cfg = {"resources": ["App.xcstrings"], "context": {"open": {"evidence": ["View.swift"]}}}
        a.write("mobile-localization.json", cfg)
        a.call("scan", "--target", "de")
        rows = a.items()
        self.assertEqual(len(rows), 2)
        old = (a.work / "report.json").read_bytes()
        preview = a.call("scan", "--preview", "--mode", "validate", "--resource", "App.xcstrings")
        self.assertEqual(preview["axes"]["technical"], "passed")
        self.assertTrue((a.work / "validate-report.json").exists())
        self.assertEqual(old, (a.work / "report.json").read_bytes())
        self.assertEqual(a.items(), rows)
        a.write(".copies/0.xcstrings", "Broken outside scope")
        (a.root / "link").symlink_to(a.root / ".copies")
        for path in ("..", ".", "link", "link/0.xcstrings", "View.swift", "absent", str(a.root / "App.xcstrings")):
            with self.subTest(path=path):
                a.call("scan", "--resource", path, status=2)
        a.review([decision(rows[0], "Öffnen")])
        a.call("report", status=1)
        selection = a.approve()
        before = (a.root / "App.xcstrings").read_bytes()
        preview = a.call("apply", selection, "--preview")
        self.assertEqual(preview["changes"][0]["proposed"], "Öffnen")
        self.assertEqual((a.root / "App.xcstrings").read_bytes(), before)
        a.call("apply", selection, "--confirm", "--expect", "wrong", status=2)
        self.assertEqual((a.root / "App.xcstrings").read_bytes(), before)
        a.call("apply", selection, "--confirm", "--expect", preview["selection_digest"])
        self.assertEqual((a.root / ".copies/0.xcstrings").read_text(), "Broken outside scope")

    def test_interrupted_catalog_write_resumes_only_the_remaining_selection(self):
        from test_catalog_formats import FIXTURE
        a = self.app
        first = a.write("App.xcstrings", FIXTURE.read_text())
        second = a.write("More.xcstrings", catalog({"action": {"localizations": {
            "ru": unit("Читать"), "en": unit("Open")}, "comment": "Keep these bytes"}}, "ru"))
        scope = ("--depth", "full", "--target", "en")
        original, rest = first.read_bytes(), second.read_bytes()
        a.call("scan", *scope)
        one, other, title = a.items()
        a.record([decision(other, "%(wrong)lld tokens")], status=2)
        a.review([decision(title, "My wallet"), decision(one), decision(other, "%(count)lld tokens")])
        a.review([decision(a.items()[0], "Read")])
        a.call("report", status=1)
        selection = a.approve()
        preview = a.call("apply", selection, "--preview")
        self.assertEqual(len(preview["changes"]), 3)
        self.assertEqual((first.read_bytes(), second.read_bytes()), (original, rest))
        second.write_bytes(rest + b"\n")
        a.call("apply", selection, "--confirm", "--expect", preview["selection_digest"], status=2)
        self.assertEqual(first.read_bytes(), original)
        second.write_bytes(rest)
        write = workflow.write_resource

        def stop_after_first(root, name, data, expected):
            if name == "More.xcstrings":
                raise OSError("Interrupted")
            write(root, name, data, expected)

        root = a.root.resolve()
        with workflow.workspace(root) as db, patch.object(workflow, "write_resource", stop_after_first):
            with self.assertRaisesRegex(ValueError, "Interrupted.*Verified writes: .*App.xcstrings"):
                workflow.apply(db, root, selection, expect=preview["selection_digest"])
        expected = original.replace(b"Wallet", b"My wallet").replace(b"%(count)lld coins", b"%(count)lld tokens")
        self.assertEqual((first.read_bytes(), second.read_bytes()), (expected, rest))
        a.call("scan", *scope, status=1)
        a.call("apply", selection, "--confirm", status=2)
        remaining = a.approve()
        plan = a.call("apply", remaining, "--preview")
        self.assertEqual([r["file"] for r in plan["changes"]], ["More.xcstrings"])
        result = a.call("apply", remaining, "--confirm", "--expect", plan["selection_digest"])
        self.assertEqual(result["axes"]["written_this_run"], 1)
        self.assertEqual(result["gate"], "technical-and-linguistic-checks-passed")
        self.assertEqual((first.read_bytes(), second.read_bytes()), (expected, rest.replace(b"Open", b"Read")))
        self.assertIsNone(a.call("scan", *scope)["next_batch"])

    def test_no_writes_to_unselected_legacy_paths(self):
        a = self.app
        name = "en.lproj/Table.strings"
        a.write(name, '"key" = "Phrase";')
        other = a.write("de.lproj/Table.strings", '"key" = "Satz";')
        a.call("scan", "--resource", name, "--source", "en", "--target", "de", status=2)
        self.assertEqual(other.read_text(), '"key" = "Satz";')
        a.write("en.lproj/Table.stringsdict", "Outside selection")
        problem = a.call("scan", "--resource", name, "--resource", "de.lproj/Table.strings",
                         "--source", "en", status=2)
        self.assertIn("en.lproj/Table.stringsdict", problem)

    def test_apply_stops_before_the_next_file_if_its_language_rules_changed(self):
        import inventory
        app = self.app
        plugin = app.root.parent / "Plugin"
        shutil.copytree(PACKAGE, plugin)
        app.cli = plugin / "scripts/localize.py"
        second = app.write("More.xcstrings", fixture())
        before = second.read_bytes()
        app.call("scan", "--target", "de", "--key", "open")
        for label in ("Öffnen", "Datei öffnen"):
            app.review([decision(app.items()[0], label)])
        app.call("report", status=1)
        selection = app.approve()
        write = workflow.write_resource

        def intervene(*args):
            write(*args)
            (plugin / "references/locales/de-DE.md").write_text("Revised locale policy")

        root = app.root.resolve()
        with patch.object(inventory, "PLUGIN", plugin), workflow.workspace(root) as db, \
                patch.object(workflow, "write_resource", intervene):
            with self.assertRaisesRegex(ValueError, "Rules changed.*Verified writes: .*App.xcstrings"):
                workflow.apply(db, root, selection)
        self.assertIn("Öffnen", (root / "App.xcstrings").read_text())
        self.assertEqual(second.read_bytes(), before)

    def test_apply_checks_companions_against_the_bytes_it_already_wrote(self):
        from test_inventory import table
        app = self.app
        app.write("en.lproj/App.strings", '"title" = "Open";')
        app.write("en.lproj/App.stringsdict", table(dict(one="%d day", other="%d days")))
        plain = app.write("de.lproj/App.strings", '"title" = "Offen";')
        plural = app.write("de.lproj/App.stringsdict", table(dict(one="%d Tag", other="%d Wochen")))
        app.call("scan", "--resource", "en.lproj", "--resource", "de.lproj", "--source", "en",
                 "--depth", "full")
        app.review([decision(app.items()[0], "Öffnen")])
        wrapper, one, other = app.items()
        app.review([decision(wrapper), decision(one), decision(other, "%d Tage")])
        app.call("report", status=1)
        selection = app.approve()
        preview = app.call("apply", selection, "--preview")
        self.assertEqual(len(preview["changes"]), 2)
        result = app.call("apply", selection, "--confirm", "--expect", preview["selection_digest"])
        self.assertEqual(result["written"], ["de.lproj/App.strings", "de.lproj/App.stringsdict"])
        self.assertEqual(plain.read_text(), '"title" = "Öffnen";')
        self.assertEqual(plural.read_text(), table(dict(one="%d Tag", other="%d Tage")))
        self.assertEqual(result["gate"], "technical-and-linguistic-checks-passed")
        self.assertEqual(result["axes"]["matched_external"], 0)
        self.assertEqual(app.items(), [])

    def test_import_never_combines_different_sentences(self):
        from test_review_integrity import forms
        a, b = self.app, self.make()
        for app in (a, b):
            app.write("mobile-localization.json", {"project_id": "test-notes"})
            app.write("App.xcstrings", catalog({"count": {"localizations": {
                x: forms(x, True) for x in ("ru", "en")}}}, "ru"))
            app.call("scan", "--depth", "full")
        wrapper, one, other = a.items()
        a.review([decision(wrapper, "See %#@count@"), decision(one), decision(other)])
        b.review([decision(b.items()[0])])
        path = b.write("in.json", a.call("export"))
        plan = b.call("import", path)
        self.assertEqual(len(plan["conflicts"]), 3)
        self.assertFalse(plan["ready"])
        b.call("import", path, "--accept", plan["plan_digest"])
        self.assertEqual(b.call("report")["gate"], "incomplete")
        self.assertEqual(len(b.items()), 2)

    def test_import_does_not_displace_a_local_form_with_a_partial_wrapper_review(self):
        from test_review_integrity import forms
        a, b = self.app, self.make()
        for app in (a, b):
            app.write("mobile-localization.json", {"project_id": "notes"})
            app.write("App.xcstrings", catalog({"count": {"localizations": {
                x: forms(x, True) for x in ("ru", "en")}}}, "ru"))
            app.call("scan", "--depth", "full")
        wrapper, _, other = a.items()
        a.review([decision(wrapper, "Read %#@count@"), decision(other)])
        _, one, _ = b.items()
        b.review([decision(one)])
        source = b.write("in.json", a.call("export"))
        plan = b.call("import", source)
        self.assertEqual({r["id"] for r in plan["conflicts"]}, {wrapper["id"], other["id"]})
        self.assertFalse(plan["ready"])
        self.assertEqual(b.call("import", source, "--accept", plan["plan_digest"])["imported"], 0)
        b.call("scan", "--depth", "full")
        self.assertEqual({r["id"] for r in b.items()}, {wrapper["id"], other["id"]})

    def test_external_wrapper_matches_retained_forms_locally_and_in_transit(self):
        from test_review_integrity import forms
        a, b = self.app, self.make()
        data = catalog({"count": {"localizations": {x: forms(x, True) for x in ("ru", "en")}}}, "ru")
        for app in (a, b):
            app.write("mobile-localization.json", {"project_id": "test-notes"})
            app.write("App.xcstrings", data)
        a.call("scan", "--depth", "full")
        wrapper, one, other = a.items()
        a.review([decision(wrapper, "Read %#@count@"), decision(one), decision(other)])
        bundle = b.write("in.json", a.call("export"))
        data["strings"]["count"]["localizations"]["en"]["stringUnit"]["value"] = "Read %#@count@"
        for app in (a, b):
            with self.subTest(imported=app is b):
                app.write("App.xcstrings", data)
                app.call("scan", "--depth", "full")
                if app is b:
                    plan = b.call("import", bundle)
                    b.call("import", bundle, "--accept", plan["plan_digest"])
                report = app.call("report")
                self.assertEqual(report["axes"]["matched_external"], 3)
                self.assertEqual(report["axes"]["written_this_run"], 0)
                self.assertEqual(report["gate"], "technical-and-linguistic-checks-passed")
                self.assertEqual(app.items(), [])

    def test_audit_reopens_retained_forms_from_a_different_sentence(self):
        from test_review_integrity import forms
        a = self.app
        data = catalog({"count": {"localizations": {x: forms(x, True) for x in ("ru", "en")}}}, "ru")
        a.write("App.xcstrings", data)
        a.call("scan", "--depth", "full", "--mode", "translate")
        wrapper, one, other = a.items()
        a.review([decision(wrapper, "Read %#@count@"), decision(one), decision(other)])
        a.call("scan", "--depth", "full", "--mode", "audit", status=1)
        a.call("scan", "--depth", "full", "--mode", "audit", status=1)
        self.assertEqual([r.get("recheck_reasons") for r in a.items() if r["variant"]], [["wrapper"]] * 2)
        a.review([decision(a.items()[0])])
        a.call("scan", "--depth", "full", "--mode", "audit")
        self.assertEqual({row["id"] for row in a.items()}, {one["id"], other["id"]})
        a.review([decision(r) for r in a.items()])
        self.assertEqual(a.call("report")["gate"], "technical-and-linguistic-checks-passed")

    def test_external_sentence_includes_all_reviewed_changes_and_retained_forms(self):
        from test_review_integrity import forms
        a, b, partial = self.app, self.make(), self.make()
        data = catalog({"count": {"localizations": {x: forms(x, True) for x in ("ru", "en")}}}, "ru")
        for app in (a, b, partial):
            app.write("mobile-localization.json", {"project_id": "notes"})
            app.write("App.xcstrings", data)
        a.call("scan", "--depth", "full")
        wrapper, one, other = a.items()
        a.review([decision(wrapper, "Read %#@count@"), decision(one), decision(other, "%lld documents")])
        bundle = a.call("export")
        sentence = data["strings"]["count"]["localizations"]["en"]
        sentence["stringUnit"]["value"] = "Read %#@count@"
        plural = sentence["substitutions"]["count"]["variations"]["plural"]
        plural["other"] = unit("%lld documents")
        for app in (a, b, partial):
            with self.subTest(local=app is a, altered=app is partial):
                if app is partial:
                    plural["one"] = unit("%lld unrelated")
                app.write("App.xcstrings", data)
                app.call("scan", "--depth", "full")
                if app is not a:
                    source = app.write("in.json", bundle)
                    plan = app.call("import", source)
                    app.call("import", source, "--accept", plan["plan_digest"])
                result = app.call("report")
                self.assertEqual(result["axes"]["written_this_run"], 0)
                if app is partial:
                    self.assertEqual(result["gate"], "incomplete")
                    self.assertIn(wrapper["id"], {r["id"] for r in app.items()})
                else:
                    self.assertEqual(result["axes"]["matched_external"], 3)
                    self.assertEqual(result["gate"], "technical-and-linguistic-checks-passed")
                    self.assertEqual(app.items(), [])

    def test_import_requires_adequate_depth_even_for_external_matches(self):
        a, b = self.app, self.make()
        for app in (a, b):
            app.write("mobile-localization.json", {"project_id": "test-notes"})
        a.call("scan", "--depth", "quick", "--target", "de")
        a.review([decision(a.items()[0], "Öffnen")])
        data = fixture()
        data["strings"]["open"]["localizations"]["de"] = unit("Öffnen")
        b.write("App.xcstrings", data)
        b.call("scan", "--depth", "full")
        plan = b.call("import", b.write("out.json", a.call("export")))
        self.assertEqual(len(plan["stale"]), 1)
        self.assertFalse(plan["ready"])

    def test_review_id_cannot_be_relabelled_at_a_higher_depth(self):
        a, b = self.app, self.make()
        for app in (a, b):
            app.write("mobile-localization.json", {"project_id": "test-notes"})
        a.call("scan", "--target", "de")
        a.review([decision(r) for r in a.items()])
        bundle = a.call("export")
        del bundle["checksum"]
        for item in bundle["items"]:
            item["decision"]["depth"] = "full"
        bundle["checksum"] = workflow.digest(bundle)
        b.call("scan", "--depth", "full")
        b.call("import", b.write("in.json", bundle), status=2)
        self.assertEqual(len(b.items()), 2)

    def test_import_requires_an_integer_schema_version(self):
        a = self.app
        a.write("mobile-localization.json", {"project_id": "test-notes"})
        a.call("scan", "--target", "de")
        a.review([decision(r) for r in a.items()])
        bundle = a.call("export")
        del bundle["checksum"]
        for invalid in (True, 1.0, "1"):
            with self.subTest(version=invalid):
                data = dict(bundle, schema_version=invalid)
                self.assertIn("schema_version", a.call(
                    "import", a.write("in.json", dict(data, checksum=workflow.digest(data))), status=2))

    def test_import_rejects_malformed_tickets_before_accepting_any_decision(self):
        a, b = self.app, self.make()
        for app in (a, b):
            app.write("mobile-localization.json", {"project_id": "notes"})
            app.call("scan", "--depth", "full", "--target", "de")
        a.review([decision(r) for r in a.items()])
        data = a.call("export")
        data.pop("checksum")
        data["items"][-1]["decision"]["ticket"] = None
        path = b.write("in.json", dict(data, checksum=workflow.digest(data)))
        self.assertIn("Malformed decision", b.call("import", path, status=2))
        self.assertEqual(len(b.items()), 2)

    def test_absolute_caller_references_are_not_portable(self):
        for ref in ("/Users/example/External/File.swift:42", "file:///Users/example/File.swift:42",
                    "caller=/Users/example/File.swift:42", "caller:/Users/example/File.swift:42",
                    r"C:\Users\example\File.swift:42", r"\\server\share\File.swift:42"):
            with self.subTest(reference=ref):
                a = self.make()
                a.write("mobile-localization.json", {"project_id": "test-notes"})
                a.call("scan", "--target", "de")
                a.review([dict(decision(a.items()[0]), evidence="See " + ref)])
                self.assertIn("relative", a.call("export", status=2))

    def test_partial_blind_audit_uses_the_shipped_wrapper_after_translate(self):
        from test_review_integrity import forms
        app = self.app
        app.write("App.xcstrings", catalog({"count": {"localizations": {
            x: forms(x, True) for x in ("ru", "en")}}}, "ru"))
        app.call("scan", "--depth", "full", "--mode", "translate")
        wrapper, one, other = app.items()
        app.review([decision(wrapper, "Display %#@count@"), decision(one), decision(other)])
        app.call("scan", "--depth", "full", "--mode", "audit", status=1)
        wrapper, one, other = app.items()
        issued = app.call("packet", "--blind")["items"]
        self.assertEqual(issued[1]["candidate_wrapper"], "Show %#@count@")
        app.review([decision(one), decision(other)], issued=issued)
        app.review([decision(wrapper)], issued=issued)
        self.assertEqual(app.call("report")["gate"], "technical-and-linguistic-checks-passed")

    def test_recheck_does_not_block_a_new_pair_after_resolution(self):
        a, b = self.app, self.make()
        scope = ("--depth", "full", "--target", "de", "--key", "open")
        for app in (a, b):
            app.write("mobile-localization.json", {"project_id": "notes"})
        a.call("scan", *scope, "--recheck")
        a.review([decision(a.items()[0])])
        self.assertEqual(a.call("report")["gate"], "technical-and-linguistic-checks-passed")
        data = fixture()
        data["strings"]["open"]["localizations"].update(en=unit("Open file"), de=unit("Datei öffnen"))
        for app in (a, b):
            app.write("App.xcstrings", data)
            app.call("scan", *scope)
        b.review([decision(b.items()[0])])
        source = a.write("new.json", b.call("export"))
        plan = a.call("import", source)
        self.assertEqual(len(plan["ready"]), 1)
        a.call("import", source, "--accept", plan["plan_digest"])
        self.assertEqual(a.call("report")["gate"], "technical-and-linguistic-checks-passed")

    def test_equivalent_source_reviews_are_portable_but_local_rechecks_still_revoke(self):
        from test_review_state import hold
        a, b = self.app, self.make()
        ux = ("--key", "open", "--mode", "ux-review", "--depth", "full")
        scope = ("--key", "open", "--depth", "full", "--target", "de")
        for app in (a, b):
            app.write("mobile-localization.json", {"project_id": "notes", "context": {"open": {"risk": "high"}}})
        for cycle in range(2):
            for app in (a, b):
                if cycle:
                    app.call("scan", *ux, "--recheck")
                    app.record([hold(app.items()[0])])
                    app.call("scan", *scope, status=1)
                    self.assertFalse(app.items())
                    app.call("scan", *ux, "--recheck", status=1)
                else:
                    app.call("scan", *ux)
                app.review([dict(decision(app.items()[0]), risk="high")])
                app.call("scan", *scope)
                self.assertEqual(len(app.items()), 1)
            if cycle:
                self.assertEqual(b.call("import", path)["stale"][0]["reasons"], ["source_review"])
            a.review([dict(decision(a.items()[0]), risk="high")])
            path = b.write("bundle.json", a.call("export"))
            plan = b.call("import", path)
            self.assertFalse(plan["stale"])
            self.assertEqual(b.call("import", path, "--accept", plan["plan_digest"])["imported"], 1)
            self.assertEqual(b.call("report")["gate"], "technical-and-linguistic-checks-passed")

    def test_mixed_legacy_forms_match_external_edits_only_in_the_reviewed_wrapper(self):
        from test_inventory import table
        a, b = self.app, self.make()
        scope = ("--source", "en", "--target", "de", "--key", "days", "--depth", "full")
        selection = ("--resource", "en.lproj", "--resource", "de.lproj")
        for app in (a, b):
            app.write("mobile-localization.json", {"project_id": "notes"})
            app.write("en.lproj/App.strings", '"days"="%d days";')
            app.write("de.lproj/App.stringsdict", table(dict(one="%d Foto", other="%d Fotos")))
            app.call("scan", *scope, *selection)
        one, other = a.items()
        a.review([decision(one, "%d Tag"), decision(other, "%d Tage")])
        bundle = b.write("in.json", a.call("export"))
        translated = dict(one="%d Tag", other="%d Tage")
        for app in (a, b):
            app.write("de.lproj/App.stringsdict", table(translated))
            app.call("scan", *scope, *selection)
            if app is b:
                plan = app.call("import", bundle)
                app.call("import", bundle, "--accept", plan["plan_digest"])
            with self.subTest(local=app is a):
                self.assertEqual(app.call("report")["axes"]["matched_external"], 2)
                self.assertFalse(app.items())
        b.write("de.lproj/App.stringsdict", table(translated, wrapper="%1$#@count@"))
        b.call("scan", *scope, *selection)
        self.assertEqual(len(b.call("import", bundle)["stale"]), 2)
        self.assertEqual(len(b.items()), 2)

    def test_returning_to_the_same_source_cannot_erase_a_source_dispute(self):
        from test_review_state import hold
        app = self.app
        app.write("mobile-localization.json", {"context": {"open": {"risk": "high"}}})
        ux = ("--key", "open", "--depth", "full", "--mode", "ux-review")
        scope = ("--key", "open", "--depth", "full", "--target", "de")
        app.call("scan", *ux)
        app.review([dict(decision(app.items()[0]), risk="high")])
        app.call("scan", *scope)
        app.review([dict(decision(app.items()[0], "Öffnen"), risk="high")])
        app.call("report", status=1)
        self.assertIn("approval", app.results()[0])
        app.call("scan", *ux, "--recheck")
        app.record([hold(app.items()[0])])
        app.call("scan", *scope, status=1)
        for source in ("Open folder", "Open"):
            data = fixture()
            data["strings"]["open"]["localizations"]["en"] = unit(source)
            app.write("App.xcstrings", data)
            app.call("scan", *ux)
            app.review([dict(decision(app.items()[0]), risk="high")])
            app.call("scan", *scope)
            self.assertEqual(len(app.items()), 1)
            self.assertNotIn("approval", app.results()[0])

    def test_recheck_does_not_restore_old_reply_or_import_after_reverting_a_write(self):
        a = self.app
        scope = ("--depth", "full", "--target", "de", "--key", "open")
        a.write("mobile-localization.json", {"project_id": "notes"})
        a.call("scan", *scope)
        original, = a.items()
        issued, = a.call("packet", "--blind")["items"]
        answer = dict(decision(original), review_id=issued["review_id"], isolation="confirmed")
        a.record([answer])
        old = a.write("old.json", a.call("export"))
        a.call("scan", *scope, "--recheck")
        a.review([decision(a.items()[0], "Öffnen")])
        a.call("report", status=1)
        a.call("apply", a.approve(), "--confirm")
        a.write("App.xcstrings", fixture())
        a.call("scan", *scope)
        row, = a.items()
        with self.subTest(path="import"):
            plan = a.call("import", old)
            self.assertFalse(plan["ready"])
            self.assertEqual(len(plan["conflicts"]), 1)
            self.assertEqual(a.call("import", old, "--accept", plan["plan_digest"])["imported"], 0)
        with self.subTest(path="record"):
            self.assertNotEqual(row["fingerprint"], original["fingerprint"])
            a.record([answer], status=2)
        self.assertEqual(a.call("report")["gate"], "incomplete")
        a.review([decision(row)])
        self.assertEqual(a.call("report")["gate"], "technical-and-linguistic-checks-passed")

    def test_reimport_after_local_apply_is_a_duplicate(self):
        a, b = self.app, self.make()
        for app in (a, b):
            app.write("mobile-localization.json", {"project_id": "notes"})
            app.call("scan", "--depth", "full", "--target", "de", "--key", "open")
        a.review([decision(a.items()[0], "Öffnen")])
        source = b.write("in.json", a.call("export"))
        b.call("import", source, "--accept", b.call("import", source)["plan_digest"])
        b.call("report", status=1)
        b.call("apply", b.approve(), "--confirm")
        plan = b.call("import", source)
        self.assertEqual(len(plan["duplicates"]), 1)
        self.assertEqual(plan["conflicts"], [])
        self.assertEqual(b.call("import", source, "--accept", plan["plan_digest"])["imported"], 0)
        self.assertEqual(b.call("report")["axes"]["matched_external"], 0)

    def test_reimport_keeps_the_review_of_an_unchanged_form_after_wrapper_write(self):
        from test_review_integrity import forms
        a, b = self.app, self.make()
        for app in (a, b):
            app.write("mobile-localization.json", {"project_id": "notes"})
            app.write("App.xcstrings", catalog({"count": {"localizations": {
                x: forms(x, True) for x in ("ru", "en")}}}, "ru"))
            app.call("scan", "--depth", "full")
        wrapper, one, other = a.items()
        a.review([decision(wrapper, "Read %#@count@"), dict(decision(one), severity="preference"),
                  decision(other, "%lld documents")])
        source = b.write("in.json", a.call("export"))
        b.call("import", source, "--accept", b.call("import", source)["plan_digest"])
        b.call("report", status=1)
        b.call("apply", b.approve(), "--confirm")
        a.write("App.xcstrings", (b.root / "App.xcstrings").read_text())
        self.assertEqual(a.call("scan", "--depth", "full")["axes"]["matched_external"], 3)
        preserved = next(r["decision"] for r in a.results() if r["id"] == one["id"])
        self.assertEqual(preserved["severity"], "preference")
        plan = b.call("import", source)
        self.assertEqual(plan["conflicts"], [])
        self.assertEqual(plan["stale"], [])
        self.assertEqual(len(plan["duplicates"]), 3)
        self.assertEqual(b.call("import", source, "--accept", plan["plan_digest"])["imported"], 0)
        self.assertEqual(b.call("report")["axes"]["matched_external"], 0)

    def test_preview_checks_match_inserted_and_replaced_catalog_values_after_write(self):
        app = self.app
        data = fixture()
        data["strings"]["open"]["localizations"]["de"]["stringUnit"]["state"] = "needs_review"
        del data["strings"]["save"]["localizations"]["de"]
        path = app.write("App.xcstrings", data)
        before = path.read_bytes()
        app.write("mobile-localization.json", {"exceptions": [
            dict(file="App.xcstrings", locale="de", key="save", check="identical", reason="Product name")
        ]})
        app.call("scan", "--target", "de", status=1)
        opened, saved = app.items()
        app.review([decision(opened, "Dokument jetzt öffnen"), decision(saved, "Save")])
        app.call("report", status=1)
        selection = app.approve()
        preview = app.call("apply", selection, "--preview")
        self.assertEqual(path.read_bytes(), before)
        checks = {r["key"]: r["checks"] for r in preview["changes"]}
        app.call("apply", selection, "--confirm", "--expect", preview["selection_digest"])
        results = app.results()
        self.assertEqual({r["key"]: r["state"] for r in results},
                         {"open": "needs_review", "save": "machine_translated"})
        for row in results:
            with self.subTest(key=row["key"]):
                expected = ["overflow", "state"] if row["key"] == "open" else ["state"]
                self.assertCountEqual([f["category"] for f in checks[row["key"]]], expected)
                self.assertEqual(checks[row["key"]], [
                    {k: f[k] for k in ("category", "severity", "reason")} for f in row["findings"]
                ])

    def test_technical_state_is_separate_from_text_and_local_approval(self):
        a = self.app
        scope = ("--target", "de", "--depth", "full")
        a.call("scan", *scope)
        first, second = a.items()
        a.review([decision(first, "Öffnen"), decision(second)])
        a.call("report", status=1)
        old = a.approve()
        data = fixture()
        for row in data["strings"].values():
            for node in row["localizations"].values():
                node["stringUnit"]["state"] = "needs_review"
        path = a.write("App.xcstrings", data)
        a.call("apply", old, "--confirm", status=2)
        result = a.call("scan", *scope, status=1)
        self.assertEqual(a.items(), [])
        self.assertEqual(result["counts"]["de"]["independent_proposals"], 1)
        a.call("apply", old, "--confirm", status=2)
        data["strings"]["open"]["localizations"]["de"]["stringUnit"]["value"] = "Öffnen"
        path = a.write("App.xcstrings", data)
        result = a.call("scan", *scope)
        self.assertEqual(result["counts"]["de"]["independent"], 2)
        self.assertEqual(result["counts"]["de"]["applied"], 0)
        self.assertEqual(a.results()[0]["decision"]["origin"], "external")
        data["strings"]["open"]["extractionState"] = "stale"
        a.write("App.xcstrings", data)
        self.assertEqual(a.call("scan", *scope)["counts"]["de"]["protected"], 1)
        self.assertNotIn("approval", a.results()[0])

    def test_document_spacing_rule_and_manifest(self):
        a = self.app
        package = a.root.parent / "Plugin"
        shutil.copytree(PACKAGE, package)
        a.cli = package / "scripts/localize.py"
        a.call("scan")
        a.review([decision(r) for r in a.items()])
        policy = package / "references/locales/de-DE.md"
        policy.write_text(policy.read_text() + "\n")
        a.call("scan")
        self.assertEqual(a.items()[0]["locale"], "fr")
        policy.write_text(policy.read_text() + "\nUse a new convention.\n")
        a.call("scan")
        self.assertIn("rules", a.items()[0]["recheck_reasons"])
        a.review([decision(r) for r in a.items()])
        manifest = package / ".claude-plugin/plugin.json"
        manifest.write_text(json.dumps(dict(json.loads(manifest.read_bytes()), version="1.0.1")))
        a.call("packet", status=2)
        a.call("scan")
        self.assertIn("plugin_version", a.items()[0]["recheck_reasons"])

    def test_exchange_status_source_context_conflict_and_local_permission(self):
        a, b = self.app, self.make()
        for app in (a, b):
            app.write("mobile-localization.json", {"project_id": "test-notes"})
        scope = ("--depth", "full")
        a.call("scan", *scope, "--batch-size", "2")
        a.review([decision(r, "Öffnen" if r["key"] == "open" else None) for r in a.items()])
        a.review([decision(r) for r in a.items()])
        a.call("report", status=1)
        original = a.approve()
        bundle = a.call("export")
        self.assertEqual(len(bundle["items"]), 4)
        self.assertNotIn("approval", json.dumps(bundle))
        self.assertNotIn(str(a.root), json.dumps(bundle))
        file = b.write("bundle.json", bundle)
        b.call("scan", *scope, "--batch-size", "1")
        plan = b.call("import", file)
        self.assertEqual(len(plan["ready"]), 4)
        self.assertEqual(len(b.items()), 1)
        b.call("import", file, "--accept", plan["plan_digest"])
        b.call("report", status=1)
        self.assertEqual(b.items(), [])
        b.call("apply", original, "--confirm", status=2)
        self.assertEqual(len(b.call("import", file)["duplicates"]), 4)
        b.call("scan", *scope, "--target", "fr", "--key", "open", "--recheck")
        self.assertFalse(b.call("import", file)["ready"])
        b.review([decision(b.items()[0], "Ouvrir")])
        self.assertTrue(b.call("import", file)["conflicts"])
        data = fixture()
        data["strings"]["save"]["localizations"]["en"] = unit("Save now")
        data["strings"]["open"]["localizations"]["de"] = unit("Geöffnet")
        b.write("App.xcstrings", data)
        b.call("scan", *scope, status=1)
        pending = {(r["locale"], r["key"]) for r in b.results() if r["status"] == "unreviewed"}
        self.assertEqual(pending, {("fr", "save"), ("de", "save"), ("de", "open")})
        self.assertEqual(len(b.call("import", file)["stale"]), 3)
        b.write("mobile-localization.json", {"project_id": "another-notes"})
        b.call("scan", *scope)
        b.call("import", file, status=2)

    def test_source_hold_and_later_resolution_both_invalidate_old_imports(self):
        from test_review_state import hold
        a, b = self.app, self.make()
        for app in (a, b):
            app.write("mobile-localization.json", {"project_id": "test-notes"})
            app.call("scan", "--depth", "full")
        for _ in range(2):
            a.review([decision(r) for r in a.items()])
        file = b.write("handoff.json", a.call("export"))
        original = b.call("import", file)
        ux = ("--mode", "ux-review", "--key", "open", "--depth", "full")
        b.call("scan", *ux, "--recheck")
        b.record([hold(b.items()[0])])
        b.call("scan", "--depth", "full", status=1)
        b.call("import", file, "--accept", original["plan_digest"], status=2)
        plan = b.call("import", file)
        self.assertEqual([r["key"] for r in plan["ready"]], ["save", "save"])
        self.assertEqual({r["locale"] for r in plan["stale"]}, {"de", "fr"})
        b.call("import", file, "--accept", plan["plan_digest"])
        self.assertEqual(b.call("report", status=1)["gate"], "blocked")
        b.call("scan", *ux, "--recheck", status=1)
        b.review([dict(decision(b.items()[0]), risk="high")])
        b.call("scan", "--depth", "full")
        plan = b.call("import", file)
        self.assertFalse(plan["ready"])
        self.assertEqual([r["reasons"] for r in plan["stale"]], [["source_review"], ["source_review"]])
        self.assertEqual(len(plan["duplicates"]), 2)
        self.assertEqual(b.call("report")["gate"], "incomplete")

    def test_exchange_compares_context_and_detects_external_result(self):
        a, b = self.app, self.make()
        for app in (a, b):
            app.write("mobile-localization.json", {"project_id": "notes", "context": {
                "save": {"evidence": ["View.swift"]}}})
            app.write("View.swift", "save()")
        a.call("scan", "--target", "de")
        first, other = a.items()
        a.review([decision(first, "Öffnen"), decision(other)])
        bundle = a.call("export")
        file = b.write("in.json", bundle)
        b.write("View.swift", "share()")
        data = fixture()
        data["strings"]["open"]["localizations"]["de"] = unit("Öffnen")
        b.write("App.xcstrings", data)
        b.call("scan")
        plan = b.call("import", file)
        self.assertEqual(len(plan["ready"]), 1)
        self.assertIn("context", plan["stale"][0]["reasons"])
        b.call("import", file, "--accept", plan["plan_digest"])
        result = b.call("report")
        self.assertEqual(result["counts"]["de"]["reviewed"], 1)
        self.assertEqual(result["counts"]["de"]["applied"], 0)
        self.assertEqual(b.results()[0]["decision"]["origin"], "external")
        bundle["items"][0]["decision"]["assessed"] = "Different"
        b.call("import", b.write("bad.json", bundle), status=2)
