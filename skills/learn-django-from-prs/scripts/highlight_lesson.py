#!/usr/bin/env python3
"""highlight_lesson.py — add hljs colouring to an authored lesson artifact in place.

Finds `<pre><code …>escaped source</code></pre>` blocks, unescapes them, runs
them through highlight.js (same bundle/options as the pi-artifacts markdown
stack), and rewrites the block as `<pre class="hljs"><code class="language-python">…`.
Also injects the theme <link> tags once, if absent.

Usage:
  highlight_lesson.py <index.html path> [--lang python] [--dry-run]

Idempotent: blocks already marked `class="hljs"` are skipped, so re-running after
an edit only processes new ones. Language is inferred from a leading comment or
the `language-*` class, defaulting to python. Never invents content — if a block
fails to highlight it is left untouched rather than mangled.
"""
import html
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import highlight as HL  # noqa: E402

THEME_LIGHT = '<link rel="stylesheet" href="/runtime/hljs/github.min.css" media="(prefers-color-scheme: light)">'
THEME_DARK = '<link rel="stylesheet" href="/runtime/hljs/github-dark.min.css" media="(prefers-color-scheme: dark)">'

# Matches either a bare <pre><code ...>block or an existing highlighted one.
BLOCK = re.compile(
    r'<pre(?P<preattrs>\s[^>]*)?><code(?P<cattrs>\s[^>]*)?>(?P<body>.*?)</code></pre>',
    re.S)


def lang_of(cattrs: str, body: str, default: str) -> str:
    m = re.search(r'language-([A-Za-z0-9_+-]+)', cattrs or "")
    if m:
        return m.group(1)
    return default


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = [a for a in sys.argv[1:] if a.startswith("--")]
    if not args:
        raise SystemExit(__doc__)
    path = args[0]
    default_lang = "python"
    for f in flags:
        if f.startswith("--lang"):
            default_lang = f.split("=", 1)[1] if "=" in f else default_lang
    dry = "--dry-run" in flags

    src = open(path, encoding="utf-8").read()
    converted = skipped = failed = 0
    out_parts, last = [], 0

    for m in BLOCK.finditer(src):
        if 'class="hljs"' in (m.group("preattrs") or ""):
            skipped += 1
            continue
        body = m.group("body")
        code = html.unescape(body)
        lang = lang_of(m.group("cattrs"), body, default_lang)
        hl = HL.hljs_via_node(code, lang)
        if hl is None:
            failed += 1
            continue
        # hljs returns markup whose *text* nodes are already entity-escaped for the
        # language tokens it wrapped, but any character it did not place inside a span
        # (notably the quotes around a string literal that arrive pre-escaped from the
        # authored block) can surface as a literal entity. Normalise by decoding every
        # entity then re-encoding the whole thing once, so nothing is double-escaped.
        plain = html.unescape(re.sub(r"<[^>]+>", "", hl))
        if plain != code:
            # Highlighting altered visible text — refuse to touch this block.
            failed += 1
            continue
        rebuilt = _reencode(hl)
        new = '<pre class="hljs"%s><code class="language-%s">%s</code></pre>' % (
            _strip_class(m.group("preattrs")), html.escape(lang), rebuilt)
        out_parts.append(src[last:m.start()]); out_parts.append(new)
        last = m.end()
        converted += 1

    out_parts.append(src[last:])
    new_src = "".join(out_parts)

    if converted and THEME_LIGHT not in new_src:
        new_src = _inject_theme(new_src)

    report = f"converted={converted} already_hljs={skipped} left_untouched={failed}"
    if dry:
        print(report + " (dry run, file unchanged)")
        return
    if converted:
        tmp = path + ".tmp"
        open(tmp, "w", encoding="utf-8").write(new_src)
        os.replace(tmp, path)
    print(report)


def _reencode(hl_markup):
    """Walk the highlight.js markup, re-escaping only text nodes.

    Keeps <span> boundaries, guarantees each text run is escaped exactly once.
    """
    out, i = [], 0
    for m in re.finditer(r"<[^>]+>", hl_markup):
        text = hl_markup[i:m.start()]
        if text:
            out.append(html.escape(html.unescape(text)))
        out.append(m.group(0))
        i = m.end()
    tail = hl_markup[i:]
    if tail:
        out.append(html.escape(html.unescape(tail)))
    return "".join(out)


def _strip_class(preattrs):
    if not preattrs:
        return ""
    return re.sub(r'\s*class="[^"]*"', "", preattrs)


def _inject_theme(src):
    links = "\n  " + THEME_LIGHT + "\n  " + THEME_DARK + "\n"
    if "</style>" in src:
        return src.replace("</style>", "</style>\n" + links, 1)
    if "<head>" in src:
        return src.replace("<head>", "<head>" + links, 1)
    return links + src


if __name__ == "__main__":
    main()
