"""Contract tests for the shipped offline value checker."""

from itertools import permutations
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins/mobile-localization/scripts"))
from checks import check, check_plural_source, check_variant, numeric_arguments, pseudo, required


def blockers(source, target, locale="de-DE", **kwargs):
    findings = check(source, target, locale, source_locale="en-US", **kwargs)
    return {code for code, severity, _ in findings if severity == "blocker"}


class FormatTests(unittest.TestCase):
    def test_numeric_display(self):
        for value in ("%lld files", "Total %2$d", "%1$@ / %2$0.2f"):
            self.assertTrue(numeric_arguments(value))
        for value in ("One file", "5 books", "%@", "%%d", "%#@items@"):
            self.assertFalse(numeric_arguments(value))
        self.assertEqual(numeric_arguments("%1$02d %1$03d"), {(1, "02d"), (1, "03d")})
        self.assertEqual(numeric_arguments("%*d %.*f"), set())

    def test_xcode_plural_inference_is_narrower_than_printf(self):
        import apple
        from test_apple import CATALOG, catalog, unit

        for fmt in ("%#d", "% d", "%'d", "%1$#x", "%+ d", "%0+d", "%-.f", "%.d", "%2.d"):
            with self.subTest(fmt=fmt):
                self.assertEqual(numeric_arguments(fmt + " files"), set())
                forms = {"one": unit("One file"), "other": unit(fmt + " files")}
                entry = {"localizations": {"en": {"variations": {"plural": forms}}}}
                with self.assertRaisesRegex(ValueError, "Cannot infer numeric plural argument"):
                    apple.parse(CATALOG, catalog({"files": entry}))
        for fmt in ("%d", "%+d", "%-02d", "%1$+007.2f", "%.2f"):
            with self.subTest(fmt=fmt):
                self.assertEqual(numeric_arguments(fmt), {(1, fmt[1:].removeprefix("1$"))})
        self.assertEqual(numeric_arguments("%#d and %d"), {(2, "d")})

    def test_space_flag_after_digits_does_not_hide_arguments(self):
        for target in ("Sensor 1 % f °C", "Sensor 1 % °C", "Sensor 1 % ld °C"):
            with self.subTest(target=target):
                self.assertIn("placeholder", blockers("Sensor 1 % d °C", target))
        self.assertIn("placeholder", blockers("Probe 1 % .2f", "Sonde 1 % .2d"))
        self.assertFalse(blockers("Sensor 1 % d °C", "Sensor 1 %1$ d °C"))
        for target in ("20 % de remise", "20 % d’économie", "20 % sparen"):
            with self.subTest(target=target):
                self.assertFalse(blockers("Save 20% off", target))
        self.assertFalse(blockers("50% a year", "50 % im Jahr"))
        self.assertFalse(blockers("10% and 20%", "10% e 20%", "pt-BR"))
        self.assertIn("placeholder", blockers("Sensor 1 % e mV", "Sensor 1 % f mV"))

    def test_spaced_percentages_with_one_letter_connectors(self):
        for source, target, locale in (
            ("From 40% to 20%", "De 40 % a 20 %", "es-ES"),
            ("Reduced by 40% and 20%", "Reduzido em 40 % e 20 %", "pt-BR"),
            ("40% or 20%", "40\u00a0% o 20\u202f%", "es-ES"),
        ):
            for catalog in (True, False):
                with self.subTest(target=target, catalog=catalog):
                    self.assertFalse(blockers(source, target, locale, catalog=catalog))
                    changed = target.replace("20", "25")
                    self.assertIn("number", blockers(source, changed, locale, catalog=catalog))
                    self.assertTrue(blockers(source, target[:-1], locale, catalog=catalog))

    def test_one_letter_conversions_before_values_and_format_escapes(self):
        for kind in ("a", "e", "o"):
            self.assertFalse(blockers(f"Sensor 1% {kind} 20%%", f"Sensor 1%1$ {kind} 20%%"))
            for tail in ("20 mV", "20%%", "20%lld", "20%(count)lld", "20% d"):
                with self.subTest(kind=kind, tail=tail):
                    source = f"Sensor 1 % {kind} {tail}"
                    self.assertFalse(blockers(source, source, catalog=True))
                    self.assertIn("placeholder", blockers(source, f"Sensor 1 % f {tail}", catalog=True))

    def test_literal_percent_in_a_formatted_sentence_must_be_escaped(self):
        source = "20% discount on day %d"
        target = "20% Rabatt am Tag %d"
        self.assertIn("source-placeholder", blockers(source, target))
        self.assertIn("placeholder", blockers(source.replace("20%", "20%%"), target))
        self.assertFalse(blockers("20%% discount on day %d", "20%% Rabatt am Tag %1$d"))

    def test_catalog_substitution_binding(self):
        source = "%@ with %#@count@"
        mappings = dict(source_substitutions={"count": 2}, target_substitutions={"count": 2})
        for target in ("%#@count@ für %1$@", "%2$#@count@ für %1$@", "%@ mit %2$#@count@"):
            with self.subTest(target=target):
                self.assertFalse(blockers(source, target, **mappings))
        for target in ("%#@count@ für %2$@", "%1$#@count@ für %2$@", "%#@count@ für %@",
                       "%3$#@count@ für %1$@", "%#@count@ für %1$d"):
            with self.subTest(target=target):
                self.assertIn("placeholder", blockers(source, target, **mappings))
        self.assertIn("source-placeholder", blockers("%@ mit %1$#@count@", source, **mappings))
        self.assertEqual(blockers(source, "%1$#@count@ für %2$@", **mappings), {"placeholder"})
        self.assertIn("placeholder", blockers(source, source, source_substitutions={"count": 2},
                                              target_substitutions={"count": 3}))
        self.assertIn("placeholder", blockers(source, "%#@count@ für %1$@"))
        self.assertIn("placeholder", blockers(source + " %d", "%1$@ mit %#@count@ %d", **mappings))

    def test_positional_rebinding(self):
        for source, target in [
            ("Selected %@ at %ld", "%2$ld, %1$@ ausgewählt"),
            ("%2$lld / %1$d", "%1$d von %2$lld"),
            ("%.*f%% of %zu", "%3$zu – %2$.*1$f%%"),
            ("%*.*f: %@", "%4$@: %3$*1$.*2$f"),
            ("Rate %1$08.2f", "Kurs %08.2f"),
            ("Cost %1$lld / %1$lld", "Kosten %1$lld von %1$lld"),
            ("%#@items@ for %@", "%2$@: %1$#@items@"),
            ("%1$#@files@ and %2$#@users@", "%2$#@users@ und %1$#@files@"),
            ("Save 20% off", "20 % de remise"),
            ("Full 100%.", "Voll 100 %."),
        ]:
            with self.subTest(target=target):
                self.assertEqual(blockers(source, target), set())

    def test_lost_mistyped_or_rebound(self):
        for source, target in [
            ("Plan 1 %.2f USD", "Plan 1 %.2s USD"),
            ("Day 1 %+d", "Tag 1 %+s"),
            ("[Order](app://orders/%02d) for %@", "%@ [Bestellung](app://orders/%02d)"),
            ("Delete %@?", "Löschen?"),
            ("Value %lld", "Wert %ld"),
            ("%ld", "%lu"),
            ("%@", "%s"),
            ("%.2f", "%.0f"),
            ("%d %@", "%@ %d"),
            ("%d %@", "%1$@ %2$d"),
            ("%1$@ and %1$@", "%1$@"),
            ("%1$d", "%1$d %1$d"),
            ("%*.*f", "%3$*2$.*1$f"),
            ("%*d", "%d"),
            ("Rate %d%%", "Wert %d%"),
            ("%% %d", "%d"),
            ("%#@items@", "%#@total@"),
            ("app://orders/%@ at %ld", "%ld, app://orders/%@"),
        ]:
            with self.subTest(target=target):
                self.assertIn("placeholder", blockers(source, target))

    def test_named_arguments(self):
        self.assertFalse(blockers("Move {file} to {folder}", "{folder} ← {file}"))
        self.assertFalse(blockers("{{_user}}: %{name}", "%{name} {{_user}}"))
        for source, target in [
            ("Hello {name}", "Hallo {user}"),
            ("{{file}}", "{file}"),
            ("{name} ({name})", "{name}"),
            ("$" + "{name}", "{name}"),
            ("{0} {1}", "{0} {2}"),
        ]:
            with self.subTest(source=source):
                self.assertIn("placeholder", blockers(source, target))

    def test_malformed_source_is_reported_even_without_translation(self):
        for value in ("%1$@ %d", "%1$d %1$@", "%0$@", "%2$", "%n", "%#@count", "{name", "{{name}"):
            with self.subTest(value=value):
                self.assertIn("source-placeholder", blockers(value, value))

    def test_icu_explicitly_out_of_scope(self):
        for text in ("{count, plural, one {File} other {Files}}",
                     "{amount, number}", "{type, select, other {Unknown}}"):
            with self.subTest(text=text):
                self.assertIn("source-unsupported-icu", blockers(text, text))
                self.assertEqual(pseudo(text), text)


class PluralTests(unittest.TestCase):
    def test_coverage(self):
        self.assertEqual(required("ru-RU"), {"one", "few", "many", "other"})
        for locale in ("en-US", "de-DE", "fr-FR", "es-ES", "pt-BR"):
            self.assertEqual(required(locale), {"one", "other"})
        with self.assertRaises(ValueError):
            required("pt-PT")

    def test_optional_count_only(self):
        for src, dst in [("One file", "%d файл"), ("%d file", "Eine Datei")]:
            issues = check(src, dst, "de-DE", plural=True, plural_other="%d files")
            self.assertIn(("plural-count", "warning"), [r[:2] for r in issues])
            self.assertFalse(blockers(src, dst, plural=True, plural_other="%d files"))
            self.assertIn("placeholder", blockers(src, dst))
        for src, dst in [("%d", "%ld"), ("%@ file", "Eine Datei"), ("%1$d", "%1$d / %1$d"),
                         ("%d of %d", "%d"), ("{count}", "Eine Datei")]:
            with self.subTest(src=src):
                self.assertIn("placeholder", blockers(src, dst, plural=True))

    def test_new_count_requires_matching_fallback(self):
        for dst, other in [("%f Datei", "%lld files"), ("%2$d Datei", "%lld files"),
                           ("%2$lld Datei", "%lld files"), ("%d Datei", "%d %d files"),
                           ("%lld Datei", "%1$lld %1$lld files"), ("%lld Datei", "%lld %Q"),
                           ("%lld Datei", "Files"), ("%lld Datei", None),
                           ("%1$lld / %1$lld", "%lld files"), ("%*d Datei", "%*d files")]:
            with self.subTest(dst=dst, other=other):
                self.assertIn("placeholder", blockers("One file", dst, plural=True, plural_other=other))
        self.assertFalse(blockers("One file", "%1$lld Datei", plural=True, plural_other="%lld files"))
        self.assertFalse(blockers("%lld file", "Eine Datei", plural=True))

    def test_plural_source_siblings(self):
        for value in ("One file", "%1$lld item", "%lld item for %@", "One file for %@"):
            self.assertEqual(check_plural_source(value, "%lld files"), [])
        self.assertEqual(check_plural_source("%lld file", "Files"), [])
        for value in ("%d file", "%2$lld file", "%1$lld / %1$lld files", "%@ owns %lld items"):
            with self.subTest(value=value):
                self.assertEqual(check_plural_source(value, "%lld files")[0][:2],
                                 ("source-plural-type", "blocker"))

    def test_substitution_metadata(self):
        for text in ("One file", "%lld files", "%2$lld files"):
            self.assertEqual(check_variant(text, "lld", 2), [])
        for text in ("%d files", "%@ files", "%1$lld files", "%2$ld files"):
            with self.subTest(text=text):
                self.assertEqual(check_variant(text, "lld", 2)[0][:2], ("plural-type", "blocker"))
        self.assertTrue(check_variant("No files", "@"))


class IntegrityTests(unittest.TestCase):
    def test_leading_decimal_keeps_fraction_and_currency_binding(self):
        for src, dst, wrong in [
                ("Only .99 USD per month", "Nur 0,99 USD im Monat", "Nur 99 USD im Monat"),
                ("Volume: .5 L", "Volumen: 0,5 L", "Volumen: 5 L"),
                ("Only $.99", "Nur 0,99 $", "Nur 99 $"),
                ("Discount: .5%", "Rabatt: 0,5 %", "Rabatt: 5 %"),
                ("Refund: -$.99", "Erstattung: −0,99 $", "Erstattung: 0,99 $"),
                ("Change: -.05", "Änderung: −,05", "Änderung: −5")]:
            with self.subTest(src=src):
                self.assertEqual(check(src, dst, "de-DE", source_locale="en-US"), [])
                self.assertIn("number", blockers(src, wrong))
        self.assertIn("amount", blockers("7 days, then $.99", "0,99 Tage, dann 7 $"))
        self.assertFalse(check("Цена ,99 USD", "Price 0.99 USD", "en-US", source_locale="ru-RU"))

    def test_sign_with_spacing_before_a_suffixed_currency(self):
        for space in (" ", "\u00a0", "\u202f"):
            source = f"Balance: −{space}9.99 USD"
            self.assertIn("number", blockers(source, "Saldo: 9,99 USD"))
            self.assertFalse(blockers(source, "Saldo: −9,99 USD"))
            self.assertFalse(blockers("Refund: -$.99", f"Erstattung: −{space}0,99 $"))

    def test_preformatted_amount_and_temperature_keep_their_signs(self):
        for src, dst in [("Balance: −%@", "Saldo: %@"), ("Minimum: −%d °C", "Tiefstwert: %d °C"),
                         ("Change: +{balance}", "Änderung: {balance}"),
                         ("−%1$@ and %2$@", "%1$@ und −%2$@")]:
            self.assertIn("number", blockers(src, dst))
        self.assertFalse(blockers("Balance: −%@", "Saldo: -%@"))

    def test_inline_markup(self):
        valid = '<a title="A > B" href="app://file"><b>Open</b></a><br>Now'
        self.assertFalse(blockers(valid, valid.replace("Open", "Öffnen").replace("Now", "Jetzt")))
        for text in ('<a href="x"><b>Hi</a></b>', '<b>Ja', '<b><i>x</b></i>', '<div',
                     '<b>bad</B>', '<b b="a" b="a" />'):
            with self.subTest(text=text):
                self.assertIn("source-markup", blockers(text, text))
        self.assertIn("markup", blockers(valid, valid.replace("title", "name")))
        self.assertIn("markup", blockers("A&nbsp;B", "A B"))
        self.assertFalse(blockers("0 < 5 and 3 > 2", "0 < 5 und 3 > 2"))

    def test_markdown_destinations_emphasis_and_code(self):
        source = "Read [here](docs/section(1)) **or** visit \x60/Users/Me\x60"
        target = "[Hier](docs/section(1)) lesen **oder** \x60/Users/Me\x60 aufrufen"
        self.assertFalse(blockers(source, target))
        for changed in (target.replace("section", "Section"), target.replace("**", ""),
                        target.replace("Me", "You"), target.replace("[Hier]", "Hier")):
            self.assertIn("markdown", blockers(source, changed))
        self.assertIn("markup", blockers(source, target.replace("(1))", "(1)")))
        self.assertIn("markup", blockers(source, target.replace("**oder**", "**oder*")))
        self.assertIn("markdown", blockers("^[File](inflect: true)", "^[Datei](inflect: false)"))
        self.assertFalse(blockers("**Read *here***", "**Hier *lesen***"))
        self.assertFalse(blockers("**https://a.com**", "Link **https://a.com**"))
        self.assertFalse(blockers("**[More](https://a.com)**", "**[Mehr](https://a.com)**"))

    def test_links_and_technical_tokens(self):
        for value in ("https://u.test/a%20b?k=7", "myapp://item/foo", "me@u.test"):
            src = f"Find <{value}>"
            self.assertFalse(blockers(src, "Suche <" + value + ">"))
            self.assertIn("url", blockers(src, src.replace("u.test", "v.test").replace("foo", "bar")))
        for value in ("ERR_404", "AB-123", "v2", "com.example.id", "file.txt", "1.2.3"):
            with self.subTest(value=value):
                self.assertIn("identifier", blockers("Code " + value, "Code"))

    def test_escapes(self):
        for escape in ("\n", "\t", "\u2066", "\\n", "\\*", "\\u0009"):
            with self.subTest(escape=escape):
                self.assertIn("escape", blockers("Open" + escape + "now", "Jetzt öffnen"))

    def test_numeric_value_and_currency(self):
        for locale, translated in (("ru-RU", "1\u00a0234,50 €"), ("de-DE", "1.234,50 €"),
                                   ("fr-FR", "1\u202f234,50 €"), ("pt-BR", "€ 1.234,50")):
            with self.subTest(locale=locale):
                self.assertFalse(blockers("€1,234.50", translated, locale))
        self.assertIn("number", blockers("Trial for 7 days", "30 Tage testen"))
        self.assertIn("number", blockers("$1.99", "19,90 $"))
        self.assertIn("number", blockers("Save 1,000", "Spare 1,000"))
        self.assertIn("number", blockers("1,000", "1,000"))
        self.assertIn("number", blockers("Limit -10", "Höchstwert 10"))
        self.assertIn("currency", blockers("Price USD 5", "Preis EUR 5"))
        self.assertFalse(blockers("€1,000,000.00", "1.000.000,00 €"))
        self.assertIn("number", blockers("Refund: -$9.99", "Erstattung: 9,99 $"))
        self.assertIn("number", blockers("Due: $9.99", "Gesamt: -$9,99"))
        self.assertFalse(blockers("Refund: -$9.99", "Erstattung: −9,99 $"))
        self.assertFalse(blockers("Save **10%**", "Spare **10 %**"))
        self.assertFalse(blockers("Day 1 %.2f km", "%.2f km am Tag 1"))
        self.assertEqual(numeric_arguments("Plan 1 %.2f USD"), {(1, ".2f")})

    def test_calendar_dates_follow_the_active_profile(self):
        source = "Trial ends 3/5/2027"
        for locale, value in [("de-DE", "5.3.2027"), ("ru-RU", "05.03.2027"),
                              ("fr-FR", "05/03/2027"), ("es-ES", "5/3/2027"), ("pt-BR", "05/03/2027")]:
            with self.subTest(locale=locale):
                self.assertFalse(blockers(source, value, locale))
        self.assertIn("date", blockers(source, source, "fr-FR"))
        self.assertIn("date", blockers(source, "3.5.2027"))
        self.assertIn("date", blockers(source, "31.2.2027"))
        self.assertFalse(blockers("Version 1.2.2024", "Version 1.2.2024"))
        self.assertIn("identifier", blockers("Version 1.2.2024", "Version 1.2.2025"))

    def test_signed_prices_and_dates_in_all_language_directions(self):
        money = {"en-US": "-$1,234.50", "de-DE": "−1.234,50 $", "ru-RU": "−1 234,50 $",
                 "fr-FR": "−1 234,50 $", "es-ES": "-1234,50 $", "pt-BR": "-$ 1.234,50"}
        dates = {"en-US": "3/5/2027", "de-DE": "5.3.2027", "ru-RU": "05.03.2027",
                 "fr-FR": "05/03/2027", "es-ES": "5/3/2027", "pt-BR": "05/03/2027"}
        for origin, target in permutations(money, 2):
            price, stamp = money[target], dates[target]
            for source, correct, wrong in (
                    (money[origin], price, [price.replace("−", "").replace("-", ""), price.replace("$", "R$")]),
                    (dates[origin], stamp, [stamp.replace("2027", "2026"), stamp.replace("5", "6")])):
                for candidate in [correct] + wrong:
                    with self.subTest(origin=origin, target=target, candidate=candidate):
                        issues = check(source, candidate, target, source_locale=origin)
                        self.assertEqual(any(i[1] == "blocker" for i in issues), candidate != correct, issues)

    def test_value_bindings_survive_reordering(self):
        for src, dst in [
                ("7 days free, then $20", "20 Tage gratis, dann 7 $"),
                ("7 days free, then $**20**", "20 Tage gratis, dann **7** $"),
                ("7 days free, then $<b>20</b>", "20 Tage gratis, dann <b>7</b> $"),
                ("Refund: -$%@", "Erstattung: %@ $"),
                ("Save 30% for 12 months", "12 % sparen für 30 Monate"),
                ("Save 30%% for 12 months", "12 %% sparen für 30 Monate"),
                ("Pay $%1$@ in %2$ld days", "%1$@ Tage, dann %2$ld $"),
                ("Pay €{price} in {days} days", "{price} Tage, dann {days} €")]:
            with self.subTest(dst=dst):
                self.assertIn("amount", blockers(src, dst))
        for src, dst in [
                ("Save 30%% for 12 months", "12 Monate lang 30 %% sparen"),
                ("Pay $%@ in %ld days", "In %2$ld Tagen %1$@ $ bezahlen"),
                ("Pay €{price} in {days} days", "In {days} Tagen {price} € bezahlen"),
                ("Pay $20 and save $7", "7 $ sparen und 20 $ bezahlen")]:
            with self.subTest(dst=dst):
                self.assertFalse(blockers(src, dst))
        for symbol in ("R$", "CA$", "A$", "$", "NZ$"):
            self.assertIn("currency", blockers("US$19.99", symbol + "19,99", "pt-BR"))

    def test_missing_visible_content(self):
        self.assertIn("empty", blockers("<b>Open</b>", "<b>\u200b</b>"))
        self.assertIn("markdown", blockers("[Save](app://save)", "[ ](app://save)"))
        self.assertFalse(blockers("<b>Open</b>", "<b>Öffnen</b>"))
        self.assertFalse(blockers("![Library](app://icon)", "![Bibliothek](app://icon)"))

    def test_preview_keeps_structure(self):
        text = ('<b>Save</b> %@ %lld {{person}} %{file} %#@items@ 50%% '
                '[More](https://a.org/path) and \x60code\x60 ERR_404\nhttps://a.org/')
        preview = pseudo(text)
        self.assertGreater(len(preview), len(text))
        self.assertFalse(blockers(text, preview))
        for token in ("<b>", "</b>", "%@", "%lld", "{{person}}", "%{file}", "%#@items@",
                      "50%%", "(https://a.org/path)", "\x60code\x60", "ERR_404", "\n"):
            self.assertIn(token, preview)
        self.assertEqual(pseudo("<strong>Unclosed"), "<strong>Unclosed")

    def test_overflow_is_a_risk_only(self):
        issues = check("Save", "Alle Einstellungen dauerhaft speichern", "de-DE")
        self.assertEqual([r[:2] for r in issues], [("overflow", "warning")])
        self.assertEqual(check("Save", "Speichern", "de-DE"), [])
        self.assertEqual(check("Save", "", "de-DE"), [])


class NumericWorkflow(unittest.TestCase):
    def test_bad_values_block_existing_and_draft_translations_then_allow_repairs(self):
        from test_workflow import Workflow, catalog, decision, unit

        app = Workflow()
        self.addCleanup(app.doCleanups)
        app.setUp()
        app.write("App.xcstrings", catalog({
            "price": {"localizations": {"en": unit("Only .99 USD per month"), "ru": unit("99 USD в месяц")}},
            "sensor": {"localizations": {"en": unit("Sensor 1 % d °C"), "ru": unit("Датчик 1 % f °C")}},
        }))
        app.call("scan", "--mode", "audit", "--depth", "full", status=1)
        price, sensor = app.items()
        self.assertIn("number", [f["category"] for f in price["checks"]])
        self.assertIn("placeholder", [f["category"] for f in sensor["checks"]])
        bad = dict(decision(price, "Всего 99 USD в месяц"), risk="high")
        self.assertIn("number", app.record([bad], status=2))
        self.assertIn("placeholder", app.record([decision(sensor, "Датчик 1 % ld °C")], status=2))
        app.review([dict(decision(price, "Всего 0,99 USD в месяц"), risk="high"),
                    decision(sensor, "Датчик 1 % d °C")])
        app.call("report", status=1)
        self.assertEqual(app.call("apply", app.approve(), "--confirm")["applied"], 2)
        app.call("scan", "--mode", "validate")
        self.assertEqual([r["current"] for r in app.results()], ["Всего 0,99 USD в месяц", "Датчик 1 % d °C"])


if __name__ == "__main__":
    unittest.main()
