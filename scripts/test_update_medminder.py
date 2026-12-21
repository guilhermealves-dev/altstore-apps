#!/usr/bin/env python3
"""Tests for update_medminder.py. Run: python3 scripts/test_update_medminder.py"""

import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "update_medminder.py"

# Facts of the real v1.0.8 release (published 2026-12-03T03:53:42Z).
FIXTURE = {
    "tag_name": "v1.0.8",
    "name": "MedMinder v1.0.8",
    "draft": False,
    "prerelease": False,
    "published_at": "2026-12-03T03:53:42Z",
    "body": "",
    "build_version": "9",
    "min_os_version": "16.0",
    "assets": [{
        "name": "MedMinder.ipa",
        "size": 4446852,
        "browser_download_url":
            "https://github.com/guilhermealves-dev/ios-medminder/releases/download/v1.0.8/MedMinder.ipa",
    }],
}


class UpdateMedMinderTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        for name in ("apps.json", "index.html", "README.md"):
            shutil.copy(ROOT / name, self.tmp / name)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_script(self, fixture, *extra):
        fixture_path = self.tmp / "fixture.json"
        fixture_path.write_text(json.dumps(fixture), encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--root", str(self.tmp),
             "--fixture", str(fixture_path), *extra],
            capture_output=True, text=True)

    def catalog(self):
        return json.loads((self.tmp / "apps.json").read_text(encoding="utf-8"))

    def app(self, name):
        return next(a for a in self.catalog()["apps"] if a["name"] == name)

    def test_syncs_current_release_and_is_idempotent(self):
        before_others = {n: copy.deepcopy(self.app(n)) for n in ("Spy Video Recorder", "YTPlus")}

        result = self.run_script(FIXTURE)
        self.assertEqual(result.returncode, 0, result.stderr)

        med = self.app("MedMinder")
        self.assertEqual(med["version"], "1.0.8")
        self.assertEqual(med["buildVersion"], "9")
        # Real UTC publish time, not local time mislabeled as UTC.
        self.assertEqual(med["versionDate"], "2026-12-03T03:53:42Z")
        self.assertEqual(med["size"], 4446852)
        newest = med["versions"][0]
        self.assertEqual(newest["version"], "1.0.8")
        self.assertEqual(newest["buildVersion"], "9")
        self.assertEqual(newest["date"], med["versionDate"])
        self.assertEqual(newest["downloadURL"], med["downloadURL"])
        self.assertEqual(newest["size"], med["size"])
        # History preserved, existing notes kept for the same version.
        self.assertEqual([v["version"] for v in med["versions"]], ["1.0.8", "1.0.7"])
        self.assertIn("race condition", newest["localizedDescription"])

        for name, snapshot in before_others.items():
            self.assertEqual(self.app(name), snapshot, f"{name} must not change")

        snapshot = {n: (self.tmp / n).read_bytes()
                    for n in ("apps.json", "index.html", "README.md")}
        result = self.run_script(FIXTURE)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("already in sync", result.stdout)
        for name, content in snapshot.items():
            self.assertEqual((self.tmp / name).read_bytes(), content,
                             f"second run must not change {name}")

    def test_new_version_is_inserted_without_duplicating(self):
        fixture = copy.deepcopy(FIXTURE)
        fixture.update(tag_name="v1.0.9", published_at="2026-12-20T12:00:00Z",
                       build_version="10", body="Persistência segura.")
        fixture["assets"][0].update(
            size=4500000,
            browser_download_url=
            "https://github.com/guilhermealves-dev/ios-medminder/releases/download/v1.0.9/MedMinder.ipa")

        self.assertEqual(self.run_script(fixture).returncode, 0)
        self.assertEqual(self.run_script(fixture).returncode, 0)

        med = self.app("MedMinder")
        self.assertEqual([v["version"] for v in med["versions"]],
                         ["1.0.9", "1.0.8", "1.0.7"])
        self.assertEqual(med["version"], "1.0.9")
        self.assertEqual(med["versions"][0]["localizedDescription"], "Persistência segura.")
        self.assertIn("v1.0.9", (self.tmp / "index.html").read_text(encoding="utf-8"))
        self.assertIn("**Versão**: 1.0.9", (self.tmp / "README.md").read_text(encoding="utf-8"))

    def test_incomplete_release_fails_without_writing(self):
        snapshot = {n: (self.tmp / n).read_bytes()
                    for n in ("apps.json", "index.html", "README.md")}
        for mutate in (
            lambda f: f.update(assets=[]),
            lambda f: f["assets"][0].update(size=0),
            lambda f: f.update(published_at="not-a-date"),
            lambda f: f.update(draft=True),
            lambda f: f.update(build_version=""),
        ):
            fixture = copy.deepcopy(FIXTURE)
            mutate(fixture)
            result = self.run_script(fixture)
            self.assertNotEqual(result.returncode, 0)
            for name, content in snapshot.items():
                self.assertEqual((self.tmp / name).read_bytes(), content,
                                 f"failed run must not write {name}")

    def test_dry_run_writes_nothing(self):
        snapshot = {n: (self.tmp / n).read_bytes()
                    for n in ("apps.json", "index.html", "README.md")}
        result = self.run_script(FIXTURE, "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        for name, content in snapshot.items():
            self.assertEqual((self.tmp / name).read_bytes(), content)


if __name__ == "__main__":
    unittest.main(verbosity=2)
