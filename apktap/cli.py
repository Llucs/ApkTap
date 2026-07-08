import sys, os, re

from . import html as _html
from .api import (
    search_by_name,
    search_by_package,
    get_versions,
    get_variants,
    get_download_url,
    download_file,
)
from .http import BASE


def _pick(items, prompt):
    if not items:
        print("  Nothing found.")
        return None
    for i, item in enumerate(items):
        print(f"  [{i+1}] {item}")
    while True:
        try:
            raw = input(f"\n{prompt} ").strip()
            if not raw:
                return None
            idx = int(raw) - 1
            if 0 <= idx < len(items):
                return idx
        except (ValueError, EOFError):
            pass
        print("  Invalid choice.")


def _find_best(variants, arch_filter=None, dpi_filter=None):
    candidates = list(variants)
    if arch_filter:
        exact = [v for v in candidates if v["arch"] == arch_filter]
        candidates = exact or [v for v in candidates if v["arch"] in ("universal", "noarch")]
    if dpi_filter:
        exact = [v for v in candidates if v["dpi"] == dpi_filter]
        if exact:
            candidates = exact
    apk = [v for v in candidates if v["type"] == "apk"]
    candidates = apk or candidates
    for key in ("universal", "noarch", "arm64-v8a"):
        for v in candidates:
            if v["arch"] == key:
                return v
    return candidates[0] if candidates else None


def main():
    sys.stdout.reconfigure(line_buffering=True)
    args = sys.argv[1:]

    if not args or args[0] in ("-h", "--help"):
        print(f"""Usage: apktap <app-name|url> [options]
   (or: python -m apktap <app-name|url> [options])

Options:
  --pkg        Search by package name (e.g. com.samsung.android.app.homup)
  --org REPO   Download directly by org/repo (e.g. --org samsung-electronics-co-ltd home-up)
  --version X  Specific version to download
  --arch X     Architecture filter (arm64-v8a, universal, etc)
  --dpi X      DPI filter (nodpi, 480dpi, etc)
  --out DIR    Output directory (default: .)
  --auto       Auto-download best variant without prompts
  --cookie X   Cloudflare cf_clearance cookie for blocked pages

Cookie help:
  Some pages are behind Cloudflare. To bypass:
  1. Open the URL in a browser, solve the challenge
  2. Open devtools (F12) > Application > Cookies > cf_clearance
  3. Run: apktap --cookie 'cf_clearance=...' --org whatsapp-inc whatsapp-messenger
  Or set: export APKTAP_COOKIE='cf_clearance=...'

Examples:
  apktap "home up samsung"
  apktap --pkg com.samsung.android.app.homup
  apktap --auto --org samsung-electronics-co-ltd home-up
""")
        return

    out_dir = "."
    arch_filter = None
    dpi_filter = None
    version_filter = None
    app_name = None
    app_url = None
    org_repo = None
    pkg_flag = False
    auto_mode = False
    cookie = None

    i = 0
    while i < len(args):
        a = args[i]
        if a == "--pkg":
            pkg_flag = True
        elif a == "--org" and i + 2 < len(args):
            org_repo = (args[i + 1], args[i + 2])
            i += 2
        elif a == "--version" and i + 1 < len(args):
            version_filter = args[i + 1]
            i += 1
        elif a == "--arch" and i + 1 < len(args):
            arch_filter = args[i + 1]
            i += 1
        elif a == "--dpi" and i + 1 < len(args):
            dpi_filter = args[i + 1]
            i += 1
        elif a == "--out" and i + 1 < len(args):
            out_dir = args[i + 1]
            i += 1
        elif a == "--auto":
            auto_mode = True
        elif a == "--cookie" and i + 1 < len(args):
            cookie = args[i + 1]
            i += 1
        elif not a.startswith("--") and app_name is None and org_repo is None:
            app_name = a
        i += 1

    if cookie:
        os.environ["APKTAP_COOKIE"] = cookie

    os.makedirs(out_dir, exist_ok=True)

    app = None
    if pkg_flag and app_name:
        print(f"Searching for package '{app_name}'...")
        res = search_by_package(app_name)
        if not res:
            print(f"Package '{app_name}' not found.")
            return
        print(f"App: {res[0]}")
        app = res
        app_url = _html.urljoin(BASE, res[1])
    elif org_repo:
        org, repo = org_repo
        app_url = f"{BASE}/apk/{org}/{repo}/"
        app_name = repo
    elif app_name and app_name.startswith("http"):
        app_url = app_name
        app_name = app_url.rstrip("/").split("/")[-1]
    elif app_name:
        print(f"Searching for '{app_name}'...")
        results = search_by_name(app_name)
        if not results:
            print("Nothing found.")
            return
        seen = {}
        unique = []
        for n, h in results:
            if n not in seen:
                seen[n] = h
                unique.append((n, h))
        if len(unique) == 1 or auto_mode:
            app = unique[0]
            app_name = unique[0][0]
            app_url = _html.urljoin(BASE, unique[0][1])
            print(f"App: {app_name}")
        else:
            idx = _pick([x[0] for x in unique], "App:")
            if idx is None:
                return
            app = unique[idx]
            app_name = app[0]
            app_url = _html.urljoin(BASE, app[1])
    else:
        print("No valid arguments. Use --help for usage.")
        return

    print("Fetching versions...")
    versions = get_versions(app_url)
    if not versions:
        print("No versions found.")
        return

    version = None
    if version_filter:
        for v in versions:
            if version_filter in v[0]:
                version = v
                break
        if not version:
            print(f"Version '{version_filter}' not found.")
            return
    elif len(versions) == 1 or auto_mode:
        version = versions[0]
        print(f"Version: {version[0]}")
    else:
        idx = _pick([v[0] for v in versions], "Version:")
        if idx is None:
            return
        version = versions[idx]

    version_url = _html.urljoin(BASE, version[1])

    print("Fetching variants...")
    variants = get_variants(version_url)
    if not variants:
        print("Getting direct download link...")
        dl_url = get_download_url(version_url)
        if not dl_url:
            print("Failed to obtain download link.")
            return
        out_name = re.sub(r'[^\w.-]', '_', app_name) + ".apk"
        out_path = os.path.join(out_dir, out_name)
        print(f"URL: {dl_url}")
        print(f"Saving to: {out_path}")
        sha = download_file(dl_url, out_path)
        print(f"Done! SHA256: {sha}")
        return

    variant = None
    if auto_mode:
        variant = _find_best(variants, arch_filter, dpi_filter)
        if not variant:
            print("No compatible variant found.")
            return
    else:
        filtered = list(variants)
        if arch_filter:
            exact = [v for v in filtered if v["arch"] == arch_filter]
            filtered = exact or [v for v in filtered if v["arch"] in ("universal", "noarch")]
        if dpi_filter:
            exact = [v for v in filtered if v["dpi"] == dpi_filter]
            if exact:
                filtered = exact
        if not filtered:
            filtered = variants
        if len(filtered) == 1:
            variant = filtered[0]
        else:
            idx = _pick(
                [f"{v['version']} | {v['type'].upper()} | {v['arch']} | Android {v['android']} | {v['dpi']}"
                 for v in filtered],
                "Variant:",
            )
            if idx is None:
                return
            variant = filtered[idx]

    print("Resolving download link...")
    dl_url = get_download_url(_html.urljoin(BASE, variant["url"]))
    if not dl_url:
        print("Failed to obtain download link.")
        return

    app_slug = re.sub(r'[^\w.-]', '_', app_name)
    ver_slug = variant["version"].split()[0].replace(" ", "_")
    ext = "apkm" if variant["type"] == "bundle" else "apk"
    out_name = f"{app_slug}-{ver_slug}-{variant['arch']}.{ext}"
    out_path = os.path.join(out_dir, out_name)

    print(f"URL: {dl_url}")
    print(f"Saving to: {out_path}")
    sha = download_file(dl_url, out_path)
    print(f"Done! SHA256: {sha}")
