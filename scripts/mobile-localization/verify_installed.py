"""Opt-in local Codex installation and 20,000-unit resume check. No language calls."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]


class InstalledPlugin(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Mobile Localization verification ")
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.project = self.home / "Scale fixture"
        self.project.mkdir()
        self.env = dict(os.environ, CODEX_HOME=str(self.home))

    def command(self, *args, status=0):
        proc = subprocess.run(args, text=True, capture_output=True, env=self.env, cwd=self.home)
        self.assertEqual(proc.returncode, status, proc.stderr + proc.stdout[:300])
        return proc.stderr if status == 2 else json.loads(proc.stdout)

    def cli(self, action, *args, status=0):
        return self.command(sys.executable, "-B", self.script, action, self.project, *args, status=status)

    def scan(self, open_count):
        start = time.monotonic()
        result = self.cli("scan", "--batch-size", "100")
        self.assertEqual(sum(c["unconfirmed"] for c in result["counts"].values()), open_count)
        self.assertEqual(sum(c["units"] for c in result["counts"].values()), 20000)
        print(f"Scan in {time.monotonic() - start:.2f} s, {open_count} open")

    def record(self, items):
        data = [dict(id=r["id"], fingerprint=r["fingerprint"], verdict="keep", proposed=None,
                     category="meaning", severity="none", risk="routine", review="self",
                     assessed=r["current"], evidence="Synthetic fixture", reason="Exercise persistence")
                for r in items]
        path = self.home / "synthetic.json"
        path.write_text(json.dumps(data))
        self.assertEqual(self.cli("record", path)["recorded"], len(items))

    def test_installed_resume(self):
        self.command("codex", "plugin", "marketplace", "add", ROOT, "--json")
        installed = self.command("codex", "plugin", "add", "mobile-localization@imaslou-agent-kit", "--json")
        plugin = Path(installed["installedPath"])
        self.assertTrue(plugin.resolve().is_relative_to(self.home))
        source = ROOT / "plugins/mobile-localization"
        for path in source.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                self.assertEqual((plugin / path.relative_to(source)).read_bytes(), path.read_bytes(), str(path))
        self.script = plugin / "scripts/localize.py"
        texts = {"en": "Open %@", "fr": "Ouvrir %@", "de": "%@ öffnen", "ru": "Открыть %@",
                 "es": "Abrir %@", "pt-BR": "Abrir %@"}
        strings = {f"screen{i // 100:02d}.item{i:04d}": {"localizations": {
            tag: {"stringUnit": {"state": "translated", "value": v}} for tag, v in texts.items()
        }} for i in range(4000)}
        catalog = dict(sourceLanguage="en", version="1.0", strings=strings)
        path = self.project / "App.xcstrings"
        path.write_text(json.dumps(catalog))
        self.scan(20000)
        first = self.cli("packet")["items"]
        self.record(first[:37])
        self.scan(19963)
        self.assertEqual(self.cli("packet")["items"], first[37:])
        for _ in range(200):
            self.record(self.cli("packet")["items"])
        self.scan(0)
        self.assertEqual(self.cli("report")["gate"], "incomplete")
        key = next(iter(strings))
        strings[key]["localizations"]["en"]["stringUnit"]["value"] = "Reopen %@"
        path.write_text(json.dumps(catalog))
        self.assertIn("Rescan", self.cli("report", status=2))
        self.scan(5)
        rows = [self.cli("packet", "--batch", str(i))["items"][0] for i in range(1, 6)]
        self.assertEqual({r["key"] for r in rows}, {key})
        self.assertEqual({r["locale"] for r in rows}, set(texts) - {"en"})


if __name__ == "__main__":
    unittest.main()
