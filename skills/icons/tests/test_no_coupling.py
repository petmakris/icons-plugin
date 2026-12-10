"""Every tool is its own sandbox: no code names another repository's folder or a home-relative projects folder."""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
CODE = (".py", ".sh", ".js", ".mjs", ".ts")
SKIP = {".git", ".scratch", "node_modules", "__pycache__", ".pytest_cache"}
HOMES = "|".join(["/Us" + "ers/[^/\\s\"']+", "/ho" + "me/[^/\\s\"']+"])
BAD = re.compile(r"(\$HOME|\$\{HOME\}|~|" + HOMES + r")/projects\b|\bprojects/[A-Za-z0-9_.-]+")


def code_files():
    for dp, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for f in files:
            if f.endswith(CODE) or (dp.endswith("bin") and not f.endswith(".md")):
                yield os.path.join(dp, f)


def test_no_code_reaches_into_another_projects_folder():
    me = os.path.abspath(__file__)
    hits = []
    for path in code_files():
        if os.path.abspath(path) == me:
            continue
        for n, line in enumerate(open(path, encoding="utf-8", errors="replace"), 1):
            if BAD.search(line):
                hits.append("%s:%d: %s" % (os.path.relpath(path, ROOT), n, line.strip()[:100]))
    assert not hits, "\n".join(hits)
