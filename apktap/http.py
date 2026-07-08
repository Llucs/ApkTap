import urllib.request, urllib.error, gzip, time, json

BASE = "https://www.apkmirror.com"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:135.0) Gecko/20100101 Firefox/135.0",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "Accept-Encoding": "gzip, deflate",
    "DNT": "1",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
}


def _open(url, method="GET", data=None, headers_out=None, timeout=30):
    req = urllib.request.Request(url, method=method, data=data)
    for k, v in HEADERS.items():
        req.add_header(k, v)
    if headers_out:
        for k, v in headers_out.items():
            req.add_header(k, v)
    try:
        resp = urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {url}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"URL error: {e.reason}") from e
    return resp


def _body(resp):
    content = resp.read()
    ce = resp.headers.get("Content-Encoding", "")
    if "gzip" in ce:
        content = gzip.decompress(content)
    return content


def get(url, delay=0.6, **kw):
    time.sleep(delay)
    resp = _open(url, **kw)
    return _body(resp).decode("utf-8", errors="replace")


def get_bytes(url, delay=0.3, **kw):
    time.sleep(delay)
    resp = _open(url, **kw)
    return _body(resp), resp.headers, resp.geturl()


def resolve_redirect(url, delay=0.3):
    time.sleep(delay)
    resp = _open(url)
    resp.read()
    return resp.geturl()


def post(url, json_data, headers_out=None, delay=0.6):
    time.sleep(delay)
    data = json.dumps(json_data).encode("utf-8")
    hdrs = {"Content-Type": "application/json"}
    if headers_out:
        hdrs.update(headers_out)
    resp = _open(url, method="POST", data=data, headers_out=hdrs)
    return _body(resp).decode("utf-8", errors="replace")
