# Contributing to ApkTap

## Code style

- No comments in source code
- No type annotations on public API functions unless necessary
- Single-line imports where possible
- `requests` + `BeautifulSoup` only — no heavy dependencies
- Tests are appreciated but not required

## Before submitting

1. Test your change:
   ```bash
   python -m apktap --auto --org google-inc youtube
   ```
2. Make sure existing functionality still works (search, variants, download)
3. Update `README.md` if you add/change CLI flags or the Python API

## PR process

1. Open an issue first for significant changes
2. Keep PRs focused — one feature/fix per PR
3. Reference the issue in your PR description
