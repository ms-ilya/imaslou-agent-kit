"""Value, role and control diagnostics on decoded source/candidate pairs."""

import unittest

from test_workflow import catalog, decision, unit
import checks


SOURCE = "Цена 9. Приз 10."
SWAPPED = "Price 10. Prize 9."
ROLES = {"number_roles": {"price": {"ru-RU": "Цена", "en-US": "Price"},
                          "prize": {"ru-RU": "Приз", "en-US": "Prize"}}}
LAYOUT = {"line_breaks": {"kind": "layout", "purpose": "Wrap the title on a small display"}}


class Diagnostics(unittest.TestCase):
    def test_equivalence_requires_review_and_shows_offsets(self):
        issues = checks.check("Первая ступень", "Level 1", "en-US", source_locale="ru-RU")
        code, severity, reason = issues[0]
        self.assertEqual((code, severity), ("number", "blocker"))
        for detail in ("Level 1", "6", "Первая", "equivalence"):
            self.assertIn(detail, reason)

    def test_sign_loss_is_distinct_from_a_new_value(self):
        for src, dst in (("Приз +9", "Reward 9"), ("Приз +%lld", "Reward %lld"),
                         ("Приз + 9", "Reward 9"), ("Приз +$%lld", "Reward $%lld")):
            with self.subTest(src=src):
                code, severity, reason = checks.check(src, dst, "en-US", source_locale="ru-RU")[0]
                self.assertIn(code, ("number", "amount"))
                self.assertEqual(severity, "blocker")
                for detail in ("sign", "+", src, dst):
                    self.assertIn(detail, reason)

    def test_reordering_unknown_roles_reports_risk(self):
        issues = checks.check(SOURCE, SWAPPED, "en-US", source_locale="ru-RU")
        self.assertEqual([f[:2] for f in issues], [("number-role", "warning")])
        for detail in ("Цена 9", "Price 10", "role"):
            self.assertIn(detail, issues[0][2])

    def test_percent_and_currency_diagnostics_locate_rebinding_and_loss(self):
        for src, dst, kind in (("Get 20% for 5 days", "Get 20 for 5% days", "amount"),
                               ("Get 20% for 5 days", "Get 20 for 5 days", "placeholder"),
                               ("Get $20 for 5 days", "Get 20 for 5 days", "currency")):
            with self.subTest(src=src, dst=dst):
                reasons = [reason for code, level, reason in checks.check(src, dst, "en-US")
                           if code == kind and level == "blocker"]
                self.assertIn(src, reasons[0])
                self.assertIn("at ", reasons[0])

    def test_confirmed_labels_bind_roles_independent_of_order(self):
        for source, swapped, right in (
                (SOURCE, SWAPPED, "Prize 10. Price 9."),
                ("Цена $9. Приз $10.", "Price: $10. Prize: $9.", "Prize: $10. Price: $9."),
                ("Цена %(a)lld. Приз %(b)lld.", "Price %2$(b)lld. Prize %1$(a)lld.",
                 "Prize %2$(b)lld. Price %1$(a)lld.")):
            with self.subTest(source=source):
                options = dict(source_locale="ru-RU", context=ROLES, catalog=True)
                self.assertFalse(checks.check(source, right, "en-US", **options))
                for bad in (swapped, right.replace("Price", "FullPrice")):
                    issues = checks.check(source, bad, "en-US", **options)
                    self.assertIn(("number-role", "blocker"), [f[:2] for f in issues])
                    self.assertIn("price", issues[0][2])

    def test_line_break_purpose_and_other_control_characters(self):
        hard = {"line_breaks": {"kind": "required", "purpose": "Separate title from body"}}
        for context, level in (({}, "blocker"), (hard, "blocker"), (LAYOUT, "warning")):
            with self.subTest(level=level):
                message = checks.check("Заголовок\nТекст", "Title and body", "en-US", context=context)
                self.assertEqual(message[0][:2], ("escape", level))
                self.assertIn("Заголовок", message[0][2])
                self.assertIn("9", message[0][2])
                if context:
                    self.assertIn(context["line_breaks"]["purpose"], message[0][2])
        for control in ("\r", "\t", "\u2028", "\u2067", "\\n"):
            with self.subTest(control=control):
                issues = checks.check("Title\nBody", "Title" + control + "Body", "en-US", context=LAYOUT)
                self.assertIn(("escape", "blocker"), [f[:2] for f in issues])
        issues = checks.check("Total\n%lld", "Total %lld\n", "en-US", context=hard)
        self.assertIn(("escape", "blocker"), [f[:2] for f in issues])
        issues = checks.check("Total\n9", "Total\n10", "en-US", context=hard)
        self.assertNotIn("escape", [f[0] for f in issues])

    def test_invalid_facts_cannot_disable_checks(self):
        for facts in ({"line_breaks": False}, {"line_breaks": {"kind": "layout", "purpose": ""}},
                      {"line_breaks": {"kind": "off", "purpose": "skip"}},
                      {"number_roles": []}, {"number_roles": {"price": {"en-US": 9}}},
                      {"number_roles": {"price": {"en-US": " "}}}):
            with self.subTest(facts=facts), self.assertRaises(ValueError):
                checks.validate_context(facts)

    def test_format_lexemes_are_excluded(self):
        self.assertFalse(checks.has_words("%lld / %lld"))
        self.assertFalse(checks.has_words("%(bank)lld / %(prize)lld", catalog=True))
        self.assertTrue(checks.has_words("Bank %(bank)lld", catalog=True))
        visible = checks.visible_text("Bank %(amount)lld ERR_404", catalog=True)
        self.assertNotIn("amount", visible)
        self.assertIn("ERR_404", visible)

    def test_current_and_candidate_share_role_constraints(self):
        from test_workflow import Workflow
        app = Workflow()
        self.addCleanup(app.doCleanups)
        app.setUp()
        app.write("mobile-localization.json", {"context": {"purchase": ROLES}})
        app.write("App.xcstrings", catalog({"purchase": {"localizations": {
            "ru": unit(SOURCE), "en": unit(SWAPPED)}}}, "ru"))
        app.call("scan", "--mode", "translate", status=1)
        row, = app.items()
        self.assertIn("number-role", [f["category"] for f in row["checks"]])
        self.assertIn("number-role", app.record([decision(row, "Prize 9. Price 10.")], status=2))
        app.review([decision(row, "Prize 10. Price 9.")])

    def test_role_profiles_are_known_and_cover_each_selected_pair(self):
        from test_workflow import Workflow
        app = Workflow()
        self.addCleanup(app.doCleanups)
        app.setUp()
        app.write("App.xcstrings", catalog({
            "purchase": {"localizations": {"ru": unit(SOURCE), "en": unit("Prize 9. Price 10."),
                                            "fr": unit("Prix 9. Gain 10.")}},
            "title": {"localizations": {"ru": unit("Покупка"), "en": unit("Purchase")}},
        }, "ru"))

        def configure(price, prize):
            app.write("mobile-localization.json", {"context": {"purchase": {
                "number_roles": {"price": price, "prize": prize}}}})

        for price, prize, missing in (
            ({"ru-RU": "Цена", "en-UK": "Price"}, {"ru-RU": "Приз", "en-UK": "Prize"}, "en-UK"),
            ({"en-US": "Price"}, {"en-US": "Prize"}, "ru-RU"),
            ({"ru-RU": "Цена"}, {"ru-RU": "Приз"}, "en-US"),
        ):
            with self.subTest(profile=missing):
                configure(price, prize)
                error = app.call("scan", "--mode", "validate", "--target", "en", status=2)
                self.assertIn("number_roles", error)
                self.assertIn("purchase", error)
                self.assertIn(missing, error)
        app.call("scan", "--mode", "ux-review")
        app.call("scan", "--target", "en", "--key", "title")

        configure({"ru-RU": "Цена", "en-US": "Price", "fr-FR": "Prix"}, {"ru-RU": "Приз", "en-US": "Prize"})
        app.call("scan", "--target", "en", "--key", "purchase", status=1)
        self.assertIn("number-role", {f["category"] for f in app.results()[0]["findings"]})
        error = app.call("scan", "--target", "en", "--target", "fr", "--key", "purchase", status=2)
        self.assertIn("prize", error)
        self.assertIn("fr-FR", error)
