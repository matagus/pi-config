---
description: Run a basic web QA pass (broken links, empty pages) on a public URL
argument-hint: "<url>"
---

Run the `web-qa` skill on this URL: $@

Follow the skill's steps: crawl the public site, check links, flag empty or
broken pages, and print a short markdown summary. Do not log in, submit forms,
or audit anything behind authentication. If no URL was given, ask for one.