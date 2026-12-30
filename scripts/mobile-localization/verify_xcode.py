"""Opt-in Xcode 27.3 comparison of catalog text, Swift parameters and compiled products."""

import json
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from test_catalog_formats import device_count, shared_owner
from test_workflow import PACKAGE, catalog, unit
import apple


def both(value):
    return value, value


# Catalog (ru, en), expected .strings (ru, en), Swift parameters (None for a property).
CASES = {
    "bank": (("Банк %(bank)lld", "Bank %(bank)lld"), ("Банк %lld", "Bank %lld"), "bank: Int"),
    "sort": (("Из %(total)lld выбрано %(first)lld", "%2$(first)lld of %1$(total)lld selected"),
             ("Из %lld выбрано %lld", "%2$lld of %1$lld selected"), "total: Int, first: Int"),
    "sortSource": (("%2$(total)lld — %1$(first)lld", "%1$(first)lld / %2$(total)lld"),
                   ("%2$lld — %1$lld", "%1$lld / %2$lld"), "first: Int, total: Int"),
    "repeated": (both("%1$(count)lld / %1$(count)lld"), both("%1$lld / %1$lld"), "count: Int"),
    "name": (both("%(name)@"), both("%@"), "name: String"),
    "count": (both("%(count)02d"), both("%02d"), "count: Int32"),
    "price": (both("%(price).2f"), both("%.2f"), "price: Float"),
    "signed": (both("%(price)+.2f"), both("%+.2f"), "price: Float"),
    "spaced": (both("%(product count)lld"), both("%lld"), "productCount: Int"),
    "dashed": (both("%(product-count)lld"), both("%lld"), "productCount: Int"),
    "dotted": (both("%(product.count)lld"), both("%lld"), "productCount: Int"),
    "underscored": (both("%(product_count)lld"), both("%lld"), "productCount: Int"),
    "cyrillic": (both("%(счёт)lld"), both("%lld"), "счёт: Int"),
    "escaped": (both("%%(count)lld"), both("%%(count)lld"), None),
    "three": (both("%%%(count)lld"), both("%%%lld"), "count: Int"),
    "link": (both("app://prices/%%20Sale?sum=%(amount)lld"), both("app://prices/%%20Sale?sum=%lld"), "amount: Int"),
    "percent": (both("%lld%%"), both("%lld%%"), "_ arg1: Int"),
    "rangeHigh": (("С 40% до 20%", "From 40% to 20%"), ("С 40% до 20%", "From 40% to 20%"), None),
    "rangeLow": (("С 20% до 0%", "From 20% to 0%"), ("С 20% до 0%", "From 20% to 0%"), None),
    "discount": (both("20% off"), both("20% off"), None),
    "saving": (both("20 % d’économie"), both("20 % d’économie"), None),
    # A generated property does not rule out a separate printf call at runtime.
    "sensor": (both("Sensor 1 % d °C"), both("Sensor 1 % d °C"), None),
}
FORMS = {"ru": dict(one="монета", few="монеты", many="монет", other="монеты"),
         "en": dict(one="coin", other="coins")}


class CatalogComparison(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Xcode catalog ")
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "Localizable.xcstrings"
        fixture = Path(__file__).parent / "fixtures/Named.xcstrings"
        data = json.loads(fixture.read_bytes())
        strings = data["strings"]
        for key, ((ru, en), _, _) in CASES.items():
            strings[key] = dict(localizations=dict(ru=unit(ru), en=unit(en)))
        strings["wallet"] = dict(localizations={
            tag: dict(unit("%1$(name)@ %2$#@count@"), substitutions={
                "count": dict(node, argNum=2, formatSpecifier="lld")
            }) for tag, node in strings["coins"]["localizations"].items()
        })
        for item in strings.values():
            item["extractionState"] = "manual"
        self.path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def test_validate_the_same_catalog(self):
        project = self.path.parent
        result = subprocess.run([sys.executable, "-B", PACKAGE / "scripts/localize.py", "scan", project,
                                 "--mode", "validate", "--pseudo"], text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        # Two English plural branches, two substitutions and their wrapper, plus title.
        self.assertEqual(json.loads(result.stdout)["counts"]["en"]["units"], len(CASES) + 6)
        rows = (project / ".mobile-localization/results.jsonl").read_text(encoding="utf-8")
        previews = {r["key"]: r["pseudo"] for r in map(json.loads, rows.splitlines()) if not r["variant"]}
        # The same-language function fixtures contain only format tokens and punctuation.
        # A static property such as %%(count)lld has literal prose after the escaped sign.
        for key, ((source, target), _, params) in CASES.items():
            if params and source == target:
                self.assertIn(source, previews[key], key)
        self.assertIn("%1$(name)@ %2$#@count@", previews["wallet"])

    def test_round_trip_preserves_names_in_catalog(self):
        original = self.path.read_bytes()
        edits = {("en", "bank", ()): "Balance %(bank)lld",
                 ("en", "coins", ("plural", "other")): "Coins: %(count)lld"}
        self.path.write_bytes(apple.parse(self.path, original).render(edits))
        after = self.path.read_bytes()
        expected = original.replace(b"Bank %(bank)lld", b"Balance %(bank)lld")
        self.assertEqual(after, expected.replace(b"%(count)lld coins", b"Coins: %(count)lld", 1))
        entries = apple.parse(self.path, after).entries
        self.assertEqual({key: entries[key].value for key in edits}, edits)

    def native_command(self, action):
        if not shutil.which("xcrun") or subprocess.run(
                ["xcrun", "--find", "xcstringstool"], capture_output=True).returncode:
            self.skipTest("Select an Xcode toolchain with xcstringstool")
        tool = ["xcrun", "xcstringstool"]
        help_text = subprocess.check_output(tool + ["--help"], text=True)
        if "generate-symbols" not in help_text:
            self.skipTest("xcstringstool lacks generate-symbols")
        help_text = subprocess.check_output(tool + [action, "--help"], text=True)
        self.assertIn("--output-directory", help_text)
        command = tool + [action, self.path, "--output-directory", self.path.parent]
        if action == "generate-symbols":
            self.assertIn("--language", help_text)
            command.extend(["--language", "swift"])
        return command

    def test_compiled_products_can_hide_incompatible_names(self):
        data = json.loads(self.path.read_bytes())
        strings = data["strings"]
        strings["collision"] = dict(extractionState="manual",
                                    localizations=dict(ru=unit("%(product.count)lld %(product-count)lld")))
        forms = strings["coins"]["localizations"]["ru"]["variations"]["plural"]
        forms["few"] = unit("%(count)lld монеты у %(user)@")
        forms["many"] = unit("%(count)lld монет у %(author)@")
        mixed = dict(one=unit("Монета у %2$@"), other=unit("%(count)lld монеты у %(name)@"))
        strings["unlabeled"] = dict(extractionState="manual",
                                    localizations=dict(ru=dict(variations=dict(plural=mixed))))
        rules = strings["wallet"]["localizations"]["ru"]["substitutions"]["count"]
        rules["variations"]["plural"]["one"] = unit("%2$(count)lld монета у %1$(author)@")
        self.path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        subprocess.run(self.native_command("compile"), check=True)
        result = subprocess.run(self.native_command("generate-symbols"), capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        for detail in ("productCount", "collision", "coins", "unlabeled", "wallet"):
            self.assertIn(detail, result.stderr)

        mixed["one"] = unit("Монета у %2$(name)@")
        data["strings"] = {"unlabeled": strings["unlabeled"]}
        self.path.write_text(json.dumps(data), encoding="utf-8")
        subprocess.run(self.native_command("generate-symbols"), check=True)
        swift, = self.path.parent.glob("*.swift")
        self.assertIn("func unlabeled(count: Int, name: String)", swift.read_text(encoding="utf-8"))

    def test_two_substitutions_cannot_bind_one_name_to_both_counts(self):
        def counter(index, name):
            forms = {key: unit(f"%({name})lld {noun}") for key, noun in FORMS["ru"].items()}
            return dict(argNum=index, formatSpecifier="lld", variations={"plural": forms})

        data = json.loads(self.path.read_bytes())
        counts = {"files": counter(1, "count"), "folders": counter(2, "count")}
        loc = dict(unit("%1$#@files@ и %2$#@folders@"), substitutions=counts)
        data["strings"] = {"items": dict(extractionState="manual", localizations={"ru": loc})}
        self.path.write_text(json.dumps(data), encoding="utf-8")
        subprocess.run(self.native_command("compile"), check=True)
        generate = self.native_command("generate-symbols")
        result = subprocess.run(generate, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("items", result.stderr)
        with self.assertRaisesRegex(apple.CatalogError, "Inconsistent catalog arguments"):
            apple.parse(self.path, self.path.read_bytes())

        counts["folders"] = counter(2, "folders")
        counts["folders"]["variations"]["plural"]["one"] = unit("%(folders)02lld монета")
        self.path.write_text(json.dumps(data), encoding="utf-8")
        apple.parse(self.path, self.path.read_bytes())
        subprocess.run(self.native_command("compile"), check=True)
        table = self.path.parent / "ru.lproj/Localizable.stringsdict"
        rule = plistlib.loads(table.read_bytes())["items"]["folders"]
        self.assertEqual((rule["NSStringFormatValueTypeKey"], rule["one"]), ("lld", "%02lld монета"))
        subprocess.run(generate, check=True)
        swift, = self.path.parent.glob("*.swift")
        self.assertIn("func items(files: Int, folders: Int)", swift.read_text(encoding="utf-8"))

    def test_url_format_can_shift_a_named_argument(self):
        data = json.loads(self.path.read_bytes())
        links = {"offer": "%02dUSD", "short": "%2f", "escaped": "%%02dUSD"}
        data["strings"] = {key: dict(extractionState="manual",
                                    localizations={"ru": unit(f"app://offers/{path} для %(user)@")})
                           for key, path in links.items()}
        self.path.write_text(json.dumps(data), encoding="utf-8")
        for action in ("compile", "generate-symbols"):
            subprocess.run(self.native_command(action), check=True)
        out = self.path.parent
        self.assertEqual(plistlib.loads((out / "ru.lproj/Localizable.strings").read_bytes()),
                         {key: f"app://offers/{path} для %@" for key, path in links.items()})
        swift, = out.glob("*.swift")
        symbols = swift.read_text(encoding="utf-8")
        self.assertIn("func offer(_ arg1: Int32, user: String)", symbols)
        self.assertIn("func short(_ arg1: Float, user: String)", symbols)
        self.assertIn("func escaped(user: String)", symbols)
        data["strings"]["short"]["localizations"]["ru"] = unit("app://offers/%2F для %(user)@")
        self.path.write_text(json.dumps(data), encoding="utf-8")
        result = subprocess.run(self.native_command("generate-symbols"), capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("%2F", result.stderr)

    def test_conflicting_repeated_types_prevent_compilation(self):
        for name in ("(count)", ""):
            with self.subTest(name=name):
                token = f"%1${name}lld"
                forms = dict(one=unit(f"{token} / %1${name}d"), other=unit(token + " photos"))
                source = dict(variations={"plural": forms})
                data = catalog({"broken": dict(extractionState="manual", localizations={"en": source})})
                self.path.write_text(json.dumps(data), encoding="utf-8")
                for action in ("compile", "generate-symbols"):
                    result = subprocess.run(self.native_command(action), capture_output=True, text=True)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("broken", result.stderr)
                with self.assertRaisesRegex(apple.CatalogError, "one.*argument 1"):
                    apple.parse(self.path, self.path.read_bytes())

    def test_conflicting_repeated_arguments_in_plain_strings_prevent_symbols(self):
        cases = {"count": "%1$(count)lld / %1$(count)d", "owner": "%1$(user)@ / %1$(author)@",
                 "anonymous": "%1$lld / %1$d"}
        data = catalog({k: dict(extractionState="manual", localizations={"en": unit(v)})
                        for k, v in cases.items()})
        self.path.write_text(json.dumps(data), encoding="utf-8")
        subprocess.run(self.native_command("compile"), check=True)
        symbols = subprocess.run(self.native_command("generate-symbols"), capture_output=True, text=True)
        self.assertNotEqual(symbols.returncode, 0)
        for key in cases:
            self.assertIn(key, symbols.stderr)
        with self.assertRaisesRegex(apple.CatalogError, "argument 1"):
            apple.parse(self.path, self.path.read_bytes())

    def test_device_and_substitution_variants_share_a_swift_signature(self):
        for compatible in (False, True):
            name, owner = ("count", "user") if compatible else ("amount", "author")
            cases = {"multi": shared_owner(owner), "device": device_count(name),
                     "nested": device_count(name, nested=True)}
            data = catalog({key: dict(extractionState="manual", localizations={"en": loc})
                            for key, loc in cases.items()})
            self.path.write_text(json.dumps(data), encoding="utf-8")
            subprocess.run(self.native_command("compile"), check=True)
            result = subprocess.run(self.native_command("generate-symbols"), capture_output=True, text=True)
            if not compatible:
                self.assertNotEqual(result.returncode, 0)
                for key in cases:
                    self.assertIn(key, result.stderr)
            else:
                self.assertEqual(result.returncode, 0, result.stderr)
                swift, = self.path.parent.glob("*.swift")
                symbols = swift.read_text(encoding="utf-8")
                self.assertIn("func multi(photos: Int, files: Int, user: String)", symbols)
                for key in ("device", "nested"):
                    self.assertIn(f"func {key}(count: Int)", symbols)

    def test_numeric_formats_are_inferred_across_each_plural_group(self):
        source = self.path.read_bytes()
        command = self.native_command("compile")
        for key, locale, spec in (("coins", "ru", "d"), ("coins", "ru", "02lld"), ("wallet", "ru", "d"),
                                  ("coins", "en", "d"), ("wallet", "en", "d")):
            with self.subTest(key=key, locale=locale):
                data = json.loads(source)
                node = data["strings"][key]["localizations"][locale]
                if key == "wallet":
                    node = node["substitutions"]["count"]
                    if locale == "ru":
                        del node["formatSpecifier"]
                node["variations"]["plural"]["one"] = unit("%(count)" + spec)
                self.path.write_text(json.dumps(data), encoding="utf-8")
                result = subprocess.run(command, capture_output=True, text=True)
                if locale == "ru":
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("more than one numerical specifier", result.stderr)
                else:
                    # The explicit source or substitution can supply an inferred
                    # type even when a target branch displays a different one.
                    self.assertEqual(result.returncode, 0, result.stderr)
                    table = self.path.parent / "en.lproj/Localizable.stringsdict"
                    entry = plistlib.loads(table.read_bytes())[key]["count" if key == "wallet" else "value"]
                    self.assertEqual((entry["NSStringFormatValueTypeKey"], entry["one"]), ("lld", "%d"))
                    symbols = subprocess.run(self.native_command("generate-symbols"), capture_output=True, text=True)
                    self.assertNotEqual(symbols.returncode, 0)
                    self.assertIn(key, symbols.stderr)
                expected = "Declared %lld" if key == "wallet" and locale == "en" else "Multiple numeric"
                with self.assertRaisesRegex(apple.CatalogError, expected):
                    apple.parse(self.path, self.path.read_bytes())

    def test_native_products_and_signatures(self):
        for action in ("compile", "generate-symbols"):
            subprocess.run(self.native_command(action), check=True)
        out = self.path.parent
        for index, tag in enumerate(("ru", "en")):
            folder = out / (tag + ".lproj")
            expected = {key: compiled[index] for key, (_, compiled, _) in CASES.items()}
            expected["title"] = ("Кошелёк", "Wallet")[index]
            self.assertEqual(plistlib.loads((folder / "Localizable.strings").read_bytes()), expected)
            rules = dict(NSStringFormatSpecTypeKey="NSStringPluralRuleType", NSStringFormatValueTypeKey="lld",
                         **{case: "%lld " + noun for case, noun in FORMS[tag].items()})
            self.assertEqual(plistlib.loads((folder / "Localizable.stringsdict").read_bytes()),
                             {"coins": dict(NSStringLocalizedFormatKey="%#@value@", value=rules),
                              "wallet": dict(NSStringLocalizedFormatKey="%1$@ %2$#@count@", count=rules)})
        swift, = out.glob("*.swift")
        symbols = swift.read_text(encoding="utf-8")
        functions = re.findall(r"static func (\w+)\(([^)]*)\) -> LocalizedStringResource", symbols)
        properties = re.findall(r"static var (\w+): LocalizedStringResource", symbols)
        self.assertCountEqual(functions, [("coins", "count: Int"), ("wallet", "name: String, count: Int")] +
                              [(key, params) for key, (_, _, params) in CASES.items() if params])
        self.assertCountEqual(properties, ["title"] + [key for key, (_, _, params) in CASES.items() if not params])


if __name__ == "__main__":
    unittest.main()
