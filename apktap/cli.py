import sys, os, re

from .models import App
from .api import (
    search_by_name,
    search_by_package,
    get_versions,
    get_variants,
    get_download_url,
    download_file,
)
from .session import BASE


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


def _find_best_variant(variants, arch_filter=None, dpi_filter=None):
    candidates = list(variants)
    if arch_filter:
        exact = [v for v in candidates if v.arch == arch_filter]
        candidates = exact or [v for v in candidates if v.arch in ("universal", "noarch")]
    if dpi_filter:
        exact = [v for v in candidates if v.dpi == dpi_filter]
        if exact:
            candidates = exact
    apk = [v for v in candidates if v.type == "apk"]
    candidates = apk or candidates
    for key in ["universal", "noarch", "arm64-v8a"]:
        for v in candidates:
            if v.arch == key:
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
        elif not a.startswith("--") and app_name is None and org_repo is None:
            app_name = a
        i += 1

    os.makedirs(out_dir, exist_ok=True)

    if pkg_flag and app_name:
        print(f"Searching for package '{app_name}'...")
        app = search_by_package(app_name)
        if not app:
            print(f"Package '{app_name}' not found.")
            return
        print(f"App: {app.name}")
        app_url = app.url
    elif org_repo:
        org, repo = org_repo
        app_url = f"{BASE}/apk/{org}/{repo}/"
        app = App(name=repo, url=app_url)
    elif app_name and app_name.startswith("http"):
        app_url = app_name
        app = App(name=app_url.rstrip("/").split("/")[-1], url=app_url)
    elif app_name:
        print(f"Searching for '{app_name}'...")
        results = search_by_name(app_name)
        if not results:
            print("Nothing found.")
            return
        seen = {}
        unique = []
        for a in results:
            if a.name not in seen:
                seen[a.name] = True
                unique.append(a)
        if len(unique) == 1 or auto_mode:
            app = unique[0]
            print(f"App: {app.name}")
        else:
            idx = _pick([a.name for a in unique], "App:")
            if idx is None:
                return
            app = unique[idx]
        app_url = app.url
    else:
        print("No valid arguments. Use --help for usage.")
        return

    print("Fetching versions...")
    versions = get_versions(app_url)
    if not versions:
        print("No versions found.")
        return

    if version_filter:
        chosen = [v for v in versions if version_filter in v.name]
        version = chosen[0] if chosen else None
        if not version:
            print(f"Version '{version_filter}' not found.")
            return
    elif len(versions) == 1 or auto_mode:
        version = versions[0]
        print(f"Version: {version.name}")
    else:
        idx = _pick([v.name for v in versions], "Version:")
        if idx is None:
            return
        version = versions[idx]

    print("Fetching variants...")
    variants = get_variants(version.url)
    if not variants:
        print("Getting direct download link...")
        dl_url = get_download_url(version.url)
        if not dl_url:
            print("Failed to obtain download link.")
            return
        ext = "apk"
        out_name = re.sub(r'[^\w.-]', '_', app.name) + "." + ext
        out_path = os.path.join(out_dir, out_name)
        print(f"URL: {dl_url}")
        print(f"Saving to: {out_path}")
        sha = download_file(dl_url, out_path)
        print(f"Done! SHA256: {sha}")
        return

    if auto_mode:
        variant = _find_best_variant(variants, arch_filter, dpi_filter)
        if not variant:
            print("No compatible variant found.")
            return
    else:
        filtered = list(variants)
        if arch_filter:
            exact = [v for v in filtered if v.arch == arch_filter]
            filtered = exact or [v for v in filtered if v.arch in ("universal", "noarch")]
        if dpi_filter:
            exact = [v for v in filtered if v.dpi == dpi_filter]
            if exact:
                filtered = exact
        if not filtered:
            filtered = variants
        if len(filtered) == 1:
            variant = filtered[0]
        else:
            idx = _pick(
                [f"{v.version} | {v.type.upper()} | {v.arch} | Android {v.android} | {v.dpi}"
                 for v in filtered],
                "Variant:",
            )
            if idx is None:
                return
            variant = filtered[idx]

    print("Resolving download link...")
    dl_url = get_download_url(variant.url)
    if not dl_url:
        print("Failed to obtain download link.")
        return

    app_slug = re.sub(r'[^\w.-]', '_', app.name)
    ver_slug = variant.version.split()[0].replace(" ", "_")
    ext = "apkm" if variant.type == "bundle" else "apk"
    out_name = f"{app_slug}-{ver_slug}-{variant.arch}.{ext}"
    out_path = os.path.join(out_dir, out_name)

    print(f"URL: {dl_url}")
    print(f"Saving to: {out_path}")
    sha = download_file(dl_url, out_path)
    print(f"Done! SHA256: {sha}")
