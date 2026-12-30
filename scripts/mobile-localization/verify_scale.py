"""Opt-in CLI benchmark on disposable data. All decisions are protocol simulations."""

from collections import Counter
from contextlib import closing
import json
import sqlite3
import time
import unittest

from test_workflow import catalog, unit


LABELS = {"ru": "Файлы", "en": "Files", "de": "Dateien", "fr": "Fichiers", "es": "Archivos", "pt-BR": "Arquivos"}
NOUNS = {"ru": ("файл", "файла", "файлов", "файла"), "en": ("file", "files"), "de": ("Datei", "Dateien"),
         "fr": ("fichier", "fichiers"), "es": ("archivo", "archivos"), "pt-BR": ("arquivo", "arquivos")}


def fixture():
    strings, counts = {}, Counter()

    def form(locale, text):
        counts["forms"] += 1
        counts["named_forms"] += "(" in text
        counts["arguments"] += text.count("(")
        counts["positional_forms"] += "$" in text
        node = unit(text)
        if locale not in ("ru", "en"):
            node["stringUnit"]["state"] = "machine_translated"
        return node

    for i in range(3678):
        entries = {}
        for locale, label in LABELS.items():
            suffix = ""
            if i < 1638:
                suffix = " %(first)lld / %(total)lld"
                if i < 206:
                    suffix += " %(name)@"
                if i < 49 and locale == "en":
                    suffix = " %3$(name)@ %1$(first)lld / %2$(total)lld"
            entries[locale] = form(locale, label + suffix)
        strings[f"row{i:04d}"] = {"localizations": entries}
    for i in range(16):
        entries = {}
        for locale, nouns in NOUNS.items():
            categories = ("one", "few", "many", "other") if locale == "ru" else ("one", "other")
            forms = {case: form(locale, "%(count)lld " + noun) for case, noun in zip(categories, nouns)}
            entries[locale] = {"variations": {"plural": forms}}
        strings[f"plural{i:02d}"] = {"localizations": entries}
    return catalog(strings, "ru"), counts


class Scale(unittest.TestCase):
    def setUp(self):
        from test_workflow import Workflow
        self.app = Workflow()
        self.addCleanup(self.app.doCleanups)
        self.app.setUp()
        self.elapsed, self.calls = Counter(), Counter()
        self.db = self.app.work / "run.sqlite"

    def measure(self, label, action, *args, stdin=None):
        start = time.monotonic()
        result = self.app.call(action, *args, "--task", "scale", stdin=stdin)
        seconds = time.monotonic() - start
        if not self.calls[label]:
            size = sum(p.stat().st_size for p in self.app.work.iterdir()) if self.app.work.exists() else 0
            print(f"{label:16} {seconds:8.3f} {(self.db.stat().st_size if self.db.exists() else 0):12} {size:12}", flush=True)
        self.elapsed[label] += seconds
        self.calls[label] += 1
        return result

    def test_six_locales(self):
        print("Synthetic CLI simulation only. No human or model reviewed these strings.", flush=True)
        data, counts = fixture()
        self.assertEqual(len(data["strings"]), 3694)
        self.assertEqual(counts, {"forms": 22292, "named_forms": 10052, "arguments": 21116, "positional_forms": 49})
        path = self.app.write("App.xcstrings", data)
        original = path.read_bytes()
        print(f"3694 keys, {dict(counts)}, {len(original)} catalog bytes")
        print("First call        seconds SQLite bytes   work bytes")
        scope = ("--depth", "full", "--batch-size", "100")
        discovery = self.measure("discovery", "scan", *scope, "--preview", "--inline")
        self.assertFalse(self.app.work.exists())
        self.assertEqual(discovery["resources"], ["App.xcstrings"])
        initial = self.measure("scan", "scan", *scope)
        self.assertEqual({tag: c["unconfirmed"] for tag, c in initial["counts"].items()},
                         {tag: 3710 for tag in LABELS if tag != "ru"})
        seen = set()
        while len(seen) < 18550:
            packet = self.measure("packet", "packet")
            self.assertTrue(packet["items"])
            blind = self.measure("neutral", "packet", "--batch", str(packet["batch"]), "--blind")
            issued = {r["id"]: r for r in blind["items"]}
            self.assertEqual(len(issued), len(packet["items"]))
            answers = []
            for row in packet["items"]:
                uid = row["id"]
                self.assertNotIn(uid, seen)
                seen.add(uid)
                self.assertEqual(issued[uid]["candidate"], row["current"])
                answers.append(dict(id=uid, fingerprint=row["fingerprint"], review_id=issued[uid]["review_id"],
                                    verdict="keep", proposed=None, assessed=row["current"], category="meaning",
                                    severity="none", risk="routine", review="independent", isolation="confirmed",
                                    author="synthetic-writer", reviewer="synthetic-reader",
                                    reason="Exercise exact handoff", evidence="Protocol simulation only"))
            response = json.dumps(answers, ensure_ascii=False)
            self.assertEqual(self.measure("record", "record", "-", stdin=response)["recorded"], len(answers))
            if self.calls["record"] == 1:
                self.assertEqual(self.measure("replay", "record", "-", stdin=response)["recorded"], 0)
        self.assertEqual(len(seen), 18550)
        report = self.measure("report", "report")
        self.assertTrue(report["finished"])
        self.assertEqual({p.name for p in self.app.work.iterdir()},
                         {"owner", "run.sqlite", "report.md", "report.json", "results.jsonl"})
        storage = report["storage"]
        self.assertEqual(storage["remaining_bytes"], sum(p.stat().st_size for p in self.app.work.iterdir()))
        self.assertEqual(storage["created_bytes"] - storage["removed_bytes"], storage["remaining_bytes"])
        print(f"Final workspace · {storage}", flush=True)
        resumed = self.measure("rescan", "scan", *scope)
        self.assertEqual(report["counts"], resumed["counts"])
        self.assertEqual(sum(c["reviewed"] for c in resumed["counts"].values()), len(seen))
        self.assertIsNone(resumed["next_batch"])
        self.assertEqual(self.app.call("packet", "--task", "scale")["items"], [])
        self.assertEqual(path.read_bytes(), original)
        with closing(sqlite3.connect(self.db.as_uri() + "?mode=ro", uri=True)) as db:
            self.assertEqual({r[0] for r in db.execute("SELECT id FROM decisions")}, seen)
            events, = db.execute("SELECT count(*) FROM log WHERE event='decision'").fetchone()
            self.assertEqual(events, len(seen))
            self.assertEqual(db.execute("SELECT count(*) FROM candidate_wrappers").fetchone()[0], 0)
        print(f"{len(seen)} unique IDs, {events} stored decisions, no new packet on rescan")
        for label in ("packet", "neutral", "record"):
            print(f"{label} totals · {self.calls[label]} calls · {self.elapsed[label]:.3f} s")
        # A status change, a shared source edit and one local correction in the same file.
        entries = data["strings"]
        entries["row0000"]["localizations"]["fr"]["stringUnit"]["state"] = "needs_review"
        entries["row2000"]["localizations"]["ru"] = unit("Все файлы")
        entries["row2001"]["localizations"]["en"] = unit("Recent files")
        self.app.write("App.xcstrings", data)
        self.measure("delta scan", "scan", *scope)
        with (self.app.work / "results.jsonl").open(encoding="utf-8") as stream:
            opened = {(r["locale"], r["key"]) for r in map(json.loads, stream) if r["status"] == "unreviewed"}
        self.assertEqual(opened, {(tag, "row2000") for tag in LABELS if tag != "ru"} | {("en", "row2001")})
        print("Reopened five source-dependent pairs and one target, none for metadata alone.")


if __name__ == "__main__":
    unittest.main()
