from html.parser import HTMLParser
from urllib.parse import urljoin


class _Node:
    __slots__ = ("tag", "attrs", "text", "children", "parent")
    def __init__(self, tag, attrs, parent=None):
        self.tag = tag
        self.attrs = dict(attrs)
        self.text = ""
        self.children = []
        self.parent = parent


VOID_ELEMENTS = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
})


class _Builder(HTMLParser):
    def __init__(self):
        super().__init__()
        self.root = _Node("__root__", [])
        self._stack = [self.root]
        self._buf = ""

    def handle_starttag(self, tag, attrs):
        self._flush()
        node = _Node(tag, attrs, self._stack[-1])
        self._stack[-1].children.append(node)
        if tag not in VOID_ELEMENTS:
            self._stack.append(node)

    def handle_endtag(self, tag):
        self._flush()
        if tag in VOID_ELEMENTS:
            return
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i].tag == tag:
                del self._stack[i:]
                break

    def handle_startendtag(self, tag, attrs):
        self._flush()
        node = _Node(tag, attrs, self._stack[-1])
        self._stack[-1].children.append(node)

    def handle_data(self, data):
        self._buf += data

    def handle_entityref(self, name):
        self._buf += {"amp": "&", "lt": "<", "gt": ">", "quot": '"', "apos": "'"}.get(name, f"&{name};")

    def handle_charref(self, name):
        try:
            self._buf += chr(int(name))
        except ValueError:
            self._buf += f"&#{name};"

    def _flush(self):
        t = self._buf.strip()
        if t:
            self._stack[-1].text = (self._stack[-1].text + " " + t).strip()
        self._buf = ""


def parse(html_str):
    b = _Builder()
    b.feed(html_str)
    return b.root


def _find_all(node, tag, class_, attrs_extra, out):
    if (tag is None or node.tag == tag) and _match(node, class_, attrs_extra):
        out.append(node)
    for c in node.children:
        _find_all(c, tag, class_, attrs_extra, out)


def _match(node, class_, attrs_extra):
    if class_ is not None:
        cls = node.attrs.get("class", "")
        if class_ not in cls.split():
            return False
    if attrs_extra:
        for k, v in attrs_extra.items():
            if node.attrs.get(k) != v:
                return False
    return True


def find_all(node, tag=None, class_=None, **attrs):
    out = []
    _find_all(node, tag, class_, attrs if attrs else None, out)
    return out


def find(node, tag=None, class_=None, **attrs):
    out = find_all(node, tag, class_, **attrs)
    return out[0] if out else None


def get_text(node):
    parts = []
    _get_text(node, parts)
    return "".join(parts).strip()


def _get_text(node, parts):
    if node.text:
        parts.append(node.text + " ")
    for c in node.children:
        _get_text(c, parts)
