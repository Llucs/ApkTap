import re, hashlib, sys

from . import http, html
from .http import BASE


def search_by_name(query):
    from urllib.parse import quote
    body = http.get(f"{BASE}/?post_type=app_release&searchtype=apk&s={quote(query, safe='')}")
    root = html.parse(body)
    results = []
    for row in html.find_all(root, "div", "appRow"):
        a = html.find(row, "a", "fontBlack")
        if not a:
            continue
        name = html.get_text(a)
        href = a.attrs.get("href", "")
        if not name or not href:
            continue
        results.append((name, href))
        if len(results) >= 15:
            break
    return results


def search_by_package(pkg_name):
    api_url = f"{BASE}/wp-json/apkm/v1/app_exists/"
    auth = "YXBpLXRvb2xib3gtZm9yLWdvb2dsZS1wbGF5OkNiVVcgQVVMZyBNRVJXIHU4M3IgS0s0SCBEbmJL"
    raw = http.post(api_url, {"pnames": [pkg_name]}, {"Authorization": f"Basic {auth}"})
    import json
    for entry in json.loads(raw).get("data", []):
        if entry.get("pname") == pkg_name and entry.get("exists"):
            d = entry["app"]
            return (d.get("name", ""), d.get("link", ""))
    return None


def get_versions(app_url):
    root = html.parse(http.get(app_url))
    widget = html.find(root, class_="listWidget")
    if not widget:
        return []
    versions = []
    seen = set()
    for a in html.find_all(widget, "a", "fontBlack"):
        name = html.get_text(a)
        href = a.attrs.get("href", "")
        if not name or not href or name in seen:
            continue
        seen.add(name)
        versions.append((name, href))
    return versions


def _is_variant_row(row):
    cells = html.find_all(row, "div", "table-cell")
    if len(cells) < 5:
        return False
    a = html.find(cells[4], "a")
    if not a:
        return False
    href = a.attrs.get("href", "")
    if not href or "#" in href:
        return False
    vals = [html.get_text(c) for c in cells[:4]]
    if not any(v.strip() for v in vals):
        return False
    return True


def get_variants(version_url):
    root = html.parse(http.get(version_url))
    table = html.find(root, class_="variants-table")
    if not table:
        return []
    variants = []
    for row in html.find_all(table, "div", "table-row"):
        if not _is_variant_row(row):
            continue
        cells = html.find_all(row, "div", "table-cell")
        a = html.find(cells[4], "a")
        ver_a = html.find(cells[0], "a")
        ver = html.get_text(ver_a) if ver_a else html.get_text(cells[0])
        arch = html.get_text(cells[1])
        android = html.get_text(cells[2])
        dpi = html.get_text(cells[3])
        ver_clean = re.sub(r'\s+(BUNDLE|APK)', '', ver).strip()
        variants.append({
            "version": ver_clean,
            "arch": arch,
            "dpi": dpi,
            "android": android,
            "type": "bundle" if "BUNDLE" in ver else "apk",
            "url": a.attrs.get("href", ""),
        })
    return variants


def get_download_url(variant_url):
    root = html.parse(http.get(variant_url))
    btn = html.find(root, "a", "downloadButton")
    if not btn:
        return None
    dl_page = html.urljoin(BASE, btn.attrs.get("href", ""))
    root2 = html.parse(http.get(dl_page))
    el = html.find(root2, "a", attrs={"rel": "nofollow"})
    if not el or "download.php" not in el.attrs.get("href", ""):
        el = None
        for cand in html.find_all(root2, "a"):
            if "key=" in cand.attrs.get("href", ""):
                el = cand
                break
    if not el:
        card = html.find(root2, class_="card-with-tabs")
        if card:
            el = html.find(card, "a")
    if not el:
        return None
    return http.resolve_redirect(html.urljoin(BASE, el.attrs.get("href", "")))


def download_file(download_url, output_path):
    body, headers, _ = http.get_bytes(download_url)
    total = int(headers.get("Content-Length", 0) or headers.get("content-length", 0) or 0)
    sha256 = hashlib.sha256()
    written = 0
    last_pct = -1
    with open(output_path, "wb") as f:
        remaining = body
        while remaining:
            chunk = remaining[:65536]
            remaining = remaining[65536:]
            f.write(chunk)
            sha256.update(chunk)
            written += len(chunk)
            if total:
                pct = int(100 * written / total)
                if pct != last_pct:
                    last_pct = pct
                    sys.stderr.write(f"\r  {pct}% ({written // 1048576}MB / {total // 1048576}MB)")
                    sys.stderr.flush()
    sys.stderr.write(f"\r  100% ({written // 1048576}MB)\n")
    return sha256.hexdigest()
