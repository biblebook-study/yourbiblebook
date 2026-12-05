#!/usr/bin/env python3
"""Read-only audit of original images and HTML references."""
from verify_texts import BASE, ROOT, git, Text
from collections import Counter
from urllib.parse import urlsplit, unquote
import posixpath
import sys
import re

class References(Text):
    def __init__(self):
        super().__init__()
        self.refs = Counter()
    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        if any(s for _, s in self.stack):
            return
        a = dict(attrs)
        if tag == "a" and not a.get("href") and a.get("data-original-href"):
            u = a["data-original-href"]
            if urlsplit(u).hostname in ("www.youtube.com", "youtu.be", "yehezkeel.narod.ru"):
                a["href"] = u
        for key in (("src", "data-src") if tag == "img" else ("href",) if tag == "a" else ()):
            if a.get(key):
                self.refs[(tag, a[key])] += 1

def refs(raw):
    p = References()
    p.feed(raw.decode("utf-8-sig"))
    p.close()
    return p.refs

def local(page, url):
    try:
        u = urlsplit(url)
    except ValueError:
        return None
    if u.scheme and u.scheme not in ("http", "https"):
        return None
    if u.netloc and u.hostname not in ("yourbiblebook.ru", "www.yourbiblebook.ru", "biblebook-study.github.io"):
        return None
    path = unquote(u.path)
    if not path:
        return page
    if path.startswith("/yourbiblebook/"):
        path = path[len("/yourbiblebook/"):]
    elif path.startswith("/") or u.netloc:
        path = path.lstrip("/")
    else:
        path = posixpath.join(posixpath.dirname(page), path)
    if not path or path.endswith("/"):
        path += "index.html"
    return posixpath.normpath(path)

def main():
    old = set(git("ls-tree", "-r", "--name-only", "-z", BASE).decode().split("\0")) - {""}
    now = set(git("ls-files", "-z").decode().split("\0")) - {""}
    errors, existing = set(), set()
    images = {p for p in old if p.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".bmp", ".ico", ".avif"))}
    for p in sorted(images):
        if not (ROOT / p).is_file():
            errors.add("Missing image: " + p)
        elif git("show", BASE + ":" + p) != (ROOT / p).read_bytes():
            errors.add("Changed image: " + p)
    checked = 0
    for p in sorted((old | now)):
        if not p.endswith(".html"):
            continue
        before = git("show", BASE + ":" + p) if p in old else b""
        if not (ROOT / p).is_file():
            errors.add("Missing page: " + p)
            continue
        after = (ROOT / p).read_bytes()
        try:
            a, b = refs(before), refs(after)
        except UnicodeDecodeError:
            if before != after:
                errors.add("Non-UTF-8 file changed: " + p)
            continue
        checked += 1
        # Accept only one-for-one Word footnote migrations to unique local anchors.
        from html.parser import HTMLParser
        class Anchors(HTMLParser):
            def __init__(self):
                super().__init__(); self.targets = Counter()
            def handle_starttag(self, tag, attrs):
                d = dict(attrs)
                for v in {d.get('id'), d.get('name')} - {None}:
                    self.targets[v] += 1
        anchors = Anchors(); anchors.feed(after.decode('utf-8-sig'))
        surplus = b-a
        for (tag, url), count in list((a-b).items()):
            u = urlsplit(url)
            frag = unquote(u.fragment)
            key = ('a', '#'+frag)
            if tag == 'a' and u.scheme == 'file' and re.fullmatch(r'_?ftn(?:ref)?\d+', frag, re.I) and anchors.targets[frag] == 1 and surplus[key] >= count:
                a[(tag,url)] -= count
                a[key] += count
                surplus[key] -= count
        for (tag, url), count in (a-b).items():
            errors.add(f"Removed {tag}: {p} -> {url} ({count})")
        for tag, url in b:
            dest = local(p, url)
            if dest is None:
                continue
            if dest.startswith("../") or not (ROOT / dest).is_file():
                msg = f"{p} -> {url}"
                if (tag, url) in a and dest not in old:
                    existing.add(msg)
                else:
                    errors.add("Broken reference: " + msg)
    for msg in sorted(existing):
        print("PRE-EXISTING:", msg)
    for msg in sorted(errors):
        print("FAIL:", msg)
    print(f"HTML pages checked: {checked}; original image files: {len(images)}")
    print(f"Pre-existing broken references: {len(existing)}")
    print(f"Failures: {len(errors)}")
    return bool(errors)

if __name__ == "__main__":
    sys.exit(main())
