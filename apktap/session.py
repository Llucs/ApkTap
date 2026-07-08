import time
import requests
from bs4 import BeautifulSoup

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


class APKMSession:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(HEADERS)

    def get(self, url, *, delay=0.6, **kw):
        time.sleep(delay)
        kw.setdefault("timeout", 30)
        r = self.session.get(url, **kw)
        r.raise_for_status()
        return r

    def post(self, url, **kw):
        time.sleep(0.6)
        kw.setdefault("timeout", 15)
        r = self.session.post(url, **kw)
        return r

    def soup(self, url, **kw):
        return BeautifulSoup(self.get(url, **kw).text, "lxml")
