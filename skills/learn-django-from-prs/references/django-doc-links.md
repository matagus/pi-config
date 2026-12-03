# Django doc link map (verified URLs for artifact cross-links)

Every URL below was checked with `curl -o /dev/null -w "%{http_code}"` against
`docs.djangoproject.com`, and every `#fragment` was confirmed to exist as an
element id on its page (`doclinks.py verify-refs` re-checks all of them). Use
this file as the **only** source of `ALIAS:`-injected hrefs in lesson artifacts:
do not invent a doc URL from a guessed page name, and do not "improve" an anchor
by adding one that is not listed here.

## Versioned URLs (hand-written, not aliases)

Django docs are versioned: `docs.djangoproject.com/en/<X.Y>/<path>/`.
When a lesson teaches behaviour that differs between releases, hand-write the
URL for the release the commit landed in (`window.sh at` prints `RELEASE=`) —
derive it from the stable path below by swapping `stable` for `<X.Y>`. Same
path, different version; `doclinks.py check` verifies every URL you actually
wrote, versioned or not. The `ALIAS:` entries all use `/en/stable/` because
they cover evergreen concepts; pre-link a term by hand (versioned) whenever
stable docs would mislead, and `inject` will skip it.

## Allowed hosts (evidence links)

- `https://docs.djangoproject.com/en/<X.Y|stable|dev>/…` — official docs.
- `code.djangoproject.com/ticket/<N>` — Trac tickets (design history).
- `github.com/django/django/pull/<N>`, `/commit/<sha>`, `/issues/<N>` —
  PRs and commits (always with the `https://` scheme in real links).
- `forum.djangoproject.com/t/<slug>/<id>` — Forum threads. Use the topic
  URL from `evidence.sh forum` search results; never guess slugs.
- `groups.google.com/g/django-developers/c/<id>` — mailing list threads,
  only when a cached/searched thread id is known.

## How to use this map

1. While authoring, collect the Django terms the lesson actually names
   (`QuerySet`, middleware, `ModelForm`, …).
2. Look each up below. Link **the first mention in each section**, not every
   occurrence. 10–25 links per lesson reads well; 60 is noise and 3 is thin.
3. Terms missing here: link the closest parent page that *is* listed, or leave
   the term unlinked. Never ship a guessed href.
4. Always write the full absolute URL. Never a relative path.

## Required link markup

The viewer opens each artifact in its own single-page window, so a plain
external link replaces the lesson and strands the reader. Every external link
must carry `target="_blank"`:

```html
<a href="https://docs.djangoproject.com/en/stable/topics/db/queries/"
   target="_blank" rel="noreferrer noopener"><code>QuerySet</code></a><span
   class="ref" aria-hidden="true">↗</span>
```

Follow each anchor with `<span class="ref" aria-hidden="true">↗</span>`; the
canonical stylesheet styles that affordance.

## ALIAS entries (parsed by `doclinks.py inject`)

Format: `ALIAS: <term> | <url>`. Terms match case-insensitively on word
boundaries; keep them specific enough that a first-mention link teaches.

### Core ORM

ALIAS: QuerySet | https://docs.djangoproject.com/en/stable/ref/models/querysets/
ALIAS: lazy | https://docs.djangoproject.com/en/stable/topics/db/queries/#querysets-are-lazy
ALIAS: field lookup | https://docs.djangoproject.com/en/stable/ref/models/querysets/#field-lookups
ALIAS: aggregation | https://docs.djangoproject.com/en/stable/topics/db/aggregation/
ALIAS: query expression | https://docs.djangoproject.com/en/stable/ref/models/expressions/
ALIAS: database transaction | https://docs.djangoproject.com/en/stable/topics/db/transactions/
ALIAS: database router | https://docs.djangoproject.com/en/stable/topics/db/multi-db/#database-routers
ALIAS: migration | https://docs.djangoproject.com/en/stable/topics/migrations/
ALIAS: model field | https://docs.djangoproject.com/en/stable/ref/models/fields/
ALIAS: database index | https://docs.djangoproject.com/en/stable/ref/models/indexes/
ALIAS: model constraint | https://docs.djangoproject.com/en/stable/ref/models/constraints/
ALIAS: related manager | https://docs.djangoproject.com/en/stable/ref/models/relations/

### HTTP layer

ALIAS: middleware | https://docs.djangoproject.com/en/stable/topics/http/middleware/
ALIAS: URLconf | https://docs.djangoproject.com/en/stable/topics/http/urls/
ALIAS: HttpRequest | https://docs.djangoproject.com/en/stable/ref/request-response/#httprequest-objects
ALIAS: HttpResponse | https://docs.djangoproject.com/en/stable/ref/request-response/#httpresponse-objects
ALIAS: class-based view | https://docs.djangoproject.com/en/stable/topics/class-based-views/intro/
ALIAS: generic view | https://docs.djangoproject.com/en/stable/ref/class-based-views/generic-display/
ALIAS: template engine | https://docs.djangoproject.com/en/stable/topics/templates/
ALIAS: autoescaping | https://docs.djangoproject.com/en/stable/ref/templates/language/#automatic-html-escaping
ALIAS: static files | https://docs.djangoproject.com/en/stable/ref/contrib/staticfiles/

### Forms

ALIAS: form field | https://docs.djangoproject.com/en/stable/ref/forms/fields/
ALIAS: ModelForm | https://docs.djangoproject.com/en/stable/topics/forms/modelforms/
ALIAS: widget | https://docs.djangoproject.com/en/stable/ref/forms/widgets/
ALIAS: form validation | https://docs.djangoproject.com/en/stable/ref/forms/validation/

### Auth, security, sessions

ALIAS: authentication | https://docs.djangoproject.com/en/stable/topics/auth/default/
ALIAS: permission | https://docs.djangoproject.com/en/stable/topics/auth/default/#permissions-and-authorization
ALIAS: session | https://docs.djangoproject.com/en/stable/topics/http/sessions/
ALIAS: CSRF protection | https://docs.djangoproject.com/en/stable/ref/csrf/
ALIAS: cross-site scripting | https://docs.djangoproject.com/en/stable/topics/security/#cross-site-scripting-xss-protection

### Infrastructure

ALIAS: settings | https://docs.djangoproject.com/en/stable/topics/settings/
ALIAS: system check | https://docs.djangoproject.com/en/stable/topics/checks/
ALIAS: management command | https://docs.djangoproject.com/en/stable/howto/custom-management-commands/
ALIAS: signal | https://docs.djangoproject.com/en/stable/topics/signals/
ALIAS: caching | https://docs.djangoproject.com/en/stable/topics/cache/
ALIAS: serialization | https://docs.djangoproject.com/en/stable/topics/serialization/
ALIAS: pagination | https://docs.djangoproject.com/en/stable/topics/pagination/
ALIAS: logging | https://docs.djangoproject.com/en/stable/topics/logging/
ALIAS: timezone | https://docs.djangoproject.com/en/stable/topics/i18n/timezones/
ALIAS: deprecation policy | https://docs.djangoproject.com/en/stable/internals/release-process/#deprecation-policy

### Async / deployment

ALIAS: async view | https://docs.djangoproject.com/en/stable/topics/async/#async-views
ALIAS: ASGI | https://docs.djangoproject.com/en/stable/howto/deployment/asgi/
ALIAS: WSGI | https://docs.djangoproject.com/en/stable/howto/deployment/wsgi/

### Testing

ALIAS: TestCase | https://docs.djangoproject.com/en/stable/topics/testing/tools/#testcase
ALIAS: test client | https://docs.djangoproject.com/en/stable/topics/testing/tools/#the-test-client

## Verified example URLs used by lesson-template.md

These appear in the template's examples and must keep resolving (checked by
`doclinks.py verify-refs`):

- https://code.djangoproject.com/ticket/31046
- https://github.com/django/django/pull/12161
- https://docs.djangoproject.com/en/stable/topics/db/queries/#querysets-are-lazy
- https://docs.djangoproject.com/en/3.1/topics/db/queries/

## Verifying a new URL

```bash
curl -sL -o /dev/null -w '%{http_code}\n' 'https://docs.djangoproject.com/en/stable/<path>/'
curl -sL 'https://docs.djangoproject.com/en/stable/<path>/' | grep -c 'id="<fragment>"'
```

Sphinx silently ignores unknown fragments (200 + wrong landing spot), so the
fragment must be grepped, not just the status code checked. Then run
`python3 scripts/doclinks.py verify-refs` before shipping.
