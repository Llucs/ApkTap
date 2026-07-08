# Contributing to ApkTap

## Code style

- No comments in source code
- No type annotations on public API functions unless necessary
- Single-line imports where possible
- **Core modules** must work with Python stdlib only (zero external dependencies)
- Heavy dependencies (Playwright, cloudscraper, curl_cffi) are allowed in optional paths
- When adding a new source, add its module under `apktap/` and register it in `apktap/sources.py`
- Tests are appreciated but not required

## Before submitting

1. Test your change against at least two sources:
   ```bash
   # APKMirror flow
   python -m apktap --auto --org google-inc youtube
   # Multi-source via package name
   python -m apktap --pkg org.videolan.vlc
   ```
2. Make sure existing functionality still works (search, variants, download)
3. Run `python -m py_compile apktap/*.py` to catch syntax errors
4. Update `README.md` if you add/change CLI flags, sources, or the Python API

## Adding a new source

1. Create a new module `apktap/<name>.py` with `search_by_package(pkg_name)` returning `{name, package, version_name, version_code, url}` and `download(url, output_path)` returning SHA-256
2. Import it in `apktap/sources.py` and add an entry to the `SOURCES` list
3. Add CLI flags in `apktap/cli.py` if the source needs special handling
4. Update this `SOURCES` section in the README

## PR process

1. Open an issue first for significant changes
2. Keep PRs focused — one feature/fix per PR
3. Reference the issue in your PR description
