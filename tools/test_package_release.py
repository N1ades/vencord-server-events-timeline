import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/package_release.py"
PREFIX = "packages/vencord-plugin/"
FILES = {
    "CHANGELOG.md", "CONTRIBUTING.md", "Install.ps1", "LICENSE",
    "README.md", "Timeline.tsx", "TimestampBadge.tsx", "core.ts",
    "docs/preview.png", "i18n.ts", "index.tsx", "loader.ts",
    "package.json", "personal.ts", "publish.ts", "scripts/preview.mjs",
    "scripts/preview.tsx", "scripts/recurrence.mjs", "scripts/test.mjs",
    "settings.ts", "style.css",
}

def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])

class PackageTests(unittest.TestCase):
    def test_release_exact_and_reproducible(self):
        head = git("rev-parse", "HEAD").decode().strip()
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp)
            a, b = root / "a", root / "b"
            for out in (a, b):
                subprocess.run([sys.executable, str(SCRIPT), "--out", str(out)], cwd=ROOT, check=True)
            version = json.loads(git("show", head + ":" + PREFIX + "package.json"))["version"]
            expected = f"ServerEventsTimeline-v{version}-qa.{head[:7]}.zip"
            first = a / expected
            self.assertEqual(first.read_bytes(), (b / expected).read_bytes())
            self.assertEqual({p.name for p in a.iterdir()}, {expected, "release-manifest.json", "SHA256SUMS"})
            manifest = json.loads((a / "release-manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["commit"], head)
            self.assertEqual(manifest["version"], version)
            self.assertEqual(manifest["package"]["sha256"], hashlib.sha256(first.read_bytes()).hexdigest())
            self.assertEqual(manifest["package"]["size"], first.stat().st_size)
            with zipfile.ZipFile(first) as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(len(z.namelist()), len(FILES))
                self.assertEqual(set(z.namelist()), {"ServerEventsTimeline/" + f for f in FILES})
                self.assertEqual(set(manifest["files"]), set(z.namelist()))
                for file in FILES:
                    name = "ServerEventsTimeline/" + file
                    data = git("show", head + ":" + PREFIX + file)
                    self.assertEqual(z.read(name), data)
                    self.assertEqual(manifest["files"][name]["sha256"], hashlib.sha256(data).hexdigest())
                self.assertTrue(z.read("ServerEventsTimeline/LICENSE").startswith(b"                    GNU GENERAL PUBLIC LICENSE") or b"GNU GENERAL PUBLIC LICENSE" in z.read("ServerEventsTimeline/LICENSE")[:100])
            sums = (a / "SHA256SUMS").read_text().splitlines()
            self.assertIn(hashlib.sha256(first.read_bytes()).hexdigest() + "  " + expected, sums)
            self.assertIn(hashlib.sha256((a / "release-manifest.json").read_bytes()).hexdigest() + "  release-manifest.json", sums)

if __name__ == "__main__":
    unittest.main()
