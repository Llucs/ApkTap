import urllib.request, urllib.error, urllib.parse
import http.cookiejar
import gzip, time, json, subprocess, io, os, re, sys

BASE = "https://www.apkmirror.com"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:135.0) Gecko/20100101 Firefox/135.0",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "Accept-Encoding": "gzip, deflate",
    "DNT": "1",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
}

HEADLESS = False

_cj = http.cookiejar.CookieJar()


def _load_cookie(val):
    if not val:
        return
    for pair in val.split(";"):
        pair = pair.strip()
        if "=" in pair:
            name, val = pair.split("=", 1)
            c = http.cookiejar.Cookie(
                version=0, name=name.strip(), value=val.strip(),
                port=None, port_specified=False,
                domain="www.apkmirror.com", domain_specified=True,
                domain_initial_dot=False, path="/", path_specified=True,
                secure=True, expires=None, discard=True,
                comment=None, comment_url=None, rest={},
            )
            _cj.set_cookie(c)


_load_cookie(os.environ.get("APKTAP_COOKIE", ""))

_opener = urllib.request.build_opener(
    urllib.request.HTTPCookieProcessor(_cj),
    urllib.request.HTTPRedirectHandler(),
)


class _FakeResponse:
    def __init__(self, data, headers=None, final_url=""):
        self._buf = io.BytesIO(data if isinstance(data, bytes) else data.encode())
        self._h = headers or {}
        self._url = final_url

    def read(self, n=-1):
        return self._buf.read(n)

    def geturl(self):
        return self._url

    @property
    def headers(self):
        return self._h


def _get_cookie():
    return os.environ.get("APKTAP_COOKIE", "")


def _is_cloudflare(body):
    return b"Just a moment" in body[:2000]


def _find_curl():
    for name in ["curl_chrome116", "curl-impersonate", "curl"]:
        try:
            subprocess.run([name, "--version"], capture_output=True, timeout=5)
            return name
        except FileNotFoundError:
            continue
    return None


def _cloudscraper_fetch(url, **kw):
    try:
        import cloudscraper as _cs
    except ImportError:
        return None
    try:
        r = _cs.create_scraper().get(url, timeout=30, headers={k: v for k, v in HEADERS.items()})
        if r.status_code == 200:
            return _FakeResponse(r.content, dict(r.headers), r.url)
    except Exception:
        pass
    return None


def _curl_cffi_fetch(url, **kw):
    try:
        from curl_cffi import requests as _cr
    except ImportError:
        return None
    try:
        s = _cr.Session(impersonate="chrome131")
        r = s.get(url, timeout=30, headers={k: v for k, v in HEADERS.items()})
        if r.status_code == 200:
            return _FakeResponse(r.content, dict(r.headers), r.url)
    except Exception:
        pass
    return None


def _curl_fetch(url, method="GET", data=None, headers_out=None, timeout=30):
    curl = _find_curl()
    if not curl:
        return None

    cmd = [curl, "-s", "-L", "--compressed", "--max-time", str(timeout)]
    if curl == "curl":
        cmd.append("--http2")
    if method == "HEAD":
        cmd.append("-I")
    elif method == "POST":
        cmd.extend(["-X", "POST"])
        if data:
            cmd.extend(["--data-binary", data.decode() if isinstance(data, bytes) else data])
    for k, v in HEADERS.items():
        cmd.extend(["-H", f"{k}: {v}"])
    if headers_out:
        for k, v in headers_out.items():
            cmd.extend(["-H", f"{k}: {v}"])
    cookie = _get_cookie()
    if cookie:
        cmd.extend(["-H", f"Cookie: {cookie}"])
    cmd.append(url)

    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout + 5)
    except FileNotFoundError:
        return None
    if r.returncode != 0:
        return None

    out = r.stdout
    if _is_cloudflare(out):
        return None

    if method == "HEAD":
        for line in out.decode(errors="replace").splitlines():
            if line.lower().startswith("location:"):
                return _FakeResponse(b"", final_url=line.split(":", 1)[1].strip())
        return _FakeResponse(b"", final_url=url)

    return _FakeResponse(out)


class _Browser:
    _pw = None
    _browser = None
    _context = None

    @classmethod
    def ensure(cls):
        if cls._browser is not None:
            return
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            print("Installing Playwright...", file=sys.stderr)
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", "playwright", "-q"],
                timeout=120,
            )
            print("Installing Chromium...", file=sys.stderr)
            subprocess.check_call(
                [sys.executable, "-m", "playwright", "install", "chromium", "--only-shell"],
                timeout=300,
            )
            from playwright.sync_api import sync_playwright

        cls._pw = sync_playwright().start()
        cls._browser = cls._pw.chromium.launch(
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu",
            ],
        )
        cls._context = cls._browser.new_context(
            user_agent=HEADERS["User-Agent"],
            locale="en-US",
            viewport={"width": 1920, "height": 1080},
        )

    @classmethod
    def close(cls):
        if cls._context:
            cls._context.close()
            cls._context = None
        if cls._browser:
            cls._browser.close()
            cls._browser = None
        if cls._pw:
            cls._pw.stop()
            cls._pw = None


_BROWSER_STEALTH_INIT = r"""
Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
window.chrome = { runtime: {} };
Object.defineProperty(navigator, 'plugins', {
    get: () => [1, 2, 3, 4, 5],
});
Object.defineProperty(navigator, 'languages', {
    get: () => ['en-US', 'en'],
});
"""


def _browser_get(url, method="GET", timeout=60):
    _Browser.ensure()
    page = _Browser._context.new_page()
    page.add_init_script(_BROWSER_STEALTH_INIT)
    try:
        page.goto(url, timeout=timeout * 1000, wait_until="networkidle")
        body = page.content()
        return _FakeResponse(
            body.encode("utf-8"),
            {"Content-Type": "text/html; charset=utf-8"},
            page.url,
        )
    except Exception:
        return None
    finally:
        page.close()


def _browser_resolve_redirect(url, timeout=60):
    _Browser.ensure()
    page = _Browser._context.new_page()
    page.add_init_script(_BROWSER_STEALTH_INIT)
    try:
        page.goto(url, timeout=timeout * 1000, wait_until="domcontentloaded")
        return page.url
    except Exception:
        return page.url if page.url != "about:blank" else None
    finally:
        page.close()


def _open(url, method="GET", data=None, headers_out=None, timeout=30):
    if isinstance(url, str):
        url = urllib.parse.urlsplit(url).geturl()
    req = urllib.request.Request(url, method=method, data=data)
    for k, v in HEADERS.items():
        req.add_header(k, v)
    if headers_out:
        for k, v in headers_out.items():
            req.add_header(k, v)
    cookie = _get_cookie()
    if cookie:
        req.add_header("Cookie", cookie)
    try:
        return _opener.open(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        if e.code == 403:
            raw = e.read()
            ce = e.headers.get("Content-Encoding", "")
            body = gzip.decompress(raw) if "gzip" in ce else raw
            if _is_cloudflare(body):
                for fallback in [_curl_fetch, _cloudscraper_fetch, _curl_cffi_fetch]:
                    fr = fallback(url, method, data, headers_out, timeout)
                    if fr is not None:
                        return fr
                if HEADLESS:
                    fr = _browser_get(url, method, timeout=300)
                    if fr is not None:
                        return fr
                hints = []
                if not _get_cookie():
                    hints.append(
                        "set APKTAP_COOKIE='cf_clearance=...' "
                        "(get from browser devtools after solving the challenge)"
                    )
                if not HEADLESS:
                    hints.append("use --headless flag (auto-installs Chromium browser)")
                try:
                    import curl_cffi
                    hints.append("pip install cloudscraper or curl-cffi for automatic bypass")
                except ImportError:
                    hints.append("pip install cloudscraper or curl-cffi for automatic bypass")
                cl = _find_curl()
                if cl and cl != "curl":
                    hints.append("install curl-impersonate (pkg install curl-impersonate)")
                hint = " | ".join(hints) if hints else "no bypass available"
                raise RuntimeError(
                    f"HTTP 403: Cloudflare blocked {url}\n"
                    f"Help: {hint}"
                ) from e
            raise RuntimeError(f"HTTP 403: {url}") from e
        raise RuntimeError(f"HTTP {e.code}: {url}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"URL error: {e.reason}") from e


def _body(resp):
    content = resp.read()
    if hasattr(resp.headers, "get"):
        ce = resp.headers.get("Content-Encoding", "")
    else:
        ce = ""
    if "gzip" in ce:
        content = gzip.decompress(content)
    return content


def get(url, delay=0.6, **kw):
    time.sleep(delay)
    return _body(_open(url, **kw)).decode("utf-8", errors="replace")


def get_bytes(url, delay=0.3, **kw):
    time.sleep(delay)
    resp = _open(url, **kw)
    return _body(resp), resp.headers, resp.geturl()


def resolve_redirect(url, delay=0.3):
    time.sleep(delay)
    if HEADLESS:
        return _browser_resolve_redirect(url)
    resp = _open(url)
    resp.read()
    return resp.geturl()


def browser_resolve_redirect(url, delay=0.3, timeout=60):
    time.sleep(delay)
    return _browser_resolve_redirect(url, timeout)


def post(url, json_data, headers_out=None, delay=0.6):
    time.sleep(delay)
    data = json.dumps(json_data).encode("utf-8")
    hdrs = {"Content-Type": "application/json"}
    if headers_out:
        hdrs.update(headers_out)
    resp = _open(url, method="POST", data=data, headers_out=hdrs)
    return _body(resp).decode("utf-8", errors="replace")
