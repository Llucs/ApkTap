import urllib.request, json, re, hashlib, sys

from . import html as _html

BASE = "https://f-droid.org"
API = "https://f-droid.org/api/v1/packages"

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:135.0) Gecko/20100101 Firefox/135.0",
}


def search_by_package(pkg_name):
    try:
        req = urllib.request.Request(f"{API}/{pkg_name}", headers=_HEADERS)
        resp = urllib.request.urlopen(req, timeout=15)
        data = json.loads(resp.read())
    except Exception:
        return None

    suggested = data.get("suggestedVersionCode")
    packages = data.get("packages", [])
    if not packages:
        return None

    target = None
    for p in packages:
        if p["versionCode"] == suggested:
            target = p
            break
    if not target:
        target = packages[0]

    name = _scrape_app_name(pkg_name) or pkg_name

    apk_url = f"{BASE}/repo/{pkg_name}_{target['versionCode']}.apk"

    return {
        "name": name,
        "package": pkg_name,
        "version_name": target["versionName"],
        "version_code": target["versionCode"],
        "url": apk_url,
    }


def search_by_name(query):
    from urllib.parse import quote
    try:
        url = f"https://search.f-droid.org/?q={quote(query)}"
        req = urllib.request.Request(url, headers=_HEADERS)
        resp = urllib.request.urlopen(req, timeout=15)
        body = resp.read().decode("utf-8", errors="replace")
    except Exception:
        return []

    root = _html.parse(body)
    results = []
    for a in _html.find_all(root, "a", "package-header"):
        href = a.attrs.get("href", "")
        name_el = _html.find(a, "h4", "package-name")
        if not name_el:
            continue
        name = _html.get_text(name_el)
        if not name or not href:
            continue
        m = re.search(r"/packages/([^/]+)", href)
        if m:
            results.append((name, m.group(1)))
    return results


def _scrape_app_name(pkg_name):
    try:
        req = urllib.request.Request(
            f"{BASE}/en/packages/{pkg_name}/", headers=_HEADERS
        )
        resp = urllib.request.urlopen(req, timeout=10)
        body = resp.read().decode("utf-8", errors="replace")
        root = _html.parse(body)
        for tag in ("h1", "h2", "h3"):
            el = _html.find(root, tag)
            if el:
                text = _html.get_text(el)
                if "(" in text:
                    text = text.split("(")[0].strip()
                if text and not text.startswith(("Version", "Donate", "Find")):
                    return text
    except Exception:
        pass
    return None


def get_versions(pkg_name):
    try:
        req = urllib.request.Request(f"{API}/{pkg_name}", headers=_HEADERS)
        resp = urllib.request.urlopen(req, timeout=15)
        data = json.loads(resp.read())
    except Exception:
        return []

    versions = []
    for p in data.get("packages", []):
        versions.append({
            "name": p["versionName"],
            "code": p["versionCode"],
        })
    return versions


def get_download_url(pkg_name, version_code=None):
    if version_code:
        url = f"{BASE}/repo/{pkg_name}_{version_code}.apk"
    else:
        data = search_by_package(pkg_name)
        if not data:
            return None
        return data["url"]
    return url


def download(download_url, output_path):
    req = urllib.request.Request(download_url, headers=_HEADERS)
    resp = urllib.request.urlopen(req, timeout=120)
    total = int(resp.headers.get("Content-Length", 0) or 0)
    sha256 = hashlib.sha256()
    written = 0
    last_pct = -1
    with open(output_path, "wb") as f:
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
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
