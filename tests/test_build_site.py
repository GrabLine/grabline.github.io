"""Exercise the deploy command against real site files and release metadata."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class BuildSiteTests(unittest.TestCase):
    def run_build(self, release, destination, source=ROOT, lastmod="2026-11-14"):
        release_path = destination.parent / "release.json"
        release_path.write_text(json.dumps(release), encoding="utf-8")
        command = [
            sys.executable,
            str(source / "scripts" / "build_site.py"),
            "--release-json",
            str(release_path),
            "--output",
            str(destination),
        ]
        if lastmod:
            command.extend(["--lastmod", lastmod])
        return subprocess.run(
            command,
            cwd=source,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_release_metadata_drives_the_published_site(self):
        assets = [
            {
                "name": "Grabline-Setup-9.8.7.exe",
                "browser_download_url": (
                    "https://github.com/GrabLine/GrabLine/releases/download/"
                    "v9.8.7/Grabline-Setup-9.8.7.exe"
                ),
                "unneeded_api_field": "excluded",
            }
        ]
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "site"
            result = self.run_build(
                {"tag_name": "v9.8.7", "assets": assets}, destination
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            html = (destination / "index.html").read_text(encoding="utf-8")
            schema = re.search(
                r'<script type="application/ld\+json">(.*?)</script>', html, re.DOTALL
            )
            self.assertIsNotNone(schema)
            self.assertEqual(json.loads(schema.group(1))["softwareVersion"], "9.8.7")
            self.assertIn('href="https://grabline.github.io/"', html)
            self.assertNotIn("grabline.github.io/GrabLine/", html)
            latest = json.loads(
                (destination / "latest.json").read_text(encoding="utf-8")
            )
            self.assertEqual(
                latest,
                {
                    "tag_name": "v9.8.7",
                    "assets": [
                        {
                            key: value
                            for key, value in assets[0].items()
                            if key != "unneeded_api_field"
                        }
                    ],
                },
            )
            sitemap = (destination / "sitemap.xml").read_text(encoding="utf-8")
            self.assertIn("<lastmod>2026-11-14</lastmod>", sitemap)
            self.assertIn("<loc>https://grabline.github.io/</loc>", sitemap)
            self.assertTrue((destination / "assets" / "og.png").is_file())
            self.assertTrue((destination / "GrabLine" / "index.html").is_file())
            self.assertFalse((destination / ".git").exists())
            self.assertFalse((destination / "scripts").exists())

    def test_invalid_release_cannot_publish_a_site(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "site"
            result = self.run_build(
                {"tag_name": "not-a-version", "assets": []}, destination
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(destination.exists())

    def test_rebuild_uses_content_dates_instead_of_the_build_clock(self):
        release = {
            "tag_name": "v9.8.7",
            "published_at": "2026-10-20T10:00:00Z",
            "assets": [
                {
                    "name": "test.zip",
                    "browser_download_url": (
                        "https://github.com/GrabLine/GrabLine/releases/download/v9.8.7/test.zip"
                    ),
                }
            ],
        }
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            source = base / "source"
            shutil.copytree(
                ROOT,
                source,
                ignore=shutil.ignore_patterns(
                    ".git", "_site", "__pycache__", ".ruff_cache"
                ),
            )

            def git(*args, day="2026-10-10"):
                environment = dict(os.environ)
                environment.update(
                    {
                        "GIT_AUTHOR_DATE": day + "T12:00:00+00:00",
                        "GIT_COMMITTER_DATE": day + "T12:00:00+00:00",
                    }
                )
                subprocess.run(
                    [
                        "git",
                        "-c",
                        "user.name=Site tests",
                        "-c",
                        "user.email=tests@example.invalid",
                        *args,
                    ],
                    cwd=source,
                    env=environment,
                    check=True,
                    capture_output=True,
                )

            git("init")
            git("add", ".")
            git("commit", "-m", "Initial content")
            # A maintenance-only commit must not make the page appear newer.
            with (source / "README.md").open("a", encoding="utf-8") as handle:
                handle.write("\nMaintenance documentation.\n")
            git("add", "README.md")
            git("commit", "-m", "Update docs", day="2026-10-30")
            for name in ("first", "repeat"):
                destination = base / name
                result = self.run_build(release, destination, source, lastmod=None)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(
                    "<lastmod>2026-10-20</lastmod>",
                    (destination / "sitemap.xml").read_text(encoding="utf-8"),
                )

            with (source / "index.html").open("a", encoding="utf-8") as handle:
                handle.write("\n<!-- Updated page content -->\n")
            git("add", "index.html")
            git("commit", "-m", "Update page", day="2026-10-25")
            destination = base / "content-update"
            result = self.run_build(release, destination, source, lastmod=None)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(
                "<lastmod>2026-10-25</lastmod>",
                (destination / "sitemap.xml").read_text(encoding="utf-8"),
            )

    DESKTOP_RELEASE = {
        "tag_name": "v9.8.7",
        "assets": [
            {
                "name": "Grabline-Setup-9.8.7.exe",
                "browser_download_url": (
                    "https://github.com/GrabLine/GrabLine/releases/download/"
                    "v9.8.7/Grabline-Setup-9.8.7.exe"
                ),
            }
        ],
    }

    def android_asset(self, name, size=1000, repo="GrabLine/grabline-android"):
        return {
            "name": name,
            "size": size,
            "browser_download_url": (
                f"https://github.com/{repo}/releases/download/v1.2.3/{name}"
            ),
            "unneeded_api_field": "excluded",
        }

    def build_with_android(self, android_release, destination):
        android_path = destination.parent / "android.json"
        android_path.write_text(json.dumps(android_release), encoding="utf-8")
        release_path = destination.parent / "release.json"
        release_path.write_text(json.dumps(self.DESKTOP_RELEASE), encoding="utf-8")
        return subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "build_site.py"),
                "--release-json",
                str(release_path),
                "--android-release-json",
                str(android_path),
                "--output",
                str(destination),
                "--lastmod",
                "2026-11-14",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_android_release_lists_only_its_apks_with_sizes(self):
        release = {
            "tag_name": "v1.2.3",
            "assets": [
                self.android_asset("GrabLine-v1.2.3-arm64-v8a.apk", 77_000_000),
                self.android_asset("GrabLine-v1.2.3-universal.apk", 233_000_000),
                self.android_asset("SHA256SUMS.txt", 383),
            ],
        }
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "site"
            result = self.build_with_android(release, destination)
            self.assertEqual(result.returncode, 0, result.stderr)
            android = json.loads(
                (destination / "android-latest.json").read_text(encoding="utf-8")
            )
            self.assertEqual(android["tag_name"], "v1.2.3")
            self.assertEqual(
                [(a["name"], a["size"]) for a in android["assets"]],
                [
                    ("GrabLine-v1.2.3-arm64-v8a.apk", 77_000_000),
                    ("GrabLine-v1.2.3-universal.apk", 233_000_000),
                ],
            )
            self.assertNotIn("unneeded_api_field", json.dumps(android))

    def test_site_builds_without_an_android_release(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "site"
            result = self.run_build(self.DESKTOP_RELEASE, destination)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse((destination / "android-latest.json").exists())

    def test_android_apk_from_another_repository_is_refused(self):
        release = {
            "tag_name": "v1.2.3",
            "assets": [
                self.android_asset("evil.apk", repo="someone/else"),
            ],
        }
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "site"
            result = self.build_with_android(release, destination)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(destination.exists())

    def test_android_release_needs_a_version_tag_and_an_apk(self):
        for release in (
            {"tag_name": "latest", "assets": [self.android_asset("a.apk")]},
            {"tag_name": "v1.2.3", "assets": [self.android_asset("SHA256SUMS.txt")]},
            {"tag_name": "v1.2.3", "assets": [self.android_asset("a.apk", size=0)]},
        ):
            with tempfile.TemporaryDirectory() as temporary:
                destination = Path(temporary) / "site"
                result = self.build_with_android(release, destination)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(destination.exists())

    def test_page_ships_with_direct_downloads(self):
        android = {
            "tag_name": "v1.2.3",
            "assets": [
                self.android_asset("GrabLine-v1.2.3-arm64-v8a.apk", 77_400_000),
                self.android_asset("GrabLine-v1.2.3-universal.apk", 233_000_000),
            ],
        }
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "site"
            result = self.build_with_android(android, destination)
            self.assertEqual(result.returncode, 0, result.stderr)
            html = (destination / "index.html").read_text(encoding="utf-8")
            base = "https://github.com/GrabLine"
            self.assertIn(
                f'data-asset="windows-setup" href="{base}/GrabLine/releases/download/'
                'v9.8.7/Grabline-Setup-9.8.7.exe"',
                html,
            )
            self.assertIn(
                f'data-asset="android-arm64" href="{base}/grabline-android/releases/'
                'download/v1.2.3/GrabLine-v1.2.3-arm64-v8a.apk"',
                html,
            )
            self.assertIn('data-size="android-arm64">77 MB<', html)
            self.assertIn('data-name="windows-setup">Grabline-Setup-9.8.7.exe<', html)
            self.assertIn('data-name="mac-dmg">macOS disk image<', html)
            self.assertIn('data-stamp="desktop-version">9.8.7<', html)
            self.assertIn('data-stamp="android-version">1.2.3<', html)
            # A file this release does not have keeps the working release-page link.
            self.assertIn(
                f'data-asset="mac-dmg" href="{base}/GrabLine/releases/latest"', html
            )
            self.assertIn("no file for mac-dmg", result.stdout)

    def test_a_file_from_another_version_is_not_linked(self):
        release = json.loads(json.dumps(self.DESKTOP_RELEASE).replace("/v9.8.7/", "/v1.0.0/"))
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "site"
            result = self.run_build(release, destination)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn(
                "Grabline-Setup-9.8.7.exe",
                (destination / "index.html").read_text(encoding="utf-8"),
            )

    def test_assets_carry_a_fingerprint_and_exist(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "site"
            result = self.run_build(self.DESKTOP_RELEASE, destination)
            self.assertEqual(result.returncode, 0, result.stderr)
            for page in ("index.html", "404.html"):
                html = (destination / page).read_text(encoding="utf-8")
                used = re.findall(r"(assets/[\w./-]+)(\?v=[0-9a-f]{10})?", html)
                self.assertTrue(used)
                for path, fingerprint in used:
                    self.assertTrue((destination / path).is_file(), path)
                    self.assertEqual(bool(fingerprint), "/fonts/" not in path, path)
            css = (destination / "assets" / "site.css").read_text(encoding="utf-8")
            for path in re.findall(r'url\("([^"]+)"\)', css):
                self.assertTrue((destination / "assets" / path).is_file(), path)


class PageTests(unittest.TestCase):
    """Rules the published pages must keep."""

    def setUp(self):
        self.pages = {
            name: (ROOT / name).read_text(encoding="utf-8")
            for name in ("index.html", "404.html")
        }
        self.index = self.pages["index.html"]

    def test_nothing_needs_a_weaker_security_policy(self):
        for name, html in self.pages.items():
            self.assertIn("default-src 'none'", html, name)
            self.assertNotIn("unsafe-", html, name)
            self.assertNotRegex(html, r"<style|\sstyle=|\son[a-z]+=\"", name)
            for attributes in re.findall(r"<script([^>]*)>", html, re.IGNORECASE):
                self.assertTrue("src=" in attributes or "ld+json" in attributes, name)

    def test_page_links_reach_a_section(self):
        ids = re.findall(r'\sid="([^"]+)"', self.index)
        self.assertEqual(len(ids), len(set(ids)), "an id is used twice")
        for target in re.findall(r'href="#([^"]+)"', self.index):
            self.assertIn(target, ids)
        # Installed apps and older links open these addresses.
        for kept in ("download", "phone", "extension", "faq"):
            self.assertIn(kept, ids)

    def test_images_reserve_their_space_and_have_alt_text(self):
        for tag in re.findall(r"<img[^>]*>", self.index):
            for attribute in ("width=", "height=", "alt="):
                self.assertIn(attribute, tag)

    def test_download_tabs_count_their_files(self):
        rows = re.findall(r'<li data-os="([a-z]+)">', self.index)
        tabs = re.findall(r'data-show="([a-z]+)"[^>]*>[^<]*<span class="count">(\d+)<', self.index)
        self.assertEqual(len(tabs), 5)
        for name, count in tabs:
            expected = len(rows) if name == "all" else rows.count(name)
            self.assertEqual(int(count), expected, name)

    def test_pictures_come_in_both_themes(self):
        for name in re.findall(r'src="assets/([\w-]+)-light\.webp"', self.index):
            self.assertIn(f'srcset="assets/{name}-dark.webp"', self.index)

    def test_the_hero_drawing_never_catches_taps_meant_for_the_button(self):
        css = (ROOT / "assets" / "site.css").read_text(encoding="utf-8")
        rule = re.search(r"^\.grip \{([^}]*)\}", css, re.M)
        self.assertIsNotNone(rule)
        self.assertIn("pointer-events: none", rule.group(1))

    def test_script_finds_every_element_it_asks_for(self):
        script = (ROOT / "assets" / "site.js").read_text(encoding="utf-8")
        for name in re.findall(r'\$\("([\w-]+)"\)', script):
            self.assertIn(f'id="{name}"', self.index)


if __name__ == "__main__":
    unittest.main()
