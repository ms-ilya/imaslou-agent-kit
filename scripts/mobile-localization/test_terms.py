"""Glossary senses, surface forms and the caller's plural count domain."""

import unittest

from test_inventory import table
from test_workflow import catalog, decision, unit


class Terminology(unittest.TestCase):
    def setUp(self):
        from test_workflow import Workflow
        self.app = Workflow()
        self.addCleanup(self.app.doCleanups)
        self.app.setUp()
        self.bank = dict(id="bank", source="Банк", meaning="Account provider", context="Payments",
                         approved={"en-US": "Bank"}, forbidden={"en-US": ["pot"]},
                         inflection={"en-US": "Use the appropriate number."})

    def inspect(self, pairs, *terms, context=None, status=0):
        data = {key: {"localizations": {"ru": unit(src), "en": unit(dst)}}
                for key, (src, dst) in pairs.items()}
        self.app.write("App.xcstrings", catalog(data, "ru"))
        self.app.write("mobile-localization.json", {"glossary": terms, "context": context or {}})
        self.app.call("scan", status=status)
        return {r["key"]: {f["category"] for f in r["findings"]} for r in self.app.results()}

    def test_approval_is_a_word_not_a_substring_or_an_argument(self):
        results = self.inspect({
            "inside": ("Банк", "Bankrupt"), "suffix": ("Банк", "Riverbank"),
            "normal": ("Банк", "Bank"), "punctuation": ("Банк", "A bank!"),
            "argument": ("Банк %(bank)lld", "Amount %(bank)lld"),
            "other": ("Банкет", "A pot"), "short": ("Я", "Map"),
        }, self.bank, dict(id="i", source="Я", meaning="Speaker", context="Profile", approved={"en-US": "A"}))
        for key in ("inside", "suffix", "argument", "short"):
            self.assertIn("terminology", results[key], key)
        for key in ("normal", "punctuation", "other"):
            self.assertFalse(results[key], key)

    def test_inflected_source_activates_forbidden_and_approved_forms(self):
        term = dict(self.bank, source_forms=["банка", "банки"], approved={"en-US": ["Bank", "Banks", "Bankcard"]})
        rows = self.inspect({
            "from": ("Из банка", "From pot"), "plural": ("Банки", "Banks"),
            "compound": ("Банк", "Bankcard"), "other": ("Банк", "Bank pottery"),
        }, term, status=1)
        self.assertIn("forbidden-term", rows["from"])
        for key in ("plural", "compound", "other"):
            self.assertFalse(rows[key], key)
        row = next(r for r in self.app.items() if r["key"] == "plural")
        error = self.app.review([decision(row, "New pot")], status=2)
        self.assertIn("forbidden-term", error)
        self.app.review([decision(row, "New banks")])

    def test_uppercase_german_keeps_casefolding_and_checks_the_whole_word(self):
        term = dict(id="road", source="Street", meaning="Street address", context="Address",
                    approved={"de-DE": "Straße"})
        self.app.write("mobile-localization.json", {"glossary": [term]})
        self.app.write("App.xcstrings", catalog({
            k: {"localizations": {"en": unit("Street"), "de": unit(text)}}
            for k, text in (("normal", "STRASSE"), ("compound", "HAUPTSTRASSE"))
        }))
        self.app.call("scan")
        flagged = {r["key"] for r in self.app.results() for f in r["findings"] if f["category"] == "terminology"}
        self.assertEqual(flagged, {"compound"})

    def test_source_and_forbidden_terms_use_the_same_casefolding_as_approved_forms(self):
        app = self.app
        term = dict(id="road", source="Straße", meaning="Street address", context="Address",
                    approved={"en-US": "Road"}, forbidden={"en-US": ["Street"]})
        app.write("mobile-localization.json", {"glossary": [term]})
        app.write("App.xcstrings", catalog({"road": {"localizations": {
            "de": unit("STRASSE"), "en": unit("Street")}}}, "de"))
        with self.subTest(side="source"):
            app.call("scan", status=1)
            self.assertIn("forbidden-term", {f["category"] for f in app.results()[0]["findings"]})
        term.update(source="Road", approved={"de-DE": "Weg"}, forbidden={"de-DE": ["Straße"]})
        app.write("mobile-localization.json", {"glossary": [term]})
        app.write("App.xcstrings", catalog({"road": {"localizations": {
            "en": unit("Large road"), "de": unit("Große STRASSE")}}}))
        with self.subTest(side="translation"):
            app.call("scan", status=1)
            issue, = [f for f in app.results()[0]["findings"] if f["category"] == "forbidden-term"]
            self.assertIn("'STRASSE' at 6", issue["reason"])

    def test_locked_term_keeps_actual_source_spelling_after_casefold(self):
        term = dict(id="brand", source="Straße", meaning="Product name", context="Store", locked=True)
        rows = self.inspect({"same": ("Купить STRASSE", "Buy STRASSE"),
                             "changed": ("Купить STRASSE", "Buy Straße")}, term, status=1)
        self.assertNotIn("locked-term", rows["same"])
        self.assertIn("locked-term", rows["changed"])

    def test_bound_sense_disambiguates_homonyms_and_respects_key_exceptions(self):
        financial = dict(self.bank, exceptions=["exception"])
        collection = dict(id="collection", source="Банк", meaning="Collection", context="Gallery",
                          approved={"en-US": "Library"})
        context = {"implicit": {"concepts": ["bank"]}, "App.xcstrings#gallery": {"concepts": ["collection"]},
                   "exception": {"concepts": ["bank"]}}
        rows = self.inspect({"implicit": ("Из банка", "From pot"), "gallery": ("Банк", "Library"),
                             "exception": ("Банк", "Pot")}, financial, collection, context=context, status=1)
        self.assertIn("forbidden-term", rows["implicit"])
        self.assertNotIn("forbidden-term", rows["exception"])
        self.assertFalse(rows["gallery"])
        issued = {r["key"]: [t["id"] for t in r["terms"]] for r in self.app.call("packet", "--blind")["items"]}
        self.assertEqual(issued["gallery"], ["collection"])
        self.assertEqual(issued["implicit"], ["bank"])
        self.assertNotIn("bank", issued["exception"])

    def test_invalid_forms_references_and_domains_are_rejected(self):
        self.app.write("App.xcstrings", catalog({"x": {"localizations": {"ru": unit("Банк"), "en": unit("Bank")}}}, "ru"))
        for term, facts in (
            (dict(self.bank, source_forms="банка"), {}), (dict(self.bank, source_forms=[""]), {}),
            (dict(self.bank, approved={"en-US": []}), {}), (dict(self.bank, approved={"en-US": ["Bank", "Pot"]}), {}),
            (self.bank, {"concepts": ["missing"]}), (self.bank, {"concepts": "bank"}),
            (self.bank, {"count_domain": {"min": False, "max": 10}}),
            (self.bank, {"count_domain": {"min": 100, "max": 1, "format": "integer"}}),
            (self.bank, {"count_domain": {"min": 1, "max": 100, "format": "ignored"}}),
        ):
            with self.subTest(term=term, facts=facts):
                self.app.write("mobile-localization.json", {"glossary": [term], "context": {"x": facts}})
                self.app.call("scan", status=2)

    def test_million_warning_uses_the_integer_domain_and_format_without_adding_forms(self):
        plural = {"variations": {"plural": {"one": unit("%d file"), "other": unit("%d files")}}}
        cases = {
            "low": {"min": 0, "max": 999999, "format": "integer"},
            "gap": {"min": 1000001, "max": 1999999, "format": "integer"},
            "million": {"min": 0, "max": 1000000, "format": "integer"},
            "negative": {"min": -1000000, "max": 0, "format": "integer"},
            "compact": {"min": 0, "max": 999999, "format": "compact"},
            "unspecified": {"min": 0, "max": 90},
        }
        data = {key: {"localizations": {"en": plural}} for key in [*cases, "unknown"]}
        self.app.write("App.xcstrings", catalog(data))
        self.app.write("mobile-localization.json", {"context": {k: {"count_domain": v} for k, v in cases.items()}})
        self.app.call("scan", "--target", "fr", "--target", "es", "--target", "pt-BR", status=1)
        for locale in ("fr", "es", "pt-BR"):
            rows = [r for r in self.app.results() if r["locale"] == locale]
            self.assertEqual({r["variant"][-1] for r in rows}, {"one", "other"})
            warnings = {r["key"] for r in rows for f in r["findings"] if f["category"] == "million"}
            self.assertEqual(warnings, {"unknown", "negative", "million", "compact", "unspecified"})

    def test_mixed_legacy_table_uses_the_same_domain(self):
        self.app.write("en.lproj/App.strings", '"days" = "%d days";')
        self.app.write("fr.lproj/App.stringsdict", table({"one": "%d jour", "other": "%d jours"}))
        facts = {"count_domain": {"min": 0, "max": 366, "format": "integer"}}
        self.app.write("mobile-localization.json", {"context": {"days": facts}})
        self.app.call("scan", "--source", "en")
        self.assertNotIn("million", {f["category"] for r in self.app.results() for f in r["findings"]})


if __name__ == "__main__":
    unittest.main()
