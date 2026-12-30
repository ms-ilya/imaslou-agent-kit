"""Binding of substitution branches to the caller's format arguments."""

import plistlib
import shutil
import subprocess
import sys
import unittest

from test_workflow import catalog, decision, unit
import checks


def legacy(wrapper, one, other):
    count = dict(NSStringFormatSpecTypeKey="NSStringPluralRuleType",
                 NSStringFormatValueTypeKey="d", one=one, other=other)
    return plistlib.dumps({"folder": dict(NSStringLocalizedFormatKey=wrapper, count=count)})


def localization(wrapper, one, other, **metadata):
    rules = dict(variations={"plural": {"one": unit(one), "other": unit(other)}}, **metadata)
    return dict(unit(wrapper), substitutions={"count": rules})


class PluralBinding(unittest.TestCase):
    def setUp(self):
        from test_workflow import Workflow
        self.app = Workflow()
        self.addCleanup(self.app.doCleanups)
        self.app.setUp()

    def test_legacy_rejects_folder_as_count_and_accepts_absolute_count_slot(self):
        app = self.app
        app.write("en.lproj/Localizable.stringsdict",
                  legacy("Folder %d: %#@count@", "%d file", "%d files").decode())
        target = app.write("de.lproj/Localizable.stringsdict",
                           legacy("Ordner %1$d: %2$#@count@", "%d Foto", "%d Fotos").decode())
        app.call("scan", "--mode", "translate", "--source", "en")
        wrapper, one, other = app.items()
        self.assertEqual((one["arg_num"], other["arg_num"]), (2, 2))
        data = target.read_bytes()
        self.assertIn("Invalid proposal", app.record([decision(one, "%1$d Datei")], status=2))
        self.assertEqual(target.read_bytes(), data)
        app.review([decision(wrapper), decision(one, "%2$d Datei"), decision(other, "%2$d Dateien")])
        app.call("report", status=1)
        self.assertEqual(app.call("apply", app.approve(), "--confirm")["applied"], 2)
        self.assertEqual(plistlib.loads(target.read_bytes())["folder"]["count"]["other"], "%2$d Dateien")
        app.call("scan", "--mode", "validate", "--source", "en")
        target.write_bytes(data.replace(b"%d Foto", b"%1$d Foto"))
        app.call("scan", "--mode", "validate", "--source", "en", status=1)
        for r in app.results():
            if r["variant"]:
                self.assertIn("placeholder", {f["category"] for f in r["findings"]})

    def test_catalog_binding_with_declared_and_inferred_positions(self):
        app = self.app
        strings = {}
        for name, metadata in (("typed", {"formatSpecifier": "d"}), ("untyped", {}),
                               ("declared", {"formatSpecifier": "d", "argNum": 2})):
            en = localization("Folder %1$d: %2$#@count@", "%2$d file", "%d files", **metadata)
            for case, number in (("wrong", "%1$d"), ("right", "%2$d"), ("implicit", "%d")):
                de = localization("%2$#@count@ in Ordner %1$d", "Eine Datei", number + " Dateien", **metadata)
                strings[name + "." + case] = {"localizations": {"en": en, "de": de}}
        app.write("Localizable.xcstrings", catalog(strings))
        app.call("scan", "--mode", "validate", status=1)
        rows = app.results()
        self.assertEqual(len(rows), 27)
        self.assertEqual({r["key"] for r in rows if any(f["severity"] == "blocker" for f in r["findings"])},
                         {"typed.wrong", "untyped.wrong", "declared.wrong"})
        self.assertEqual({r["arg_num"] for r in rows if r["variant"]}, {2})
        self.assertEqual(len([r for r in rows if r["variant"][-1:] == ["one"] and
                              any(f["category"] == "plural-count" for f in r["findings"])]), 9)

    def test_reorder_multiple_substitutions_and_restore_spelled_out_count(self):
        self.assertEqual(checks.substitution_arguments("%*d %#@files@ / %#@folders@"), {"files": 3, "folders": 4})
        self.assertEqual(checks.substitution_arguments("%2$#@items@, %1$@, %2$#@items@"), {"items": 2})
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            checks.substitution_arguments("%#@items@ / %#@items@")
        for src, dst in [("%d of %d files", "%2$d von %3$d Dateien"), ("One file", "%2$d Datei")]:
            issues = checks.check(src, dst, "de-DE", plural=True, plural_arg_num=2, plural_other="%d files")
            self.assertFalse(any(f[1] == "blocker" for f in issues), issues)
            broken = checks.check(src, dst.replace("%2$", "%1$"), "de-DE",
                                  plural=True, plural_arg_num=2, plural_other="%d files")
            self.assertIn(("placeholder", "blocker"), [f[:2] for f in broken])
        self.assertTrue(checks.check_variant("%1$d / %3$d", "d", 2))
        self.assertTrue(checks.check_variant("%1$d", None, 2))

    def test_single_count_rejects_additional_arguments(self):
        self.assertEqual(checks.single_count_type("Days: %lld"), "lld")
        self.assertEqual(checks.single_count_type("%1$02d %%"), "d")
        for value in ("%d %@", "%d {name}", "%1$d of %1$d", "%*d", "%.*f", "%2$d", "%@", "Days"):
            with self.subTest(value=value):
                self.assertIsNone(checks.single_count_type(value))

    def test_spelled_count_can_retain_another_argument(self):
        app = self.app
        meta = dict(formatSpecifier="lld", argNum=2)
        en = localization("%#@count@", "One file by %1$@", "%2$lld files by %1$@", **meta)
        de = localization("%#@count@", "Eine Datei von %1$@", "%2$lld Dateien von %1$@", **meta)
        app.write("App.xcstrings", catalog({"files": {"localizations": {"en": en, "de": de}}}))
        app.call("scan")
        one = next(r for r in app.items() if r["variant"][-1:] == ["one"])
        for invalid in ("Eine Datei", "Eine Datei von %3$@", "%2$lld Datei", "%2$d Datei von %1$@"):
            self.assertIn("Invalid proposal", app.record([decision(one, invalid)], status=2))
        app.review([decision(one, "%2$lld Datei von %1$@")])
        app.call("report", status=1)
        app.call("apply", app.approve(), "--confirm")
        app.call("scan", "--mode", "validate")

    def test_spelled_count_retains_numbered_folder_only_with_sibling_evidence(self):
        meta = dict(formatSpecifier="lld", argNum=2)
        en = localization("%#@count@", "One file in folder %1$d", "%2$lld files in folder %1$d", **meta)
        de = localization("%#@count@", "Eine Datei in Ordner %1$d", "%2$lld Dateien in Ordner %1$d", **meta)
        self.app.write("App.xcstrings", catalog({"files": {"localizations": {"en": en, "de": de}}}))
        self.app.call("scan")
        one = next(r for r in self.app.items() if r["variant"][-1:] == ["one"])
        self.assertIn("Invalid proposal", self.app.record([decision(one, "Eine Datei in Ordner %3$d")], status=2))
        self.app.review([decision(one, "%2$lld Datei in Ordner %1$d")])
        self.assertTrue(checks.check_variant("%1$d", "lld", 2, other="%2$lld Dateien"))

    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("clang"), "Needs macOS Foundation and clang")
    def test_native_count_is_the_second_argument(self):
        # Verify the exact values Foundation displays, including the rejected translation.
        folder = self.app.root / "de.lproj"
        folder.mkdir()
        cases = {}
        for key, spec in (("implicit", "%d"), ("absolute", "%2$d"), ("wrong", "%1$d")):
            data = legacy("Ordner %1$d: %2$#@count@", spec + " Datei", spec + " Dateien")
            cases[key] = plistlib.loads(data)["folder"]
        (folder / "Localizable.stringsdict").write_bytes(plistlib.dumps(cases))
        binary = folder.parent / "render"
        program = r'''
#import <Foundation/Foundation.h>
int main(int argc, char **argv) {
    @autoreleasepool {
        NSBundle *bundle = [NSBundle bundleWithPath:[NSString stringWithUTF8String:argv[1]]];
        NSLocale *locale = [NSLocale localeWithLocaleIdentifier:@"de_DE"];
        for (NSString *key in @[@"implicit", @"absolute", @"wrong"]) {
            NSString *fmt = [bundle localizedStringForKey:key value:@"MISSING" table:@"Localizable"];
            NSString *result = [[NSString alloc] initWithFormat:fmt locale:locale, 14, 2];
            puts(result.UTF8String);
        }
    }
}
'''
        subprocess.run(["clang", "-framework", "Foundation", "-x", "objective-c", "-", "-o", binary],
                       text=True, input=program, check=True)
        lines = subprocess.check_output([binary, folder.resolve()], text=True).splitlines()
        self.assertEqual(lines, ["Ordner 14: 2 Dateien", "Ordner 14: 2 Dateien", "Ordner 14: 14 Dateien"])
