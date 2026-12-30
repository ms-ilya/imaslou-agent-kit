"""Xcode catalog argument identity, plural inference and percent signs."""

import json
from pathlib import Path
import unittest

from test_workflow import catalog, decision, unit
import apple
import checks


FIXTURE = Path(__file__).parent / "fixtures/Named.xcstrings"


def pair(source, target):
    return {"localizations": {"ru": unit(source), "en": unit(target)}}


def shared_owner(owner):
    def counter(index, name, author):
        text = f"%{index}$({name})lld by %3$({author})@"
        forms = dict(one=unit(text), other=unit(text))
        return dict(argNum=index, formatSpecifier="lld", variations={"plural": forms})

    return dict(unit("%#@photos@, %#@files@"), substitutions={
        "photos": counter(1, "photos", "user"), "files": counter(2, "files", owner)})


def device_count(name, nested=False):
    count = f"%({name})lld"
    phone = unit(count + " photos")
    if nested:
        phone = dict(variations={"plural": dict(one=unit(count + " photo"), other=phone)})
    return dict(variations={"device": {"iphone": phone, "other": unit("%(count)lld photos")}})


class CatalogWorkflow(unittest.TestCase):
    def setUp(self):
        from test_workflow import Workflow
        self.app = Workflow()
        self.addCleanup(self.app.doCleanups)
        self.app.setUp()

    def test_numeric_plural_and_unrelated_selection(self):
        app = self.app
        app.write(FIXTURE.name, FIXTURE.read_text())
        for args, units in (((), 3), (("--key", "title"), 1)):
            with self.subTest(args=args):
                result = app.call("scan", "--mode", "validate", "--pseudo", *args)
                self.assertEqual(result["counts"]["en"]["units"], units)
                for row in app.results():
                    if row["key"] == "coins":
                        self.assertIn("%(count)lld", row["pseudo"])

    def test_corrupt_plural_reports_lost_scope_and_branch(self):
        app = self.app
        for malformed, branch in ((FIXTURE.read_text().replace("%(count)lld", "no number"), ["plural"]),
                                  (FIXTURE.read_text().replace("lld монеты", "lld %d монеты", 1),
                                   ["plural", "few"]),
                                  (FIXTURE.read_text().replace('"few"', '"some"'), ["plural", "some"])):
            with self.subTest(branch=branch):
                app.write(FIXTURE.name, malformed)
                app.call("scan", "--mode", "validate", "--source", "ru", "--target", "en",
                         "--key", "title", status=1)
                report = json.loads((app.work / "report.json").read_text())
                self.assertEqual([e["category"] for e in report["errors"]], ["parse"])
                error = report["errors"][0]
                self.assertEqual((error["file"], error["locale"], error["key"], error["variant"]),
                                 (FIXTURE.name, "ru", "coins", branch))
                self.assertEqual(report["counts"], {})

    def test_conflicting_group_formats_cannot_hide_behind_key_or_locale_filters(self):
        for locale, extra in (("ru", ("--key", "title")), ("en", ("--key", "title")),
                              ("de", ("--target", "en"))):
            with self.subTest(locale=locale, extra=extra):
                data = json.loads(FIXTURE.read_text())
                locales = data["strings"]["coins"]["localizations"]
                if locale == "de":
                    locales["de"] = json.loads(json.dumps(locales["en"]))
                forms = locales[locale]["variations"]["plural"]
                forms["one"]["stringUnit"]["value"] = forms["one"]["stringUnit"]["value"].replace("lld", "d")
                path = self.app.write(FIXTURE.name, data)
                self.app.call("scan", "--mode", "validate", *extra, status=1)
                report = json.loads((self.app.work / "report.json").read_text())
                error, = report["errors"]
                self.assertEqual(report["unchecked_files"], [FIXTURE.name])
                self.assertEqual((error["category"], error["locale"], error["key"], error["variant"]),
                                 ("parse", locale, "coins", ["plural", "one"]))
                for detail in ("other", "lld", "one", "unchecked"):
                    self.assertIn(detail, error["reason"])
                with self.assertRaisesRegex(apple.CatalogError, "Multiple numeric"):
                    apple.parse(path, path.read_bytes())

    def test_target_repair_must_resolve_all_conflicting_formats_before_any_write(self):
        damaged = FIXTURE.read_text().replace('%(count)lld coin"', '%(count)d coin"')
        path = self.app.write(FIXTURE.name, damaged)
        before = path.read_bytes()
        self.app.call("scan", "--mode", "translate", status=1)
        rows = {tuple(r["variant"]): r for r in self.app.items()}
        self.app.review([decision(rows[()], "Purse"), decision(rows["plural", "one"], "%(count)lld coin")])
        self.app.call("report", status=1)
        approvals = self.app.approve()
        selected = json.loads(approvals.read_text())
        self.assertEqual(len(selected), 2)
        single = self.app.write(".mobile-localization/single.json", [r for r in selected if r["id"] == rows[()]["id"]])
        for action in ("--preview", "--confirm"):
            self.assertIn("Multiple numeric", self.app.call("apply", single, action, status=2))
            self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self.app.call("apply", approvals, "--confirm")["applied"], 2)
        self.assertEqual(path.read_text(), FIXTURE.read_text().replace("Wallet", "Purse"))
        self.app.call("scan", "--mode", "validate")

    def test_incompatible_named_slots_cannot_hide_behind_a_title_filter(self):
        app = self.app
        path = app.write(FIXTURE.name, FIXTURE.read_text())
        app.call("scan", "--mode", "translate", "--key", "title")
        app.review([decision(app.items()[0], "My wallet")])
        app.call("report", status=1)
        old = app.approve()
        for locale, case, value in (("ru", "few", "%(count)@ монеты"),
                                    ("en", "one", "%(total)lld coin")):
            data = json.loads(FIXTURE.read_bytes())
            data["strings"]["coins"]["localizations"][locale]["variations"]["plural"][case] = unit(value)
            path = app.write(FIXTURE.name, data)
            before = path.read_bytes()
            with self.subTest(locale=locale):
                result = app.call("scan", "--mode", "translate", "--key", "title", status=1)
                self.assertEqual(result["axes"]["technical"], "blocked")
                error, = json.loads((app.work / "report.json").read_bytes())["errors"]
                self.assertEqual((error["locale"], error["key"], error["variant"]), (locale, "coins", ["plural", case]))
                self.assertEqual(app.items(), [])
                app.call("apply", old, "--confirm", status=2)
                self.assertEqual(path.read_bytes(), before)

    def test_one_plural_form_cannot_hide_a_conflicting_repeated_argument(self):
        app = self.app
        for name in ("(count)", ""):
            with self.subTest(name=name):
                first, second = f"%1${name}lld", f"%1${name}d"
                source = dict(one=unit(f"{first} / {second}"), other=unit(first + " photos"))
                target = dict(one=unit(first + " Foto"), other=unit(first + " Fotos"))
                locales = {"en": dict(variations={"plural": source}), "de": dict(variations={"plural": target})}
                data = catalog({"title": dict(localizations={"en": unit("Title"), "de": unit("Titel")}),
                                "broken": dict(localizations=locales)})
                path = app.write(FIXTURE.name, data)
                before = path.read_bytes()
                full = app.call("scan", "--mode", "validate", status=1)
                self.assertEqual(full["blockers"], 1)
                self.assertEqual(full["examples"][0]["category"], "source-placeholder")
                for mode in ("validate", "translate"):
                    app.call("scan", "--mode", mode, "--key", "title", status=1)
                    report = json.loads((app.work / "report.json").read_text())
                    self.assertEqual(report["unchecked_files"], [FIXTURE.name])
                    error, = report["errors"]
                    self.assertEqual((error["category"], error["locale"], error["key"], error["variant"]),
                                     ("parse", "en", "broken", ["plural", "one"]))
                    self.assertIn("argument 1", error["reason"])
                    self.assertIn(second, error["reason"])
                self.assertEqual(app.items(), [])
                app.call("apply", app.approve(), "--confirm", status=2)
                self.assertEqual(path.read_bytes(), before)
                with self.assertRaisesRegex(apple.CatalogError, "argument 1"):
                    apple.parse(path, before, allow_format_repairs=True).render({("de", "title", ()): "Überschrift"})

    def test_plain_string_cannot_hide_two_bindings_for_a_single_slot(self):
        app = self.app
        good = "%1$(count)lld / %1$(count)lld"
        for value in ("%1$(count)lld / %1$(count)d", "%1$(user)@ / %1$(author)@", "%1$lld / %1$d"):
            with self.subTest(value=value):
                data = catalog({"title": pair("Название", "Title"), "ratio": pair(value, value)}, "ru")
                path = app.write(FIXTURE.name, data)
                before = path.read_bytes()
                app.call("scan", "--key", "title", status=1)
                error, = json.loads((app.work / "report.json").read_text())["errors"]
                self.assertEqual((error["category"], error["key"], error["variant"]), ("parse", "ratio", []))
                self.assertFalse(app.items())
                self.assertEqual(path.read_bytes(), before)
        data["strings"]["ratio"] = pair(good, "%1$(count)lld / %1$(count)d")
        app.write(FIXTURE.name, data)
        app.call("scan", "--key", "ratio", status=1)
        app.review([decision(app.items()[0], good)])
        app.call("report", status=1)
        self.assertEqual(app.call("apply", app.approve(), "--confirm")["applied"], 1)
        app.call("scan", "--key", "title")

    def test_conflicting_argument_in_other_or_declared_count_is_repairable_only_in_scope(self):
        for declared in (False, True):
            with self.subTest(declared=declared):
                good = "%1$(count)lld / %1$(count)lld"
                broken = "%1$(count)lld / %1$(sum)lld"

                def localization(value):
                    node = dict(variations={"plural": dict(one=unit(good), other=unit(value))})
                    if declared:
                        rules = dict(node, argNum=1, formatSpecifier="lld")
                        return dict(unit("%#@count@"), substitutions={"count": rules})
                    return node

                data = catalog({"photos": dict(localizations={"en": localization(good), "de": localization(broken)})})
                path = self.app.write(FIXTURE.name, data)
                with self.assertRaisesRegex(apple.CatalogError, "other.*argument 1"):
                    apple.parse(path, path.read_bytes())
                self.app.call("scan", "--mode", "translate", status=1)
                row = next(r for r in self.app.items() if r["variant"][-1:] == ["other"])
                self.app.review([decision(row, good)])
                self.app.call("report", status=1)
                self.assertEqual(self.app.call("apply", self.app.approve(), "--confirm")["applied"], 1)
                self.app.call("scan", "--mode", "validate")

    def test_explicit_count_type_checks_only_the_declared_slot_even_when_filtered(self):
        data = json.loads(FIXTURE.read_text())
        forms = {"one": unit("One file in folder %1$d"), "other": unit("%2$lld files in folder %1$d")}
        rules = dict(argNum=2, formatSpecifier="lld", variations={"plural": forms})
        wrapper = dict(unit("%1$d: %2$#@count@"), substitutions={"count": rules})
        data["strings"]["files"] = {"localizations": {"en": wrapper}}
        self.app.write(FIXTURE.name, data)
        self.app.call("scan", "--mode", "validate", "--key", "title")
        forms["one"] = unit("%2$d file in folder %1$d")
        self.app.write(FIXTURE.name, data)
        self.app.call("scan", "--mode", "validate", "--key", "title", status=1)
        error, = json.loads((self.app.work / "report.json").read_text())["errors"]
        self.assertEqual(error["variant"], ["substitution", "count", "plural", "one"])

    def test_protected_source_without_target_does_not_hide_uncompilable_group(self):
        data = json.loads(FIXTURE.read_text())
        coins = data["strings"]["coins"]
        coins["shouldTranslate"] = False
        del coins["localizations"]["en"]
        coins["localizations"]["ru"]["variations"]["plural"]["one"] = unit("%(count)d монета")
        self.app.write(FIXTURE.name, data)
        self.app.call("scan", "--mode", "validate", status=1)
        self.assertIn("Multiple numeric", (self.app.work / "report.json").read_text())

    def test_failed_catalog_cannot_infer_targets_but_still_explains_failure(self):
        app = self.app
        app.write(FIXTURE.name, FIXTURE.read_text().replace("%(count)lld", "no number"))
        args = ("--mode", "validate", "--source", "ru", "--key", "title")
        for target in ((), ("--target", "ru"), ("--target", "en", "--target", "en")):
            with self.subTest(target=target):
                message = app.call("scan", *args, *target, status=2)
                self.assertIn("target", message)
                self.assertIn("coins", message)
        app.call("scan", *args, "--preview", status=1)
        error, = json.loads((app.work / "validate-report.json").read_text())["errors"]
        self.assertEqual((error["category"], error["locale"], error["key"]), ("parse", "ru", "coins"))
        self.assertIn("unchecked", error["reason"])
        app.write("About.xcstrings", catalog({"about": {"localizations": {"ru": unit("О нас")}}}, "ru"))
        self.assertIn("coins", app.call("scan", "--source", "ru", "--key", "title", status=2))
        result = app.call("scan", "--source", "ru", "--key", "title", "--target", "en", status=1)
        self.assertEqual(result["examples"][0]["category"], "parse")

    def test_named_arguments_in_current_proposed_and_written_text(self):
        app = self.app
        source = "Банк %(bank)lld"
        data = json.loads(FIXTURE.read_text())
        data["strings"]["bank"] = pair(source, "Savings %(sum)lld")
        path = app.write(FIXTURE.name, data)
        before = path.read_bytes()
        app.call("scan", "--mode", "translate", "--pseudo", status=1)
        row = next(r for r in app.results() if r["key"] == "bank")
        self.assertIn("%(bank)lld", row["pseudo"])
        self.assertIn("placeholder", [f["category"] for f in row["findings"]])
        rows = {tuple(r["variant"]): r for r in app.items() if r["key"] != "title"}
        bank = rows[()]
        for bad in ("Bank %(sum)lld", "Bank %(bank)@", "Bank", "Bank %(bank)lld %(bank)lld"):
            with self.subTest(bad=bad):
                self.assertIn("placeholder", app.record([decision(bank, bad)], status=2))
                self.assertEqual(path.read_bytes(), before)
        plural = rows["plural", "other"]
        app.review([decision(bank, "Bank %(bank)lld"), decision(plural, "%(count)lld gold coins")])
        app.call("report", status=1)
        self.assertEqual(app.call("apply", app.approve(), "--confirm")["applied"], 2)
        expected = before.replace(b"Savings %(sum)lld", b"Bank %(bank)lld")
        expected = expected.replace(b"%(count)lld coins", b"%(count)lld gold coins")
        self.assertEqual(path.read_bytes(), expected)
        app.call("scan", "--mode", "validate")
        self.assertIn("Bank %(bank)lld", [r["current"] for r in app.results()])

    def test_numbering_and_order(self):
        src = "Из %(total)lld выбрано %(first)lld"
        self.app.write(FIXTURE.name, catalog({
            "correct": pair(src, "%2$(first)lld of %1$(total)lld selected"),
            "conflict": pair(src, "%1$(first)lld of %2$(total)lld selected"),
            "implicit": pair(src, "%(first)lld of %(total)lld selected"),
            "mixed": pair(src, "%2$(first)lld of %(total)lld selected"),
        }, "ru"))
        self.app.call("scan", "--mode", "validate", status=1)
        errors = {r["key"]: f["reason"] for r in self.app.results() for f in r["findings"]
                  if f["category"] == "placeholder"}
        self.assertEqual(set(errors), {"implicit", "conflict", "mixed"})
        for key in ("implicit", "conflict"):
            self.assertIn("first", errors[key])
            self.assertIn("total", errors[key])
        self.assertIn("mixed", errors["mixed"])

    def test_plural_names_are_shared_even_when_other_omits_them(self):
        data = json.loads(FIXTURE.read_text())
        forms = data["strings"]["coins"]["localizations"]["ru"]["variations"]["plural"]
        forms["few"] = unit("%(count)lld монеты у %(user)@")
        forms["many"] = unit("%(count)lld монет у %(author)@")
        for _ in range(2):
            self.app.write(FIXTURE.name, data)
            self.app.call("scan", "--mode", "validate", status=1)
            error, = json.loads((self.app.work / "report.json").read_text())["errors"]
            self.assertEqual((error["category"], error["variant"]), ("source-plural-type", ["plural", "many"]))
            for name in ("user", "author"):
                self.assertIn(name, error["reason"])
            reversed_forms = list(reversed(forms.items()))
            forms.clear()
            forms.update(reversed_forms)
        forms["many"] = unit("%2$(user)@ — %1$(count)lld монет")
        self.app.write(FIXTURE.name, data)
        self.app.call("scan", "--mode", "validate")

    def test_declared_count_display_format_is_checked_per_branch(self):
        def localization(one, other):
            forms = dict(one=unit("%(count)02lld " + one), other=unit("%(count)lld " + other))
            count = dict(argNum=1, formatSpecifier="lld", variations={"plural": forms})
            return dict(unit("%#@count@"), substitutions={"count": count})

        source, target = localization("file", "files"), localization("Datei", "Dateien")
        data = catalog({"items": {"localizations": {"en": source, "de": target}}})
        self.app.write(FIXTURE.name, data)
        self.app.call("scan", "--mode", "translate")
        one = next(r for r in self.app.items() if r["variant"][-1:] == ["one"])
        self.assertIn("placeholder", self.app.record([decision(one, "%(count)lld Datei")], status=2))
        del source["substitutions"]["count"]["formatSpecifier"]
        path = self.app.write(FIXTURE.name, data)
        with self.assertRaisesRegex(apple.CatalogError, "Multiple numeric"):
            apple.parse(path, path.read_bytes())

    def test_separate_substitutions_share_the_same_argument_names(self):
        def counter(index, noun):
            forms = dict(one=unit("One " + noun), other=unit("%(count)lld " + noun + "s"))
            return dict(argNum=index, formatSpecifier="lld", variations={"plural": forms})

        folders = counter(2, "folder")
        loc = dict(unit("%1$#@files@ and %2$#@folders@"),
                   substitutions={"files": counter(1, "file"), "folders": folders})
        data = catalog({"items": {"localizations": {"en": loc, "de": loc}}})
        self.app.write(FIXTURE.name, data)
        self.app.call("scan", "--mode", "validate", status=1)
        error, = json.loads((self.app.work / "report.json").read_text())["errors"]
        self.assertEqual((error["category"], error["variant"]),
                         ("source-plural-type", ["substitution", "folders", "plural", "other"]))
        for detail in ("%(count)lld", "argument 1", "argument 2"):
            self.assertIn(detail, error["reason"])
        folders["variations"]["plural"]["other"] = unit("%(folders)lld folders")
        self.app.write(FIXTURE.name, data)
        self.app.call("scan", "--mode", "validate")

    def test_shared_non_count_arguments_across_substitutions_and_device_forms(self):
        for build, good, broken, branch in (
                (shared_owner, "user", "author", ["substitution", "files", "plural"]),
                (device_count, "count", "amount", ["device", "iphone"]),
                (lambda name: device_count(name, nested=True), "count", "amount", ["device", "iphone", "plural"])):
            for name in (good, broken):
                with self.subTest(name=name, branch=branch):
                    loc = build(name)
                    data = catalog({"title": dict(localizations={"en": unit("Title"), "de": unit("Titel")}),
                                    "items": dict(localizations={"en": loc, "de": loc})})
                    self.app.write(FIXTURE.name, data)
                    status = int(name == broken)
                    self.app.call("scan", "--mode", "validate", status=status)
                    self.app.call("scan", "--mode", "validate", "--key", "title", status=status)
                    if status:
                        error, = json.loads((self.app.work / "report.json").read_text())["errors"]
                        self.assertEqual(error["variant"][:len(branch)], branch)
                        for label in (good, broken):
                            self.assertIn(label, error["reason"])

    def test_plural_forms_share_named_arguments_with_their_wrapper(self):
        form = dict(variations={"plural": {"one": unit("One"), "other": unit("%2$(count)lld %1$(author)@")}},
                    argNum=2, formatSpecifier="lld")
        loc = dict(unit("%1$(user)@ %2$#@count@"), substitutions={"count": form})
        data = catalog({"items": {"localizations": {"en": loc, "de": loc}}})
        self.app.write(FIXTURE.name, data)
        self.app.call("scan", "--mode", "validate", status=1)
        error, = json.loads((self.app.work / "report.json").read_text())["errors"]
        self.assertEqual(error["category"], "source-plural-type")
        for name in ("user", "author"):
            self.assertIn(name, error["reason"])
        form["variations"]["plural"]["other"] = unit("%2$(count)lld %1$(user)@")
        self.app.write(FIXTURE.name, data)
        self.app.call("scan", "--mode", "validate")


class CatalogArguments(unittest.TestCase):
    def test_named_formats_and_escape_boundaries(self):
        for token in ("%(name)@", "%(count)02d", "%(price).2f", "%(product count)lld",
                      "%(product-count)lld", "%(product.count)lld", "%(product_count)lld", "%(счёт)lld"):
            with self.subTest(token=token):
                self.assertIn(token, checks.pseudo("Value " + token, catalog=True))
                self.assertFalse(checks.check(token, token, "en-US", catalog=True))
                wrong = token.replace("(", "(new")
                errors = checks.check(token, wrong, "en-US", catalog=True)
                self.assertEqual(errors[0][:2], ("placeholder", "blocker"))
                for detail in (token, wrong, "0"):
                    self.assertIn(detail, errors[0][2])
        self.assertEqual(checks.numeric_arguments("%(count)02d", catalog=True), {(1, "02d")})
        self.assertEqual(checks.numeric_arguments("%(price).2f", catalog=True), {(1, ".2f")})
        self.assertFalse(checks.numeric_arguments("%%(count)lld", catalog=True))
        self.assertEqual(checks.numeric_arguments("%%%(count)lld", catalog=True), {(1, "lld")})
        self.assertFalse(checks.numeric_arguments("%(count)lld"))
        self.assertFalse(checks.check("Rate %(count)lld", "Rate %(other)lld", "en-US"))

    def test_numbering_and_duplicate_bindings(self):
        for src, dst in (("%2$(total)lld %1$(first)lld", "%(first)lld %(total)lld"),
                         ("%1$(one)lld %1$(one)lld", "%1$(one)lld / %1$(one)lld"),
                         ("%(name)@ %#@count@ %{file}", "%{file} %2$#@count@ %1$(name)@")):
            with self.subTest(src=src):
                self.assertFalse(checks.check(src, dst, "en-US", catalog=True))
        for text in ("%(name)@ %(name)@", "%1$(one)lld %1$(two)lld", "%(price)*.2f", "%()lld"):
            with self.subTest(text=text):
                self.assertEqual(checks.check(text, text, "en-US", catalog=True)[0][:2],
                                 ("source-placeholder", "blocker"))

    def test_uri_escapes_do_not_hide_positions_or_split_percent_pairs(self):
        for path in ("%%20", "%%20Sale"):
            text = f"app://prices/{path}?sum=%(amount)lld"
            with self.subTest(path=path):
                self.assertFalse(checks.check(text, text, "en-US", catalog=True))
                self.assertEqual(checks.numeric_arguments(text, catalog=True), {(1, "lld")})
        url = "app://prices/%10$(amount)lldUSD"
        self.assertEqual(checks.numeric_arguments(url, catalog=True), {(10, "lld")})
        for extra in ("%(user)@", "%10$(user)@", "%1$(amount)@"):
            text = f"[Link]({url}) {extra}"
            self.assertIn(("source-placeholder", "blocker"),
                          [f[:2] for f in checks.check(text, text, "en-US", catalog=True)])
        self.assertFalse(checks.numeric_arguments("app://prices/%20Sale", catalog=True))

    def test_width_in_a_catalog_url_can_shift_a_named_argument(self):
        for path in ("%02dUSD", "%20discount", "%2f", "%dc"):
            url = f"app://offers/{path}"
            with self.subTest(path=path):
                self.assertFalse(checks.numeric_arguments(url, catalog=True))
                source = f"{url} for %(user)@"
                target = f"%(user)@: {url}"
                issues = checks.check(source, target, "de-DE", catalog=True)
                self.assertIn(("placeholder", "blocker"), [f[:2] for f in issues])
                self.assertIn("argument 2", next(f[2] for f in issues if f[0] == "placeholder"))
        for path in ("%20b", "%%C3%%A9", "%%20discount", "%%02dUSD"):
            url = f"app://offers/{path}"
            with self.subTest(path=path):
                self.assertFalse(checks.check(f"{url} for %(user)@", f"%(user)@: {url}", "de-DE", catalog=True))
        static = "20% off at app://offers/%20discount"
        self.assertFalse(checks.check(static, static, "en-US", catalog=True))
        for path in ("%C3%A9", "%2F", "%20Sale"):
            url = f"app://offers/{path}"
            with self.subTest(path=path):
                self.assertFalse(checks.numeric_arguments(url, catalog=True))
                text = f"{url} for %(user)@"
                issues = checks.check(text, text, "en-US", catalog=True)
                self.assertEqual([f[:2] for f in issues], [("source-format-context", "warning")])
                self.assertIn("URL", issues[0][2])

    def test_printf_callers_and_generated_signatures_have_different_limits(self):
        source = "%*.*f %(name)@"
        target = "%4$(name)@ %3$*1$.*2$f"
        issues = checks.check(source, target, "en-US", catalog=True)
        self.assertEqual([f[:2] for f in issues], [("source-format-context", "warning"),
                                                   ("format-context", "warning")])
        broken = checks.check(source, target.replace("*1$", "*2$"), "en-US", catalog=True)
        self.assertIn(("placeholder", "blocker"), [f[:2] for f in broken])
        missing = "%2$(count)lld"
        issues = checks.check(missing, missing, "en-US", catalog=True)
        self.assertIn(("source-format-context", "warning"), [f[:2] for f in issues])
        self.assertFalse(checks.check(missing, missing, "en-US", catalog=True, plural=True, plural_arg_num=2))

    def test_potential_swift_label_collisions_require_xcode(self):
        for left, right in (("product.count", "product-count"), ("product count", "productCount"),
                            ("product_count", "product.count"), ("First", "first")):
            with self.subTest(left=left, right=right):
                text = f"%({left})lld %({right})lld"
                issues = checks.check(text, text, "en-US", catalog=True)
                self.assertEqual([f[:2] for f in issues], [("source-format-context", "warning")])
                for detail in (left, right, "Swift"):
                    self.assertIn(detail, issues[0][2])
        for text in ("%(firstname)@ %(firstName)@", "%(first-id)lld %(firstID)lld"):
            self.assertFalse(checks.check(text, text, "en-US", catalog=True))

    def test_named_count_consistency_and_wrapper_inference(self):
        self.assertTrue(checks.check_plural_source("%(a)lld", "%(b)lld", catalog=True))
        self.assertTrue(checks.check_variant("%(count)d", "lld", 2, catalog=True))
        self.assertFalse(checks.check_variant("%(count)lld", "lld", 2, catalog=True))
        error = checks.check("One", "%(a)lld", "en-US", plural=True, plural_other="%(b)lld", catalog=True)
        self.assertEqual(error[0][:2], ("placeholder", "blocker"))
        loc = dict(unit("%(name)@ %#@count@"), substitutions={
            "count": {"variations": {"plural": {"other": unit("%(count)lld")}}}})
        data = catalog({"count": {"localizations": {"en": loc}}})
        doc = apple.parse(FIXTURE, json.dumps(data).encode())
        self.assertEqual(doc.entries["en", "count", ("substitution", "count", "plural", "other")].arg_num, 2)

    def test_catalog_plural_shared_slots_allow_omissions_but_not_rebinding(self):
        other = "%(count)lld items for %(user)@"
        for one in ("One", "%(count)lld item", "One item for %2$(user)@", "%2$(user)@ — %1$(count)lld"):
            self.assertFalse(checks.check_plural_source(one, other, catalog=True))
        for one in ("%(user)@", "%(count)lld %(author)@", "%(count)lld %@", "%3$(user)@"):
            with self.subTest(one=one):
                result = checks.check_plural_source(one, other, catalog=True)
                self.assertEqual([f[:2] for f in result], [("source-plural-type", "blocker")])


class PercentTests(unittest.TestCase):
    def test_ranges_are_static_and_keep_value_and_sign_checks(self):
        for low, high in ((20, 40), (0, 20)):
            src = f"С {high}% до {low}%"
            target = f"From {high}% to {low}%"
            self.assertFalse(checks.check(src, target, "en-US", source_locale="ru-RU"))
            changes = checks.check(src, target.replace("20", "25"), "en-US", source_locale="ru-RU")
            self.assertIn(("number", "blocker"), [f[:2] for f in changes])
            self.assertTrue(any(f[1] == "blocker" for f in checks.check(src, target[:-1], "en-US")))

    def test_genuine_conversions_are_still_bound(self):
        for src, dst in (("%to", "%d"), ("Sensor 1 % d °C", "Sensor 1 % f °C"), ("%lld%%", "%lld"),
                         ("20% for 5 days", "20 for 5% days")):
            with self.subTest(src=src):
                self.assertTrue(any(f[1] == "blocker" for f in checks.check(src, dst, "en-US")))
        self.assertFalse(checks.check("20% off", "20 % d’économie", "fr-FR"))

    def test_spacing_without_percentage_range_needs_caller_evidence(self):
        issues = checks.check("Label 1% to 2", "Label 1% to 2", "en-US")
        self.assertIn("caller", next(reason for code, _, reason in issues if "percent-context" in code))

    def test_explicit_positions_and_format_escapes_are_not_static_percentages(self):
        issues = checks.check("Sensor 1 %1$ dms", "Sensor 1 %1$ fms", "en-US")
        self.assertIn(("placeholder", "blocker"), [f[:2] for f in issues])
        for end in ("20%%", "20%lld", "20%(count)lld", "20% d"):
            with self.subTest(end=end):
                source = f"Sensor 1 % to {end}"
                self.assertIn(("placeholder", "blocker"),
                              [f[:2] for f in checks.check(source, f"Sensor 1 % off {end}", "en-US", catalog=True)])
                issues = checks.check(source, source, "en-US", catalog=True)
                self.assertEqual([f[:2] for f in issues], [("source-percent-context", "warning")])
        issues = checks.check("Sensor 1 % to 20%%", "Sensor 1 %1$ to 20%%", "en-US")
        self.assertEqual([f[:2] for f in issues], [("source-percent-context", "warning")])
        for tail in ("!", " off", " to 0%", " (today)"):
            actual = checks.check("С 40% до 20%" + tail, "From 40% to 20%" + tail, "en-US")
            self.assertFalse(any(i[1] == "blocker" for i in actual), actual)
