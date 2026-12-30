"""Lossless native adapter checks, including Xcode and plutil where available."""

import codecs
import json
import plistlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins/mobile-localization/scripts"))
import apple


CATALOG = Path("Products.xcstrings")
TABLE = Path("App/ru.lproj/Products.strings")
PLURALS = TABLE.with_suffix(".stringsdict")


def unit(text, state="translated"):
    return {"stringUnit": {"value": text, "state": state}}


def catalog(strings, **options):
    return json.dumps({"sourceLanguage": "en", "strings": strings, "version": "1.0"},
                      ensure_ascii=False, **options).encode()


def plural_data():
    return plistlib.dumps({
        "homes": {
            "NSStringLocalizedFormatKey": "Found %1$#@homes@",
            "homes": {
                "NSStringFormatSpecTypeKey": "NSStringPluralRuleType",
                "NSStringFormatValueTypeKey": "lld",
                "other": "%lld дома",
                "one": "%lld дом",
                "zero": "Нет домов",
            },
        },
    }).replace(b"<key>homes</key>", b"<!-- Homes card -->\n\t<key>homes</key>", 1)


def count_catalog():
    return catalog({
        "Skip": {},
        "Homes": {"localizations": {"en": {
            **unit("Found %#@homes@"),
            "substitutions": {"homes": {
                "argNum": 1, "formatSpecifier": "lld",
                "variations": {"plural": {"one": unit("%lld home"), "other": unit("%lld homes")}},
            }},
        }}},
    }, indent=2, separators=(",", " : "))


def count_changes():
    return {
        ("ru", "Skip", ()): "Пропустить",
        ("es-ES", "Skip", ()): "Omitir",
        ("ru", "Homes", ()): "Найдено %#@homes@",
        **{("ru", "Homes", ("substitution", "homes", "plural", case)): "%lld " + noun
           for case, noun in [("one", "дом"), ("few", "дома"), ("many", "домов"), ("other", "дома")]},
    }


def reordered_catalog():
    def wrapper(text, one, other):
        return {**unit(text), "substitutions": {"photos": {
            "argNum": 2, "formatSpecifier": "lld",
            "variations": {"plural": {"one": unit(one), "other": unit(other)}},
        }}}

    return catalog({"photos": {"localizations": {
        "en": wrapper("%@ has %#@photos@", "%lld photo", "%lld photos"),
        "de": wrapper("%#@photos@ für %1$@", "%lld Foto", "%lld Fotos"),
    }}})


class CatalogTests(unittest.TestCase):
    def test_patch_one_value_preserves_unknown_metadata_and_state(self):
        raw = codecs.BOM_UTF8 + catalog({
            "product.name": {"comment": "Title with 💬", "future": [{"x": "Old"}],
                             "localizations": {"en": unit("Old"), "ru": unit("Old", "needs_review")}},
        }, indent=2).replace(b"\n", b"\r\n")
        doc = apple.parse(CATALOG, raw)
        key = ("ru", "product.name", ())
        self.assertEqual(doc.source_language, "en")
        self.assertEqual(doc.entries[key].comment, "Title with 💬")
        self.assertEqual(doc.entries[key].state, "needs_review")
        self.assertEqual(doc.render({key: "Old"}), raw)
        value = 'Город\n"👐"'
        pos = raw.rindex(b'"Old"')
        self.assertEqual(doc.render({key: value}),
                         raw[:pos] + json.dumps(value, ensure_ascii=False).encode() + raw[pos + 5:])

    def test_missing_locales_and_substitutions_share_insertions(self):
        raw = count_catalog()
        doc = apple.parse(CATALOG, raw)
        self.assertTrue(doc.entries["en", "Skip", ()].implicit)
        changes = count_changes()
        patched = doc.render(changes)
        self.assertEqual(doc.render(dict(reversed(list(changes.items())))), patched)
        after = apple.parse(CATALOG, patched)
        for key, value in changes.items():
            self.assertEqual(after.entries[key].value, value)
            self.assertEqual(after.entries[key].state, "machine_translated")
        child = after.entries["ru", "Homes", ("substitution", "homes", "plural", "few")]
        self.assertEqual((child.arg_num, child.value_type), (1, "lld"))
        self.assertIn(b'"state" : "machine_translated"', patched)
        self.assertEqual(after.render(changes), patched)
        del changes["ru", "Homes", ()]
        with self.assertRaises(ValueError):
            doc.render(changes)

    def test_device_plural_path_and_sibling(self):
        tree = {"variations": {"device": {
            "iphone": {"variations": {"plural": {"one": unit("%d дом"), "other": unit("%d домов")}}},
            "other": unit("Дома"),
        }}}
        raw = catalog({"homes": {"localizations": {"ru": tree}}})
        path = ("device", "iphone", "plural")
        doc = apple.parse(CATALOG, raw)
        edits = {("ru", "homes", path + (case,)): "%d дома" for case in ("few", "other")}
        after = apple.parse(CATALOG, doc.render(edits))
        self.assertEqual(after.entries["ru", "homes", ("device", "other")].value, "Дома")
        self.assertEqual(after.entries["ru", "homes", path + ("few",)].value, "%d дома")

    def test_device_fallback_and_plural_cases_are_terminal(self):
        devices = {"variations": {"device": {"iphone": unit("%lld photo"), "other": unit("%lld photo")}}}
        plurals = {"variations": {"plural": {"one": unit("%lld photo"), "other": unit("%lld photos")}}}
        for node in ({"variations": {"plural": {"one": devices, "other": unit("%lld photos")}}},
                     {"variations": {"device": {"iphone": unit("%lld photos"), "other": plurals}}}):
            with self.subTest(node=node), self.assertRaisesRegex(ValueError, "Cannot further vary"):
                apple.parse(CATALOG, catalog({"photos": {"localizations": {"en": node}}}))

    def test_device_insertions_require_a_supported_selector_and_fallback(self):
        doc = apple.parse(CATALOG, catalog({"Save": {}}))
        changes = {("de", "Save", ("device", "iphone")): "Auf iPhone speichern"}
        with self.assertRaisesRegex(ValueError, "device fallback"):
            doc.render(changes)
        changes["de", "Save", ("device", "other")] = "Speichern"
        data = doc.render(changes)
        self.assertEqual(apple.parse(CATALOG, data).entries["de", "Save", ("device", "other")].value,
                         "Speichern")
        with self.assertRaisesRegex(ValueError, "Unsupported device"):
            apple.parse(CATALOG, data.replace(b"iphone", b"iphnoe"))

    def test_plural_count_requires_a_numeric_argument_or_declared_type(self):
        def plural(other):
            return {"variations": {"plural": {"one": unit("One item"), "other": unit(other)}}}

        for locales in ({"en": plural("Items")}, {"en": plural("%@ items")}, {"en": plural("%%d items")},
                        {"de": plural("Mehrere Artikel")}, {"en": unit("Items"), "de": plural("Artikel")}):
            with self.subTest(locales=locales), self.assertRaisesRegex(ValueError, "numeric plural argument"):
                apple.parse(CATALOG, catalog({"%lld items": {"localizations": locales}}))
        for source in (unit("%lld items"), plural("%2$lld items")):
            locales = {"de": plural("Mehrere Artikel"), "en": source}
            raw = catalog({"items": {"localizations": locales}})
            self.assertEqual(apple.parse(CATALOG, raw).render({}), raw)
        wrapper = {**unit("%#@items@"), "substitutions": {
            "items": {**plural("Several items"), "argNum": 1, "formatSpecifier": "lld"},
        }}
        raw = catalog({"items": {"localizations": {"en": wrapper}}})
        self.assertEqual(apple.parse(CATALOG, raw).render({}), raw)

    def test_plural_count_inference_requires_an_unambiguous_argument(self):
        def plural(value):
            return {"variations": {"plural": {"one": unit("Ein Artikel"), "other": unit(value)}}}

        for value, error in [("%lld und %d", "Multiple numeric"), ("%1$02d %1$03d", "Multiple numeric"),
                             ("%1$d %2$d", "Unsupported ambiguous"), ("%*d", "Cannot infer")]:
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, error):
                apple.parse(CATALOG, catalog({"items": {"localizations": {"de": plural(value)}}}))
        locales = {"en": unit("%d in %lld"), "de": plural("Mehrere Artikel")}
        with self.assertRaisesRegex(ValueError, "Multiple numeric"):
            apple.parse(CATALOG, catalog({"items": {"localizations": locales}}))
        for value in ("%1$d %1$d", "%1$@ %2$02d"):
            raw = catalog({"items": {"localizations": {"de": plural(value)}}})
            self.assertEqual(apple.parse(CATALOG, raw).render({}), raw)
        wrapper = {**unit("%#@items@"), "substitutions": {
            "items": {**plural("%1$d von %2$d"), "argNum": 2},
        }}
        raw = catalog({"items": {"localizations": {"de": wrapper}}})
        self.assertEqual(apple.parse(CATALOG, raw).render({}), raw)

    def test_substitution_bindings_preserve_wrapper_spelling(self):
        raw = reordered_catalog()
        doc = apple.parse(CATALOG, raw)
        key = ("de", "photos", ())
        self.assertEqual(doc.entries[key].substitution_args, {"photos": 2})
        self.assertEqual(doc.entries[key].value, "%#@photos@ für %1$@")
        self.assertEqual(doc.render({key: "%#@photos@ für %1$@"}), raw)
        self.assertEqual(doc.render({key: "%#@photos@ von %1$@"}), raw.replace("für".encode(), b"von"))

    def test_new_plural_group_requires_fallback_in_same_edit(self):
        doc = apple.parse(CATALOG, catalog({"%d homes": {}}))
        changes = {("de", "%d homes", ("plural", "one")): "%d Haus"}
        with self.assertRaisesRegex(ValueError, "fallback"):
            doc.render(changes)
        changes["de", "%d homes", ("plural", "other")] = "%d Häuser"
        self.assertIn(("de", "%d homes", ("plural", "other")), apple.parse(CATALOG, doc.render(changes)).entries)

    def test_protected_keys_cannot_be_edited_or_created(self):
        doc = apple.parse(CATALOG, catalog({
            "Skip": {}, "old": {"extractionState": "stale"}, "brand": {"shouldTranslate": False},
        }))
        self.assertTrue(doc.entries["en", "old", ()].stale)
        self.assertFalse(doc.entries["en", "brand", ()].translatable)
        for locale, key in [("en", "Skip"), ("ru", "old"), ("de", "brand"), ("es", "invented")]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                doc.render({(locale, key, ()): "X"})

    def test_equivalent_catalog_keys_collide_but_original_spelling_survives(self):
        composed, decomposed = "é", "e\u0301"
        with self.assertRaisesRegex(ValueError, "Duplicate catalog key"):
            apple.parse(CATALOG, catalog({composed: {}, decomposed: {}}))
        raw = catalog({decomposed: {"localizations": {"de": unit("Alt")}}})
        doc = apple.parse(CATALOG, raw)
        self.assertEqual(doc.render({("de", decomposed, ()): "Neu"}), raw.replace(b"Alt", b"Neu"))

    def test_bad_catalog(self):
        bad = [
            b'{"a":{},"\\u0061":{}}',
            b'{"sourceLanguage":"en","strings":{},"version":NaN}',
            b'{"sourceLanguage":"en","strings":{}}',
            catalog({"key": {"localizations": {"ru": {"stringUnit": {"value": "No state"}}}}}),
            catalog({"key": {"localizations": {"de": {"variations": {"plural": {"some": unit("X")}}}}}}),
            catalog({"key": {"localizations": {"pt-BR": unit("%#@absent@")}}}),
            catalog({"key": {"isCommentAutoGenerated": "true"}}),
            catalog({"key\x00suffix": {}}),
            catalog({"key": {"localizations": {"de": unit("A\x00B")}}}),
            catalog({"key": {"localizations": {"en": unit("OK")}}}).replace(b'"OK"', b'"\\uD800"'),
            count_catalog().replace(b'"argNum" : 1', b'"argNum" : true'),
        ]
        for raw in bad:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                apple.parse(CATALOG, raw)


class LegacyTests(unittest.TestCase):
    def test_openstep_whitespace_and_line_comment_boundaries(self):
        raw = '// A\u2028"a" = "A\u00a0B"; // B\u2029"b" = "C\\\r\nD";'.encode()
        doc = apple.parse(TABLE, raw)
        self.assertEqual(doc.entries["ru", "a", ()], apple.Leaf("A\u00a0B", "A"))
        self.assertEqual(doc.entries["ru", "b", ()], apple.Leaf("C\r\nD", "B"))
        self.assertEqual(doc.render({("ru", "b", ()): "E"}), raw.replace(b"C\\\r\nD", b"E"))
        with self.assertRaisesRegex(ValueError, "Invalid .strings syntax"):
            apple.parse(TABLE, '"a"\u00a0= "A";'.encode())

    def test_comments_escapes_encoding_and_append(self):
        text = ('/* Title ∞ */\r\n"draft"  = "\\UD83D\\UDE00\\nA\\"B";\r\n'
                '// Keep other escapes\r\n"ok"   =   "\\117K";')
        for bom, codec in [(b"", "utf-8"), (codecs.BOM_UTF8, "utf-8"),
                           (codecs.BOM_UTF16_LE, "utf-16-le"), (codecs.BOM_UTF16_BE, "utf-16-be")]:
            with self.subTest(codec=codec, bom=bom):
                raw = bom + text.encode(codec)
                doc = apple.parse(TABLE, raw)
                self.assertEqual(doc.entries["ru", "draft", ()], apple.Leaf('😀\nA"B', "Title ∞"))
                self.assertEqual(doc.entries["ru", "ok", ()].value, "OK")
                expected = text.replace('\\UD83D\\UDE00\\nA\\"B', '👐\\nМир') + '\r\n"new" = "Ещё";\r\n'
                edits = {("ru", "draft", ()): "👐\nМир", ("ru", "new", ()): "Ещё"}
                self.assertEqual(doc.render(edits), bom + expected.encode(codec))

    def test_new_table_and_invalid_grammar(self):
        empty = apple.parse(TABLE, b"")
        self.assertEqual(empty.render({("ru", "ok", ()): "Да"}), '"ok" = "Да";\n'.encode())
        for data in [b'"x"="x";"\\U0078"="y";', b'"x"="y"', b'"x"="\\x41";', b'/* unclosed',
                     b'"a"="unterminated', b'"k"="v"; trailing', b'"x" = "\\UD800";']:
            with self.subTest(data=data), self.assertRaises(ValueError):
                apple.parse(TABLE, data)
        with self.assertRaises(ValueError):
            apple.parse(Path("Products.strings"), b'""="";')
        with self.assertRaises(ValueError):
            empty.render({("de", "ok", ()): "Ja"})

    def test_xml_strings_bom_empty_and_spacing(self):
        text = ('<?xml version="1.0" encoding="UTF-16"?><plist><dict>'
                '<key>👐</key><string/><key>x</key><string >A &amp; B</string></dict></plist>')
        doc = apple.parse(TABLE, text.encode("utf-16"))
        result = doc.render({("ru", "👐", ()): "Привет", ("ru", "x", ()): "А < В"})
        expected = text.replace("<string/>", "<string>Привет</string>").replace("A &amp; B", "А &lt; В")
        self.assertEqual(result, expected.encode("utf-16"))

    def test_xml_preserves_native_line_endings_in_keys_and_values(self):
        text = ('<plist><dict><key>👐\r\nkey</key><string>A\r\nB\rC&#10;D</string>'
                '<key>👐\nkey</key><string>Line</string></dict></plist>')
        for encoding in ("utf-8", "utf-16"):
            raw = text.encode(encoding)
            doc = apple.parse(TABLE, raw)
            self.assertEqual(doc.entries["ru", "👐\r\nkey", ()].value, "A\r\nB\rC\nD")
            result = doc.render({("ru", "👐\nkey", ()): "Test"})
            self.assertEqual(result, text.replace("Line", "Test").encode(encoding))

    def test_xml_plural_value_only(self):
        raw = plural_data()
        doc = apple.parse(PLURALS, raw)
        self.assertEqual(doc.entries["ru", "homes", ()].comment, "Homes card")
        identity = ("ru", "homes", ("substitution", "homes", "plural", "other"))
        self.assertEqual(doc.entries[identity].value_type, "lld")
        patched = doc.render({identity: "%lld дома & квартиры"})
        self.assertEqual(patched, raw.replace("дома".encode(), "дома &amp; квартиры".encode()))

    def test_insert_plural_categories_preserves_variable_metadata_and_comments(self):
        raw = plural_data().replace(b"</dict>", b"<!-- end -->\n\t\t</dict>", 1)
        doc = apple.parse(PLURALS, raw)
        updates = {("ru", "homes", ("substitution", "homes", "plural", case)): value
                   for case, value in [("few", "%lld дома"), ("many", "%lld домов"), ("zero", "Нет жилья")]}
        result = doc.render(updates)
        self.assertIn(b"<!-- end -->", result)
        self.assertIn(b"\n\t\t\t<key>few</key>", result)
        self.assertEqual(plistlib.loads(result)["homes"]["homes"],
                         dict(plistlib.loads(raw)["homes"]["homes"], few="%lld дома",
                              many="%lld домов", zero="Нет жилья"))
        with self.assertRaises(ValueError):
            doc.render({("ru", "missing", ("substitution", "homes", "plural", "few")): "A"})

    def test_xml_invalid_inputs(self):
        raw = plural_data()
        for bad in [
            raw.replace(b"other", b"one"), raw.replace(b"other", b"few"),
            raw.replace(b"#@homes@", b"#@else@"), raw.replace(b"lld", b"@"),
            raw.replace(b"<string>lld", b"<string><!--note-->lld"),
            raw.replace(b"UTF-8", b"UTF-16"),
            raw.replace(b"<dict>", "<dict>\u00a0".encode(), 1),
            b'<!DOCTYPE plist [<!ENTITY x "x">]><plist><dict/></plist>',
            plistlib.dumps({"x": "y"}, fmt=plistlib.FMT_BINARY),
        ]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                apple.parse(PLURALS, bad)


@unittest.skipUnless(sys.platform == "darwin", "Requires macOS")
class PlatformTests(unittest.TestCase):
    def test_decoded_legacy_entries_match_plutil(self):
        for raw in ['// Note\u2028"k"="A\\\r\nB";'.encode(),
                    b'<plist><dict><key>k\r\n</key><string>A\r\nB&#10;C</string></dict></plist>']:
            with self.subTest(raw=raw):
                native = subprocess.run(["plutil", "-convert", "binary1", "-o", "-", "-"],
                                        input=raw, capture_output=True, check=True)
                entries = apple.parse(TABLE, raw).entries
                self.assertEqual({key: leaf.value for (_, key, _), leaf in entries.items()},
                                 plistlib.loads(native.stdout))

    def test_plutil_on_output(self):
        for path, raw, changes in [
            (TABLE, b"", {("ru", "message", ()): 'Файл "👐"\nсохранён'}),
            (PLURALS, plural_data(), {("ru", "homes", ()): "Найдено %1$#@homes@"}),
        ]:
            with self.subTest(table=path):
                data = apple.parse(path, raw).render(changes)
                subprocess.run(["plutil", "-lint", "-s", "-"], input=data, check=True)

    def test_xcode_compiles_catalog_and_substitutions(self):
        if not shutil.which("xcrun") or subprocess.run(
                ["xcrun", "--find", "xcstringstool"], capture_output=True).returncode:
            self.skipTest("Select an Xcode toolchain with xcstringstool")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / CATALOG
            path.write_bytes(apple.parse(path, count_catalog()).render(count_changes()))
            subprocess.run(["xcrun", "xcstringstool", "compile", str(path),
                            "--output-directory", tmp], check=True)
            data = plistlib.loads((Path(tmp) / "ru.lproj/Products.stringsdict").read_bytes())
            self.assertEqual(data["Homes"]["homes"]["few"], "%lld дома")
            self.assertEqual(data["Homes"]["homes"]["NSStringFormatValueTypeKey"], "lld")
            path.write_bytes(apple.parse(path, reordered_catalog()).render({
                ("de", "photos", ()): "%#@photos@ von %1$@"}))
            subprocess.run(["xcrun", "xcstringstool", "compile", str(path),
                            "--output-directory", tmp], check=True)
            data = plistlib.loads((Path(tmp) / "de.lproj/Products.stringsdict").read_bytes())
            self.assertEqual(data["photos"]["NSStringLocalizedFormatKey"], "%2$#@photos@ von %1$@")


if __name__ == "__main__":
    unittest.main()
