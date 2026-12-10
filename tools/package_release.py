"""Create the desktop Vencord user-plugin QA source package from exact Git blobs."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "packages/vencord-plugin/"
FILES = (
    "CHANGELOG.md", "CONTRIBUTING.md", "Install.ps1", "LICENSE",
    "README.md", "Timeline.tsx", "TimestampBadge.tsx", "core.ts",
    "docs/preview.png", "i18n.ts", "index.tsx", "loader.ts",
    "package.json", "personal.ts", "publish.ts", "scripts/preview.mjs",
    "scripts/preview.tsx", "scripts/recurrence.mjs", "scripts/test.mjs",
    "settings.ts", "style.css",
)

def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])

def describe(data):
    return {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def package(out):
    commit = git("rev-parse", "HEAD").decode().strip()
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("Invalid source commit")
    metadata = json.loads(git("show", commit + ":" + PREFIX + "package.json"))
    version = metadata["version"]
    if not re.fullmatch(r"\d+\.\d+\.\d+", version) or metadata["license"] != "GPL-3.0-or-later":
        raise ValueError("Package version or license requires review")

    files = {}
    for relative in FILES:
        path = PREFIX + relative
        entry = git("ls-tree", commit, "--", path).decode("utf-8")
        if not re.match(r"100(?:644|755) blob [0-9a-f]{40}\t", entry):
            raise ValueError("Required tracked regular file missing: " + path)
        data = git("show", commit + ":" + path)
        if not data:
            raise ValueError("Required file is empty: " + path)
        files["ServerEventsTimeline/" + relative] = data

    out.mkdir(parents=True, exist_ok=False)
    name = f"ServerEventsTimeline-v{version}-qa.{commit[:7]}.zip"
    archive = out / name
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_STORED) as z:
        for path, data in sorted(files.items()):
            entry = zipfile.ZipInfo(path, (1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, data)

    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None or set(z.namelist()) != set(files):
            raise ValueError("Package verification failed")
        for path, data in files.items():
            if z.read(path) != data:
                raise ValueError("Package source mismatch: " + path)

    manifest = {
        "version": version,
        "commit": commit,
        "license": metadata["license"],
        "scope": "desktop Vencord custom user-plugin source; no Chromium bundle or service deployment",
        "package": {"name": name, **describe(archive.read_bytes())},
        "files": {path: describe(data) for path, data in sorted(files.items())},
    }
    manifest_path = out / "release-manifest.json"
    manifest_path.write_bytes((json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    sums = out / "SHA256SUMS"
    sums.write_bytes(("".join(
        f"{describe(path.read_bytes())['sha256']}  {path.name}\n"
        for path in (archive, manifest_path)
    )).encode("utf-8"))
    print(json.dumps({"package": manifest["package"], "commit": commit, "files": len(files)}))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    package(parser.parse_args().out)
