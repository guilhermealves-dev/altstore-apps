#!/usr/bin/env python3
"""Sync the MedMinder entry of this AltStore source with its latest release.

Reads the newest published release of guilhermealves-dev/ios-medminder
(tag, publish date in UTC, IPA asset size/URL), plus the build number and
minimum iOS version from the project files at that tag, and updates the
MedMinder entry in apps.json, index.html and README.md. Other apps
(Spy Video Recorder, YTPlus) are never touched.

The script is idempotent: when everything already matches the release it
writes nothing and exits 0. If any required fact is missing or inconsistent
it fails without writing any file.

Usage:
    python3 scripts/update_medminder.py [--dry-run] [--notes "release notes"]
    python3 scripts/update_medminder.py --fixture release.json [--dry-run]

--fixture reads release facts from a JSON file instead of the network
(used by the tests). The fixture has the GitHub release shape plus
"build_version" and "min_os_version" fields.
"""

from __future__ import annotations

import argparse
import json
import os
import plistlib
import re
import sys
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

APP_NAME = "MedMinder"
APP_REPO = "guilhermealves-dev/ios-medminder"
ASSET_NAME = "MedMinder.ipa"
ROOT = Path(__file__).resolve().parent.parent


class UpdateError(RuntimeError):
    pass


@dataclass
class ReleaseFacts:
    version: str
    build_version: str
    min_os_version: str
    date_utc: str  # ISO 8601, e.g. 2026-12-03T03:53:42Z
    download_url: str
    size: int
    body: str


def fetch(url: str, token: str | None) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "gad-apps-source-updater"})
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def facts_from_release(release: dict, build_version: str, min_os_version: str) -> ReleaseFacts:
    if release.get("draft") or release.get("prerelease"):
        raise UpdateError("latest release is a draft/prerelease; refusing to publish it in the source")
    tag = release.get("tag_name") or ""
    match = re.fullmatch(r"v(\d+\.\d+\.\d+)", tag)
    if not match:
        raise UpdateError(f"unexpected release tag: {tag!r}")
    version = match.group(1)

    published = release.get("published_at") or ""
    try:
        moment = datetime.strptime(published, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise UpdateError(f"unparsable published_at: {published!r}") from exc
    date_utc = moment.strftime("%Y-%m-%dT%H:%M:%SZ")

    assets = [a for a in release.get("assets", []) if a.get("name") == ASSET_NAME]
    if len(assets) != 1:
        raise UpdateError(f"expected exactly one {ASSET_NAME} asset, found {len(assets)}")
    asset = assets[0]
    size = asset.get("size")
    url = asset.get("browser_download_url") or ""
    if not isinstance(size, int) or size <= 0:
        raise UpdateError(f"invalid asset size: {size!r}")
    if not url.startswith("https://"):
        raise UpdateError(f"invalid asset download URL: {url!r}")
    if not build_version or not min_os_version:
        raise UpdateError("missing build version or minimum iOS version")

    return ReleaseFacts(
        version=version,
        build_version=str(build_version),
        min_os_version=str(min_os_version),
        date_utc=date_utc,
        download_url=url,
        size=size,
        body=(release.get("body") or "").strip(),
    )


def fetch_facts(token: str | None) -> ReleaseFacts:
    release = json.loads(fetch(f"https://api.github.com/repos/{APP_REPO}/releases/latest", token))
    tag = release.get("tag_name") or ""

    plist = plistlib.loads(fetch(
        f"https://raw.githubusercontent.com/{APP_REPO}/{tag}/MedMinder/Resources/Info.plist", token))
    plist_version = str(plist.get("CFBundleShortVersionString") or "")
    build_version = str(plist.get("CFBundleVersion") or "")
    if plist_version != tag.removeprefix("v"):
        raise UpdateError(
            f"Info.plist version {plist_version!r} does not match release tag {tag!r}")

    project_yml = fetch(
        f"https://raw.githubusercontent.com/{APP_REPO}/{tag}/project.yml", token).decode("utf-8")
    match = re.search(r'deploymentTarget:\s*\n\s*iOS:\s*"?([\d.]+)"?', project_yml) or re.search(
        r'deploymentTarget:\s*"?([\d.]+)"?', project_yml)
    if not match:
        raise UpdateError("could not read minimum iOS version from project.yml")

    return facts_from_release(release, build_version, match.group(1))


def human_size(size: int) -> str:
    if size >= 1_000_000:
        return f"{size / 1_000_000:.1f} MB"
    return f"{round(size / 1000)} KB"


def update_apps_json(text: str, facts: ReleaseFacts, notes: str | None) -> str:
    catalog = json.loads(text)
    apps = [a for a in catalog.get("apps", []) if a.get("name") == APP_NAME]
    if len(apps) != 1:
        raise UpdateError(f"expected exactly one {APP_NAME} entry in apps.json, found {len(apps)}")
    app = apps[0]

    versions = app.setdefault("versions", [])
    current = next((v for v in versions if v.get("version") == facts.version), None)
    is_new_version = current is None
    if is_new_version:
        current = {"version": facts.version}
        versions.insert(0, current)
    elif versions[0] is not current:
        versions.remove(current)
        versions.insert(0, current)

    release_notes = notes or facts.body
    if is_new_version and not current.get("localizedDescription"):
        current["localizedDescription"] = release_notes or f"Atualização para a versão {facts.version}."
    current.update({
        "version": facts.version,
        "buildVersion": facts.build_version,
        "date": facts.date_utc,
        "downloadURL": facts.download_url,
        "size": facts.size,
        "minOSVersion": facts.min_os_version,
    })
    # Keep a stable, readable key order inside the version entry.
    ordered = {key: current[key] for key in
               ("version", "buildVersion", "date", "localizedDescription",
                "downloadURL", "size", "minOSVersion") if key in current}
    ordered.update({k: v for k, v in current.items() if k not in ordered})
    versions[0] = ordered

    if is_new_version or not app.get("versionDescription"):
        app["versionDescription"] = (
            f"Versão {facts.version}: {release_notes}" if release_notes
            else f"Versão {facts.version}."
        )
    app.update({
        "version": facts.version,
        "buildVersion": facts.build_version,
        "versionDate": facts.date_utc,
        "downloadURL": facts.download_url,
        "size": facts.size,
    })
    ordered_app = {key: app[key] for key in
                   ("name", "bundleIdentifier", "developerName", "version",
                    "buildVersion", "versionDate", "versionDescription",
                    "downloadURL", "localizedDescription", "iconURL",
                    "tintColor", "size", "screenshotURLs", "versions")
                   if key in app}
    ordered_app.update({k: v for k, v in app.items() if k not in ordered_app})
    catalog["apps"][catalog["apps"].index(app)] = ordered_app
    return json.dumps(catalog, indent=2, ensure_ascii=False) + "\n"


def update_index_html(text: str, facts: ReleaseFacts) -> str:
    card = re.search(
        r'(<img src="icons/MedMinder\.png".*?</a>\s*</div>)', text, flags=re.DOTALL)
    if not card:
        raise UpdateError("MedMinder card not found in index.html")
    block = card.group(1)
    new_block, meta_count = re.subn(
        r'v[\d.]+ • [\d.,]+ (?:MB|KB) • iOS [\d.]+',
        f"v{facts.version} • {human_size(facts.size)} • iOS {facts.min_os_version}",
        block)
    new_block, link_count = re.subn(
        r'href="https://[^"]*/MedMinder\.ipa"',
        f'href="{facts.download_url}"',
        new_block)
    if meta_count != 1 or link_count != 1:
        raise UpdateError(
            f"index.html MedMinder card: expected 1 meta and 1 link, got {meta_count}/{link_count}")
    return text[:card.start(1)] + new_block + text[card.end(1):]


def update_readme(text: str, facts: ReleaseFacts) -> str:
    section = re.search(r'(### 💊 MedMinder\n)(.*?)(?=\n### |\Z)', text, flags=re.DOTALL)
    if not section:
        raise UpdateError("MedMinder section not found in README.md")
    body = section.group(2)
    body, version_count = re.subn(
        r'(\* \*\*Versão\*\*: )[\d.]+', rf'\g<1>{facts.version}', body)
    body, compat_count = re.subn(
        r'(\* \*\*Compatibilidade\*\*: iOS )[\d.]+', rf'\g<1>{facts.min_os_version}', body)
    if version_count != 1 or compat_count != 1:
        raise UpdateError(
            f"README.md MedMinder section: expected 1 version and 1 compat line, "
            f"got {version_count}/{compat_count}")
    return text[:section.start(2)] + body + text[section.end(2):]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true",
                        help="report what would change without writing")
    parser.add_argument("--notes", default=None,
                        help="release notes for a brand-new version entry")
    parser.add_argument("--fixture", type=Path, default=None,
                        help="read release facts from this JSON file instead of the network")
    parser.add_argument("--root", type=Path, default=ROOT,
                        help="source repository root (default: parent of scripts/)")
    args = parser.parse_args()

    try:
        if args.fixture:
            fixture = json.loads(args.fixture.read_text(encoding="utf-8"))
            facts = facts_from_release(
                fixture, fixture.get("build_version", ""), fixture.get("min_os_version", ""))
        else:
            facts = fetch_facts(os.environ.get("GITHUB_TOKEN"))

        files = {
            "apps.json": update_apps_json,
            "index.html": update_index_html,
            "README.md": update_readme,
        }
        # Compute every new content first: if anything is inconsistent we
        # fail here, before a single byte is written.
        planned: dict[Path, str] = {}
        for name, updater in files.items():
            path = args.root / name
            original = path.read_text(encoding="utf-8")
            if name == "apps.json":
                updated = updater(original, facts, args.notes)
                json.loads(updated)  # never write invalid JSON
            else:
                updated = updater(original, facts)
            if updated != original:
                planned[path] = updated
    except (UpdateError, OSError, ValueError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(f"MedMinder {facts.version} (build {facts.build_version}), "
          f"released {facts.date_utc}, {facts.size} bytes")
    if not planned:
        print("Source already in sync; nothing to change.")
        return 0
    for path, content in planned.items():
        print(f"{'would update' if args.dry_run else 'updating'} {path.name}")
        if not args.dry_run:
            temp = path.with_suffix(path.suffix + ".tmp")
            temp.write_text(content, encoding="utf-8")
            temp.replace(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
