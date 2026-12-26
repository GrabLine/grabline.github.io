# GrabLine website

The website for [GrabLine](https://github.com/GrabLine/GrabLine), published at
https://grabline.github.io/. It presents the desktop app, GrabLine for Android
and the GrabLine Connect extension, and points each download button at the
latest release. Desktop and browser-extension code stays in the main GrabLine
repository; the Android app lives in
[grabline-android](https://github.com/GrabLine/grabline-android). This repository preserves the original `website/`
directory's history, filtered from development commit
`613aeb181890860b4ed58cd2c72c5cf82fa4476a` in a separate fresh clone.

## Build and check

Use Python 3.12 or later and Git; there are no Python package dependencies.

```sh
python -m unittest discover -s tests -v
gh api repos/GrabLine/GrabLine/releases/latest > release.json
gh api repos/GrabLine/grabline-android/releases/latest > android.json
python scripts/build_site.py --release-json release.json --android-release-json android.json
python -m http.server --directory _site 8000
```

`release.json` and `android.json` are temporary build input; do not commit them.
The builder writes each download address, file name, size and version straight into
`index.html`: a link with `data-asset="windows-setup"` gets that file's address
from the release. If a release lacks a file, the build prints a warning and the
link keeps pointing at the release page. Addresses must be https downloads from
the right repository and the same release. It also adds a fingerprint to every
asset address, so browsers never mix an old stylesheet with a new page.

`_site/latest.json` and `_site/android-latest.json` are still published for other
readers; the page itself does not load them.

The page has no framework: `index.html`, `assets/site.css` and `assets/site.js`.
Its Content-Security-Policy allows only files from this site, so inline scripts,
inline styles and outside services do not work. Downloads and text work without
JavaScript. The script picks the visitor's system and runs the hero, the
download list's tabs, the connection demonstration, the app tour and the
phone/PC switch.

The page is laid out like the apps: the PC app's sidebar on a computer, only its
icons in a narrow window (with short names under them on a tablet), and the
phone app's bottom tabs on a phone. Its colours
and corners are the values of `app/ui/design.py` and `app/ui/theme.py` in the
desktop repository, and it follows the system's light or dark theme as the apps
do. Every app picture exists twice, `name-light.webp` and `name-dark.webp`;
`name-m-…` is a crop for phones. Take new ones with made-up downloads, never from
a real profile.

The sitemap uses the later of the last published-content commit date and the
release publication date. Rebuilding unchanged content preserves that date.
Use a full Git checkout for accurate history; source archives can supply an
explicit `--lastmod YYYY-MM-DD`. A new app release needs no manual website
version bump.

Pull requests run the tests and a build without deploying. The Pages workflow
runs after a main push, manual dispatch, `release-published`
repository dispatch and a daily fallback, so a new Android release appears within
a day. It builds in one job and deploys in a second job that needs the first, as
GitHub recommends; a deploy in the same job as the upload sometimes found no
artifact yet. GitHub can disable scheduled
workflows after 60 days without repository activity; release dispatch is the
primary automatic update path. Its fine-grained token belongs in the desktop
repository's `WEBSITE_DISPATCH_TOKEN` secret, never in this repository.

The desktop release workflow warns and continues if that optional token is
missing or dispatch fails. Deploy manually from Actions in that case. The
workflow first fetches the latest published desktop release, so dispatch payloads
cannot replace the download URLs.

## Old links

`/GrabLine/` redirects to `/`, preserving query strings and fragments. `404.html`
redirects `/GrabLine/<path>` to `/<path>` before showing an unrelated not-found
page. An old asset URL initially returns HTTP 404 with this HTML fallback;
JavaScript-capable browsers then navigate to the asset. This is browser
compatibility, not an HTTP 301 redirect for API/download clients.

## License and support

The site retains the parent project's AGPL-3.0-or-later license. See
[LICENSE](LICENSE). Report website bugs in the
[GrabLine issue tracker](https://github.com/GrabLine/GrabLine/issues) with the
`area:website` label; questions belong in
[Q&A](https://github.com/GrabLine/GrabLine/discussions/categories/q-a).

## Screenshots

The images in `assets/` are real screenshots of the current releases, taken with
demo downloads (open movies, Debian, Blender, LibreOffice) so no personal files
appear. Keep them in the app's dark theme and replace them when the interface
changes. The same set lives in the desktop repository's `docs/screenshots/` and
the Android repository's `docs/screenshots/`.
