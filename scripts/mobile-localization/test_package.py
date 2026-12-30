"""Check the installed surface and exercise the editorial fixture through discovery."""

from collections import defaultdict
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/mobile-localization"
SKILLS = {"audit", "ux-review", "translate", "localize-all", "validate", "apply"}
ROLES = {"copy-editor", "translator", "reviewer", "technical-qa", "adjudicator"}
LOCALES = {"ru-RU", "en-US", "fr-FR", "es-ES", "de-DE", "pt-BR"}


class Package(unittest.TestCase):
    def test_inventory_and_apply_grants(self):
        for host in (".claude-plugin", ".codex-plugin"):
            meta = json.loads((PLUGIN / host / "plugin.json").read_text())
            self.assertEqual(meta["name"], PLUGIN.name)
        for folder in (".claude-plugin", ".agents/plugins"):
            data = json.loads((ROOT / folder / "marketplace.json").read_text())
            entries = [item["source"] for item in data["plugins"] if item["name"] == PLUGIN.name]
            self.assertEqual(len(entries), 1)
            source = entries[0] if isinstance(entries[0], str) else entries[0]["path"]
            self.assertEqual((ROOT / source).resolve(), PLUGIN)
        self.assertEqual({p.parent.name for p in (PLUGIN / "skills").glob("*/SKILL.md")}, SKILLS)
        self.assertEqual({p.stem for p in (PLUGIN / "agents").glob("*.md")}, ROLES)
        self.assertEqual({p.stem for p in (PLUGIN / "references/locales").glob("*.md")}, LOCALES)
        for skill in SKILLS:
            path = PLUGIN / "skills" / skill
            _, grants, body = (path / "SKILL.md").read_text().split("---", 2)
            self.assertIn("commands.md#task-lifecycle", body)
            self.assertNotIn("  - Write\n", grants)
            self.assertEqual("localize.py apply " in grants, skill == "apply")
            self.assertEqual("localize.py import " in grants, skill == "localize-all")
            self.assertEqual("localize.py export " in grants, skill in {"localize-all", "audit", "translate"})
            self.assertNotIn("  - Bash\n", grants)
            self.assertTrue((path / "agents/openai.yaml").is_file())
        self.assertFalse((PLUGIN / "hooks").exists())
        for role in (PLUGIN / "agents").glob("*.md"):
            self.assertIn("\ntools: Read\n", role.read_text().split("---", 2)[1])

    def test_editorial_fixture_reaches_six_regional_profiles(self):
        # This verifies the actual agent inputs. Linguistic outcomes need a blind run.
        groups = defaultdict(list)
        for row in json.loads((Path(__file__).parent / "fixtures/editorial.json").read_text()):
            groups[row["locale"]].append(row)
        self.assertEqual(set(groups), LOCALES)
        for locale, cases in groups.items():
            with self.subTest(locale=locale), tempfile.TemporaryDirectory() as tmp:
                project = Path(tmp)
                source = "ru" if locale == "en-US" else "en"
                entries = {}
                for case in cases:
                    units = {source: case["source"], locale: case["current"]}
                    entries[case["key"]] = {"comment": case["context"], "localizations": {
                        tag: {"stringUnit": {"state": "translated", "value": text}} for tag, text in units.items()
                    }}
                data = {"sourceLanguage": source, "strings": entries, "version": "1.0"}
                path = project / "App.xcstrings"
                path.write_text(json.dumps(data))
                original = path.read_bytes()
                run = subprocess.run([sys.executable, "-B", PLUGIN / "scripts/localize.py", "scan", project,
                                      "--mode", "audit", "--depth", "full"], capture_output=True, text=True)
                self.assertEqual(run.returncode, 0, run.stderr + run.stdout)
                results = project / ".mobile-localization/results.jsonl"
                rows = {r["key"]: r for r in map(json.loads, results.read_text().splitlines())}
                self.assertEqual(len(rows), len(cases))
                for case in cases:
                    item = rows[case["key"]]
                    self.assertEqual((item["source"], item["current"], item["profile"], item["comment"]),
                                     (case["source"], case["current"], locale, case["context"]))
                    self.assertEqual(item["status"], "unreviewed")
                    self.assertNotIn("expected", item)
                self.assertEqual(original, path.read_bytes())


if __name__ == "__main__":
    unittest.main()
