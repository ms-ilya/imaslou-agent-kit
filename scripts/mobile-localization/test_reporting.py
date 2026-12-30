"""Report current coverage, technical findings and write history independently."""

import json
import unittest

from test_workflow import catalog, decision, unit


def pair(source, current):
    return {"localizations": {"ru": unit(source), "en": unit(current)}}


class Reporting(unittest.TestCase):
    def setUp(self):
        from test_workflow import Workflow
        self.app = Workflow()
        self.addCleanup(self.app.doCleanups)
        self.app.setUp()

    def read(self, result, prefix=""):
        work = self.app.work
        md = work / (prefix + "report.md")
        self.assertEqual(str(md.resolve()), result["report"])
        summary = json.loads((work / (prefix + "report.json")).read_bytes())
        for key in ("gate", "axes", "counts", "queues", "xcode_states", "examples"):
            self.assertEqual(result[key], summary[key], key)
        text = md.read_text()
        for axis in ("technical", "linguistic"):
            self.assertIn(f"{axis.capitalize()} · {result['axes'][axis]}", text)
        self.assertIn(prefix + "results.jsonl", text)
        self.assertIn(prefix + "report.json", text)
        return summary

    def test_validate_between_full_audits_does_not_claim_a_language_result(self):
        app = self.app
        app.write("App.xcstrings", catalog({"title": pair("Главная", "Home")}, "ru"))
        app.call("scan", "--depth", "full")
        app.review([decision(app.items()[0])])
        first = self.read(app.call("report"))
        self.assertEqual(first["gate"], "technical-and-linguistic-checks-passed")
        self.assertEqual(first["axes"]["linguistic"], "complete")
        check = self.read(app.call("scan", "--mode", "validate"))
        self.assertEqual(check["gate"], "incomplete")
        self.assertEqual(check["axes"]["technical"], "passed")
        self.assertEqual(check["axes"]["linguistic"], "not-checked")
        self.assertIsNone(check["axes"]["reviewed_proposals"])
        self.assertEqual(check["queues"]["unconfirmed"], {})
        self.assertEqual(app.results()[0]["axes"]["linguistic"], "not-checked")
        last = self.read(app.call("scan", "--depth", "full"))
        self.assertEqual((last["gate"], last["axes"]), (first["gate"], first["axes"]))

    def test_technical_preview_preserves_the_active_report_and_open_packet(self):
        app = self.app
        app.write("App.xcstrings", catalog({"title": pair("Главная", "Home")}, "ru"))
        app.call("scan", "--depth", "full")
        files = {app.work / name for name in ("report.json", "report.md", "results.jsonl")}
        original = {p: p.read_bytes() for p in files}
        pending = app.items()
        check = self.read(app.call("scan", "--mode", "validate", "--preview"), "validate-")
        self.assertEqual(check["axes"]["linguistic"], "not-checked")
        self.assertTrue((app.work / "validate-results.jsonl").is_file())
        self.assertEqual(original, {p: p.read_bytes() for p in files})
        self.assertEqual(app.items(), pending)

    def test_missing_work_does_not_hide_existing_defects_or_unchecked_files(self):
        app = self.app
        items = {f"title{i}": pair("Главная", "Home") for i in range(12)}
        items.update(price=pair("Цена 10", "Price 9"), source=pair("", "Something"),
                     absent={"localizations": {"ru": unit("Нет")}})
        app.write("App.xcstrings", catalog(items, "ru"))
        app.write("Broken.xcstrings", "{")
        summary = self.read(app.call("scan", "--target", "de", "--target", "en", "--target", "fr", status=1))
        self.assertEqual(summary["axes"]["technical"], "blocked")
        self.assertEqual(summary["unchecked_files"], ["Broken.xcstrings"])
        queues = summary["queues"]
        self.assertEqual(queues["new_locale"], {"de": 14, "fr": 14})
        self.assertEqual(queues["missing"], {"en": 1})
        self.assertEqual(queues["existing"], {"en": 1})
        self.assertEqual(queues["source"], {"ru": 1})
        self.assertIn("en", queues["unconfirmed"])
        self.assertEqual(summary["batches_by_locale"], {"de": [1], "en": [2], "fr": [3]})
        ids = {f["finding_id"] for r in app.results() for f in r["findings"] if f["category"] == "source-empty"}
        self.assertEqual(len(ids), 1)
        self.assertLessEqual(len(summary["examples"]), 10)
        examples = {(item["locale"], item["category"]) for item in summary["examples"]}
        self.assertTrue({("project", "parse"), ("ru", "source-empty"), ("en", "number"),
                         ("de", "missing"), ("fr", "missing"), ("en", "missing")} <= examples)
        text = (app.work / "report.md").read_text()
        for name in ("Broken.xcstrings", "price", "source-empty"):
            self.assertIn(name, text)
        limited = self.read(app.call("scan", "--target", "en", "--key", "absent", status=1))
        self.assertEqual(limited["queues"]["missing"], {"en": 1})
        self.assertFalse(limited["queues"]["new_locale"])

    def test_native_authoring_for_a_new_locale_is_not_an_existing_translation_defect(self):
        from test_inventory import table
        app = self.app
        app.write("en.lproj/App.stringsdict", table({"one": "One day", "other": "%d days"}))
        check = self.read(app.call("scan", "--source", "en", "--target", "de", status=1))
        self.assertEqual(check["queues"]["new_locale"], {"de": 3})
        self.assertEqual(check["queues"]["existing"], {})
        self.assertEqual(check["queues"]["project"], {"de": 3})
        self.assertEqual(check["categories"]["de"], {"missing": 3, "native-authoring": 3})
        self.assertEqual(check["blockers"], 6)

    def test_proposal_and_history_are_separate_from_writes_and_current_text(self):
        app = self.app
        path = app.write("App.xcstrings", catalog({"open": pair("Открыть файл", "Open")}, "ru"))
        app.call("scan", "--depth", "full")
        app.review([decision(app.items()[0], "Open file")])
        proposal = self.read(app.call("report", status=1))
        self.assertEqual(proposal["axes"]["technical"], "passed")
        self.assertEqual(proposal["axes"]["linguistic"], "incomplete")
        self.assertEqual(proposal["axes"]["reviewed_proposals"], 1)
        self.assertEqual(proposal["axes"]["written_this_run"], 0)
        applied = self.read(app.call("apply", app.approve(), "--confirm"))
        self.assertEqual(applied["axes"]["written_this_run"], 1)
        self.assertEqual(applied["axes"]["linguistic"], "complete")
        self.assertEqual(applied["axes"]["reviewed_proposals"], 0)
        self.assertEqual(app.results()[0]["axes"]["written_this_run"], 1)
        again = self.read(app.call("scan", "--depth", "full"))
        self.assertEqual(again["axes"]["written_this_run"], 0)
        self.assertEqual(again["axes"]["linguistic"], "complete")
        self.assertEqual(again["axes"]["matched_external"], 0)
        path.write_text(path.read_text().replace("Open file", "Open document"))
        changed = self.read(app.call("scan", "--depth", "full"))
        self.assertEqual(changed["axes"]["linguistic"], "incomplete")
        self.assertEqual(changed["axes"]["reviewed_proposals"], 0)
        row, = app.results()
        self.assertNotIn("approval", row)
        self.assertEqual(row["previous_proposal"], "Open file")
        self.assertIsNone(row["proposed"])
        self.assertIn("current", changed["rechecks"]["en"])

    def test_plural_source_errors_use_the_same_finding_in_every_target(self):
        from test_review_integrity import forms
        app = self.app
        locales = {tag: forms(tag, True) for tag in ("ru", "en", "de")}
        branches = locales["ru"]["substitutions"]["count"]["variations"]["plural"]
        branches["one"] = unit("")
        branches["other"] = unit("%lld %(broken")
        app.write("App.xcstrings", catalog({"count": {"localizations": locales}}, "ru"))
        check = self.read(app.call("scan", "--mode", "validate", status=1))
        ids = {e["finding_id"] for e in check["errors"]}
        self.assertEqual(len(ids), 2)
        self.assertEqual(check["queues"]["source"], {"ru": 2})
        self.assertEqual(check["categories"]["ru"], {"source-empty": 1, "source-placeholder": 1})
        for row in app.results():
            actual = [f["finding_id"] for f in row["findings"] if f["category"].startswith("source-")]
            self.assertCountEqual(actual, ids)
            self.assertEqual(row["axes"]["technical"], "blocked")

    def test_source_findings_follow_the_original_branch_when_targets_add_device_variants(self):
        def devices(value):
            return {"variations": {"device": {"iphone": unit(value), "other": unit(value)}}}

        app = self.app
        app.write("App.xcstrings", catalog({
            "shared": {"localizations": {"ru": unit(""), "en": devices("Open"), "de": unit("Öffnen")}},
            "separate": {"localizations": {"ru": devices(""), "en": devices("Save"), "de": devices("Speichern")}},
        }, "ru"))
        check = self.read(app.call("scan", "--mode", "validate", status=1))
        self.assertEqual(check["queues"]["source"], {"ru": 3})
        for key, count in (("shared", 1), ("separate", 2)):
            ids = {f["finding_id"] for row in app.results() if row["key"] == key
                   for f in row["findings"] if f["category"] == "source-empty"}
            self.assertEqual(len(ids), count)

    def test_external_match_survives_state_only_change_without_claiming_a_plugin_write(self):
        app = self.app
        item = pair("Открыть файл", "Open")
        catalog_data = catalog({"open": item}, "ru")
        app.write("App.xcstrings", catalog_data)
        app.call("scan", "--depth", "full")
        app.review([decision(app.items()[0], "Open file")])
        item["localizations"]["en"] = unit("Open file")
        for state in ("translated", "needs_review"):
            item["localizations"]["en"]["stringUnit"]["state"] = state
            app.write("App.xcstrings", catalog_data)
            check = self.read(app.call("scan", "--depth", "full"))
            self.assertEqual(check["axes"]["written_this_run"], 0)
            self.assertEqual(check["axes"]["matched_external"], 1)
            self.assertEqual(check["axes"]["linguistic"], "complete")
            self.assertEqual(check["xcode_states"]["en"], {state: 1})
            row, = app.results()
            self.assertEqual(row["axes"]["matched_external"], 1)
            self.assertNotIn("approval", row)
            self.assertEqual(row["decision"]["origin"], "external")
            self.assertEqual(row["status"], "keep")

    def test_retained_forms_in_a_proposed_sentence_do_not_certify_the_current_one(self):
        from test_review_integrity import forms
        app = self.app
        locales = {tag: forms(tag, True) for tag in ("ru", "en")}
        app.write("App.xcstrings", catalog({"count": {"localizations": locales}}, "ru"))
        app.call("scan", "--depth", "full")
        wrapper, one, other = app.items()
        proposed = "Read %#@count@"
        app.review([decision(wrapper, proposed), decision(one), decision(other)])
        before = self.read(app.call("report", status=1))
        self.assertEqual(before["counts"]["en"]["reviewed"], 0)
        self.assertEqual(before["counts"]["en"]["reviewed_proposals"], 3)
        self.assertEqual(before["counts"]["en"]["reviewed_in_wrapper"], 2)
        for row in app.results()[1:]:
            self.assertEqual(row["axes"]["linguistic"], "incomplete")
            self.assertEqual(row["axes"]["reviewed_proposals"], 1)
            self.assertEqual(row["proposed_wrapper"], proposed)
            self.assertNotIn("approval", row)
        after = self.read(app.call("apply", app.approve(), "--confirm"))
        self.assertEqual(after["counts"]["en"]["reviewed"], 3)
        self.assertEqual(after["axes"]["reviewed_proposals"], 0)
        self.assertEqual(after["axes"]["written_this_run"], 1)

    def test_reopened_forms_explain_the_wrapper_change_until_reviewed(self):
        from test_review_integrity import forms
        app = self.app
        locales = {tag: forms(tag, True) for tag in ("ru", "en")}
        app.write("App.xcstrings", catalog({"count": {"localizations": locales}}, "ru"))
        app.call("scan", "--depth", "full", "--mode", "translate")
        wrapper, one, other = app.items()
        app.review([decision(wrapper, "Read %#@count@"), decision(one), decision(other)])
        audit = self.read(app.call("scan", "--depth", "full", "--mode", "audit", status=1))
        for row in app.results()[1:]:
            self.assertEqual(row["recheck_reasons"], ["wrapper"])
        self.assertEqual(audit["rechecks"]["en"], {"wrapper": 2})
        self.assertIn("wrapper (2)", (app.work / "report.md").read_text())
        app.review([decision(row) for row in app.items()])
        resolved = self.read(app.call("report"))
        self.assertEqual(resolved["rechecks"], {})
        self.assertEqual(resolved["gate"], "technical-and-linguistic-checks-passed")

    def test_xcode_state_and_explicit_layout_risk_do_not_count_as_measurement(self):
        app = self.app
        item = pair("Остаток — %lld", "Left — %lld")
        item["localizations"]["en"]["stringUnit"]["state"] = "needs_review"
        app.write("App.xcstrings", catalog({"balance": item, "total": item}, "ru"))
        context = dict(screen="Checkout", component="badge", layout_risk="An isolated dash on a narrow label",
                       samples={"short": [1], "long": [123456]}, uses=[{"before": "Review", "after": "Done"}])
        app.write("mobile-localization.json", {"context": {"balance": context}})
        check = self.read(app.call("scan", "--mode", "validate"))
        self.assertEqual(check["xcode_states"]["en"], {"needs_review": 2})
        self.assertEqual(check["axes"]["ui"], "unverified")
        self.assertEqual(check["axes"]["build"], "unverified")
        risk = next(r for r in check["layout_risks"] if r["key"] == "balance")
        for field in context:
            self.assertEqual(risk[field], context[field])
        self.assertEqual(risk["locale"], "en")
        self.assertIn("needs_review (2)", (app.work / "report.md").read_text())

    def test_pseudo_respects_catalog_positions_in_the_wrapper_and_plural_forms(self):
        def language(wrapper, one, other):
            plural = {"one": unit(one), "other": unit(other)}
            count = dict(argNum=2, formatSpecifier="lld", variations={"plural": plural})
            return dict(unit(wrapper), substitutions={"count": count})

        app = self.app
        locales = {
            "en": language("Files %#@count@ for %1$(name)@", "%(count)lld file", "%(count)lld files"),
            "de": language("Dateien %#@count@ für %1$(name)@", "%(count)lld Datei", "%(count)lld Dateien"),
        }
        app.write("App.xcstrings", catalog({"files": {"localizations": locales}}))
        self.read(app.call("scan", "--mode", "validate", "--pseudo"))
        wrapper, one, other = app.results()
        self.assertIn("Fïlës %#@count@ för %1$(name)@", wrapper["pseudo"])
        self.assertIn("%(count)lld fïlë ", one["pseudo"])
        self.assertIn("%(count)lld fïlës ", other["pseudo"])


if __name__ == "__main__":
    unittest.main()
