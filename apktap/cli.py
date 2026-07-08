import sys, os, re, atexit

from . import html as _html
from . import api as _api
from . import fdroid as _fdroid
from . import apkpure as _apkpure
from . import uptodown as _uptodown
from . import sources as _sources
from .http import BASE, HEADLESS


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


def _close_browser():
    try:
        from .http import _Browser
        _Browser.close()
    except Exception:
        pass


def _apkmirror_flow(app_url, app_name, out_dir, arch_filter, dpi_filter, version_filter, auto_mode):
    print("Fetching versions...")
    versions = _api.get_versions(app_url)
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
    variants = _api.get_variants(version_url)
    if not variants:
        print("Getting direct download link...")
        dl_url = _api.get_download_url(version_url)
        if not dl_url:
            print("Failed to obtain download link.")
            return
        out_name = re.sub(r'[^\w.-]', '_', app_name) + ".apk"
        out_path = os.path.join(out_dir, out_name)
        print(f"URL: {dl_url}")
        print(f"Saving to: {out_path}")
        sha = _api.download_file(dl_url, out_path)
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
    dl_url = _api.get_download_url(_html.urljoin(BASE, variant["url"]))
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
    sha = _api.download_file(dl_url, out_path)
    print(f"Done! SHA256: {sha}")


def main():
    sys.stdout.reconfigure(line_buffering=True)
    atexit.register(_close_browser)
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
  --headless   Use headless browser to bypass Cloudflare (auto-installs Playwright+Chromium)
  --fdroid     Search F-Droid instead of multi-source

Sources (auto-selected, tries all and picks newest):
  1. APKPure     (mobile API, no Cloudflare, largest catalog)
  2. F-Droid     (JSON API, no Cloudflare, FOSS apps)
  3. Uptodown    (HTML scrape, no Cloudflare)
  4. APKMirror   (requires --headless or cookie for Cloudflare)

Examples:
  apktap "home up samsung"
  apktap --pkg com.whatsapp          # auto-selects best source
  apktap --auto --org samsung-elec... home-up
  apktap --headless --pkg com.whatsapp  # uses APKMirror via Chromium
  apktap --fdroid --pkg org.videolan.vlc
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
    fdroid_flag = False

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
        elif a == "--headless":
            import apktap.http
            apktap.http.HEADLESS = True
        elif a == "--fdroid":
            fdroid_flag = True
        elif not a.startswith("--") and app_name is None and org_repo is None:
            app_name = a
        i += 1

    if cookie:
        os.environ["APKTAP_COOKIE"] = cookie

    os.makedirs(out_dir, exist_ok=True)

    app = None
    if pkg_flag and app_name:
        print(f"Searching for package '{app_name}'...")
        if fdroid_flag:
            res = _fdroid.search_by_package(app_name)
            if not res:
                print(f"Package '{app_name}' not found on F-Droid.")
                return
            app_name = res["name"]
            print(f"App: {app_name}")
            print(f"Version: {res['version_name']} ({res['version_code']})")
            out_name = re.sub(r'[^\w.-]', '_', app_name) + ".apk"
            out_path = os.path.join(out_dir, out_name)
            print(f"URL: {res['url']}")
            print(f"Saving to: {out_path}")
            sha = _fdroid.download(res["url"], out_path)
            print(f"Done! SHA256: {sha}")
            return
        best = _sources.get_latest(app_name)
        if not best:
            print(f"Package '{app_name}' not found in any source.")
            return
        print(f"Source: {best.get('source', 'Unknown')}")
        print(f"App: {best['name']}")
        app_name = best["name"]

        source = best.get("source", "")
        if source == "APKMirror":
            print("Using APKMirror download flow...")
            app_url = _html.urljoin(BASE, best["_apkmirror_url"])
            try:
                _apkmirror_flow(app_url, app_name, out_dir, arch_filter, dpi_filter, version_filter, auto_mode)
            except RuntimeError as e:
                if "Cloudflare" in str(e):
                    print(f"APKMirror blocked by Cloudflare: {e}")
                    hints = []
                    if not HEADLESS:
                        hints.append("use --headless flag")
                    hints.append("set APKTAP_COOKIE='cf_clearance=...'")
                    print(f"Try: {' or '.join(hints)}")
                    return
                raise
            return

        ver = best.get("version_name", "latest")
        vc = best.get("version_code", "")
        print(f"Version: {ver} ({vc})" if vc else f"Version: {ver}")
        out_name = re.sub(r'[^\w.-]', '_', app_name) + ".apk"
        out_path = os.path.join(out_dir, out_name)
        print(f"URL: {best['url']}")
        print(f"Saving to: {out_path}")
        sha = _sources.download(best, out_path)
        print(f"Done! SHA256: {sha}")
        return
    elif fdroid_flag and app_name:
        print(f"Searching for '{app_name}' on F-Droid...")
        results = _fdroid.search_by_name(app_name)
        if not results:
            print("Nothing found on F-Droid.")
            return
        seen = {}
        unique = []
        for n, p in results:
            if n not in seen:
                seen[n] = p
                unique.append((n, p))
        if len(unique) == 1 or auto_mode:
            pkg = unique[0][1]
            app_name = unique[0][0]
        else:
            idx = _pick([f"{n} ({p})" for n, p in unique], "App:")
            if idx is None:
                return
            pkg = unique[idx][1]
            app_name = unique[idx][0]
        res = _fdroid.search_by_package(pkg)
        if not res:
            print(f"Failed to get info for '{pkg}'.")
            return
        print(f"Version: {res['version_name']} ({res['version_code']})")
        out_name = re.sub(r'[^\w.-]', '_', app_name) + ".apk"
        out_path = os.path.join(out_dir, out_name)
        print(f"URL: {res['url']}")
        print(f"Saving to: {out_path}")
        sha = _fdroid.download(res["url"], out_path)
        print(f"Done! SHA256: {sha}")
        return
    elif org_repo:
        org, repo = org_repo
        app_url = f"{BASE}/apk/{org}/{repo}/"
        app_name = repo
    elif app_name and app_name.startswith("http"):
        app_url = app_name
        app_name = app_url.rstrip("/").split("/")[-1]
    elif app_name:
        print(f"Searching for '{app_name}'...")
        results = _sources.search_all(app_name)
        if not results:
            print("Nothing found.")
            return
        seen = {}
        unique = []
        for n, key, src in results:
            label = f"{n} [{src}]"
            if label not in seen:
                seen[label] = (n, key, src)
                unique.append((n, key, src))
        if len(unique) == 1 or auto_mode:
            picked = unique[0]
        else:
            idx = _pick([f"{n} [{src}]" for n, _, src in unique], "App:")
            if idx is None:
                return
            picked = unique[idx]
        app_name, key, src = picked
        if src == "Uptodown":
            dl = _uptodown.get_download_info(key)
            if dl and dl.get("url"):
                print(f"Source: Uptodown")
                print(f"Version: {dl.get('version_name', '?')}")
                out_name = re.sub(r'[^\w.-]', '_', app_name) + ".apk"
                out_path = os.path.join(out_dir, out_name)
                print(f"URL: {dl['url']}")
                print(f"Saving to: {out_path}")
                sha = _uptodown.download(dl["url"], out_path)
                print(f"Done! SHA256: {sha}")
                return
            print("  Uptodown failed, falling back to APKMirror...")
            res = _api.search_by_name(app_name)
            if not res:
                print("  Nothing on APKMirror either.")
                return
            app_url = _html.urljoin(BASE, res[0][1])
        elif src == "APKMirror":
            app_url = _html.urljoin(BASE, key)
        else:
            print(f"  Looking up {src} details...")
            best = _sources.get_latest(key)
            if best and best.get("url"):
                print(f"Source: {src}")
                print(f"Version: {best.get('version_name', '?')}")
                out_name = re.sub(r'[^\w.-]', '_', best.get("name", app_name)) + ".apk"
                out_path = os.path.join(out_dir, out_name)
                print(f"URL: {best['url']}")
                print(f"Saving to: {out_path}")
                sha = _sources.download(best, out_path)
                print(f"Done! SHA256: {sha}")
                return
            print(f"  {src} failed, falling back to APKMirror...")
            res_am = _api.search_by_package(key)
            if res_am:
                app_url = _html.urljoin(BASE, res_am[1])
            else:
                res_am2 = _api.search_by_name(app_name)
                if not res_am2:
                    print("  Nothing on APKMirror either.")
                    return
                app_url = _html.urljoin(BASE, res_am2[0][1])
    else:
        print("No valid arguments. Use --help for usage.")
        return

    _apkmirror_flow(app_url, app_name, out_dir, arch_filter, dpi_filter, version_filter, auto_mode)
