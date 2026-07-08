<p align="center">
  <img src="https://raw.githubusercontent.com/Llucs/ApkTap/main/.github/logo.svg" alt="ApkTap" width="120" height="120">
</p>

<h1 align="center">ApkTap</h1>

<p align="center">
  <b>Download APK files from APKMirror — fast, simple, programmable.</b>
</p>

<p align="center">
  <a href="https://pypi.org/project/apktap/"><img src="https://img.shields.io/pypi/v/apktap?style=flat-square" alt="PyPI"></a>
  <a href="https://github.com/Llucs/ApkTap/blob/main/LICENSE"><img src="https://img.shields.io/github/license/Llucs/ApkTap?style=flat-square" alt="License"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.9+-blue?style=flat-square" alt="Python"></a>
</p>

---

ApkTap lets you search, browse, and download APK files from [APKMirror](https://www.apkmirror.com)
directly from your terminal or your own Python code. No API keys, no sign-up, no Android emulator.

## Features

- **Search apps** by name or Android package ID
- **Browse versions** – pick any published release
- **Choose variants** – filter by architecture, DPI, Android version, APK or Bundle
- **Auto mode** – download the best variant in one command
- **Progress & integrity** – live progress bar + SHA-256 verification
- **Python API** – import `apktap` in your own scripts
- **Lightweight** – depends only on `requests` and `beautifulsoup4`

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

## Usage

### CLI

```bash
# Interactive search
apktap "home up samsung"

# Download the best variant automatically
apktap --auto --org samsung-electronics-co-ltd home-up

# Specify version and architecture
apktap --auto --org google-inc youtube --version 19.16.36 --arch arm64-v8a

# Look up by package name
apktap --pkg com.samsung.android.app.homup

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

## How it works

1. **Search** – ApkTap queries APKMirror's public search or its internal REST API
2. **Versions** – list every published version of an app
3. **Variants** – each version may ship multiple APK variants (arch, DPI, Android API)
4. **Download** – resolves the Cloudflare-protected download chain and streams the file

Requests are rate-limited by default (600 ms between calls) to avoid being blocked.

## Disclaimer

ApkTap is an independent project and **is not affiliated, endorsed, or sponsored by APKMirror**.
All APK files are hosted by APKMirror and subject to their terms of service.
This tool is intended for personal, educational use only. Download only what you have the right to use.

## License

[MIT](LICENSE) © Llucs
