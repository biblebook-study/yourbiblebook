#!/usr/bin/env python3
"""Compare original visible HTML text against study, excluding known ad blocks."""
import hashlib
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

BASE = "517c12ed0ba0c2b5f6a1922b3d91b0de01e9d5a2"
ROOT = Path(__file__).resolve().parents[1]
def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])

class Text(HTMLParser):
    void = set("area base br col embed hr img input link meta param source track wbr".split())
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.parts = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = set((a.get("class") or "").split())
        skip = (tag in {"script", "style", "noscript", "template"} or
                a.get("id") == "ads" or bool(classes & {
                    "block-type-counters", "block-type-siteinfo", "setup-bottom-panel"}))
        if tag not in self.void:
            self.stack.append((tag, skip or any(s for _, s in self.stack)))
    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.void:
            self.handle_endtag(tag)
    def handle_endtag(self, tag):
        for i in range(len(self.stack)-1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break
    def handle_data(self, data):
        if not any(s for _, s in self.stack):
            self.parts.append(data)
def normalized(raw):
    p = Text()
    p.feed(raw.decode("utf-8-sig"))
    p.close()
    return re.sub(r"\s+", " ", " ".join(p.parts)).strip()
def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()

def main():
    paths = [p for p in git("ls-tree", "-r", "--name-only", "-z", BASE).decode().split("\0") if p.endswith(".html")]
    failures = []
    checked = 0
    for name in paths:
        original = git("show", BASE + ":" + name)
        # Also compare non-content HTML files; no silent exclusions.
        target = ROOT / name
        if not target.is_file():
            failures.append(name + ": missing")
            continue
        current = target.read_bytes()
        checked += 1
        try:
            a, b = normalized(original), normalized(current)
        except UnicodeDecodeError:
            if original == current:
                print(name + ": non-UTF-8 file unchanged (byte comparison)")
            else:
                failures.append(name + ": non-UTF-8 file differs; manual review required")
            continue
        if digest(a) != digest(b):
            failures.append(name + ": text differs " + digest(a) + " != " + digest(b))
    print(f"Compared {checked}/{len(paths)} original HTML files")
    for failure in failures:
        print(failure)
    print(f"Failures: {len(failures)}")
    return bool(failures)
if __name__ == "__main__":
    sys.exit(main())
