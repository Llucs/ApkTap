<p align="center">
  <img src="https://raw.githubusercontent.com/Llucs/ApkTap/main/.github/logo.svg" alt="ApkTap" width="120" height="120">
</p>

<h1 align="center">ApkTap</h1>

<p align="center">
  <b>Multi-source APK downloader — tries 4 sources, picks the newest version.</b>
</p>

<p align="center">
  <a href="https://pypi.org/project/apktap/"><img src="https://img.shields.io/pypi/v/apktap?style=flat-square" alt="PyPI"></a>
  <a href="https://github.com/Llucs/ApkTap/blob/main/LICENSE"><img src="https://img.shields.io/github/license/ApkTap?style=flat-square" alt="License"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.9+-blue?style=flat-square" alt="Python"></a>
</p>

---

ApkTap searches and downloads APK files from **4 sources** automatically,
selecting the newest version available. No API keys, no sign-up, no Android emulator.

## Sources

| # | Source | Method | Cloudflare | Catalog |
|---|--------|--------|------------|---------|
| 1 | **APKPure** | Mobile API (`tapi.pureapk.com/v3`) | No | Largest |
| 2 | **F-Droid** | JSON API (`f-droid.org/api/v1`) | No | FOSS only |
| 3 | **Uptodown** | HTML scrape | No | Large |
| 4 | **APKMirror** | REST API + HTML scrape | Yes (see --headless) | Large |

When you search by package name (`--pkg`), the orchestrator queries all sources
and returns the app with the highest version code/name.

## Features

- **4 sources** – tries APKPure, F-Droid, Uptodown, APKMirror; picks newest version
- **Search by name** or **Android package ID**
- **Browse versions & variants** on APKMirror (arch, DPI, Android API, APK/Bundle)
- **Auto mode** – download the best variant in one command
- **Cloudflare bypass** – chain of `curl` → `cloudscraper` → `curl_cffi` → headless Chromium
- **Zero external deps** – core works with Python stdlib only
- **Progress & integrity** – live progress bar + SHA-256 verification
- **Python API** – `import apktap` in your own scripts

## Installation

```bash
pip install apktap
```

Or run directly from source:

```bash
git clone https://github.com/Llucs/ApkTap.git
cd ApkTap
pip install .
```

After installation the `apktap` command is available globally.
You can also `import apktap` in any Python script.

### Optional: Cloudflare bypass extras

For automatic Cloudflare bypass on APKMirror:

```bash
# Headless browser (auto-installs Chromium)
pip install "apktap[headless]"

# Or lighter fallback libraries
pip install cloudscraper
pip install curl_cffi
```

Without these, ApkTap falls back to showing helpful hints on how to get
past Cloudflare manually.

## Usage

### CLI — multi-source (recommended)

```bash
# Auto-select best source by package name
apktap --pkg com.whatsapp

# Force F-Droid only
apktap --fdroid --pkg org.videolan.vlc

# With headless browser for APKMirror
apktap --headless --pkg com.whatsapp
```

### CLI — APKMirror only (original flow)

```bash
# Interactive search
apktap "home up samsung"

# Download the best variant automatically
apktap --auto --org samsung-electronics-co-ltd home-up

# Specify version and architecture
apktap --auto --org google-inc youtube --version 19.16.36 --arch arm64-v8a

# Save to a custom directory
apktap --auto --org google-inc youtube --out ./downloads

# Or via python -m if you prefer
python -m apktap --auto --org google-inc youtube
```

### Python API

```python
from apktap import search_by_name, get_versions, get_variants, get_download_url, download_file

apps = search_by_name("youtube")
app = apps[0]

versions = get_versions(app.url)
latest = versions[0]

variants = get_variants(latest.url)
best = variants[0]

dl_url = get_download_url(best.url)
sha = download_file(dl_url, "./youtube.apk")
print(f"SHA-256: {sha}")
```

#### Multi-source API

```python
from apktap import sources

# Search all sources for the newest version of a package
info = sources.get_latest("com.whatsapp")
print(f"Best source: {info['source']} — {info['version_name']}")

# Download it
sources.download(info, "./whatsapp.apk")
```

## CLI flags

| Flag | Description |
|------|-------------|
| `--pkg` | Search by package name (enables multi-source orchestration) |
| `--fdroid` | Search F-Droid only (with or without `--pkg`) |
| `--headless` | Use Playwright+Chromium to bypass Cloudflare on APKMirror |
| `--auto` | Auto-download best variant without prompts |
| `--org REPO` | APKMirror direct org/repo download (bypasses search) |
| `--version X` | Specific version to download (APKMirror only) |
| `--arch X` | Architecture filter: `arm64-v8a`, `universal`, etc. |
| `--dpi X` | DPI filter: `nodpi`, `480dpi`, etc. |
| `--out DIR` | Output directory (default: `.`) |
| `--cookie X` | Cloudflare `cf_clearance` cookie for blocked pages |

## How it works (multi-source)

1. **Orchestrator** (`sources.py`) queries all 4 sources in parallel for a package
2. **Version comparison** – compares `version_code` first, falls back to semantic version name
3. **Download** – streams the APK from whichever source had the newest version
4. **APKMirror fallback** – if no other source has the app, the orchestrator returns the APKMirror link for manual variant selection

### How it works (APKMirror original flow)

1. **Search** – queries APKMirror's public search or its internal REST API
2. **Versions** – lists every published version
3. **Variants** – each version may ship multiple APK variants (arch, DPI, Android API)
4. **Download** – resolves the Cloudflare-protected download chain and streams the file

Requests are rate-limited by default (600 ms between calls) to avoid being blocked.

## Cloudflare bypass

APKMirror uses Cloudflare. ApkTap tries these strategies in order:

1. **`curl`/`curl-impersonate`** – best if installed, fast, no heavy deps
2. **`cloudscraper`** – Python module that mimics browser TLS fingerprints
3. **`curl_cffi`** – Python `curl-impersonate` bindings
4. **Headless browser** (`--headless`) – auto-installs Playwright + Chromium, runs stealth JS patches
5. **Manual cookie** – export `cf_clearance` from browser and set `APKTAP_COOKIE`

The first three are lightweight. The headless browser downloads ~200 MB of Chromium
on first run but is the most reliable.

## Adding a new source

See [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Disclaimer

ApkTap is an independent project and **is not affiliated, endorsed, or sponsored**
by APKMirror, APKPure, F-Droid, or Uptodown. All APK files are hosted by their
respective sources and subject to their terms of service.
This tool is intended for personal, educational use only. Download only what you
have the right to use.

## License

[MIT](LICENSE) © Llucs
