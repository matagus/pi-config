#!/usr/bin/env python3
"""doclinks.py — verify, inject, and audit Django doc links in a lesson artifact.

Deterministic helpers so link quality does not depend on how careful the author
felt today. The single source of truth for hrefs stays
`references/django-doc-links.md`.

  check  <index.html>...     every external href resolves: page 200, and any
                             `#fragment` exists as an element id on that page
  inject <index.html>        wrap first mentions of `ALIAS:` terms in
                             `<a target="_blank">` markup (prose or inline code)
  audit  <index.html>...     link density + malformed-link report
  css    [index.html]        emit the canonical lesson <style> block (--stdout to
                             print); replaces the first style block in place
  test                       run the built-in fixture checks (no network)
  verify-refs                resolve every href in the link map AND the lesson
                             template, page and fragment (~2 min, network)

Injection contract:
  * One link per term per page, at its earliest eligible mention.
  * Mentions inside `<pre>` (code snippets, Mermaid blocks) are never wrapped —
    those stay copy-pasteable. Prose and inline `<code>` both qualify; when the
    term sat inside `<code>`, the anchor wraps the whole `<code>` element.
  * Terms already used as anchor text anywhere on the page are skipped, so
    re-running is a no-op.
  * Output shape matches "Required link markup" in django-doc-links.md, which is
    also the shape the template asks authors to write by hand.
  * Edits are applied right-to-left so earlier offsets stay valid.

Usage:
  python3 scripts/doclinks.py check  <bundle>/index.html
  python3 scripts/doclinks.py inject <bundle>/index.html --dry-run [--limit 24]
  python3 scripts/doclinks.py audit  <bundle>/index.html
  python3 scripts/doclinks.py test

Exit codes: 0 ok, 1 findings to act on (bad hrefs / nothing injected although
mapped terms were present), 2 usage or missing files.
"""
import html
import os
import re
import subprocess
import sys
import time

# docs.djangoproject.com rate-limits bursts (HTTP 429). Throttle between
# requests and back off once on 429 so verify-refs/check stay reliable.
LINK_DELAY = float(os.environ.get("DL_LINK_DELAY", "1.2"))
_last_request = [0.0]


def _throttle():
    gap = time.monotonic() - _last_request[0]
    if gap < LINK_DELAY:
        time.sleep(LINK_DELAY - gap)
    _last_request[0] = time.monotonic()

HERE = os.path.dirname(os.path.abspath(__file__))
MAP = os.path.normpath(os.path.join(HERE, "..", "references", "django-doc-links.md"))
DOC_HOSTS = ("docs.djangoproject.com", "code.djangoproject.com",
             "forum.djangoproject.com", "github.com", "groups.google.com")
# Hosts whose fragment ids are dynamic or unverifiable by grep; page reachability
# is still checked, fragments are reported as "not verified" instead of failing.
NO_FRAG_CHECK = ("github.com", "groups.google.com", "forum.djangoproject.com")

ANCHOR = ('<a href="{url}" target="_blank" rel="noreferrer noopener">{inner}</a>'
          '<span class="ref" aria-hidden="true">\u2197</span>')


# ------------------------------------------------------------------ map loading

def load_map(path=MAP):
    """[(term, url)] from the `ALIAS:` lines of django-doc-links.md."""
    if not os.path.exists(path):
        raise SystemExit(f"missing link map: {path}")
    entries, seen = [], set()
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            m = re.match(r"\s*ALIAS:\s*(.+?)\s*\|\s*(https://\S+)\s*$", line)
            if not m:
                continue
            term, url = m.group(1).strip(), m.group(2).strip().rstrip("`,;")
            if len(term) < 3 or (term.lower(), url) in seen:
                continue
            seen.add((term.lower(), url))
            entries.append((term, url))
    return entries


# --------------------------------------------------------------------- checking

def external_hrefs(src):
    found = []
    for m in re.finditer(r'<a\b[^>]*\bhref\s*=\s*["\']([^"\']+)["\']', src, re.I):
        u = html.unescape(m.group(1))
        if u.startswith(("http://", "https://")) and any(h in u for h in DOC_HOSTS):
            found.append(u)
    return sorted(set(found))


def _curl(args, timeout=25):
    try:
        return subprocess.run(["curl", "-sL", "--max-time", str(timeout)] + args,
                              capture_output=True, text=True)
    except Exception:
        return None


def resolve(url):
    base, _, frag = url.partition("#")
    _throttle()
    r = _curl(["-o", "/dev/null", "-w", "%{http_code}", base])
    if r is None:
        return "ERR", "curl unavailable"
    code = r.stdout.strip()
    if code == "429":
        time.sleep(8)
        _throttle()
        r = _curl(["-o", "/dev/null", "-w", "%{http_code}", base])
        code = r.stdout.strip() if r is not None else "ERR"
    if code != "200":
        return code, "page not found"
    if not frag:
        return "200", ""
    page = _curl([base])
    body = page.stdout if page is not None else ""
    if f'id="{frag}"' in body or f'name="{frag}"' in body:
        return "200", ""
    if any(h in base for h in NO_FRAG_CHECK):
        return "200", f"fragment not verified on {base.split('/')[2]} (#{frag})"
    return "FRAG", f"no id #{frag} on {base}"


def cmd_check(paths):
    bad = 0
    for path in paths:
        src = open(path, encoding="utf-8").read()
        urls = external_hrefs(src)
        print(f"{os.path.basename(path)}: {len(urls)} distinct doc href(s)")
        for u in urls:
            code, note = resolve(u)
            if code != "200":
                bad += 1
                print(f"  {code:5} {u}" + (f"   <- {note}" if note else ""))
            elif note:
                # Advisory only: hosts in NO_FRAG_CHECK (GitHub, Forum, Google
                # Groups) build fragment targets in JS, so the id cannot be
                # grepped. The page resolves; the anchor is the author's claim.
                print(f"  WARN  {u}   <- {note}")
    print("FIX required." if bad else "all hrefs resolve.")
    return 1 if bad else 0


# ------------------------------------------------------------------- injection

PRE_BLOCK = re.compile(
    r"<pre\b.*?</pre>"
    # Section 2 (#snapshot) is deliberately link-free prose (lesson-template
    # rule), so the injector must treat it as non-editable like <pre>.
    r"|<section\b[^>]*\bid=[\"']snapshot[\"'][^>]*>.*?</section>",
    re.S | re.I)


def editable_spans(src):
    """Absolute (start, end) ranges outside any <pre> element."""
    spans, pos = [], 0
    for m in PRE_BLOCK.finditer(src):
        if m.start() > pos:
            spans.append((pos, m.start()))
        pos = m.end()
    if len(src) > pos:
        spans.append((pos, len(src)))
    return spans


_SMART = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"'})


def _term_alternation(term):
    """Regex for a term that also survives case and smart-quote differences."""
    chars = []
    for ch in term:
        if ch.isalpha():
            chars.append(f"[{ch.lower()}{ch.upper()}]")
        elif ch in _SMART:
            plain = _SMART[ch]
            chars.append(f"(?:{re.escape(ch)}|{re.escape(plain)})")
        else:
            chars.append(re.escape(ch))
    return "".join(chars)


def mention_pattern(term):
    """Match `term` as prose text, or as the whole content of an inline <code>.

    Group "code" captures the full <code>…</code> element so the anchor can wrap
    it instead of breaking the code styling.
    """
    body = _term_alternation(html.escape(term))
    # (?<!</) rejects a closing tag: '</p> Ownership' must not count as prose.
    bare = r"(?<!</)(?<![\w:./&;\-])" + body + r"(?![\w\-<>])"
    code = r"(?P<code><code>\s*" + body + r"\s*</code>)"
    # IGNORECASE so "Iterators"/"iterators" both hit; the emitted anchor text is
    # always the source's own spelling, never the map's.
    return re.compile(code + r"|" + bare, re.IGNORECASE)


def linked_terms(src):
    texts = [re.sub(r"<[^>]+>", "", t)
             for t in re.findall(r"<a\b[^>]*>(.*?)</a>", src, re.S | re.I)]
    return {t.strip().lower() for t in texts if t.strip()}


# Headings and quiz legends are labels, not explanations; linking a term there
# teaches nothing and the ↗ affordance looks broken inside an <h3>.
# <dt>/<dd> are the annotation pairs in "Code close-read" — real teaching prose,
# so they must stay linkable.
_LABEL = re.compile(r"<(h[1-4]|legend|summary|caption|th)\b[^>]*>(?:(?!<\1)[\s\S])*?</\1>", re.I)


def _label_spans(src):
    return [(m.start(), m.end()) for m in _LABEL.finditer(src)]


def _overlaps(start, end, spans):
    return any(start < b and a < end for a, b in spans)


class Hit(tuple):
    """(start, end, term, url, is_code, source_text) — a tuple subclass so the
    existing index arithmetic keeps working."""
    __slots__ = ()

    def __new__(cls, start, end, term, url, is_code, text):
        return super().__new__(cls, (start, end, term, url, is_code, text))

    @property
    def start(self): return self[0]
    @property
    def end(self): return self[1]
    @property
    def term(self): return self[2]
    @property
    def url(self): return self[3]
    @property
    def is_code(self): return self[4]
    @property
    def text(self): return self[5]


def find_mentions(src, entries, limit=24):
    """[(abs_start, abs_end, term, url, is_code_element)] sorted by position.

    Each term links at its first mention that is neither inside `<pre>` nor
    inside a heading/legend label. Terms whose only mentions are of those kinds
    are skipped entirely rather than linked at a worse spot.
    """
    spans = editable_spans(src)
    labels = _label_spans(src)
    already = linked_terms(src)
    hits = []
    for term, url in entries:
        if term.lower() in already:
            continue
        pat = mention_pattern(term)
        for s, e in spans:
            for m in pat.finditer(src, s, e):
                if _overlaps(m.start(), m.end(), labels):
                    continue
                hits.append(Hit(m.start(), m.end(), term, url,
                                m.group("code") is not None, m.group(0)))
                break
            else:
                continue
            break
    hits.sort(key=lambda h: h[0])
    return hits[:limit]


def _anchor_for(hit):
    """Anchor markup for one hit: whole <code> element if it sat in one, else
    the source's own spelling of the term."""
    inner = hit.text if hit.is_code else html.escape(hit.text)
    return ANCHOR.format(url=html.escape(hit.url, quote=True), inner=inner)


def apply_mentions(src, hits):
    """Rewrite src wrapping each hit. Right-to-left keeps offsets valid."""
    out, cursor = [], len(src)
    log = []
    for hit in sorted(hits, key=lambda h: h[0], reverse=True):
        out.append(src[hit.end:cursor])
        out.append(_anchor_for(hit))
        cursor = hit.start
        log.append((hit.term, hit.url, hit.text))
    out.append(src[:cursor])
    return "".join(reversed(out)), list(reversed(log))


def inject(src, entries, limit=24):
    hits = find_mentions(src, entries, limit=limit)
    if not hits:
        return src, []
    return apply_mentions(src, hits)


def cmd_inject(paths, dry=False, limit=24):
    entries = load_map()
    total = 0
    for path in paths:
        src = open(path, encoding="utf-8").read()
        new, log = inject(src, entries, limit=limit)
        print(f"{os.path.basename(path)}: {len(log)} link(s)")
        for row in log:
            term, url = row[0], row[1]
            shown = f" [{row[2]}]" if len(row) > 2 and row[2] != term else ""
            print(f"  {term:24}{shown:22} {url}")
        if log and not dry:
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(new)
            os.replace(tmp, path)
        total += len(log)
    if dry:
        print("(dry run, files unchanged)")
    return 0 if total else 1


# ------------------------------------------------------------ lesson stylesheet

SCALE = 0.75          # learner request: 25% smaller type than the first lessons
# Pico v2.1.1 classless re-declares `--pico-font-size` inside six width media
# queries (100% -> 131.25%), so a single `:root` override loses to whichever of
# those blocks comes later in the cascade. Restate every breakpoint with the
# scale baked in. Measured: html font-size 20px -> 15px at 1400px viewport.
PICO_STEPS = [(0, "100%"), (576, "106.25%"), (768, "112.5%"),
              (1024, "118.75%"), (1280, "125%"), (1536, "131.25%")]

def _scale_block():
    """`:root` type scale declarations, one per Pico breakpoint."""
    lines = ["  :root {",
             f"    --rh-font-scale: {SCALE};",
             f"    --pico-font-size: calc({PICO_STEPS[0][1]} * var(--rh-font-scale));",
             "  }"]
    for px, pct in PICO_STEPS[1:]:
        lines += [f"  @media (min-width: {px}px) {{",
                  "    :root {",
                  f"      --pico-font-size: calc({pct} * var(--rh-font-scale));",
                  "    }",
                  "  }"]
    return "\n".join(lines)


LESSON_CSS_HEAD = (
    "<style>\n"
    "  /* Type scale: 25% below the Pico default. Every Pico breakpoint is\n"
    "     restated because Pico itself redeclares --pico-font-size inside its\n"
    "     own media queries, and a lone :root rule loses that cascade race. */\n"
    + _scale_block() + "\n"
)

LESSON_CSS = LESSON_CSS_HEAD + """  main {
    max-width: 62rem;
  }
  .prov {
    font-size: 0.85em;
    color: #777;
    margin-block-start: -0.4em;
  }
  article h3 {
    font-size: 1.05em;
  }
  code {
    font-size: 0.92em;
  }
  pre {
    overflow-x: auto;
  }
  dt {
    font-weight: 600;
    margin-block-start: 0.6em;
  }
  dd {
    margin-inline-start: 0;
    color: #555;
  }
  /* External doc reference: quiet until hovered, then obviously clickable. */
  .ref {
    font-size: 0.75em;
    line-height: 0;
    vertical-align: 0.15em;
    margin-inline-start: 0.15em;
    color: color-mix(in srgb, currentColor 45%, transparent);
  }
  a[target="_blank"]:hover + .ref,
  a[target="_blank"]:focus-visible + .ref {
    color: inherit;
  }
  a[target="_blank"] {
    text-decoration-thickness: 1px;
    text-underline-offset: 0.15em;
  }
  .quiz fieldset {
    border: 0;
    padding: 0;
    margin-block: 1.5em;
  }
  .quiz legend {
    font-weight: 600;
  }
  .quiz .opt {
    display: block;
    padding: 0.4em 0.7em;
    border: 1px solid #9993;
    border-radius: 0.4em;
    margin-block: 0.3em;
    cursor: pointer;
  }
  .quiz input[type="radio"] {
    margin-inline-end: 0.55em;
  }
  .quiz input.ok:checked + .opt {
    border-color: #1b8a3a;
    background: #e6f6ea;
  }
  .quiz input.no:checked + .opt {
    border-color: #b3261e;
    background: #fbeae9;
  }
  .quiz fieldset:has(input:checked) .opt {
    opacity: 0.9;
  }
  .quiz fieldset:has(> input.ok:checked) legend::after {
    content: " \u2713 correct";
    color: #1b8a3a;
    font-weight: 400;
  }
  .quiz fieldset:has(> input:checked):not(:has(> .ok:checked)) legend::after {
    content: " \u2717 not quite";
    color: #b3261e;
    font-weight: 400;
  }
  .cmp {
    display: grid;
    gap: 1em;
  }
  @media (min-width: 46rem) {
    .cmp {
      grid-template-columns: 1fr 1fr;
    }
  }
</style>"""


def _css_selftest():
    """Structural checks on the generated stylesheet."""
    css = LESSON_CSS
    problems = []
    if "{{" in css or "}}" in css:
        problems.append("unrendered f-string braces leaked into the stylesheet")
    for needle in ("--rh-font-scale", "--pico-font-size", ".ref {",
                   'a[target="_blank"]:hover + .ref', ".quiz .opt",
                   "@media (min-width: 1536px)"):
        if needle not in css:
            problems.append(f"missing rule: {needle}")
    if "0.75" not in css:
        problems.append("scale factor missing")
    return problems


def cmd_css(path=None, stdout=False):
    """Emit (or write) the canonical lesson <style> block."""
    if stdout or not path:
        print(LESSON_CSS)
        return 0
    src = open(path, encoding="utf-8").read()
    # count=1 and a *non-greedy* body: the old greedy `.*?</style>` was fine, but
    # the missing count would let one call rewrite several blocks. Only the first
    # block is ours; a second one is an intentional lesson-specific addition.
    if "<style>" in src:
        new = re.sub(r"<style>.*?</style>", lambda _m: LESSON_CSS, src,
                     count=1, flags=re.S)
    else:
        new = LESSON_CSS + "\n" + src
    if new != src:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(new)
        os.replace(tmp, path)
        print("stylesheet replaced")
    else:
        print("stylesheet already canonical")
    return 0


def cmd_audit(paths):
    entries = load_map()
    rc = 0
    for path in paths:
        src = open(path, encoding="utf-8").read()
        ext = external_hrefs(src)
        anchors = re.findall(r"<a\b[^>]*>", src, re.I)
        doc_anchors = [a for a in anchors if any(h in a for h in DOC_HOSTS)]
        no_target = [a for a in doc_anchors if "target=" not in a]
        internal_blank = [a for a in anchors if 'href="#' in a and "target=" in a]
        # every external anchor should be followed by <span class="ref">↗</span>
        no_ref = [m.group(0)[:90] for m in re.finditer(
            r'<a\b[^>]*target="_blank"[^>]*>[\s\S]{0,400}?</a>(?!\s*<span\s+class="ref")',
            src, re.I)]
        mentioned = sum(1 for t, _u in entries
                        if re.search(r"(?<![\w:])" + re.escape(t) + r"(?![\w-])", src))
        print(os.path.basename(path))
        print(f"  doc hrefs={len(ext)} doc anchors={len(doc_anchors)} "
              f"without target=_blank={len(no_target)} "
              f"internal-with-target={len(internal_blank)} "
              f"missing .ref affordance={len(no_ref)} mapped terms present={mentioned}")
        if no_target:
            rc = 1
            print('  WARN: these replace the lesson page in-viewer; add target="_blank":')
            for a in no_target[:6]:
                print("   ", a[:120])
        if internal_blank:
            rc = 1
            print("  WARN: in-page nav should not open a new tab:")
            for a in internal_blank[:4]:
                print("   ", a[:120])
        if no_ref:
            rc = 1
            print("  WARN: external links without the ↗ affordance span look unclickable:")
            for a in no_ref[:4]:
                print("   ", a)
        if ext and len(doc_anchors) < 8:
            rc = 1
            print("  WARN: thin linking — run inject, then hand-add section-specific hrefs.")
    return rc


# ----------------------------------------------------------------------- tests

_FIXTURE = """<p>The <code>QuerySet</code> is lazy. Middleware order matters.</p>
<pre class="hljs"><code>qs = Model.objects.all()  # migrations everywhere</code></pre>
<p>A form field validates data. The template engine autoescapes by default.</p>
<section id="snapshot"><h2>2 · Django at this point</h2>
<p>Middleware and the template engine exist here too.</p></section>
"""


# Two documents that must always be consistent with each other and with the map.
MAP_FILE = MAP
TEMPLATE = os.path.normpath(os.path.join(HERE, "..", "references", "lesson-template.md"))


def _urls_in(text):
    pat = re.compile(
        r"https://(?:docs\.djangoproject\.com|code\.djangoproject\.com"
        r"|forum\.djangoproject\.com|github\.com|groups\.google\.com)"
        r"/[^\s\"'`()<>]+")
    urls = set()
    for u in pat.findall(text):
        # Placeholders like https://docs.rs/<crate>/<item> are prose, not links;
        # the trailing `>` is excluded by the class above, so a stray glob marker
        # or angle bracket means "skip this one".
        if any(c in u for c in "*<>") or "{" in u:
            continue
        urls.add(u.rstrip(".,;:"))
    return sorted(urls)


def cmd_verify_refs():
    """Cross-check the link map against the template's own examples.

    Catches the two ways this drifts: a template example URL that is not in the
    map (so `check` may pass while authors follow an unverified href), and a
    template example whose page or fragment has since rotted.
    """
    if not os.path.exists(TEMPLATE):
        print(f"missing template: {TEMPLATE}")
        return 2
    map_text = open(MAP_FILE, encoding="utf-8").read()
    tpl_text = open(TEMPLATE, encoding="utf-8").read()
    map_urls = set(_urls_in(map_text))
    tpl_urls = set(_urls_in(tpl_text))
    rc = 0

    missing = sorted(u for u in tpl_urls if u not in map_urls)
    if missing:
        rc = 1
        print("Template uses hrefs absent from django-doc-links.md:")
        for u in missing:
            print(f"  {u}")
    else:
        print(f"ok   all {len(tpl_urls)} template hrefs are also in the map")

    bad = []
    for u in sorted(tpl_urls | map_urls):
        code, note = resolve(u)
        if code != "200" or note:
            bad.append((code, u, note))
    if bad:
        rc = 1
        print(f"{len(bad)} unresolved href(s):")
        for code, u, note in bad[:40]:
            print(f"  {code:5} {u}" + (f"   <- {note}" if note else ""))
    else:
        print(f"ok   all {len(tpl_urls | map_urls)} map+template hrefs resolve")
    return rc


def cmd_test():
    entries = load_map()
    assert entries, "link map parsed empty"
    assert all(len(t) >= 3 for t, _ in entries), "alias too short"

    # 1. known aliases only fire where they should
    spans = editable_spans(_FIXTURE)
    body = "".join(_FIXTURE[s:e] for s, e in spans)
    # case-insensitivity: the map says "Ownership"; source may say either
    ci_new, ci_log = inject("<p>ownership matters here.</p>", [("Ownership", "https://example.test/a")])
    assert ci_log and "ownership" in ci_new, ci_new
    assert ">ownership<" in ci_new, "anchor text must keep the source's spelling"
    print("  ok   mentions match case-insensitively, source casing preserved")

    probe = [("QuerySet", True), ("middleware", True), ("form field", True),
             ("template engine", True),
             # only inside <pre>: must be invisible to the editable region
             ("migrations", False)]
    for term, expect in probe:
        if not any(t.lower() == term.lower() for t, _ in entries):
            continue
        found = bool(mention_pattern(term).search(body))
        ok = found == expect
        print(f"  {'ok  ' if ok else 'FAIL'} mention {term!r}: found={found} expected={expect}")
        assert ok, term

    # 2. pre blocks are protected
    assert "migrations everywhere" not in body, "<pre> content leaked into editable spans"
    assert "migrations everywhere" in _FIXTURE, "fixture lost its pre block"
    print("  ok   <pre> content excluded from editable spans")

    # 2b. the #snapshot section is protected (lesson rule: no links in section 2)
    assert "exist here too" not in body, "#snapshot content leaked into editable spans"
    new2, log2b = inject(_FIXTURE, [("template engine", "https://example.test/b")])
    snap2 = re.search(r"<section\b[^>]*id=[\"']snapshot[\"'][^>]*>(.*?)</section>", new2, re.S | re.I)
    assert "<a " not in snap2.group(1), "inject linked inside #snapshot"
    print("  ok   #snapshot section excluded from injection")

    # 3. inject adds anchors, preserves length-monotonicity and text
    new, log = inject(_FIXTURE, entries)
    assert log, "nothing injected on a fixture that mentions mapped terms"
    assert new.count("<a href=") == len(log), (new.count("<a href="), len(log))
    assert len(new) > len(_FIXTURE), "output shrank"
    assert new.startswith("<p>"), f"prefix lost: {new[:40]!r}"
    assert new.endswith("</section>\n"), f"suffix lost: {new[-40:]!r}"
    assert "</pre>" in new and "migrations everywhere" in new, "pre block damaged"
    print(f"  ok   inject produced {len(log)} link(s), document intact")

    # 4. idempotent
    again, log2 = inject(new, entries)
    assert again == new and not log2, f"second pass changed the file ({log2})"
    print("  ok   second pass is a no-op")

    # 5. every emitted anchor carries target=_blank
    for a in re.findall(r"<a\b[^>]*>", new):
        assert "target=\"_blank\"" in a, a
    print("  ok   all injected anchors use target=_blank")

    # 6. emitted anchor markup matches the documented required shape
    for term, url in entries[:3]:
        probe = f"<p>{html.escape(term)}.</p>"
        got, log = inject(probe, [(term, url)])
        if log:
            assert 'target="_blank"' in got and '<span class="ref"' in got, got
    print("  ok   anchor shape matches django-doc-links.md")

    # 7. stylesheet integrity
    probs = _css_selftest()
    for pr in probs:
        print(f"  FAIL css: {pr}")
    assert not probs, probs[0]
    print(f"  ok   stylesheet block is clean ({len(LESSON_CSS.splitlines())} lines)")

    print("PASS")
    return 0


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = [a for a in sys.argv[1:] if a.startswith("--")]
    if not args:
        print(__doc__)
        return 2
    sub = args[0]
    if sub == "test":
        return cmd_test()
    if sub == "verify-refs":
        return cmd_verify_refs()
    if sub == "css" and "--stdout" in flags:
        return cmd_css(None, stdout=True)
    paths = args[1:]
    for p in paths:
        if not os.path.exists(p):
            print(f"missing file: {p}")
            return 2
    limit = 24
    for f in flags:
        if f.startswith("--limit"):
            limit = int(f.split("=", 1)[1]) if "=" in f else limit
    if sub == "check":
        return cmd_check(paths)
    if sub == "inject":
        return cmd_inject(paths, dry="--dry-run" in flags, limit=limit)
    if sub == "audit":
        return cmd_audit(paths)
    if sub == "css":
        return cmd_css(paths[0] if paths else None, stdout="--stdout" in flags)
    # verify-refs takes no file arguments
    print(f"unknown subcommand: {sub}\n")
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
