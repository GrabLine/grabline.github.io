"""Build the public Pages artifact using the latest desktop release (and, if given, the latest Android release)."""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]

DESKTOP_DOWNLOADS = "/GrabLine/GrabLine/releases/download/"
ANDROID_DOWNLOADS = "/GrabLine/grabline-android/releases/download/"

# The files the page links to: its data-asset names and the release files they mean.
DESKTOP_FILES = {
    "windows-setup": r"Grabline-Setup-.+\.exe",
    "windows-portable": r"Grabline-.+-windows-portable\.zip",
    "mac-dmg": r"Grabline-.+-applesilicon\.dmg",
    "linux-appimage": r"Grabline-.+-x86_64\.AppImage",
    "linux-deb": r"grabline_.+_amd64\.deb",
    "linux-tar": r"Grabline-.+-linux-x86_64\.tar\.gz",
    "desktop-sums": r"SHA256SUMS\.txt",
}
ANDROID_FILES = {
    "android-arm64": r"GrabLine-.+-arm64-v8a\.apk",
    "android-arm32": r"GrabLine-.+-armeabi-v7a\.apk",
    "android-x86": r"GrabLine-.+-x86_64\.apk",
    "android-universal": r"GrabLine-.+-universal\.apk",
    "android-sums": r"SHA256SUMS\.txt",
}


def release_files(release: dict, wanted: dict, prefix: str) -> dict:
    """Addresses, sizes and names of the files the page links to, from this release only."""
    start = f"{prefix}{release['tag_name']}/"
    found = {}
    for key, pattern in wanted.items():
        for asset in release.get("assets", []):
            url = asset.get("browser_download_url", "")
            parsed = urlsplit(url)
            if (
                re.fullmatch(pattern, asset.get("name") or "")
                and parsed.scheme == "https"
                and parsed.netloc == "github.com"
                and parsed.path.startswith(start)
            ):
                found[key] = (url, asset.get("size"), asset["name"])
                break
        else:
            # The link in the page keeps pointing at the release page, which works.
            print(f"::warning::{release['tag_name']} has no file for {key}")
    return found


def size_label(size: object) -> str:
    if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
        return ""
    return f"{max(1, round(size / 1_000_000))} MB"


def stamp_downloads(html: str, files: dict, versions: dict) -> str:
    """Write the download addresses, sizes, names and versions into the page itself."""

    def link(match: re.Match) -> str:
        key = match[2]
        if key not in files:
            return match[0]
        return f'{match[1]}{key}" href="{escape(files[key][0], quote=True)}"'

    html = re.sub(r'(data-asset=")([a-z0-9-]+)" href="[^"]*"', link, html)
    html = re.sub(
        r'(data-size="([a-z0-9-]+)">)[^<]*',
        lambda m: m[1] + (size_label(files[m[2]][1]) if m[2] in files else ""),
        html,
    )
    html = re.sub(
        r'(data-name="([a-z0-9-]+)">)[^<]*',
        lambda m: m[1] + escape(files[m[2]][2]) if m[2] in files else m[0],
        html,
    )
    return re.sub(
        r'(data-stamp="([a-z-]+)">)[^<]*',
        lambda m: m[1] + escape(versions[m[2]]) if m[2] in versions else m[0],
        html,
    )


def stamp_assets(html: str) -> str:
    """Add each file's fingerprint to its address, so browsers never mix versions.

    A missing file stops the build. Fonts keep plain addresses: the stylesheet
    names them too, and a preload only helps when both addresses are the same.
    """

    def stamp(match: re.Match) -> str:
        path = ROOT / match[1]
        if not path.is_file():
            raise ValueError(f"The page uses a missing file: {match[1]}")
        if match[1].startswith("assets/fonts/"):
            return match[1]
        # Text files are hashed with plain line ends, the same on every system.
        content = path.read_bytes().replace(b"\r\n", b"\n")
        return f"{match[1]}?v={hashlib.sha256(content).hexdigest()[:10]}"

    return re.sub(r"\b(assets/[\w./-]+\.\w+)", stamp, html)


def content_lastmod(release: dict) -> str:
    """Use source/release content dates, so scheduled rebuilds stay stable."""
    source_date = subprocess.check_output(
        [
            "git",
            "log",
            "-1",
            "--format=%cs",
            "--",
            "index.html",
            "assets",
            "404.html",
            "GrabLine",
            "robots.txt",
            "sitemap.xml",
            "scripts/build_site.py",
            ".github/workflows/pages.yml",
        ],
        cwd=ROOT,
        text=True,
    ).strip()
    dates = [date.fromisoformat(source_date)]
    if release.get("published_at"):
        dates.append(date.fromisoformat(release["published_at"][:10]))
    return max(dates).isoformat()


def android_latest(release: dict) -> dict:
    """The Android APKs of a release, for the page's direct download buttons."""
    tag = release.get("tag_name", "")
    if not re.fullmatch(r"v\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?", tag):
        raise ValueError("The latest Android release must have a version tag")
    apks = []
    for asset in release.get("assets", []):
        name = asset.get("name")
        if not isinstance(name, str) or not name.lower().endswith(".apk"):
            continue  # SHA256SUMS.txt and the like stay on the release page
        url = asset.get("browser_download_url", "")
        parsed = urlsplit(url)
        size = asset.get("size")
        if (
            parsed.scheme != "https"
            or parsed.netloc != "github.com"
            or not parsed.path.startswith(ANDROID_DOWNLOADS)
            or not isinstance(size, int)
            or isinstance(size, bool)
            or size <= 0
        ):
            raise ValueError("Android release contains an invalid APK entry")
        apks.append({"name": name, "size": size, "browser_download_url": url})
    if not apks:
        raise ValueError("The latest Android release has no APK")
    return {"tag_name": tag, "assets": apks}


def build_site(
    release_path: Path,
    output: Path,
    lastmod: str | None,
    android_release_path: Path | None = None,
) -> dict:
    release = json.loads(release_path.read_text(encoding="utf-8-sig"))
    tag = release.get("tag_name", "")
    if not re.fullmatch(r"v\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?", tag):
        raise ValueError("The latest release must have a version tag")
    lastmod = lastmod or content_lastmod(release)
    date.fromisoformat(lastmod)
    assets = []
    for asset in release.get("assets", []):
        name = asset.get("name")
        url = asset.get("browser_download_url", "")
        parsed = urlsplit(url)
        if (
            not isinstance(name, str)
            or not name
            or parsed.scheme != "https"
            or parsed.netloc != "github.com"
            or not parsed.path.startswith(DESKTOP_DOWNLOADS)
        ):
            raise ValueError("Release contains an invalid asset name or download URL")
        assets.append({"name": name, "browser_download_url": url})
    if not assets:
        raise ValueError("The latest release has no downloadable assets")
    if output.resolve() == ROOT:
        raise ValueError("The output must be separate from the source checkout")

    files = release_files(release, DESKTOP_FILES, DESKTOP_DOWNLOADS)
    versions = {"desktop-version": tag[1:]}
    android = None
    if android_release_path is not None:
        android_release = json.loads(android_release_path.read_text(encoding="utf-8-sig"))
        android = android_latest(android_release)
        files |= release_files(android_release, ANDROID_FILES, ANDROID_DOWNLOADS)
        versions["android-version"] = android["tag_name"][1:]

    html = (ROOT / "index.html").read_text(encoding="utf-8")
    html, count = re.subn(
        r'("softwareVersion"\s*:\s*")[^"]*(")',
        lambda match: match[1] + tag[1:] + match[2],
        html,
    )
    if count != 1:
        raise ValueError("Expected one softwareVersion in the site JSON-LD")
    html = stamp_assets(stamp_downloads(html, files, versions))
    not_found = stamp_assets((ROOT / "404.html").read_text(encoding="utf-8"))
    sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
    sitemap = re.sub(
        r"<lastmod>[^<]*</lastmod>", f"<lastmod>{lastmod}</lastmod>", sitemap
    )

    output.mkdir(parents=True, exist_ok=True)
    for filename in ("robots.txt", "favicon.ico", ".nojekyll"):
        shutil.copy2(ROOT / filename, output / filename)
    for directory in ("assets", "GrabLine"):
        shutil.copytree(ROOT / directory, output / directory, dirs_exist_ok=True)
    (output / "index.html").write_text(html, encoding="utf-8")
    (output / "404.html").write_text(not_found, encoding="utf-8")
    (output / "sitemap.xml").write_text(sitemap, encoding="utf-8")
    latest = {"tag_name": tag, "assets": assets}
    (output / "latest.json").write_text(
        json.dumps(latest, indent=2) + "\n", encoding="utf-8"
    )
    if android is not None:
        (output / "android-latest.json").write_text(
            json.dumps(android, indent=2) + "\n", encoding="utf-8"
        )
    return latest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-json", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "_site")
    parser.add_argument("--lastmod", help="Override the source/release content date")
    parser.add_argument("--android-release-json", type=Path, help="Latest grabline-android release")
    arguments = parser.parse_args()
    result = build_site(
        arguments.release_json,
        arguments.output,
        arguments.lastmod,
        arguments.android_release_json,
    )
    print(f"Built {result['tag_name']} with {len(result['assets'])} release assets")
