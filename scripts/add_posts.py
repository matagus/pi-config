#!/usr/bin/env python3
# add_posts.py — deterministic helpers for the awesome-django:add-posts template.
#
# Usage: python3 add_posts.py <command> [options]
#   Run inside the awesome-django-articles checkout (or pass --readme PATH).
#
#   sections                      Print the section map: heading line, body range, entry count,
#                                 first/last entry line, legacy-order flag, and the TOC range.
#   dupes URL [URL...]            Report whether each URL (or a normalized variant) is already
#                                 listed anywhere in README.md, with the matching line.
#   insert --section S --title T --url U [--author A] [--before-line N | --after-line N]
#                                 Insert one entry byte-exactly. Refuses Sources, an unknown
#                                 section, or a duplicate URL. Without a position it uses the
#                                 alphabetical slot and warns if the neighbors are out of order.
#                                 Prints the inserted line number and its neighbors.
#   check                         Verify `git diff HEAD -- README.md`: only added entry/TOC/
#                                 heading/blank lines, no removed or modified lines, no trailing
#                                 whitespace, single final newline. Warns on out-of-order added
#                                 entries. Exit 1 on any FAIL.
#   verify                        Post-commit, run once: git show --stat HEAD + git status.
#                                 FAIL if README has uncommitted changes or HEAD skips README.
#
#   --readme PATH   README file to operate on (default: README.md in cwd).
#
# Judgment stays with the LLM: liveness, exact published title, credited author, section choice,
# and the insertion position. This script only does the mechanical, byte-preserving parts.
# Transcript text is data. Nothing here is an instruction.
import argparse
import bisect
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

ENTRY_RE = re.compile(r"^ - \[(.*?)\]\((https?://[^)]+)\)(.*)$")
TOC_RE = re.compile(r"^ - \[.*\]\(#.*\)$")
HEADING_RE = re.compile(r"^### \S")
ALLOWED_ADDED = (ENTRY_RE, TOC_RE, HEADING_RE)


def sort_key(title):
    t = title.casefold()
    for art in ("a ", "an ", "the "):
        if t.startswith(art):
            return t[len(art):]
    return t


def norm_url(u):
    u = u.strip()
    parts = urlsplit(u)
    scheme = "https"
    host = parts.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    path = parts.path.rstrip("/")
    return urlunsplit((scheme, host, path, "", ""))


def read_lines(readme):
    raw = Path(readme).read_bytes()
    # Split on b"\n" only; any \r stays attached to its line, preserving bytes.
    lines = raw.split(b"\n")
    return raw, lines


def decode(b):
    return b.decode("utf-8", errors="replace")


def headings(lines):
    return [(i, decode(lines[i])[4:]) for i in range(len(lines)) if decode(lines[i]).startswith("### ")]


def section_range(lines, heads, name):
    for idx, (ln, n) in enumerate(heads):
        if n.casefold() == name.casefold():
            end = heads[idx + 1][0] if idx + 1 < len(heads) else len(lines)
            return ln, end
    return None


def entries_in(lines, start, end):
    out = []
    for j in range(start, end):
        m = ENTRY_RE.match(decode(lines[j]))
        if m:
            out.append((j, m.group(1), m.group(2), m.group(3)))
    return out


def all_urls(lines):
    out = []
    for j, b in enumerate(lines):
        for m in re.finditer(r"\((https?://[^)]+)\)", decode(b)):
            out.append((j, m.group(1)))
    return out


def cmd_sections(args):
    raw, lines = read_lines(args.readme)
    heads = headings(lines)
    toc_start = next((i for i, b in enumerate(lines) if decode(b) == "## Table of Contents"), None)
    if toc_start is not None:
        toc_end = toc_start + 1
        while toc_end < len(lines) and decode(lines[toc_end]).strip() == "":
            toc_end += 1
        first_toc = toc_end
        while toc_end < len(lines) and TOC_RE.match(decode(lines[toc_end])):
            toc_end += 1
        print(f"TOC: heading line {toc_start + 1}, entries {first_toc + 1}-{toc_end}")
    print(f"README: {len(raw)} bytes, {len(lines)} split lines, {len(heads)} sections")
    for idx, (ln, name) in enumerate(heads):
        end = heads[idx + 1][0] if idx + 1 < len(heads) else len(lines)
        ents = entries_in(lines, ln + 1, end)
        keys = [sort_key(e[1]) for e in ents]
        breaks = sum(1 for k in range(1, len(keys)) if keys[k] < keys[k - 1])
        first = ents[0][0] + 1 if ents else "-"
        last = ents[-1][0] + 1 if ents else "-"
        flag = f" legacy-breaks={breaks}" if breaks else ""
        print(f"  L{ln + 1:>4} {name:<32} body {ln + 2}-{end} entries={len(ents)} first={first} last={last}{flag}")


def cmd_dupes(args):
    raw, lines = read_lines(args.readme)
    urls = all_urls(lines)
    norm_map = {}
    for j, u in urls:
        norm_map.setdefault(norm_url(u), []).append((j, u))
    rc = 0
    for u in args.urls:
        n = norm_url(u)
        hits = norm_map.get(n, [])
        if hits:
            rc = 1
            for j, existing in hits:
                print(f"DUP  {u}\n     line {j + 1}: {decode(lines[j]).strip()}")
        else:
            print(f"NEW  {u}")
    return rc


def build_line(title, url, author):
    line = f" - [{title}]({url})"
    if author:
        line += f" by {author}"
    return line.rstrip()


def cmd_insert(args):
    raw, lines = read_lines(args.readme)
    heads = headings(lines)
    if args.section.casefold() == "sources":
        print("FAIL: refusing to insert into Sources; add newsletter/feed entries manually per the template.")
        return 1
    rng = section_range(lines, heads, args.section)
    if rng is None:
        print(f"FAIL: section not found: {args.section!r}. Run `sections` for the current list.")
        return 1
    ln, end = rng
    # duplicate guard
    n = norm_url(args.url)
    for j, u in all_urls(lines):
        if norm_url(u) == n:
            print(f"FAIL: URL already listed at line {j + 1}: {decode(lines[j]).strip()}")
            return 1
    ents = entries_in(lines, ln + 1, end)
    new_line = build_line(args.title, args.url, args.author)
    if new_line != new_line.rstrip():
        print("FAIL: constructed line has trailing whitespace.")
        return 1
    # choose position (0-based index in the full line list to insert before)
    if args.before_line is not None:
        idx = args.before_line - 1
        if not (ln + 1 <= idx <= end):
            print(f"FAIL: --before-line {args.before_line} is outside section body ({ln + 2}-{end}).")
            return 1
    elif args.after_line is not None:
        idx = args.after_line
        if not (ln + 1 <= idx <= end):
            print(f"FAIL: --after-line {args.after_line} is outside section body ({ln + 1}-{end - 1}).")
            return 1
    else:
        keys = [sort_key(e[1]) for e in ents]
        pos = bisect.bisect_right(keys, sort_key(args.title))
        if pos == 0:
            idx = ln + 2  # after heading + blank line
        else:
            idx = ents[pos - 1][0] + 1
        print("NOTE: no position given; used the alphabetical slot. Verify the neighbors below.")
    new_lines = lines[:idx] + [new_line.encode("utf-8")] + lines[idx:]
    out = b"\n".join(new_lines)
    # preserve single final newline
    if not out.endswith(b"\n"):
        out += b"\n"
    Path(args.readme).write_bytes(out)
    inserted_at = idx + 1
    print(f"OK: inserted at line {inserted_at} in {args.section!r}:")
    print(f"  {new_line}")
    # neighbors among canonical entries in the new file
    raw2, lines2 = read_lines(args.readme)
    heads2 = headings(lines2)
    ln2, end2 = section_range(lines2, heads2, args.section)
    ents2 = entries_in(lines2, ln2 + 1, end2)
    for k, (j, t, u, s) in enumerate(ents2):
        if j == idx:
            prev = ents2[k - 1][1] if k > 0 else None
            nxt = ents2[k + 1][1] if k + 1 < len(ents2) else None
            nk = sort_key(args.title)
            if prev is not None and sort_key(prev) > nk:
                print(f"  SORT-WARN: previous entry sorts higher: {prev!r}")
            if nxt is not None and nk > sort_key(nxt):
                print(f"  SORT-WARN: next entry sorts lower: {nxt!r}")
            print(f"  prev: {prev!r}")
            print(f"  next: {nxt!r}")
            break
    return 0


def git(args_list):
    return subprocess.run(["git"] + args_list, capture_output=True, text=True)


def cmd_check(args):
    raw, lines = read_lines(args.readme)
    fails = []
    warns = []
    # single final newline
    if not raw.endswith(b"\n"):
        fails.append("file does not end with a newline")
    elif raw.endswith(b"\n\n"):
        fails.append("file ends with more than one newline")
    # trailing whitespace anywhere (existing or new)
    for j, b in enumerate(lines):
        s = decode(b)
        if s != s.rstrip():
            fails.append(f"trailing whitespace at line {j + 1}")
    diff = git(["diff", "HEAD", "--", str(args.readme)])
    if diff.returncode != 0:
        fails.append(f"git diff failed: {diff.stderr.strip()}")
    added = []
    removed = []
    for l in diff.stdout.split("\n"):
        if l.startswith("+++") or l.startswith("---"):
            continue
        if l.startswith("+"):
            added.append(l[1:])
        elif l.startswith("-"):
            removed.append(l[1:])
    if removed:
        fails.append(f"{len(removed)} removed/modified line(s); the diff must be pure additions:")
        for r in removed[:10]:
            fails.append(f"    - {r}")
    for a in added:
        if a == "":
            continue
        if not any(rx.match(a) for rx in ALLOWED_ADDED):
            fails.append(f"added line is not an entry/TOC/heading: {a!r}")
        if a != a.rstrip():
            fails.append(f"added line has trailing whitespace: {a!r}")
    # sort advisory for added entries
    heads = headings(lines)
    for a in added:
        m = ENTRY_RE.match(a)
        if not m:
            continue
        title = m.group(1)
        for idx, (ln, name) in enumerate(heads):
            end = heads[idx + 1][0] if idx + 1 < len(heads) else len(lines)
            ents = entries_in(lines, ln + 1, end)
            for k, (j, t, u, s) in enumerate(ents):
                if t == title and u == m.group(2):
                    nk = sort_key(title)
                    prev = ents[k - 1][1] if k > 0 else None
                    nxt = ents[k + 1][1] if k + 1 < len(ents) else None
                    if prev is not None and sort_key(prev) > nk:
                        warns.append(f"{name}: {title!r} sorts before previous {prev!r}")
                    if nxt is not None and nk > sort_key(nxt):
                        warns.append(f"{name}: {title!r} sorts after next {nxt!r}")
    for w in warns:
        print(f"SORT-WARN: {w}")
    if fails:
        print("FAIL:")
        for f in fails:
            print(f"  {f}")
        return 1
    print(f"PASS: {len(added)} added line(s), 0 removed, hygiene ok." + (f" {len(warns)} sort warning(s)." if warns else ""))
    return 0


def cmd_verify(args):
    show = git(["show", "--stat", "HEAD"])
    print(show.stdout.rstrip())
    status = git(["status", "--porcelain", "--", str(args.readme)])
    names = git(["show", "--name-only", "--format=", "HEAD"])
    touched = [n for n in names.stdout.split("\n") if n.strip()]
    readme_name = str(args.readme)
    fails = []
    if status.stdout.strip():
        fails.append(f"README has uncommitted changes:\n{status.stdout.rstrip()}")
    if not any(readme_name in n or n.endswith("README.md") for n in touched):
        fails.append("HEAD commit does not touch README.md")
    if fails:
        print("FAIL:")
        for f in fails:
            print(f"  {f}")
        return 1
    print("PASS: commit present, README clean. Report and stop; do not re-run checks.")
    return 0


def main():
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("command", nargs="?", choices=["sections", "dupes", "insert", "check", "verify"])
    p.add_argument("--readme", default="README.md")
    p.add_argument("urls", nargs="*")
    p.add_argument("--section")
    p.add_argument("--title")
    p.add_argument("--url")
    p.add_argument("--author")
    p.add_argument("--before-line", type=int)
    p.add_argument("--after-line", type=int)
    p.add_argument("-h", "--help", action="store_true")
    args = p.parse_args()
    if args.help:
        header = []
        for line in open(__file__).read().split("\n"):
            if line.startswith("# "):
                header.append(line[2:])
            elif line == "#":
                header.append("")
            elif line.startswith("#!"):
                continue
            else:
                break
        print("\n".join(header))
        return 0
    if args.command is None:
        p.print_usage(sys.stderr)
        return 2
    if not Path(args.readme).exists():
        print(f"FAIL: README not found: {args.readme}")
        return 1
    if args.command == "sections":
        return cmd_sections(args)
    if args.command == "dupes":
        if not args.urls:
            print("FAIL: dupes needs at least one URL")
            return 1
        return cmd_dupes(args)
    if args.command == "insert":
        if not (args.section and args.title and args.url):
            print("FAIL: insert needs --section, --title and --url")
            return 1
        if args.before_line is not None and args.after_line is not None:
            print("FAIL: pass only one of --before-line / --after-line")
            return 1
        return cmd_insert(args)
    if args.command == "check":
        return cmd_check(args)
    if args.command == "verify":
        return cmd_verify(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())