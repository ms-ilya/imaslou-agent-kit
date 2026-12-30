"""Cross-format coverage, protected values and the public CLI reports."""

import json
import plistlib
import shutil
import subprocess
import sys
import unittest

from test_workflow import catalog, decision, unit


def key(en, target, locale="de", **meta):
    return dict(localizations={"en": unit(en), locale: unit(target) if isinstance(target, str) else target}, **meta)


def table(forms, wrapper="%#@count@", spec="d"):
    count = dict(NSStringFormatSpecTypeKey="NSStringPluralRuleType",
                 NSStringFormatValueTypeKey=spec, **forms)
    return plistlib.dumps({"days": dict(NSStringLocalizedFormatKey=wrapper, count=count)}).decode()


RUSSIAN = dict(one="%d день", few="%d дня", many="%d дней", other="%d дня")


class InventoryCoverage(unittest.TestCase):
    def setUp(self):
        from test_workflow import Workflow
        self.app = Workflow()
        self.addCleanup(self.app.doCleanups)
        self.app.setUp()

    def summary(self):
        return json.loads((self.app.work / "report.json").read_text())

    def test_explicit_scope_cannot_alias_paths_bound_to_caller_context(self):
        app = self.app
        app.write("Resources/App.xcstrings", catalog({"open": key("Open", "Öffnen")}))
        app.write("mobile-localization.json", {"context": {"Resources/App.xcstrings#open": {"risk": "high"}}})
        app.call("scan", "--resource", "Resources", "--resource", "Resources/App.xcstrings")
        row, = app.items()
        self.assertEqual(row["context"]["risk"], "high")
        for alias in ("resources", "Resources/app.xcstrings"):
            with self.subTest(alias=alias):
                app.call("scan", "--resource", alias, status=2)

    def test_case_only_rename_invalidates_the_packet_before_review(self):
        app = self.app
        original = app.write("Resources/App.xcstrings", catalog({"open": key("Open", "Öffnen")}))
        app.write("mobile-localization.json", {"context": {"Resources/app.xcstrings#open": {"risk": "high"}}})
        app.call("scan", "--resource", "Resources")
        row, = app.items()
        original.rename(original.with_name("app.xcstrings"))
        with self.subTest(action="packet"):
            app.call("packet", status=2)
        with self.subTest(action="record"):
            app.record([decision(row, review="self")], status=2)
        app.call("scan", "--resource", "Resources")
        self.assertEqual(app.items()[0]["context"]["risk"], "high")

    def test_missing_legacy_target_cannot_reuse_a_differently_cased_locale_directory(self):
        app = self.app
        app.write("Resources/en.lproj/App.strings", '"open" = "Open";')
        other = app.root / "Resources/DE.lproj"
        other.mkdir()
        if not (other.parent / "de.lproj").exists():
            self.skipTest("Requires a case-insensitive filesystem")
        error = app.call("scan", "--resource", "Resources", "--source", "en", "--target", "de", status=2)
        self.assertIn("Resources/de.lproj/App.strings", error)
        self.assertFalse(list(other.iterdir()))

    def test_resource_identity_uses_unicode_spelling_discovered_on_disk(self):
        app = self.app
        app.write("Résumé/O\u0308ffnen.xcstrings", catalog({"open": key("Open", "Öffnen")}))
        name = next(app.root.rglob("*.xcstrings")).relative_to(app.root).as_posix()
        app.call("scan", "--resource", name)
        row, = app.items()
        self.assertEqual(row["file"], name)
        app.review([decision(row)])

    def test_link_cycle_is_rejected_with_a_path_error_in_both_scopes(self):
        app = self.app
        loop = app.root / "Loop.xcstrings"
        loop.symlink_to(loop.name)
        for scope in ((), ("--resource", loop.name)):
            with self.subTest(scope=scope):
                self.assertIn(loop.name, app.call("scan", *scope, status=2))

    def test_filtered_mixed_table_does_not_require_a_destination_for_unselected_keys(self):
        app = self.app
        source = "en.lproj/App.strings"
        target = "ru.lproj/App.stringsdict"
        app.write(source, '"close" = "Close"; "days" = "Days: %d";')
        app.write(target, table(RUSSIAN))
        scope = ("--resource", source, "--resource", target, "--source", "en")
        app.call("scan", *scope, "--key", "days")
        self.assertEqual({(r["file"], r["key"]) for r in app.results()}, {(target, "days")})
        app.call("scan", *scope, status=2)

    def test_unrepaired_plural_in_another_catalog_stays_blocked_without_stopping_a_selected_write(self):
        app = self.app
        selected = app.write("App.xcstrings", catalog({"open": key("Open", "Offen")}))
        source = {"one": unit("%lld file"), "other": unit("%lld files")}
        target = {"one": unit("%d Datei"), "other": unit("%lld Dateien")}
        other = app.write("Other.xcstrings", catalog({"files": {"localizations": {
            "en": {"variations": {"plural": source}}, "de": {"variations": {"plural": target}}}}}))
        before = other.read_bytes()
        app.call("scan", "--mode", "translate", status=1)
        row, = app.items()
        app.review([decision(row, "Öffnen")])
        app.call("report", status=1)
        selection = app.approve()
        preview = app.call("apply", selection, "--preview")
        self.assertEqual([r["file"] for r in preview["changes"]], ["App.xcstrings"])
        result = app.call("apply", selection, "--confirm", "--expect", preview["selection_digest"], status=1)
        self.assertEqual(result["written"], ["App.xcstrings"])
        self.assertEqual(result["axes"]["technical"], "blocked")
        self.assertEqual(result["examples"][0]["file"], "Other.xcstrings")
        self.assertIn("Öffnen", selected.read_text())
        self.assertEqual(other.read_bytes(), before)

    def test_key_exception_changes_only_that_keys_review_rules(self):
        app = self.app
        app.write("App.xcstrings", catalog({"plan": key("Pro", "Pro"), "save": key("Save", "Speichern")}))
        app.call("scan", "--depth", "full")
        app.review([decision(row) for row in app.items()])
        app.write("mobile-localization.json", {"exceptions": [
            dict(file="App.xcstrings", key="plan", locale="de", check="identical", reason="Product name")
        ]})
        app.call("scan", "--depth", "full")
        self.assertEqual([row["key"] for row in app.items()], ["plan"])
        self.assertEqual(self.summary()["rechecks"]["de"], {"rules": 1})

    def test_failed_catalog_is_reported_when_legacy_tables_have_no_source_hint(self):
        app = self.app
        app.setup_pair()
        app.call("scan", "--source", "en")
        previous = app.items()
        app.write("App.xcstrings", catalog({"days": {"localizations": {
            "en": {"variations": {"plural": {"other": unit("Days")}}}}}}))
        app.write("en.lproj/Info.strings", '"title" = "Title";')
        error = app.call("scan", "--key", "title", status=2)
        for detail in ("--source", "App.xcstrings", "Cannot infer numeric plural argument", "en.lproj/Info.strings"):
            self.assertIn(detail, error)
        app.call("scan", "--key", "title", "--preview", status=1)
        preview = json.loads((app.work / "preview-report.json").read_text())
        self.assertEqual(preview["unchecked_files"], ["App.xcstrings"])
        invalid, unbound = [e for e in preview["errors"] if e["file"] in ("App.xcstrings", "en.lproj/Info.strings")]
        self.assertIn("Cannot infer numeric plural argument", invalid["reason"])
        self.assertEqual((unbound["category"], unbound["file"]), ("missing-source", "en.lproj/Info.strings"))
        self.assertIn("--source", unbound["reason"])
        self.assertFalse(preview["pending_batches"])
        self.assertEqual(app.items(), previous)

    def test_existing_protected_values_are_checked_but_never_assigned(self):
        app = self.app
        data = {"close": key("Close", "Schließen"),
                "pay": key("Pay %@ now", "Jetzt zahlen", extractionState="stale"),
                "plan": key("Plan %d", "Plan %@", shouldTranslate=False),
                "hidden": {"shouldTranslate": False}}
        path = app.write("App.xcstrings", catalog(data))
        before = path.read_bytes()
        result = app.call("scan", "--mode", "validate", status=1)
        self.assertEqual(result["counts"]["de"]["technical_blockers"], 2)
        for row in app.results():
            if row["key"] != "close":
                self.assertEqual(row["status"], "protected")
                self.assertIn("placeholder", {f["category"] for f in row["findings"]})
        app.call("scan", "--depth", "full", status=1)
        regular, = app.items()
        self.assertEqual(regular["key"], "close")
        app.review([decision(regular)])
        self.assertEqual(app.call("report", status=1)["gate"], "blocked")
        self.assertEqual(path.read_bytes(), before)
        data["plan"] = key("Plan %d", "Plan %d", shouldTranslate=False)
        data["pay"] = key("Pay %@ now", "Jetzt %@ zahlen", extractionState="stale")
        app.write("App.xcstrings", catalog(data))
        result = app.call("scan", "--depth", "full")
        self.assertEqual(result["gate"], "technical-and-linguistic-checks-passed")
        self.assertEqual(result["counts"]["de"]["protected"], 2)
        self.assertEqual(result["counts"]["de"]["reviewed"], 1)
        result = app.call("scan", "--depth", "full", "--key", "pay")
        self.assertEqual(result["gate"], "incomplete")
        self.assertEqual(app.items(), [])
        self.assertNotIn("approval", app.results()[0])

    def test_required_fallback_for_target_only_device_variants(self):
        app = self.app
        tree = {"variations": {"device": {"iphone": unit("Speichern")}}}
        path = app.write("App.xcstrings", catalog({"save": key("Save", tree)}))
        app.call("scan", "--depth", "full", status=1)
        phone, fallback = app.items()
        self.assertEqual(fallback["variant"], ["device", "other"])
        self.assertEqual(fallback["source"], "Save")
        app.review([decision(phone)])
        self.assertEqual(app.call("report", status=1)["gate"], "blocked")
        app.review([decision(fallback, "Sichern")])
        app.call("report", status=1)
        result = app.call("apply", app.approve(), "--confirm")
        self.assertEqual(result["gate"], "technical-and-linguistic-checks-passed")
        loc = json.loads(path.read_text())["strings"]["save"]["localizations"]["de"]
        self.assertEqual(loc["variations"]["device"]["other"]["stringUnit"]["value"], "Sichern")
        app.write("App.xcstrings", catalog({"save": {"localizations": {"en": tree, "de": tree}}}))
        app.call("scan", "--mode", "validate", status=1)
        self.assertIn("source-device", {e["category"] for e in self.summary()["errors"]})

    def test_locked_brand_preserves_case_and_multiplicity_around_prepositions(self):
        app = self.app
        app.write("mobile-localization.json", {"glossary": [dict(
            id="plan", source="Pro", meaning="Product tier", context="Subscription", locked=True, brand=True)]})
        good = "Pro kostet 39,99 € pro Jahr"
        app.write("App.xcstrings", catalog({"plan": key("Pro costs €39.99 a year", good)}))
        app.call("scan")
        row, = app.items()
        app.review([decision(row)])
        for wrong in ("pro kostet 39,99 € pro Jahr", "Pro Pro kostet 39,99 € pro Jahr"):
            app.write("App.xcstrings", catalog({"plan": key("Pro costs €39.99 a year", wrong)}))
            app.call("scan", status=1)
            row, = app.items()
            self.assertIn("locked-term", {f["category"] for f in row["checks"]})
            app.review([dict(decision(row, good), category="terminology")])
            self.assertEqual(app.call("report", status=1)["blockers"], 1)

    def test_plain_source_maps_to_existing_plural_table_and_repairs_only_its_form(self):
        app = self.app
        src = app.write("en.lproj/Kit.strings", '"close" = "Close"; "days" = "Days: %d";')
        sibling = app.write("ru.lproj/Kit.strings", '"close" = "Закрыть";')
        dst = app.write("ru.lproj/Kit.stringsdict", table(dict(RUSSIAN, few="%@ дня")))
        originals = src.read_bytes(), sibling.read_bytes()
        result = app.call("scan", "--source", "en", status=1)
        self.assertEqual(result["counts"]["ru"]["units"], 5)
        self.assertFalse(self.summary()["errors"])
        days = [r for r in app.results() if r["key"] == "days"]
        self.assertEqual({r["variant"][-1] for r in days}, set(RUSSIAN))
        self.assertEqual({r["file"] for r in days}, {"ru.lproj/Kit.stringsdict"})
        wrong, = [r for r in days if r["findings"]]
        self.assertEqual(wrong["variant"][-1], "few")
        app.call("scan", "--source", "en", "--key", "days", status=1)
        row = next(r for r in app.items() if r["variant"][-1] == "few")
        app.review([decision(row, "%d дня")])
        app.call("report", status=1)
        self.assertEqual(app.call("apply", app.approve(), "--confirm")["applied"], 1)
        self.assertEqual(dst.read_text(), table(RUSSIAN))
        self.assertEqual((src.read_bytes(), sibling.read_bytes()), originals)
        app.call("scan", "--mode", "validate", "--source", "en")
        app.call("scan", "--mode", "validate", "--source", "ru")
        reverse, = [r for r in app.results() if r["key"] == "days"]
        self.assertEqual(reverse["plural_siblings"], RUSSIAN)
        self.assertEqual(reverse["source"], RUSSIAN["other"])

    def test_cross_table_matching_does_not_invent_mappings(self):
        app = self.app
        app.write("en.lproj/Kit.strings", '"days" = "Days: %d";')
        app.write("ru.lproj/Kit.stringsdict", table(RUSSIAN, wrapper="Всего: %#@count@"))
        app.call("scan", "--source", "en", status=1)
        self.assertEqual(self.summary()["errors"][0]["category"], "mixed-table")
        app.write("ru.lproj/Kit.stringsdict", table(RUSSIAN, spec="lld"))
        app.call("scan", "--source", "en", status=1)
        self.assertTrue(all(any(f["category"] == "metadata" for f in r["findings"]) for r in app.results()))
        app.write("en.lproj/Kit.strings", '"days" = "Days: %d for %@";')
        app.call("scan", "--source", "en", status=1)
        self.assertEqual(self.summary()["errors"][0]["category"], "mixed-table")
        app.write("ru.lproj/Other.stringsdict", table(RUSSIAN))
        app.call("scan", "--source", "en", status=1)
        self.assertIn("missing-source", {e["category"] for e in self.summary()["errors"]})

    def test_scoped_run_ignores_unrelated_missing_source_and_counts_actual_writes(self):
        app = self.app
        app.write("en.lproj/Kit.strings", '"done" = "Done";')
        app.write("de.lproj/Kit.strings", '"done" = "Fehler";')
        app.write("fr.lproj/InfoPlist.strings", '"CFBundleDisplayName" = "Notes";')
        app.write("de.lproj/Other.strings", '"title" = "Titel";')
        scope = ("--source", "en", "--target", "de", "--key", "done", "--depth", "full")
        app.call("scan", *scope)
        app.review([decision(app.items()[0], "Fertig")])
        app.call("report", status=1)
        result = app.call("apply", app.approve(), "--confirm")
        self.assertEqual(result["counts"]["de"]["applied"], 1)
        self.assertEqual(app.call("report")["counts"]["de"]["applied"], 1)
        self.assertEqual(app.results()[0]["decision"]["severity"], "none")
        self.assertEqual(app.call("scan", *scope)["counts"]["de"]["applied"], 0)
        self.assertIn("key filter active", (app.work / "report.md").read_text())
        stats = app.call("scan", *scope, "--recheck")["counts"]["de"]
        self.assertEqual((stats["pending"], stats["applied"]), (1, 0))
        app.call("scan", "--source", "en", "--target", "de", status=1)
        self.assertEqual([e["file"] for e in self.summary()["errors"]], ["en.lproj/Other.strings"])

    def test_same_locale_dictionary_overrides_plain_fallback(self):
        app = self.app
        for language in ("en", "de"):
            app.write(f"{language}.lproj/App.strings", '"days" = "%@";')
            app.write(f"{language}.lproj/App.stringsdict", table({"one": "One day", "other": "%d days"}))
        app.call("scan", "--source", "en", status=1)
        plain, = [r for r in app.results() if r["file"].endswith(".strings")]
        self.assertTrue(any(f["category"] == "metadata" and "takes precedence" in f["reason"]
                            for f in plain["findings"]))
        for language in ("en", "de"):
            app.write(f"{language}.lproj/App.strings", '"days" = "%d";')
        app.call("scan", "--source", "en")
        plain, = [r for r in app.results() if r["file"].endswith(".strings")]
        self.assertIn("fallback", {f["category"] for f in plain["findings"]})

    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("xcrun"), "Needs Xcode")
    def test_xcode_generated_legacy_layout_matches_catalog(self):
        if subprocess.run(["xcrun", "--find", "xcstringstool"], capture_output=True).returncode:
            self.skipTest("Requires xcstringstool")
        app = self.app
        ru = {"variations": {"plural": {k: unit(v) for k, v in RUSSIAN.items()}}}
        path = app.write("Kit.xcstrings", catalog({"days": key("Days: %d", ru, "ru"),
                                                  "close": key("Close", "Закрыть", "ru")}))
        app.call("scan", "--mode", "validate")
        expected = {(r["key"], r["current"]) for r in app.results()}
        app.root = app.root.parent / "Compiled"
        app.root.mkdir()
        app.work = app.root / ".mobile-localization"
        subprocess.run(["xcrun", "xcstringstool", "compile", path, "-o", app.root], check=True)
        for resource in app.root.rglob("*.strings*"):
            resource.write_bytes(plistlib.dumps(plistlib.loads(resource.read_bytes())))
        result = app.call("scan", "--mode", "validate", "--source", "en")
        self.assertEqual(result["counts"]["ru"]["units"], 5)
        self.assertEqual({(r["key"], r["current"]) for r in app.results()}, expected)

    def test_missing_source_forms_reported_once_and_linked_across_targets(self):
        app = self.app
        ru = {"variations": {"plural": {"one": unit("%d письмо"), "other": unit("%d письма")}}}
        en = {"variations": {"plural": {"one": unit("%d letter"), "other": unit("%d letters")}}}
        de = {"variations": {"plural": {"one": unit("%d Brief"), "other": unit("%d Briefe")}}}
        app.write("App.xcstrings", catalog({"mail": {"localizations": {"ru": ru, "en": en, "de": de}}}, "ru"))
        app.write("mobile-localization.json", {"context": {"mail": {"screen": "Inbox"}}})
        report = app.call("scan", "--mode", "validate", status=1)
        self.assertEqual(report["blockers"], 1)
        summary = self.summary()
        error, = summary["errors"]
        self.assertEqual((error["locale"], error["key"], error["missing"]), ("ru", "mail", ["few", "many"]))
        self.assertEqual(error["context"]["screen"], "Inbox")
        self.assertEqual(summary["categories"]["ru"]["source-plural"], 1)
        self.assertEqual(len(app.results()), 4)
        for row in app.results():
            self.assertEqual(row["findings"], [error])
            self.assertEqual(row["status"], "blocked")
        self.assertIn("source-plural (1)", (app.work / "report.md").read_text())

    def test_shared_source_question_suspends_all_languages_during_localize_all(self):
        app = self.app
        app.write("en.lproj/App.strings", '"remove" = "Remove";')
        french = app.write("fr.lproj/App.strings", '"remove" = "Supprimer";')
        app.write("de.lproj/App.strings", '"remove" = "Entfernen";')
        scope = ("--source", "en", "--depth", "full", "--key", "remove")
        targets = (*scope, "--mode", "localize-all", "--target", "fr")
        app.call("scan", *targets)
        app.review([dict(decision(app.items()[0], "Retirer"), risk="high")])
        app.call("report", status=1)
        self.assertIn("approval", app.results()[0])
        old = app.approve()
        app.call("scan", *targets, "--target", "de", status=1)
        german, = app.items()
        self.assertEqual(german["locale"], "de")
        app.call("scan", *scope, "--mode", "ux-review", "--recheck")
        question = dict(decision(app.items()[0], review="pending"), verdict="hold", category="context",
                        severity="major", risk="high", reason="Does Remove delete a shared file for everyone?")
        app.record([question])
        report = app.call("scan", *targets, "--target", "de", status=1)
        self.assertFalse(app.items())
        self.assertEqual(report["blockers"], 1)
        self.assertEqual(self.summary()["categories"]["en"]["source-review"], 1)
        self.assertCountEqual([row["locale"] for row in app.results()], ["fr", "de"])
        shared = set()
        for row in app.results():
            flag, = [f for f in row["findings"] if f["category"] == "source-review"]
            self.assertEqual((flag["key"], flag["locale"], flag["source"]), ("remove", "en", "Remove"))
            self.assertEqual(flag["file"], "en.lproj/App.strings")
            shared.add(flag["finding_id"])
            self.assertNotIn("approval", row)
        self.assertEqual(len(shared), 1)
        app.call("apply", old, "--confirm", status=2)
        self.assertEqual(french.read_text(), '"remove" = "Supprimer";')

    def test_missing_and_proposed_translation_count_as_one_outstanding_defect(self):
        app = self.app
        app.write("App.xcstrings", catalog({"Download file": {}}))
        app.call("scan", "--target", "ru", status=1)
        app.review([decision(app.items()[0], "Скачать файл")])
        self.assertEqual(app.call("report", status=1)["blockers"], 1)
        row, = app.results()
        self.assertEqual([f["category"] for f in row["findings"]], ["missing"])
        self.assertEqual(row["proposed"], "Скачать файл")
        self.assertIn("approval", row)
