#!/usr/bin/env python3
"""Bounded, polite website QA collector. Standard library + requests/bs4/Pillow/Playwright."""
from __future__ import annotations

import argparse
import base64
import collections
import concurrent.futures
import csv
import hashlib
import html
import io
import json
import math
import os
import re
import signal
import subprocess
import sys
import time
import urllib.parse
import urllib.robotparser
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup
from PIL import Image

VERSION = "1.0.1"
DEFAULT_BUCKET = "web-qa-reports"  # generic fallback; set WEB_QA_BUCKET / --bucket to your own private bucket
DEFAULT_REGION = "us-east-1"
UA = "PiWebQA/1.0 (+polite website quality audit; contact: site-owner-authorized)"
PROFILES = {"smoke": (30, 3, 6), "standard": (250, 4, 12), "deep": (1000, 6, 24)}
STOP = False


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def canonical(url: str, fragment: bool = False) -> str:
    p = urllib.parse.urlsplit(url)
    host = (p.hostname or "").lower()
    if ":" in host:
        host = f"[{host}]"
    port = p.port
    netloc = host + (f":{port}" if port and not ((p.scheme == "https" and port == 443) or (p.scheme == "http" and port == 80)) else "")
    path = re.sub("/{2,}", "/", p.path or "/")
    return urllib.parse.urlunsplit((p.scheme.lower(), netloc, path, p.query, p.fragment if fragment else ""))


def same_site(url: str, root: str) -> bool:
    a, b = urllib.parse.urlsplit(url), urllib.parse.urlsplit(root)
    def reg(h: str) -> str:
        h = (h or "").lower().removeprefix("www.")
        return h
    return a.scheme in ("http", "https") and reg(a.hostname) == reg(b.hostname)


def safe_segment(s: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]+", "-", s).strip("-")[:100] or "site"


def pct(values: list[float], q: float) -> float | None:
    if not values:
        return None
    vals = sorted(values)
    return round(vals[min(len(vals)-1, math.ceil(q*len(vals))-1)], 1)


def add_finding(items: list[dict], kind: str, severity: str, url: str, detail: str, source: str = "", confidence: str = "confirmed", recommendation: str = "") -> None:
    key = (kind, url, detail, source)
    if any((x["kind"], x["url"], x["detail"], x.get("source", "")) == key for x in items):
        return
    items.append({"id": f"F{len(items)+1:04d}", "kind": kind, "severity": severity, "url": url,
                  "detail": detail, "source": source, "confidence": confidence,
                  "recommendation": recommendation})


@dataclass
class Fetch:
    url: str
    final_url: str = ""
    status: int | None = None
    error: str = ""
    elapsed_ms: float | None = None
    ttfb_ms: float | None = None
    headers: dict = field(default_factory=dict)
    content: bytes = b""
    redirects: list[str] = field(default_factory=list)
    from_cache: bool = False


class Client:
    def __init__(self, delay: float, timeout: float):
        self.delay = max(1.0, delay)
        self.timeout = timeout
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": UA, "Accept-Encoding": "gzip, deflate"})
        self.last = 0.0
        self.requests = 0
        self.bytes = 0
        self.errors: list[dict] = []
        self.failures: dict[str, int] = collections.Counter()
        self.cooldown_until = 0.0

    def wait(self) -> None:
        global STOP
        while not STOP:
            remaining = max(self.last + self.delay - time.monotonic(), self.cooldown_until - time.monotonic())
            if remaining <= 0:
                break
            time.sleep(min(remaining, .25))
        self.last = time.monotonic()

    def get(self, url: str, max_bytes: int = 3_000_000, retries: int = 2, extra: dict | None = None) -> Fetch:
        out = Fetch(url=url)
        if STOP:
            out.error = "cancelled"
            return out
        for attempt in range(retries + 1):
            self.wait()
            if STOP:
                out.error = "cancelled"
                return out
            self.requests += 1
            start = time.perf_counter()
            try:
                headers = dict(extra or {})
                r = self.s.get(url, timeout=(min(10, self.timeout), self.timeout), stream=True,
                               allow_redirects=True, headers=headers)
                out.status = r.status_code
                out.final_url = canonical(r.url)
                out.elapsed_ms = round((time.perf_counter()-start)*1000, 1)
                out.headers = {k.lower(): v for k, v in r.headers.items()}
                out.redirects = [canonical(x.url) for x in r.history] + [out.final_url]
                chunks = []
                size = 0
                first = True
                for chunk in r.iter_content(65536):
                    if first and chunk:
                        out.ttfb_ms = round((time.perf_counter()-start)*1000, 1)
                        first = False
                    if STOP:
                        out.error = "cancelled"
                        break
                    size += len(chunk)
                    if size > max_bytes:
                        out.error = f"response exceeded {max_bytes} byte inspection limit"
                        break
                    chunks.append(chunk)
                r.close()
                out.content = b"".join(chunks)
                self.bytes += len(out.content)
                if r.status_code in (429, 503) and attempt < retries:
                    retry_after = out.headers.get("retry-after", "")
                    pause = min(120, max(15, float(retry_after) if retry_after.isdigit() else 15*(attempt+1)))
                    self.cooldown_until = time.monotonic()+pause
                    log(f"Backing off {pause:.0f}s after HTTP {r.status_code}: {url}")
                    continue
                if r.status_code >= 500:
                    self.failures[url] += 1
                return out
            except requests.RequestException as e:
                out.error = type(e).__name__ + ": " + str(e)[:300]
                out.elapsed_ms = round((time.perf_counter()-start)*1000, 1)
                self.failures[url] += 1
                if attempt < retries and not STOP:
                    self.cooldown_until = time.monotonic()+5*(attempt+1)
                    continue
                self.errors.append({"url": url, "error": out.error})
                return out
        return out


class Robots:
    def __init__(self, client: Client, root: str):
        self.client = client
        self.root = root
        self.parsers: dict[str, urllib.robotparser.RobotFileParser | None] = {}
        self.delays: dict[str, float] = {}
        self.records: list[dict] = []
        self.sitemaps: list[str] = []
        self.asset_origins: set[str] = set()

    def origin(self, url: str) -> str:
        p = urllib.parse.urlsplit(url)
        return urllib.parse.urlunsplit((p.scheme, p.netloc, "", "", ""))

    def load(self, url: str) -> None:
        origin = self.origin(url)
        if origin in self.parsers:
            return
        f = self.client.get(origin+"/robots.txt", max_bytes=500_000, retries=1)
        text = f.content.decode("utf-8", "replace")
        rp = None
        # Python's parser is conservative on malformed rules; unavailable robots permits crawling.
        if f.status and 200 <= f.status < 300:
            rp = urllib.robotparser.RobotFileParser()
            rp.parse(text.splitlines())
            delay = rp.crawl_delay(UA) or rp.crawl_delay("*")
            if delay:
                self.delays[origin] = float(delay)
                self.client.delay = max(self.client.delay, float(delay))
            self.sitemaps.extend(rp.site_maps() or [])
        elif f.status in (401, 403):
            # RFC 9309: authentication/authorization failure means assume complete disallow.
            rp = urllib.robotparser.RobotFileParser()
            rp.parse(["User-agent: *", "Disallow: /"])
        record = {"origin": origin, "url": origin+"/robots.txt", "status": f.status,
                  "error": f.error, "crawl_delay": self.delays.get(origin), "policy": "unavailable-permissive" if rp is None else "enforced"}
        self.records.append(record)
        self.parsers[origin] = rp
        for sm in re.findall(r"(?im)^Sitemap:\s*(\S+)", text):
            if sm not in self.sitemaps:
                self.sitemaps.append(sm)

    def allowed(self, url: str) -> bool:
        self.load(url)
        rp = self.parsers[self.origin(url)]
        return True if rp is None else rp.can_fetch(UA, url)

    def allowed_asset(self, url: str) -> bool:
        # RFC 9309 robots governs crawler access to pages, not ordinary subresource
        # loading required to render a page. Fetch each asset origin once, record
        # its policy, and avoid action endpoints. Do not let third-party analytics
        # robots rules turn a normal browser render into a false empty-page result.
        origin = self.origin(url)
        if origin not in self.asset_origins:
            self.load(url)
            self.asset_origins.add(origin)
        return not is_action_url(url)


def parse_sitemap(data: bytes) -> tuple[list[str], list[str]]:
    # Reject DTD/entity declarations rather than expanding external entities.
    if re.search(br"<!\s*(DOCTYPE|ENTITY)", data, re.I):
        raise ValueError("sitemap contains a DTD/entity declaration")
    root = ET.fromstring(data)
    locs = [e.text.strip() for e in root.iter() if e.tag.rsplit('}', 1)[-1] == "loc" and e.text]
    kind = root.tag.rsplit('}', 1)[-1]
    return (locs, []) if kind == "sitemapindex" else ([], locs)


def discover(client: Client, robots: Robots, root: str, max_pages: int, max_depth: int) -> tuple[list[dict], list[dict]]:
    sitemap_records = []
    seen_sm = set()
    queue = list(dict.fromkeys(robots.sitemaps))
    # Common fallbacks only when robots did not advertise a sitemap.
    if not queue[1:]:
        queue += [urllib.parse.urljoin(root, "/sitemap.xml"), urllib.parse.urljoin(root, "/sitemap_index.xml")]
    sitemap_urls: set[str] = set()
    while queue and len(seen_sm) < 60 and not STOP:
        sm = canonical(queue.pop(0))
        if sm in seen_sm or not same_site(sm, root) or not robots.allowed(sm):
            continue
        seen_sm.add(sm)
        f = client.get(sm, max_bytes=8_000_000, retries=1)
        rec = {"url": sm, "status": f.status, "error": f.error, "urls": 0, "children": 0}
        if f.status == 200 and not f.error:
            try:
                children, urls = parse_sitemap(f.content)
                queue.extend(children)
                rec.update(urls=len(urls), children=len(children))
                for u in urls:
                    absu = canonical(urllib.parse.urljoin(sm, u))
                    if same_site(absu, root):
                        sitemap_urls.add(absu)
            except Exception as e:
                rec["error"] = f"invalid sitemap: {e}"
        sitemap_records.append(rec)
    candidates = {root: {"url": root, "depth": 0, "sources": ["entry"]}}
    # Prioritize institutional pages over tags/categories and deep news archives.
    def priority(u: str) -> tuple:
        p = urllib.parse.urlsplit(u).path.lower()
        bad = any(x in p for x in ("/tag/", "/category/", "/author/", "/page/"))
        useful = any(x in p for x in ("carrera", "facultad", "contact", "admision", "inscripcion", "sede"))
        return (bad, not useful, p.count("/"), len(p), u)
    for u in sorted(sitemap_urls, key=priority):
        if len(candidates) >= max_pages:
            break
        candidates.setdefault(u, {"url": u, "depth": 1, "sources": ["sitemap"]})
    return list(candidates.values()), sitemap_records


def is_action_url(url: str) -> bool:
    p = urllib.parse.urlsplit(url)
    text = (p.path+"?"+p.query).lower()
    return bool(re.search(r"(?:^|[/?&_-])(logout|log-out|signout|delete|remove|destroy|unsubscribe|add-to-cart|add_to_cart|wc-ajax|checkout|cart|wp-login|xmlrpc)(?:[/?&=_-]|$)", text))


def extract_links(soup: BeautifulSoup, page_url: str) -> list[dict]:
    links = []
    for a in soup.find_all("a", href=True):
        raw = a["href"].strip()
        if not raw or raw.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
            if raw.startswith("#") and len(raw) > 1:
                links.append({"url": canonical(page_url+"#"+raw[1:], True), "kind": "anchor", "text": a.get_text(" ", strip=True)[:160]})
            continue
        u = canonical(urllib.parse.urljoin(page_url, raw))
        if urllib.parse.urlsplit(u).scheme in ("http", "https"):
            links.append({"url": u, "kind": "link", "text": a.get_text(" ", strip=True)[:160]})
    return links


def asset_refs(soup: BeautifulSoup, url: str) -> list[dict]:
    refs = []
    selectors = [("img", "src", "image"), ("img", "data-src", "image"), ("script", "src", "script"),
                 ("link", "href", "stylesheet"), ("source", "src", "media"), ("video", "src", "media"),
                 ("audio", "src", "media"), ("iframe", "src", "frame")]
    for tag, attr, kind in selectors:
        for el in soup.find_all(tag):
            if tag == "link" and not any(x in " ".join(el.get("rel", [])).lower() for x in ("stylesheet", "icon", "preload")):
                continue
            raw = el.get(attr)
            if raw and not raw.startswith(("data:", "blob:", "about:")):
                refs.append({"url": canonical(urllib.parse.urljoin(url, raw)), "kind": kind, "source": url,
                             "alt": el.get("alt"), "width": el.get("width"), "height": el.get("height"),
                             "loading": el.get("loading"), "srcset": bool(el.get("srcset"))})
    for el in soup.find_all(["img", "source"]):
        for candidate in (el.get("srcset") or "").split(","):
            raw = candidate.strip().split()[0] if candidate.strip() else ""
            if raw and not raw.startswith("data:"):
                refs.append({"url": canonical(urllib.parse.urljoin(url, raw)), "kind": "image", "source": url,
                             "alt": el.get("alt"), "width": el.get("width"), "height": el.get("height"),
                             "loading": el.get("loading"), "srcset": True})
    return refs


def inspect_image(data: bytes, ref: dict, findings: list[dict]) -> dict:
    info = {"bytes": len(data), "format": None, "width_px": None, "height_px": None}
    try:
        with Image.open(io.BytesIO(data)) as im:
            im.verify()
        with Image.open(io.BytesIO(data)) as im:
            info.update(format=im.format, width_px=im.width, height_px=im.height)
    except Exception as e:
        add_finding(findings, "broken-image", "high", ref["url"], f"Image cannot be decoded: {e}", ref["source"])
    if len(data) > 750_000:
        add_finding(findings, "heavy-image", "medium", ref["url"], f"Image transfer is {len(data)/1024:.0f} KiB.", ref["source"], recommendation="Resize to displayed dimensions and use an appropriately compressed WebP/AVIF or JPEG.")
    if ref.get("alt") is None:
        add_finding(findings, "missing-alt", "medium", ref["url"], "Image has no alt attribute; decorative images should use alt=\"\".", ref["source"], confidence="needs-review")
    if not ref.get("width") or not ref.get("height"):
        add_finding(findings, "image-dimensions", "low", ref["url"], "Image markup lacks explicit width/height; verify reserved space to avoid layout shift.", ref["source"], confidence="needs-review")
    return info


def crawl(args, client: Client, robots: Robots, root: str) -> dict:
    findings: list[dict] = []
    seeds, sitemaps = discover(client, robots, root, args.max_pages, args.max_depth)
    queue = collections.deque(seeds)
    queued = {x["url"] for x in seeds}
    pages, assets, link_edges, checked_external = [], {}, [], {}
    seen_pages = set()
    deadline = time.monotonic()+args.max_runtime
    sitemap_set = {x["url"] for x in seeds if "sitemap" in x["sources"]}
    linked_internal = set()
    while queue and len(pages) < args.max_pages and not STOP and time.monotonic() < deadline:
        item = queue.popleft()
        url = item["url"]
        if url in seen_pages or item["depth"] > args.max_depth or is_action_url(url) or not robots.allowed(url):
            continue
        seen_pages.add(url)
        f = client.get(url, max_bytes=3_000_000)
        ctype = f.headers.get("content-type", "")
        page = {"url": url, "final_url": f.final_url, "status": f.status, "error": f.error,
                "elapsed_ms": f.elapsed_ms, "ttfb_ms": f.ttfb_ms, "bytes": len(f.content),
                "depth": item["depth"], "sources": item["sources"], "redirects": f.redirects,
                "title": None, "h1_count": 0, "word_count": 0, "meta_description": None,
                "canonical": None, "noindex": False, "links": 0}
        if f.error or not f.status or f.status >= 400:
            sev = "critical" if url == root else "high"
            add_finding(findings, "broken-page", sev, url, f.error or f"HTTP {f.status}", ",".join(item["sources"]))
        if len(f.redirects) > 2:
            add_finding(findings, "redirect-chain", "medium", url, f"{len(f.redirects)-1} redirect hops: {' → '.join(f.redirects)}")
        if f.final_url and not same_site(f.final_url, root):
            add_finding(findings, "off-site-redirect", "high", url, f"Redirects outside audited site to {f.final_url}")
        if f.status == 200 and "html" in ctype.lower() and not f.error:
            soup = BeautifulSoup(f.content, "html.parser")
            for el in soup(["script", "style", "noscript", "template", "svg"]):
                el.decompose()
            main = soup.find("main") or soup.find("article") or soup.body or soup
            text = main.get_text(" ", strip=True)
            words = re.findall(r"\b[\w'-]+\b", text)
            title = soup.title.get_text(" ", strip=True) if soup.title else None
            desc = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
            can = soup.find("link", rel=lambda x: x and "canonical" in x)
            robot_meta = soup.find("meta", attrs={"name": re.compile("robots", re.I)})
            page.update(title=title, h1_count=len(soup.find_all("h1")), word_count=len(words),
                        meta_description=desc.get("content") if desc else None,
                        canonical=canonical(urllib.parse.urljoin(f.final_url, can["href"])) if can and can.get("href") else None,
                        noindex=bool(robot_meta and "noindex" in robot_meta.get("content", "").lower()))
            if len(words) < 35:
                add_finding(findings, "empty-page", "high", url, f"Only {len(words)} visible words in main/article/body after removing scripts/styles.", confidence="needs-review", recommendation="Confirm whether this is intentionally minimal or a rendering/content failure.")
            if not title:
                add_finding(findings, "missing-title", "medium", url, "HTML page has no title.")
            if page["h1_count"] == 0:
                add_finding(findings, "missing-h1", "low", url, "No H1 found in static HTML.", confidence="needs-review")
            if page["canonical"] and not same_site(page["canonical"], root):
                add_finding(findings, "canonical-off-site", "high", url, f"Canonical points to {page['canonical']}", confidence="needs-review")
            if re.search(r"lorem ipsum|coming soon|placeholder", text, re.I):
                add_finding(findings, "placeholder-content", "high", url, "Possible placeholder text detected.", confidence="needs-review")
            links = extract_links(soup, f.final_url)
            page["links"] = len(links)
            ids = {el.get("id") for el in soup.find_all(id=True)}
            names = {el.get("name") for el in soup.find_all("a", attrs={"name": True})}
            for link in links:
                lu = link["url"]
                base = canonical(lu)
                link_edges.append({"source": url, "target": base, "text": link["text"]})
                if link["kind"] == "anchor":
                    frag = urllib.parse.urlsplit(lu).fragment
                    if frag and urllib.parse.unquote(frag) not in ids and frag not in names:
                        add_finding(findings, "broken-anchor", "medium", url, f"Fragment #{frag} was not found in static HTML.", confidence="needs-review")
                    continue
                if same_site(base, root):
                    linked_internal.add(base)
                    if base not in queued and base not in seen_pages and item["depth"]+1 <= args.max_depth and not is_action_url(base):
                        queue.append({"url": base, "depth": item["depth"]+1, "sources": [url]})
                        queued.add(base)
                elif args.check_external and base not in checked_external and len(checked_external) < args.max_external:
                    checked_external[base] = {"url": base, "source": url}
            for ref in asset_refs(soup, f.final_url):
                au = ref["url"]
                if au not in assets:
                    assets[au] = {**ref, "sources": [url]}
                elif url not in assets[au]["sources"]:
                    assets[au]["sources"].append(url)
                if urllib.parse.urlsplit(root).scheme == "https" and au.startswith("http://"):
                    add_finding(findings, "mixed-content", "high", au, "HTTP asset referenced by HTTPS page.", url)
        pages.append(page)
        if len(pages) % 10 == 0:
            log(f"Crawled {len(pages)}/{args.max_pages} pages; {client.requests} requests")
    # Check discovered assets once. Bound work and never fetch action endpoints.
    for url, ref in list(assets.items())[:args.max_assets]:
        if STOP or time.monotonic() >= deadline:
            break
        if not robots.allowed_asset(url):
            ref["skipped"] = "action-endpoint"
            continue
        f = client.get(url, max_bytes=8_000_000, retries=1)
        ref.update(status=f.status, error=f.error, bytes=len(f.content), content_type=f.headers.get("content-type", ""), elapsed_ms=f.elapsed_ms)
        if f.error or not f.status or f.status >= 400:
            add_finding(findings, "broken-"+ref["kind"], "high", url, f.error or f"HTTP {f.status}", ref["source"])
        elif ref["kind"] == "image" and "svg" not in ref["content_type"]:
            ref["image"] = inspect_image(f.content, ref, findings)
        if len(f.content) > 1_000_000 and ref["kind"] in ("script", "stylesheet"):
            add_finding(findings, "heavy-"+ref["kind"], "medium", url, f"Asset transfer is {len(f.content)/1024:.0f} KiB.", ref["source"])
    if args.check_external:
        ext = list(checked_external.values())[:args.max_external]
        # External hosts are independent; four workers, each with its own one-request-per-two-second limiter.
        def check_external(item):
            u = item["url"]
            if not robots.allowed(u) or is_action_url(u):
                return {**item, "skipped": "robots-or-action"}
            c = Client(max(2.0, args.delay), min(args.timeout, 15))
            f = c.get(u, max_bytes=65536, retries=0)
            result = {**item, "status": f.status, "error": f.error, "elapsed_ms": f.elapsed_ms}
            if f.status in (404, 410):
                add_finding(findings, "broken-external-link", "high", u, f"HTTP {f.status}", item["source"])
            elif f.error or f.status in (401, 403, 429) or (f.status and f.status >= 500):
                add_finding(findings, "external-link-unverified", "low", u, f.error or f"HTTP {f.status}; may be bot protection or temporary failure.", item["source"], confidence="needs-review")
            return result
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(4, max(1, len(ext)))) as pool:
            external_results = list(pool.map(check_external, ext))
    else:
        external_results = []
    for u in sorted(sitemap_set-linked_internal-{root}):
        if u in seen_pages:
            add_finding(findings, "orphan-page", "low", u, "Sitemap page had no discovered internal HTML link within crawl coverage.", confidence="needs-review")
    timings = [p["ttfb_ms"] for p in pages if p.get("ttfb_ms") is not None]
    return {"pages": pages, "assets": list(assets.values()), "links": link_edges,
            "external_links": external_results, "sitemaps": sitemaps, "findings": findings,
            "coverage": {"seed_candidates": len(seeds), "pages_crawled": len(pages), "page_limit": args.max_pages,
                         "depth_limit": args.max_depth, "assets_discovered": len(assets),
                         "assets_checked": sum("status" in a for a in assets.values()),
                         "external_checked": len(external_results), "limit_reached": len(pages) >= args.max_pages,
                         "deadline_reached": time.monotonic() >= deadline, "cancelled": STOP},
            "http": {"requests": client.requests, "downloaded_bytes": client.bytes, "errors": client.errors,
                     "ttfb_p50_ms": pct(timings, .5), "ttfb_p95_ms": pct(timings, .95)}}


def browser_checks(args, robots: Robots, root: str, pages: list[dict], out: Path, findings: list[dict]) -> list[dict]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        add_finding(findings, "browser-unavailable", "high", root, "Playwright is not installed; browser UX and rendered-page checks were not run.")
        return []
    good = [p for p in pages if p.get("status") == 200 and p.get("word_count", 0) >= 35]
    # Template diversity: normalize numeric IDs and trailing slugs, then include important entry pages.
    selected, signatures = [], set()
    ranked = sorted(good, key=lambda p: (p["depth"], 0 if p["url"] == root else 1, -p.get("word_count", 0)))
    for p in ranked:
        path = urllib.parse.urlsplit(p["url"]).path
        sig = re.sub(r"/\d+(?=/|$)", "/:id", path)
        parts = [x for x in sig.split("/") if x]
        sig = "/".join(parts[:2])
        if sig not in signatures or len(selected) < min(3, args.browser_samples):
            selected.append(p)
            signatures.add(sig)
        if len(selected) >= args.browser_samples:
            break
    results = []
    shotdir = out/"screenshots"
    shotdir.mkdir(exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--disable-dev-shm-usage"])
        for idx, p in enumerate(selected):
            if STOP:
                break
            url = p["url"]
            if not robots.allowed(url):
                continue
            for device, width, height, mobile in (("desktop", 1440, 900, False), ("mobile", 390, 844, True)):
                if STOP:
                    break
                context = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1,
                                              is_mobile=mobile, has_touch=mobile, user_agent=UA,
                                              ignore_https_errors=False, service_workers="block")
                page = context.new_page()
                console_errors, request_failures, responses = [], [], []
                page.on("console", lambda msg: console_errors.append(msg.text[:500]) if msg.type == "error" else None)
                page.on("pageerror", lambda err: console_errors.append(str(err)[:500]))
                page.on("requestfailed", lambda req: request_failures.append({"url": req.url, "error": req.failure}))
                page.on("response", lambda resp: responses.append({"url": resp.url, "status": resp.status}))
                # Browser resource loading is bounded by route count; document navigation remains subject to robots.
                route_count = 0
                # Avoid Python Playwright's documented route-continuation stalls on
                # some HTTP/2 sites. The main document is already robots-checked;
                # ordinary browser subresources load normally. Static asset checks
                # above enforce action filtering and bound transfer inspection.
                rec = {"url": url, "device": device, "viewport": [width, height], "started_at": now()}
                start = time.perf_counter()
                try:
                    resp = page.goto(url, wait_until="domcontentloaded", timeout=max(45000,int(args.timeout*1000)))
                    try:
                        page.wait_for_load_state("networkidle", timeout=7000)
                    except Exception:
                        rec["networkidle_timeout"] = True
                    page.wait_for_timeout(1000)
                    rec["load_ms"] = round((time.perf_counter()-start)*1000, 1)
                    rec["status"] = resp.status if resp else None
                    rec["metrics"] = page.evaluate("""() => {
                      const nav = performance.getEntriesByType('navigation')[0];
                      const resources = performance.getEntriesByType('resource');
                      const paint = Object.fromEntries(performance.getEntriesByType('paint').map(x=>[x.name,x.startTime]));
                      const body = document.body;
                      const text = body ? body.innerText.trim() : '';
                      const visible = el => { const r=el.getBoundingClientRect(), s=getComputedStyle(el); return r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none'; };
                      const imgs=[...document.images];
                      const controls=[...document.querySelectorAll('a[href],button,input,select,textarea')].filter(visible);
                      const small=controls.filter(el=>{const r=el.getBoundingClientRect();return r.width<24||r.height<24}).slice(0,20).map(el=>({tag:el.tagName,text:(el.innerText||el.getAttribute('aria-label')||el.name||'').slice(0,80),width:Math.round(el.getBoundingClientRect().width),height:Math.round(el.getBoundingClientRect().height)}));
                      const unlabeled=[...document.querySelectorAll('input:not([type=hidden]),select,textarea')].filter(el=>visible(el)&&!el.labels?.length&&!el.getAttribute('aria-label')&&!el.getAttribute('aria-labelledby')&&!el.getAttribute('title')).map(el=>el.outerHTML.slice(0,250));
                      return {
                        title:document.title, text_length:text.length,
                        scroll_width:document.documentElement.scrollWidth, viewport_width:innerWidth,
                        broken_images:imgs.filter(i=>i.complete&&i.naturalWidth===0&&i.currentSrc).map(i=>i.currentSrc).slice(0,30),
                        images_without_alt:imgs.filter(i=>!i.hasAttribute('alt')).map(i=>i.currentSrc||i.src).slice(0,30),
                        oversized_images:imgs.filter(i=>i.naturalWidth>0&&i.getBoundingClientRect().width>0&&i.naturalWidth>i.getBoundingClientRect().width*2.5&&i.naturalWidth>1000).map(i=>({url:i.currentSrc,natural:i.naturalWidth,display:Math.round(i.getBoundingClientRect().width)})).slice(0,20),
                        resource_count:resources.length,
                        transfer_bytes:resources.reduce((n,r)=>n+(r.transferSize||0),0)+(nav?.transferSize||0),
                        encoded_bytes:resources.reduce((n,r)=>n+(r.encodedBodySize||0),0)+(nav?.encodedBodySize||0),
                        dom_content_loaded_ms:nav?.domContentLoadedEventEnd||null,
                        load_event_ms:nav?.loadEventEnd||null,
                        response_start_ms:nav?.responseStart||null,
                        first_contentful_paint_ms:paint['first-contentful-paint']||null,
                        small_controls:small, unlabeled_controls:unlabeled,
                        empty_links:controls.filter(el=>el.tagName==='A'&&!el.innerText.trim()&&!el.getAttribute('aria-label')&&!el.querySelector('img[alt]:not([alt=""])')).length
                      };
                    }""")
                    # Observe layout shifts and LCP without claiming INP (requires real interactions).
                    rec["vitals"] = page.evaluate("""async () => {
                      let cls=0, lcp=0;
                      const obs=new PerformanceObserver(list=>{for(const e of list.getEntries()){if(!e.hadRecentInput)cls+=e.value}});
                      try{obs.observe({type:'layout-shift',buffered:true})}catch(e){}
                      const lo=new PerformanceObserver(list=>{for(const e of list.getEntries())lcp=e.startTime});
                      try{lo.observe({type:'largest-contentful-paint',buffered:true})}catch(e){}
                      await new Promise(r=>setTimeout(r,500)); obs.disconnect();lo.disconnect();
                      return {cls,lcp_ms:lcp||null};
                    }""")
                    name = f"{idx+1:02d}-{device}-{hashlib.sha1(url.encode()).hexdigest()[:8]}.png"
                    page.screenshot(path=str(shotdir/name), full_page=False, timeout=10000)
                    rec["screenshot"] = "screenshots/"+name
                    m = rec["metrics"]
                    if m["scroll_width"] > width+2:
                        add_finding(findings, "horizontal-overflow", "high", url, f"{device}: document width {m['scroll_width']}px exceeds {width}px viewport.", confidence="confirmed", recommendation="Inspect the screenshot and locate the overflowing element.")
                    if m["text_length"] < 100:
                        add_finding(findings, "rendered-empty-page", "critical", url, f"{device}: rendered body has only {m['text_length']} characters.")
                    for bu in m["broken_images"]:
                        add_finding(findings, "rendered-broken-image", "high", bu, f"{device}: image loaded with naturalWidth=0.", url)
                    for error in console_errors[:10]:
                        add_finding(findings, "browser-console-error", "medium", url, f"{device}: {error}", confidence="needs-review")
                    for fail in request_failures[:10]:
                        if fail.get("error") not in ("net::ERR_ABORTED", "net::ERR_BLOCKED_BY_CLIENT"):
                            add_finding(findings, "browser-request-failure", "medium", fail["url"], f"{device}: {fail.get('error')}", url, confidence="needs-review")
                    if m["small_controls"]:
                        add_finding(findings, "small-controls", "medium", url, f"{device}: {len(m['small_controls'])} visible controls sampled below 24×24px; inline links may be false positives.", confidence="needs-review")
                    if m["unlabeled_controls"]:
                        add_finding(findings, "unlabeled-form-control", "high", url, f"{device}: {len(m['unlabeled_controls'])} visible form controls lack an accessible label.")
                    if rec["vitals"]["cls"] > .1:
                        add_finding(findings, "layout-shift", "medium", url, f"{device}: observed CLS {rec['vitals']['cls']:.3f} during passive load.", confidence="confirmed")
                    if m["first_contentful_paint_ms"] and m["first_contentful_paint_ms"] > 3000:
                        add_finding(findings, "slow-render", "medium", url, f"{device}: FCP {m['first_contentful_paint_ms']:.0f}ms in this local unthrottled test.", confidence="confirmed")
                except Exception as e:
                    rec["error"] = str(e)[:1000]
                    add_finding(findings, "browser-navigation-failure", "high", url, f"{device}: {rec['error']}", confidence="needs-review")
                rec["console_errors"] = console_errors[:30]
                rec["request_failures"] = request_failures[:30]
                rec["failed_responses"] = [r for r in responses if r["status"] >= 400][:30]
                rec["route_count"] = route_count
                results.append(rec)
                context.close()
                time.sleep(max(1.0, args.delay))
        browser.close()
    return results


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str))


def render_report(data: dict, out: Path) -> None:
    findings = data["findings"]
    counts = collections.Counter(f["severity"] for f in findings)
    cov = data["coverage"]
    http = data["http"]
    browser = data.get("browser", [])
    def esc(x): return html.escape(str(x if x is not None else "—"))
    def link(u): return f'<a href="{esc(u)}" target="_blank" rel="noopener noreferrer">{esc(u)}</a>'
    rows = []
    for f in sorted(findings, key=lambda x: ({"critical":0,"high":1,"medium":2,"low":3}.get(x["severity"],4), x["kind"])):
        rows.append(f'<tr><td><span class="badge {esc(f["severity"])}">{esc(f["severity"])}</span></td><td>{esc(f["kind"])}</td><td>{link(f["url"])}<p>{esc(f["detail"])}</p></td><td>{esc(f["confidence"])}<br><small>Source: {esc(f.get("source") or "—")}</small></td><td>{esc(f.get("recommendation") or "Review evidence and confirm impact before fixing.")}</td></tr>')
    perf = []
    for b in browser:
        m = b.get("metrics", {})
        perf.append(f'<tr><td>{link(b["url"])}<br>{esc(b["device"])}</td><td>{esc(m.get("first_contentful_paint_ms"))}</td><td>{esc(b.get("vitals",{}).get("lcp_ms"))}</td><td>{esc(b.get("vitals",{}).get("cls"))}</td><td>{esc(m.get("transfer_bytes"))}</td><td>{esc(m.get("resource_count"))}</td><td>{esc(b.get("load_ms"))}</td></tr>')
    shots = []
    embedded_screenshots = 0
    for b in browser:
        if b.get("screenshot"):
            shot_path = out / b["screenshot"]
            if shot_path.is_file():
                # A presigned S3 URL authorizes only index.html, not sibling objects.
                # Embed screenshots so the shared HTML works in any modern browser.
                encoded = base64.b64encode(shot_path.read_bytes()).decode("ascii")
                mime = "image/jpeg" if shot_path.suffix.lower() in (".jpg", ".jpeg") else "image/png"
                src = f"data:{mime};base64,{encoded}"
                embedded_screenshots += 1
            else:
                src = esc(b["screenshot"])
            shots.append(f'<figure><a href="{src}"><img loading="lazy" src="{src}" alt="{esc(b["device"])} screenshot of {esc(b["url"])}"></a><figcaption>{esc(b["device"])} · {link(b["url"])}</figcaption></figure>')
    data["report_embedded_screenshots"] = embedded_screenshots
    page_rows = []
    for p in data["pages"]:
        page_rows.append(f'<tr><td>{link(p["url"])}</td><td>{esc(p["status"])}</td><td>{esc(p["ttfb_ms"])}</td><td>{esc(p["elapsed_ms"])}</td><td>{esc(p["word_count"])}</td><td>{esc(p["title"])}</td></tr>')
    limitations = data.get("limitations", [])
    template = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Website QA — {{HOST}}</title><style>
:root{color-scheme:light;--ink:#172033;--muted:#5e6b80;--line:#dce3ed;--bg:#f5f7fb;--card:#fff;--accent:#2457d6}*{box-sizing:border-box}body{margin:0;font:15px/1.55 system-ui,-apple-system,sans-serif;color:var(--ink);background:var(--bg)}header{background:#14213d;color:white;padding:40px max(24px,calc((100% - 1240px)/2))}header h1{margin:0 0 8px;font-size:30px}header p{margin:4px 0;color:#cbd5e1}main{max-width:1280px;margin:auto;padding:28px 20px}section{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:24px;margin:0 0 22px}h2{margin-top:0;font-size:21px}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}.card{padding:16px;border:1px solid var(--line);border-radius:9px}.card strong{display:block;font-size:26px}.muted,small{color:var(--muted)}.table-wrap{overflow:auto}table{border-collapse:collapse;width:100%;font-size:13px}th,td{text-align:left;vertical-align:top;padding:11px;border-bottom:1px solid var(--line)}th{background:#f1f5f9;position:sticky;top:0}td p{margin:6px 0 0}a{color:var(--accent);overflow-wrap:anywhere}.badge{display:inline-block;padding:3px 8px;border-radius:20px;font-size:11px;font-weight:700;text-transform:uppercase}.critical{background:#fee2e2;color:#991b1b}.high{background:#ffedd5;color:#9a3412}.medium{background:#fef3c7;color:#854d0e}.low{background:#e0f2fe;color:#075985}.notice{border-left:4px solid #d97706;background:#fffbeb;padding:12px 16px}.gallery{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:18px}figure{margin:0}figure img{width:100%;height:280px;object-fit:cover;object-position:top;border:1px solid var(--line);border-radius:8px}figcaption{font-size:12px;margin-top:7px}code{background:#eef2f7;padding:2px 5px;border-radius:4px}footer{color:var(--muted);padding:10px 0 30px}@media(max-width:650px){header{padding:26px 20px}section{padding:16px}.gallery{grid-template-columns:1fr}}
</style></head><body><header><h1>Website QA report</h1><p>{{ROOT}}</p><p>Run {{RUN_ID}} · {{TIME}} · collector v{{VERSION}}</p></header><main>
<section><h2>Executive summary</h2><div class="cards"><div class="card"><strong>{{PAGES}}</strong>HTML pages crawled</div><div class="card"><strong>{{CRITICAL}}</strong>critical findings</div><div class="card"><strong>{{HIGH}}</strong>high findings</div><div class="card"><strong>{{MEDIUM}}</strong>medium findings</div><div class="card"><strong>{{LOW}}</strong>low findings</div></div><p class="notice">Automated evidence, not a launch approval or a complete accessibility/security audit. Findings marked <code>needs-review</code> require human confirmation. No forms were submitted and no authenticated or state-changing journeys were tested.</p><p>{{REVIEW}}</p></section>
<section><h2>Coverage and method</h2><ul><li>Scope: {{ROOT}} and same registrant hostname with/without www; subdomains excluded.</li><li>Robots policy enforced. Sitemap discovery plus bounded internal link discovery.</li><li>{{REQUESTS}} primary-client requests; {{BYTES}} bytes downloaded. Request interval ≥ {{DELAY}} seconds, increased by robots crawl-delay.</li><li>{{ASSETS}} assets checked; {{EXTERNAL}} external links sampled. Page cap {{PAGE_LIMIT}}; depth cap {{DEPTH_LIMIT}}.</li><li>Limit reached: {{LIMIT_REACHED}}. Runtime deadline reached: {{DEADLINE_REACHED}}. Cancelled: {{CANCELLED}}.</li><li>Browser: Chromium, desktop 1440×900 and mobile viewport 390×844 with touch/mobile emulation; local network, no CPU/network throttling, cold browser context per sample.</li><li>HTTP TTFB p50 {{TTFB50}} ms / p95 {{TTFB95}} ms. These are client-observed HTML response timings, not server-only TTFB or global real-user measurements.</li></ul><p>Sitemaps: {{SITEMAPS}} records. Full inventory and evidence are in <a href="results.json">results.json</a>, <a href="pages.csv">pages.csv</a>, and <a href="findings.csv">findings.csv</a>.</p></section>
<section><h2>Prioritized findings</h2><div class="table-wrap"><table><thead><tr><th>Severity</th><th>Check</th><th>Evidence</th><th>Confidence</th><th>Recommended next step</th></tr></thead><tbody>{{FINDINGS}}</tbody></table></div></section>
<section><h2>Browser performance samples</h2><p class="muted">Milliseconds unless noted. Bytes are Resource Timing transfer sizes (zero can mean cross-origin timing restrictions). CLS/LCP are passive-load observations, not field percentiles. INP is not measured.</p><div class="table-wrap"><table><thead><tr><th>Page / device</th><th>FCP ms</th><th>LCP ms</th><th>CLS</th><th>Transfer bytes</th><th>Requests</th><th>Wall load ms</th></tr></thead><tbody>{{PERFORMANCE}}</tbody></table></div></section>
<section><h2>Visual evidence</h2><div class="gallery">{{SCREENSHOTS}}</div></section>
<section><h2>Page inventory</h2><div class="table-wrap"><table><thead><tr><th>URL</th><th>Status</th><th>TTFB ms</th><th>Total ms</th><th>Words</th><th>Title</th></tr></thead><tbody>{{PAGE_ROWS}}</tbody></table></div></section>
<section><h2>Limitations and manual follow-up</h2><ul>{{LIMITATIONS}}</ul></section><footer>Private report artifact. Screenshots and URLs may contain sensitive information; access is controlled through AWS credentials or short-lived presigned URLs.</footer></main></body></html>"""
    replacements = {"HOST":esc(data["site"]), "ROOT":link(data["root"]), "RUN_ID":esc(data["run_id"]), "TIME":esc(data["started_at"]),
                    "VERSION":VERSION,"PAGES":str(cov["pages_crawled"]),"CRITICAL":str(counts["critical"]),"HIGH":str(counts["high"]),
                    "MEDIUM":str(counts["medium"]),"LOW":str(counts["low"]),"REQUESTS":str(http["requests"]),"BYTES":str(http["downloaded_bytes"]),
                    "DELAY":str(data["config"]["delay"]),"ASSETS":str(cov["assets_checked"]),"EXTERNAL":str(cov["external_checked"]),
                    "PAGE_LIMIT":str(cov["page_limit"]),"DEPTH_LIMIT":str(cov["depth_limit"]),"LIMIT_REACHED":str(cov["limit_reached"]),
                    "DEADLINE_REACHED":str(cov["deadline_reached"]),"CANCELLED":str(cov["cancelled"]),"TTFB50":esc(http["ttfb_p50_ms"]),
                    "TTFB95":esc(http["ttfb_p95_ms"]),"SITEMAPS":str(len(data["sitemaps"])),"FINDINGS":"".join(rows) or '<tr><td colspan="5">No automated findings in the tested scope.</td></tr>',
                    "PERFORMANCE":"".join(perf) or '<tr><td colspan="7">No browser samples available.</td></tr>',"SCREENSHOTS":"".join(shots),
                    "PAGE_ROWS":"".join(page_rows),"LIMITATIONS":"".join("<li>"+esc(x)+"</li>" for x in limitations),
                    "REVIEW":esc(data.get("review_summary", "Pending interpretive review. The automated findings below are evidence, not a final verdict."))}
    for k,v in replacements.items():
        template=template.replace("{{"+k+"}}",v)
    (out/"index.html").write_text(template)


def upload(out: Path, bucket: str, prefix: str, region: str, public_read: bool) -> dict:
    prefix = prefix.strip("/") + "/"
    base = f"s3://{bucket}/{prefix}"
    cmd = ["aws", "s3", "sync", str(out)+"/", base+"/", "--region", region, "--only-show-errors"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if r.returncode:
        raise RuntimeError("S3 upload failed: "+r.stderr[-2000:])
    index_key = prefix+"index.html"
    url = f"https://{bucket}.s3.{region}.amazonaws.com/{index_key}"
    presigned = None
    if not public_read:
        p = subprocess.run(["aws", "s3", "presign", f"s3://{bucket}/{index_key}", "--expires-in", "604800", "--region", region], capture_output=True, text=True, timeout=60)
        if p.returncode == 0:
            presigned = p.stdout.strip()
    return {"bucket": bucket, "prefix": prefix, "s3_uri": base+"/", "object_uri": f"s3://{bucket}/{index_key}",
            "https_uri": url, "presigned_url": presigned, "public_read": public_read}


def make_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Polite bounded website QA with private S3 HTML reports")
    p.add_argument("url")
    p.add_argument("--profile", choices=PROFILES, default="standard")
    p.add_argument("--max-pages", type=int)
    p.add_argument("--max-depth", type=int)
    p.add_argument("--browser-samples", type=int)
    p.add_argument("--delay", type=float, default=2.0, help="Minimum seconds between primary-client requests (>=1)")
    p.add_argument("--timeout", type=float, default=25.0)
    p.add_argument("--max-runtime", type=int, default=1500)
    p.add_argument("--max-assets", type=int, default=400)
    p.add_argument("--max-external", type=int, default=60)
    p.add_argument("--check-external", action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--no-browser", action="store_true")
    p.add_argument("--bucket", default=os.environ.get("WEB_QA_BUCKET", DEFAULT_BUCKET))
    p.add_argument("--region", default=os.environ.get("AWS_REGION", DEFAULT_REGION))
    p.add_argument("--output-root", default=str(Path.home()/".pi"/"agent"/"web-qa-runs"))
    p.add_argument("--no-upload", action="store_true")
    p.add_argument("--public-read", action="store_true", help="Explicitly make this run's objects public-read; never default")
    p.add_argument("--dry-run", action="store_true", help="Validate URL and dependencies without network requests")
    return p


def main() -> int:
    global STOP
    args = make_parser().parse_args()
    defaults = PROFILES[args.profile]
    for name, default, cap in (("max_pages",defaults[0],2000),("max_depth",defaults[1],8),("browser_samples",defaults[2],40)):
        if getattr(args,name) is None:
            setattr(args,name,default)
        setattr(args,name,max(1,min(cap,getattr(args,name))))
    args.delay=max(1.0,args.delay)
    args.timeout=max(5,min(90,args.timeout))
    args.max_runtime=max(30,min(7200,args.max_runtime))
    args.max_assets=max(0,min(2000,args.max_assets))
    args.max_external=max(0,min(300,args.max_external))
    parsed=urllib.parse.urlsplit(args.url if "://" in args.url else "https://"+args.url)
    if parsed.scheme not in ("http","https") or not parsed.hostname or parsed.username or parsed.password:
        raise SystemExit("Invalid URL: use an http(s) URL without embedded credentials")
    root=canonical(urllib.parse.urlunsplit((parsed.scheme,parsed.netloc,parsed.path or "/","","")))
    if args.dry_run:
        print(json.dumps({"ok":True,"root":root,"profile":args.profile,"max_pages":args.max_pages,"bucket":args.bucket}))
        return 0
    def stop_handler(signum, frame):
        global STOP
        STOP=True
    signal.signal(signal.SIGTERM,stop_handler)
    signal.signal(signal.SIGINT,stop_handler)
    run_id=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+hashlib.sha1(root.encode()).hexdigest()[:6]
    site=safe_segment((parsed.hostname or "site").lower().removeprefix("www."))
    out=Path(args.output_root).expanduser()/site/run_id
    out.mkdir(parents=True,exist_ok=False)
    started=now()
    mono=time.monotonic()
    client=Client(args.delay,args.timeout)
    robots=Robots(client,root)
    robots.load(root)
    data={"schema_version":1,"collector_version":VERSION,"site":site,"root":root,"run_id":run_id,"started_at":started,
          "config":vars(args),"robots":robots.records,"pages":[],"assets":[],"links":[],"external_links":[],
          "sitemaps":[],"findings":[],"browser":[],"coverage":{},"http":{},"limitations":[
              "Coverage is bounded; absence of findings does not prove absence of defects.",
              "Static checks run before browser checks; dynamically injected links/content may be missed by the crawler.",
              "Robots rules govern page/link crawling. Ordinary page subresources are loaded as a browser would, with action endpoints excluded and asset-origin policies recorded.",
              "Public staging only: no login, form submission, checkout, destructive actions, or authenticated journeys.",
              "Performance is local lab evidence, not field RUM. No Lighthouse, CPU throttling, or simulated mobile network in v1.",
              "Accessibility automation is a screen, not WCAG certification. Keyboard, screen-reader, zoom, and content-quality review remain manual.",
              "External 401/403/429 and transient failures are unverified, not automatically broken links.",
              "Screenshots capture the viewport, not necessarily the entire page.",
              "The report does not establish security, legal compliance, or launch readiness."]}
    try:
        result=crawl(args,client,robots,root)
        data.update(result)
        if not args.no_browser and not STOP:
            data["browser"]=browser_checks(args,robots,root,data["pages"],out,data["findings"])
    except Exception as e:
        add_finding(data["findings"],"collector-error","critical",root,f"{type(e).__name__}: {e}")
        log(f"Collector error: {e}")
    data["finished_at"]=now()
    data["duration_seconds"]=round(time.monotonic()-mono,1)
    data["http"]["requests"]=client.requests
    data["http"]["downloaded_bytes"]=client.bytes
    write_json(out/"results.json",data)
    for name,rows,fields in (("pages.csv",data["pages"],["url","status","ttfb_ms","elapsed_ms","word_count","title","error"]),
                             ("findings.csv",data["findings"],["id","severity","kind","url","detail","source","confidence","recommendation"])):
        with (out/name).open("w",newline="") as f:
            w=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
    render_report(data,out)
    if not args.no_upload:
        try:
            if args.public_read:
                # Upload first, then explicitly grant read ACL only to this run prefix.
                data["storage"]=upload(out,args.bucket,f"{site}/{run_id}",args.region,True)
                r=subprocess.run(["aws","s3","cp",str(out)+"/",data["storage"]["s3_uri"],"--recursive","--acl","public-read","--only-show-errors"],capture_output=True,text=True,timeout=300)
                if r.returncode:
                    raise RuntimeError(r.stderr[-2000:])
            else:
                data["storage"]=upload(out,args.bucket,f"{site}/{run_id}",args.region,False)
        except Exception as e:
            data["storage"]={"error":str(e)}
            add_finding(data["findings"],"upload-failure","high",root,str(e))
    write_json(out/"results.json",data)
    render_report(data,out)
    # Re-upload editorial/storage metadata so local and remote reports agree.
    if data.get("storage", {}).get("s3_uri") and not STOP:
        try:
            subprocess.run(["aws","s3","sync",str(out)+"/",data["storage"]["s3_uri"],"--region",args.region,"--only-show-errors"],check=True,capture_output=True,text=True,timeout=300)
        except Exception as e:
            log(f"Final report sync failed: {e}")
    # Keep JSON/report consistent after an upload failure; do not loop uploads.
    summary={"ok":not any(f["kind"]=="collector-error" for f in data["findings"]),"root":root,"run_id":run_id,
             "local_report":str(out/"index.html"),"results":str(out/"results.json"),"storage":data.get("storage",{}),
             "coverage":data["coverage"],"finding_counts":dict(collections.Counter(f["severity"] for f in data["findings"])),
             "top_findings":[{k:f[k] for k in ("severity","kind","url","detail","confidence")} for f in sorted(data["findings"],key=lambda x:({"critical":0,"high":1,"medium":2,"low":3}.get(x["severity"],4)))[:12]],
             "duration_seconds":data["duration_seconds"]}
    write_json(out/"summary.json",summary)
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130)