import hashlib
import gzip
import io
import json
import random
import time
import uuid
import urllib.request, urllib.parse

_API_BASE = "https://tapi.pureapk.com/v3"
_AUTH_KEY = "qNKrYmW8SSUqJ73k3P2yfMxRTo3sJTR"
_SIGN_SECRET = "d33cb23fd17fda8ea38be504929b77ef"

_HEADERS = {
    "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 14; SM-G955F Build/AP2A.240805.005); APKPure/3.20.6309 (Aegon)",
    "Ual-Access-Businessid": "projecta",
    "Accept-Encoding": "gzip",
}


def _make_project_a(device_uuid):
    return json.dumps({
        "device_info": {
            "abis": ["arm64-v8a", "armeabi-v7a"],
            "android_id": hashlib.md5(device_uuid.encode()).hexdigest()[:16],
            "brand": "samsung",
            "country": "United States",
            "country_code": "US",
            "imei": "",
            "language": "en-US",
            "manufacturer": "samsung",
            "mode": "SM-G955F",
            "os_ver": "34",
            "os_ver_name": "14",
            "platform": 1,
            "product": "dream2lte",
            "screen_height": 2888,
            "screen_width": 1440,
        },
        "host_app_info": {
            "build_no": "873",
            "channel": "",
            "md5": "",
            "pkg_name": "com.apkpure.aegon",
            "sdk_ver": "3.20.6309",
            "version_code": 3206397,
            "version_name": "3.20.6309",
        },
        "net_info": {
            "carrier_code": 0,
            "ipv4": "",
            "ipv6": "",
            "mac_address": "",
            "net_type": 1,
            "use_vpn": False,
            "wifi_bssid": "",
            "wifi_ssid": "",
        },
        "user_info": {
            "auth_key": _AUTH_KEY,
            "country": "United States",
            "country_code": "US",
            "guid": "",
            "language": "en-US",
            "qimei": "",
            "qimei_token": "",
            "user_id": "",
            "uuid": device_uuid,
        },
    })


def _make_headers():
    device_uuid = str(uuid.uuid4())
    project_a = _make_project_a(device_uuid)
    ext_info = json.dumps({
        "ext_info": json.dumps({"gaid": "", "oaid": ""}),
        "lbs_info": {
            "accuracy": 0, "city": "", "city_code": 0, "country": "",
            "country_code": "", "district": "", "latitude": 0,
            "longitude": 0, "province": "", "street": "",
        },
    })
    return {
        **_HEADERS,
        "Ual-Access-ProjectA": project_a,
        "Ual-Access-ExtInfo": ext_info,
        "Ual-Access-Sequence": str(uuid.uuid4()),
    }


def _sign_body(body):
    ts = str(int(time.time() * 1000))
    nonce = str(random.randint(10000000, 99999999))
    sig = hashlib.md5((body + ts + _SIGN_SECRET + nonce).encode()).hexdigest()
    return {"Ual-Access-Signature": sig, "Ual-Access-Nonce": nonce, "Ual-Access-Timestamp": ts}


def _request(method, url, data=None, params=None):
    hdrs = _make_headers()
    if data is not None:
        body = json.dumps(data)
        hdrs.update(_sign_body(body))
        hdrs["Content-Type"] = "application/json; charset=utf-8"
        req = urllib.request.Request(url, data=body.encode(), headers=hdrs, method=method)
    else:
        if params:
            qs = urllib.parse.urlencode(params)
            url = f"{url}?{qs}" if "?" not in url else f"{url}&{qs}"
        req = urllib.request.Request(url, headers=hdrs, method=method)
    try:
        resp = urllib.request.urlopen(req, timeout=15)
        raw = resp.read()
        ce = resp.headers.get("Content-Encoding", "")
        if "gzip" in ce:
            raw = gzip.decompress(raw)
        return json.loads(raw)
    except Exception:
        return None


def search_by_name(query):
    data = _request("GET", f"{_API_BASE}/search_query_new", params={
        "hl": "en-US", "key": query, "page": "1", "search_type": "active_search",
    })
    if not data:
        return []

    results = []
    seen = set()
    for section in data.get("data", {}).get("data", []):
        for item in section.get("data", []):
            ai = item.get("app_info", {})
            pkg = ai.get("package_name", "")
            if not pkg or pkg in seen:
                continue
            seen.add(pkg)
            results.append((ai.get("title", ""), pkg))
    return results


def search_by_package(pkg_name):
    data = _request("POST", f"{_API_BASE}/get_app_detail", {"package_name": pkg_name, "hl": "en-US"})
    if not data:
        return None
    detail = data.get("app_detail")
    if not detail:
        return None
    asset = detail.get("asset", {})
    url = asset.get("url", "")
    if not url:
        return None
    return {
        "name": detail.get("title", pkg_name),
        "package": pkg_name,
        "version_name": detail.get("version_name", ""),
        "version_code": detail.get("version_code"),
        "url": url,
        "source": "APKPure",
    }


def download(url, output_path):
    import hashlib, sys
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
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
