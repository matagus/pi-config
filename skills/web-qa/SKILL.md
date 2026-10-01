---
name: web-qa
description: Audit a public website for broken links and empty pages. Use when asked to QA a website URL or run /qa-site.
---

# Web QA (raw version)

A basic first pass: crawl a public site, check its links, and flag empty or
broken pages. Rendered UX checks, Playwright evidence, request throttling,
robots.txt handling and report uploads come later.

## Steps

1. Ask for the URL if not given. Only audit public sites; never bypass
   authentication or submit forms.
2. Fetch the start page and follow same-origin links, bounded in depth and
   total page count.
3. For each page record the HTTP status and flag: non-200 responses, empty
   bodies, and pages with no title.
4. Collect broken links (404s) and slow responses.
5. Print a short markdown summary: broken links, empty pages, slow pages. No
   uploads or screenshots yet.

## Rules

- Be polite: keep concurrency and page count low; stop on repeated errors.
- Read only. Do not log in, submit forms, or trigger state changes.
- Report what you actually fetched; do not guess.