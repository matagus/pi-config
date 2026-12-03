---
description: QA a public website or beta/staging URL; polite crawl, mobile/desktop checks, private S3 HTML report
argument-hint: "<https://site-or-staging-url> [--profile smoke|standard|deep] [--max-pages N] [--browser-samples N]"
skill: web-qa
---
# Website QA request

Run the reusable website QA workflow for this user input:

$@

Follow the loaded `web-qa` skill exactly. The target must be a public HTTP(S) URL without credentials. If the input is empty, ask for the URL and stop without making network requests.

Use the bundled runner `scripts/run.sh` inside the `web-qa` skill directory. Pass the URL as one quoted argument and preserve supported options from the user input. Default to `--profile standard`; use `--profile smoke` when requested or when the user asks for a quick first check. Do not add Lighthouse, authentication, form submission, load testing, or robots bypasses.

The collector is deterministic Python + Playwright code. Let it perform robots-aware sitemap discovery, throttled crawling, asset inspection, browser sampling, report generation, and S3 upload. Do not manually recrawl the site in place of the runner. Use a sufficiently long execution timeout and report partial coverage if capped or interrupted.

After it finishes:
1. Read the compact summary and inspect relevant evidence/screenshots, not the entire raw inventory.
2. Distinguish confirmed defects from heuristic signals and unverified external responses.
3. Prioritize launch blockers and practical fixes for a web developer delivering a client site.
4. Return the local HTML report path, S3 prefix, and temporary presigned report URL if available. Keep reports private by default.
5. State test conditions and coverage limits. Do not claim exhaustive QA, WCAG compliance, security certification, or production readiness.

If the user supplied no options beyond the URL, proceed with the standard profile without asking unnecessary questions. Ask before a deep scan or any material scope expansion.