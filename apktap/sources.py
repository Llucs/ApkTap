import sys

from . import api as _apkmirror
from . import fdroid as _fdroid
from . import apkpure as _apkpure
from . import uptodown as _uptodown

SOURCES = [
    {"name": "APKPure",  "get": _apkpure.search_by_package,  "label": "APKPure"},
    {"name": "F-Droid",  "get": _fdroid.search_by_package,   "label": "F-Droid"},
    {"name": "Uptodown", "get": _uptodown.get_latest,        "label": "Uptodown"},
]


def search_all(query):
    results = []
    seen = set()
    for src_name, src in [("APKPure", _apkpure), ("F-Droid", _fdroid), ("APKMirror", _apkmirror), ("Uptodown", _uptodown)]:
        try:
            if hasattr(src, "search_by_name"):
                for name, key in src.search_by_name(query):
                    dedup = key if not key.startswith("/") else name
                    if dedup not in seen:
                        seen.add(dedup)
                        results.append((name, key, src_name))
        except Exception:
            continue
    return results


def get_latest(pkg_name, apkmirror_fallback=True):
    best = None

    for src in SOURCES:
        try:
            sys.stderr.write(f"  Trying {src['label']}...\n")
            info = src["get"](pkg_name)
            if info:
                info["source"] = src["label"]
                if not best or _is_newer(info, best):
                    best = info
        except Exception as e:
            sys.stderr.write(f"  {src['label']} failed: {e}\n")
            continue

    if not best and apkmirror_fallback:
        sys.stderr.write("  Trying APKMirror...\n")
        try:
            res = _apkmirror.search_by_package(pkg_name)
            if res:
                best = {
                    "name": res[0],
                    "package": pkg_name,
                    "source": "APKMirror",
                    "_apkmirror_url": res[1],
                    "version_name": None,
                    "version_code": None,
                    "url": None,
                }
        except Exception:
            pass

    return best


def _version_tuple(v):
    try:
        return tuple(int(x) for x in v.split("."))
    except ValueError:
        return ()


def _is_newer(a, b):
    ac = a.get("version_code")
    bc = b.get("version_code")
    if ac and bc:
        return int(ac) > int(bc)
    an = a.get("version_name", "")
    bn = b.get("version_name", "")
    if an and bn:
        av = _version_tuple(an)
        bv = _version_tuple(bn)
        if av and bv and av != bv:
            return av > bv
    if ac and not bc:
        return True
    return False


def download(app_info, output_path):
    url = app_info.get("url")
    source = app_info.get("source", "")

    if source == "F-Droid":
        return _fdroid.download(url, output_path)
    elif source == "APKPure":
        return _apkpure.download(url, output_path)
    elif source == "Uptodown":
        return _uptodown.download(url, output_path)
    elif source == "APKMirror":
        raise RuntimeError(
            "APKMirror download requires the full variant-selection flow. "
            "Use --pkg without --fdroid and the orchestrator will guide you."
        )

    raise RuntimeError(f"No download method for source: {source}")
