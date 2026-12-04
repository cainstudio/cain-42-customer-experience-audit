# Regression test guide

All commands run from the repository root. Gateway tests redirect their databases through
`platform-gateway/tests/conftest.py`; for tests under `tests/` that import `main`, set the variables shown so nothing
writes to the live `/app/data`. Check `free -m` first: this host serves production.

## Unit and integration tests added or extended by this audit

```bash
# FAQ links, browser views of menu pages, /fabric/try body handling, lang fallback
cd platform-gateway && python3 -m pytest -q -p no:cacheprovider tests/test_faq_links.py tests/test_browser_views.py tests/test_csp.py tests/test_mobile_cx.py

# Static accessibility of every page both sites serve from disk (names, lang, ticker tab order, scroll boxes)
python3 -m pytest -q -p no:cacheprovider tests/test_static_a11y.py

# clawx.click server: branded 404, banner without inline styles, plus the existing hostile-path suite
python3 -m pytest -q -p no:cacheprovider tests/test_clawx_site.py

# accounts: 422 never echoes submitted values
cd cainaccounts && python3 -m pytest -q -p no:cacheprovider tests/test_validation_no_echo.py

# site chrome that the fixes touched
T=$(mktemp -d); GATEWAY_DB_PATH=$T/g.db GATEWAY_RATELIMIT_DB=$T/r.db FABRIC_DECISION_KEY_PATH=$T/k.pem GATEWAY_ADMIN_KEY=t \
  python3 -m pytest -q -p no:cacheprovider tests/test_site_profiles.py tests/test_unified_trio.py platform-gateway/tests/test_html_rewrite_cache.py
```

Results recorded at the end of the audit are in `RELEASE_READINESS.md`.

## Live browser checks (read-only)

The drivers are in `tools/` next to this guide (copied from the session scratchpad). They need the cached Playwright
Chromium (`/root/.cache/ms-playwright/chromium_headless_shell-1243`) and `pip install websocket-client`.
No environment variables or credentials are needed; they never submit forms, sign up or pay.

```bash
cd artifacts/customer-experience-audit
mkdir -p tools/vendor && curl -so tools/vendor/axe.min.js https://cdnjs.cloudflare.com/ajax/libs/axe-core/4.10.2/axe.min.js
python3 tools/cdp_audit.py raw/desktop_pages_136.txt /tmp/run.jsonl --shots /tmp/shots   # add --mobile for 390x844
python3 build_inventory.py raw/desktop_baseline_136.jsonl /tmp/run.jsonl /tmp/inventory.csv
python3 grade.py /tmp/run.jsonl                                                     # site + ecosystem grades
python3 tools/journeys.py /tmp/journeys.json                                        # signed-out journeys
```

`cdp_audit.py` records per page: main status, console errors, failed requests, broken images, inert-control
candidates, axe-core 4.10.2 (wcag2a/aa, 21a/aa), lang/title/h1, overflow, LCP/CLS/TTFB and bytes.

Peer session -16's Playwright drivers (mobile, target size, occlusion, product live-status) are in `raw/peer16_drivers/`.

## Known false positives

- Crawled URLs containing `${...}`: JavaScript template literals in /dashboard and /console, not links.
- A crawler that follows the clawx.click `/book-demo` 302 must resolve relative links against the final URL.
- `/llms.txt` and `/.well-known/security.txt` are plain text; title/lang/h1 checks do not apply.
- `/api/v1/live-cluster/*` 404s when the clawx server is run alone; Traefik routes them to the gateway in production.

## What these tests cannot prove

They do not exercise signed-in journeys (see `raw/signedin_*` from session -16 when present), paid checkout, email
delivery, or real-user performance. Passing tests do not show that a workflow is easy for every person.
