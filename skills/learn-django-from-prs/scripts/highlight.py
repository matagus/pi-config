#!/usr/bin/env python3
"""highlight.py — server-side highlight.js for lesson snippets, no JS in the artifact.

Emits `<pre class="hljs"><code …>` markup using the same highlight.js `common`
bundle and github/github-dark theme CSS that the pi-artifacts markdown stack
uses, so HTML lessons get identical colouring to markdown lessons.

Usage:
  highlight.py <language> [input-file]        # default language: python
  echo 'print(1)' | highlight.py python
  highlight.py python django/db/models/query.py --lines 40-62  # slice first (provenance-safe)

Output: highlighted HTML ready to paste into an artifact's index.html. Nothing
is escaped twice; entities are produced here exactly once.

Requires highlight.js reachable from the pi-artifacts install. Falls back to
plain escaped <pre><code> if it is not found, so a lesson never fails on this.
"""
import html
import re
import subprocess
import sys

PKG_CANDIDATES = [
    "~/.pi/agent/npm/node_modules/@jakeryderv/pi-artifacts",
    "/usr/local/lib/node_modules/@jakeryderv/pi-artifacts",
]


def find_pkg():
    """Return the highlight.js package dir, found by walking up from pi-artifacts.

    npm hoists siblings into one node_modules, and scoped packages add a level
    (.../node_modules/@jakeryderv/pi-artifacts), so take dirname twice then probe.
    """
    import os
    for c in PKG_CANDIDATES:
        pkg = os.path.abspath(os.path.expanduser(c))
        d = pkg
        for _ in range(6):
            d = os.path.dirname(d)
            cand = os.path.join(d, "highlight.js")
            if os.path.isfile(os.path.join(cand, "package.json")):
                return cand
    return None


def hljs_via_node(code: str, lang: str):
    """Run highlight.js through node, matching markdown.ts options exactly."""
    pkg = find_pkg()
    if not pkg:
        return None
    script = r'''
const path = require("path");
const m = %s;
const req = require("module").createRequire(path.join(m, "package.json"));
let hl = req("./lib/common");
if (hl.default) hl = hl.default;
const chunks = [];
process.stdin.on("data", d => chunks.push(d));
process.stdin.on("end", () => {
  const code = Buffer.concat(chunks).toString("utf8");
  const lang = process.argv[1];
  if (!hl.getLanguage(lang)) { process.stdout.write("__NOGRAMMAR__"); return; }
  process.stdout.write(hl.highlight(code, {language: lang, ignoreIllegals: true}).value);
});
''' % repr(pkg)
    try:
        r = subprocess.run(
            ["node", "-e", script, lang], input=code.encode(),
            capture_output=True, timeout=30, cwd=pkg)
    except Exception:
        return None
    if r.returncode != 0:
        return None
    out = r.stdout.decode("utf-8", "replace")
    if not out or out == "__NOGRAMMAR__":
        return None
    return out


def slice_lines(text: str, spec: str):
    m = re.fullmatch(r"(\d+)(?:-(\d+))?", spec)
    if not m:
        raise SystemExit(f"bad --lines spec: {spec} (use 40 or 40-62)")
    start = int(m.group(1))
    end = int(m.group(2)) if m.group(2) else len(text.split("\n"))
    lines = text.split("\n")
    return "\n".join(lines[start - 1:end])


THEME_LINKS = (
    '<link rel="stylesheet" href="/runtime/hljs/github.min.css"\n'
    '      media="(prefers-color-scheme: light)">\n'
    '  <link rel="stylesheet" href="/runtime/hljs/github-dark.min.css"\n'
    '      media="(prefers-color-scheme: dark)">'
)


def main():
    args = sys.argv[1:]
    links_only = "--links" in args
    args = [a for a in args if a != "--links"]
    if links_only:
        print(THEME_LINKS)
        return

    lang = args[0] if args else "python"
    rest = args[1:]
    lines_spec = None
    infile = None
    i = 0
    while i < len(rest):
        if rest[i] == "--lines":
            lines_spec = rest[i + 1]; i += 2
        else:
            infile = rest[i]; i += 1

    if infile:
        with open(infile, encoding="utf-8", errors="replace") as f:
            code = f.read()
    else:
        code = sys.stdin.read()

    if lines_spec:
        code = slice_lines(code, lines_spec)
    code = code.rstrip("\n")

    highlighted = hljs_via_node(code, lang)
    if highlighted is None:
        # Deterministic fallback: uncoloured but correct.
        sys.stderr.write("note: highlight.js unavailable; emitted plain escaped block\n")
        print(f'<pre><code class="language-{html.escape(lang)}">{html.escape(code)}</code></pre>')
        return

    print('<pre class="hljs"><code class="language-%s">%s</code></pre>'
          % (html.escape(lang), highlighted))


if __name__ == "__main__":
    main()
