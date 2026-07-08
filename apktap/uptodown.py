import urllib.request, urllib.parse
import json, re, hashlib, sys

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:135.0) Gecko/20100101 Firefox/135.0",
    "Referer": "https://en.uptodown.com/",
}


def search_by_name(query):
    data = urllib.parse.urlencode({"queryString": query}).encode()
    req = urllib.request.Request(
        "https://en.uptodown.com/android/en/s",
        data=data,
        headers={**_HEADERS, "Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        resp = urllib.request.urlopen(req, timeout=15)
        j = json.loads(resp.read())
    except Exception:
        return []

    results = []
    for a in j.get("data", {}).get("apps", []):
        name = re.sub(r"<[^>]*>", "", a.get("name", ""))
        url = a.get("url", "")
        if name and url:
            results.append((name, url))
    return results


def _slug_exists(slug):
    try:
        req = urllib.request.Request(
            f"https://{slug}.en.uptodown.com/android", method="HEAD", headers=_HEADERS
        )
        resp = urllib.request.urlopen(req, timeout=10)
        return resp.status == 200
    except Exception:
        return False


def _try_direct_slug(pkg_name):
    parts = pkg_name.lower().split(".")
    candidates = set()
    for p in parts:
        if len(p) >= 3 and p not in ("com", "org", "net", "io", "co", "uk", "app", "android"):
            candidates.add(p)
    for i in range(len(parts) - 1):
        pair = f"{parts[i]}-{parts[i+1]}"
        if len(pair) >= 5:
            candidates.add(pair)
    for slug in sorted(candidates, key=len, reverse=True):
        if _slug_exists(slug):
            return slug
    return None


def search_by_package(pkg_name):
    parts = pkg_name.lower().split(".")
    queries = []
    seen_queries = set()
    for p in reversed(parts):
        if len(p) >= 4 and p not in seen_queries:
            queries.append(p)
            seen_queries.add(p)
    if len(parts) >= 2:
        q = " ".join(parts[1:])
        if q not in seen_queries:
            queries.append(q)
    if not queries:
        queries = [parts[-1]]

    seen_urls = set()
    for query in queries:
        for name, url in search_by_name(query):
            if url in seen_urls:
                continue
            seen_urls.add(url)
            if pkg_name.lower() in url.lower():
                return {"name": name, "url": url}
            slug = url.split("//")[1].split(".")[0]
            if any(p == slug for p in parts):
                return {"name": name, "url": url}

    slug = _try_direct_slug(pkg_name)
    if slug:
        url = f"https://{slug}.en.uptodown.com/android"
        name = slug.replace("-", " ").title()
        return {"name": name, "url": url}

    return None


def get_download_info(app_url):
    slug = app_url.split("//")[1].split(".")[0]
    try:
        req = urllib.request.Request(app_url.rstrip("/") + "/dw", headers=_HEADERS)
        resp = urllib.request.urlopen(req, timeout=15)
        html = resp.read().decode("utf-8", errors="replace")
    except Exception:
        return None

    version_m = re.search(r'<div class="version">([^<]+)', html)
    hash_m = re.search(r'data-url="([^"]+)"\s+data-download', html)
    if not version_m or not hash_m:
        return None

    version = version_m.group(1).strip()
    dl_hash = hash_m.group(1)
    is_xapk = "button variants" in html
    version_code = None
    vc_m = re.search(r'data-version-code=["\']?(\d+)', html)
    if vc_m:
        version_code = vc_m.group(1)

    result = {
        "version_name": version,
        "version_code": version_code,
        "hash": dl_hash,
        "slug": slug,
        "is_xapk": is_xapk,
        "url": f"https://dw.uptodown.net/dwn/{dl_hash}{slug}-{version.replace('.', '-')}.apk",
    }

    if is_xapk:
        file_id_m = re.search(r'data-file-id="(\d+)"', html)
        if file_id_m:
            file_id = file_id_m.group(1)
            var_url = f"https://{slug}.en.uptodown.com/android/download/{file_id}-x"
            try:
                vreq = urllib.request.Request(var_url, headers=_HEADERS)
                vresp = urllib.request.urlopen(vreq, timeout=15)
                vhtml = vresp.read().decode("utf-8", errors="replace")
                vhash_m = re.search(r'data-url="([^"]+)"\s+data-download', vhtml)
                if vhash_m:
                    result["hash"] = vhash_m.group(1)
                    result["url"] = f"https://dw.uptodown.net/dwn/{vhash_m.group(1)}{slug}-{version.replace('.', '-')}.xapk"
            except Exception:
                pass

    return result


def get_latest(pkg_name):
    info = search_by_package(pkg_name)
    if not info:
        return None
    dl_info = get_download_info(info["url"])
    if not dl_info:
        return None
    return {
        "name": info["name"],
        "package": pkg_name,
        "version_name": dl_info["version_name"],
        "version_code": dl_info.get("version_code"),
        "url": dl_info["url"],
        "source": "Uptodown",
    }


def download(url, output_path):
    req = urllib.request.Request(url, headers=_HEADERS)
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
