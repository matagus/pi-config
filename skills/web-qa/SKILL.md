---
name: web-qa
description: Audit public websites and public beta/staging sites for broken links, empty pages, heavy or broken images, slow responses, rendered UX defects, and mobile overflow. Use when asked to QA a website URL, run /qa-site, compare staging quality, or produce a reusable client website QA report. Enforces robots.txt, uses sitemaps, throttles requests, captures Playwright evidence, and uploads private HTML reports to the shared AWS S3 bucket.
---

# Website QA

Run a bounded, read-only audit and interpret its evidence. The collector measures; you review. Never turn an automated screen into a claim of complete QA, accessibility compliance, security certification, or launch approval.

## Runtime and storage

- Skill directory: `~/.pi/agent/skills/web-qa/`
- Runner: `~/.pi/agent/skills/web-qa/scripts/run.sh`
- Isolated Python runtime: `.venv/` inside this skill (requests, BeautifulSoup, Pillow, Playwright Chromium).
- Report bucket: configure your own private S3 bucket via `WEB_QA_BUCKET` (or
  `--bucket`); region `us-east-1` by default. No bucket or account is committed here.
- The bucket should have S3 Block Public Access enabled, default AES256 encryption, versioning, and purpose tags.
- Object layout: `s3://<your-report-bucket>/<hostname>/<run-id>/`.
  Example: `ucalp.edu.ar/20260820T120000Z-a1b2c3/index.html`.
- Local evidence: `~/.pi/agent/web-qa-runs/<hostname>/<run-id>/`.
- Reports are private by default. The runner returns a presigned URL valid for up to seven days when supported by the caller's credentials. Do not change bucket-wide public access. Only use `--public-read` after explicit user approval for that run; it applies object ACLs to that prefix, not a bucket policy.
- Never put AWS credentials, cookies, passwords, or signed URLs into uploaded report content.

## Invocation

The `/qa-site` prompt loads this skill and asks you to run the collector with the user's arguments. Run it through bash, using the absolute runner path. Do not invent results or scrape manually in place of the collector.

Examples:

```bash
~/.pi/agent/skills/web-qa/scripts/run.sh 'https://www.ucalp.edu.ar/' --profile smoke
~/.pi/agent/skills/web-qa/scripts/run.sh 'https://beta.example.com/' --profile standard
~/.pi/agent/skills/web-qa/scripts/run.sh 'https://example.com/' --max-pages 100 --browser-samples 8
```

Profiles: smoke = 30 pages / depth 3 / 6 browser templates; standard = 250 / 4 / 12; deep = 1000 / 6 / 24. Each browser template is checked desktop and mobile. Defaults: at least two seconds between primary-client requests, 25-second request timeout, 1500-second collection deadline, 400 assets, 60 external links. Robots crawl-delay can increase the interval. Explicit flags override profile limits within safety caps.

Use smoke for a first check or connectivity test; standard for normal client QA. Ask before deep scans or materially expanding scope. For a redesigned section, keep the target URL scoped to that section when possible; the crawler still checks same-site links discovered there.

## Safety and scope

1. Accept only public HTTP(S) targets without embedded credentials. This v1 does not authenticate. If login is required, stop and ask for a public route or a separately authorized approach.
2. Treat the user's supplied target as authorization for ordinary read-only QA of that public site, not for load testing, exploitation, or unrelated domains.
3. Enforce robots.txt for page, sitemap, internal-link, and external-link crawling. Unavailable robots is permissive under RFC 9309; 401/403 robots is restrictive. Do not bypass robots for staging. Ordinary subresources needed to render an allowed page (images, CSS, JS, fonts) are loaded as a browser would; static asset checks exclude action endpoints and record asset-origin policies. Browser navigation avoids request interception because Python Playwright route continuation can stall some HTTP/2 sites. Third-party analytics robots rules must not block normal rendering.
4. Stay on the target hostname and its www/non-www variant. Other subdomains and external sites are link-check targets only, never crawled as HTML.
5. Skip state-changing/action-looking paths and query parameters. Never submit forms, click purchase/submit buttons, log in, or perform destructive actions.
6. Keep concurrency at one for the primary site. External checks use at most four independent host-limited workers. Honor backoff and stop on cancellation.
7. Do not run repeated performance loops against the whole site. Browser samples are deliberately small. This is QA, not a stress test.
8. Public beta/staging may contain private content. Keep reports private unless the user explicitly requests publication.

## Workflow

1. Parse the URL and options. If no URL is supplied, ask for one; do not guess a client target.
2. Optionally run `--dry-run` to validate configuration without network traffic.
3. Run the collector once with a generous tool timeout (at least 1800 seconds for standard; deep may need more). It prints a compact JSON summary to stdout and progress to stderr.
4. Read `summary.json` first. Use targeted searches or small excerpts from `results.json`; do not dump the full inventory into chat.
5. Inspect representative screenshots with the read tool, especially findings for overflow, empty rendering, broken images, navigation, and mobile layout. Review both desktop and mobile where available.
6. Separate confirmed failures from `needs-review` signals. A 403/429 external response is not proof of a broken link. Small inline text links can trigger the 24px heuristic without being a real defect. Missing alt can be correct for decorative images only when explicitly empty alt is used; absent alt still needs review.
7. Prioritize launch blockers: inaccessible key pages, broken primary navigation, empty rendered pages, broken critical images/assets, severe mobile overflow, and obvious staging-to-production/canonical mistakes.
8. Explain speed with conditions: local machine/network, cold browser contexts, no CPU/network throttling, no Lighthouse. HTTP timing includes connection overhead and is not server-only TTFB. Passive LCP/CLS are observations, not field p75. INP is not measured without interaction.
9. Give the user the local HTML path and private S3 URI. Include the presigned link only if generated; warn that it grants temporary access to anyone who possesses it. If upload failed, preserve local evidence and explain the error rather than silently retrying or changing permissions.
10. Summarize coverage, limitations, confirmed findings, likely issues needing manual review, and next fixes. Do not call the site production-ready based solely on this run.

## Report refinement

The collector writes a portable styled `index.html` with screenshots embedded as data URIs, plus original screenshot files, `results.json`, `pages.csv`, and `findings.csv`. Embedding is required because a presigned S3 URL authorizes only `index.html`, not sibling screenshot objects. After reviewing evidence, you may add a concise `review_summary` string to `results.json` and regenerate the report using the bundled `report.py` helper:

```bash
~/.pi/agent/skills/web-qa/.venv/bin/python ~/.pi/agent/skills/web-qa/scripts/report.py /absolute/path/to/run
```

Then sync the updated run directory to the exact existing S3 prefix from `storage.s3_uri` using `aws s3 sync ... --only-show-errors`. Do not create a new run ID for editorial updates. Do not upload credentials or presigned URLs. If you cannot safely update the report, provide your interpretation in chat and leave the automated report intact.

## Checks included

- Sitemap-index and URL-set discovery, with common sitemap fallbacks.
- Bounded internal link crawl; HTTP errors, timeouts, redirect chains, off-site redirects, broken static anchors, mixed content, and orphan-page signals.
- Empty/static and rendered-empty pages, placeholder text, missing titles/H1, canonical signals.
- Image decode failures, transfer weight, dimensions, alt attributes, responsive-image hints; CSS/JS/media/frame failures and heavy assets.
- Chromium desktop/mobile rendering, console/page errors, failed requests, horizontal overflow, broken rendered images, unlabeled visible form controls, small-control heuristics, passive FCP/LCP/CLS, resource count and transfer size.
- Private S3 HTML report with screenshots and machine-readable evidence.

## Not included in v1

Lighthouse; authenticated flows; form submission; full keyboard/screen-reader testing; exhaustive JavaScript-discovered link crawling; visual regression against production; old-to-new redirect migration comparison; security scanning; real-user monitoring; automatic fixes. State these gaps when relevant.

## Troubleshooting

- Missing venv/browser: recreate with `python3 -m venv ~/.pi/agent/skills/web-qa/.venv`, install `requests beautifulsoup4 Pillow playwright` into that venv, then run its `python -m playwright install chromium`.
- AWS failure: check `aws sts get-caller-identity` and bucket permissions. Do not disable Block Public Access to make a report viewable.
- Root AWS credentials were detected on this machine during setup. Recommend replacing them with least-privilege IAM/SSO credentials for routine use; do not print or copy credentials.
- If a run is cancelled or hits its cap/deadline, report partial coverage explicitly. Never present a partial crawl as exhaustive.