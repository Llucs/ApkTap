import re, hashlib, sys
from urllib.parse import urljoin, quote

from .models import App, Version, Variant
from .session import APKMSession, BASE

_api = APKMSession()


def search_by_name(query):
    url = f"{BASE}/?post_type=app_release&searchtype=apk&s="
    soup = _api.soup(url + quote(query, safe=""))
    apps = []
    for row in soup.select("div.appRow"):
        a = row.select_one("h5.appRowTitle a")
        if not a:
            continue
        apps.append(App(name=a.get_text(strip=True), url=urljoin(BASE, a["href"])))
        if len(apps) >= 15:
            break
    return apps


def search_by_package(pkg_name):
    api_url = f"{BASE}/wp-json/apkm/v1/app_exists/"
    auth = "YXBpLXRvb2xib3gtZm9yLWdvb2dsZS1wbGF5OkNiVVcgQVVMZyBNRVJXIHU4M3IgS0s0SCBEbmJL"
    r = _api.post(
        api_url,
        json={"pnames": [pkg_name]},
        headers={"Authorization": f"Basic {auth}"},
    )
    if r.status_code != 200:
        return None
    for entry in r.json().get("data", []):
        if entry.get("pname") == pkg_name and entry.get("exists"):
            d = entry["app"]
            return App(name=d.get("name", ""), url=urljoin(BASE, d.get("link", "")), package=pkg_name)
    return None


def get_versions(app_url):
    soup = _api.soup(app_url)
    versions = []
    seen = set()
    for a in soup.select('.listWidget a.fontBlack[href]'):
        name = a.get_text(strip=True)
        if not name or name in seen:
            continue
        seen.add(name)
        versions.append(Version(name=name, url=urljoin(BASE, a["href"])))
    return versions


def get_variants(version_url):
    soup = _api.soup(version_url)
    table = soup.select_one(".variants-table")
    if not table:
        return []
    variants = []
    for row in table.select("div.table-row"):
        cells = row.select("div.table-cell")
        if len(cells) < 5:
            continue
        a = cells[4].select_one("a[href]")
        if not a:
            continue
        ver = cells[0].get_text(" ", strip=True)
        arch = cells[1].get_text(strip=True)
        android = cells[2].get_text(strip=True)
        dpi = cells[3].get_text(strip=True)
        ver_clean = re.sub(r'\s+(BUNDLE|APK)', '', ver).strip()
        variants.append(Variant(
            version=ver_clean,
            arch=arch,
            dpi=dpi,
            android=android,
            type="bundle" if "BUNDLE" in ver else "apk",
            url=urljoin(BASE, a["href"]),
        ))
    return variants


def get_download_url(variant_url):
    soup = _api.soup(variant_url)
    btn = soup.select_one("a.downloadButton[href]")
    if not btn:
        return None
    dl_page = urljoin(BASE, btn["href"])
    soup2 = _api.soup(dl_page)
    for sel in [
        "a[rel='nofollow'][href*='download.php']",
        "a[href*='key=']",
        ".card-with-tabs a[href]",
    ]:
        el = soup2.select_one(sel)
        if el:
            r = _api.get(urljoin(BASE, el["href"]), delay=0.3, allow_redirects=True, stream=True)
            r.close()
            return r.url
    return None


def download_file(download_url, output_path):
    r = _api.get(download_url, delay=0.3, stream=True)
    total = int(r.headers.get("content-length", 0))
    written = 0
    sha256 = hashlib.sha256()
    last_pct = -1
    with open(output_path, "wb") as f:
        for chunk in r.iter_content(chunk_size=65536):
            if not chunk:
                continue
            f.write(chunk)
            sha256.update(chunk)
            written += len(chunk)
            if total:
                pct = int(100 * written / total)
                if pct != last_pct:
                    last_pct = pct
                    sys.stderr.write(f"\r  {pct}% ({written // 1024 // 1024}MB / {total // 1024 // 1024}MB)")
                    sys.stderr.flush()
    sys.stderr.write(f"\r  100% ({written // 1024 // 1024}MB)\n")
    return sha256.hexdigest()
