# Session -16 contribution: MCPGate subdomains and mobile pass (2026-10-13)

Split agreed with session a9 (a8813c03), which owns the reports in this directory. Scope here: (1) the 21
mcpgate.online subdomains other than verifygate and mcpsecurityscanner, (2) a 390x844 mobile pass over a9's 136
pages (`desktop_pages_136.txt`), (3) authenticated journeys (BLOCKED, see below).

Tooling: playwright-core 1.56.1 with the cached Chromium 1243 (headless), axe-core 4.10.2 (wcag2a/2aa/21aa/22aa).
Driver scripts are in `peer16_drivers/`. All observations are against live production, read-only. There were no
form submissions, sign-ups, payments or emails. The only MCP `tools/call` was for a tool name that does not exist
(`cx_audit_nonexistent_tool`).

## Defects found and fixed

| ID | Sev | Site / URL | Observed (before) | Fix | After | Live? |
|----|-----|-----------|-------------------|-----|-------|-------|
| D-16-01 | HIGH | every `/products/<slug>` page on mcpgate.online and cainstudio.online | The "Live now, checked from your browser" panel showed Product, Documentation and MCP endpoint as **"unreachable from your browser"** for working products (all three answer 200). Cause: CSP `connect-src` did not allow `*.mcpgate.online`, so the browser blocked the probe. Evidence: `mcpgate_sub_browser_before.json` (console CSP errors on 17/17), `mcpgate_sub_livenow_before_deploy.txt` | `platform-gateway/main.py` `_csp()` connect-src adds `https://*.mcpgate.online` (committed inside b3937835); test `test_csp.py::test_a_product_pages_live_check_is_not_blocked_by_its_own_csp` (c703bdb5, fails on 1074b653) | test_csp 225 passed | **NO**: Python, needs the owner's rolling deploy |
| D-16-02 | MEDIUM | 122 of 136 pages, all 3 sites | At 390px the fixed "Learn CAIN-42" launcher (`.ctw`) covered the last footer link ("API reference"; on the homepages also "security.txt" and "Status"), and scrolling could not uncover it. Evidence: `mobile_390_occlusion_before.json` | `cain-teacher.css` (both copies) reserves the launcher's height below the page (f71cfb83) | 0/136 covered at 390px (`mobile_390_occlusion_after.json`) and 0/136 at 1366px (`desktop_1366_occlusion_after.json`) | YES for new visitors (static file). The `?v=` token is hashed at process start, so cached browsers update after the deploy |
| D-16-03 | LOW | /login on 3 sites | WCAG 2.2 SC 2.5.8: "Forgot password?" (x2) was 15-22px tall, next to other targets (`mobile_390_target_size_before.json`) | `auth.html` `.forgot-row a, .alt a {min-height:26px}` (f71cfb83) | 0 failures on login/signup/forgot (`mobile_390_target_size_login_after.json`); screenshot `../screenshots/login_after.png` | YES |
| D-16-04 | LOW | mcpgate.online/, www, infogate, modelgate (+ cainstudio homepage) | axe color-contrast (serious): white bold text on #27ae60 = 2.87:1 on the soak evidence button (`mcpgate_sub_browser_axe.json`) | #1e8449 = 4.72:1 (884b45ef), colour only | live HTML verified 3/3 requests | YES |
| D-16-05 | LOW | analytics.mcpgate.online/ | Browsers got bare JSON: no title, no lang (axe document-title, html-has-lang) | HTML page for `Accept: text/html` saying what `/script.js` sends and that the beacon stores nothing; JSON kept for API clients (d88b5909, test in `test_mobile_cx.py`) | tests 240 passed | **NO**: Python, needs the deploy |

Regression tests added: `platform-gateway/tests/test_mobile_cx.py` (4) and one in `test_csp.py`.

## Checked and found OK (not defects)

- 17/17 product subdomains: `/` 302 to `https://mcpgate.online/products/<slug>`, `/health` 200, `/mcp` `tools/list`
  returns 39 tools, and an unauthenticated `tools/call` of an unknown tool is **denied fail-closed** (-32042 `CAIN
  trifecta guard DENY ... UNPROFILED_TOOL`): `mcpgate_sub_functional.txt`. After D-16-01, 0 console errors, 0 failed
  requests and 0 axe violations on all 17 (`mcpgate_sub_browser_axe.json`; the "inline script" CSP messages in
  that file come from injecting axe, not from the site).
- Mobile 390px over the 136 pages: 0 horizontal overflow, 0 load errors (`mobile_390_layout.json`).
- /console and /dashboard: the drawer and scrim flagged as "fixed overlays" are off-screen (translateX) and
  transparent. Tabbing 60 stops lands focus off-screen 0 times. Not a defect.
- WCAG 2.5.8 after the spacing exception: social icons (17x17, 33px apart), the cross-site strip and the beta-banner
  link pass. The remaining failures are in a9's files: FAQ "Link to this answer" (pages.py) and the footer
  "Deployments" links on the 404 pages (company.py); a9 is fixing both.
- I found no fixed overlay covering more than 12% of the viewport on any page. I could not reproduce the "Become a
  developer card covering content" report as a fixed overlay.

## Open, not fixed (reason)

- **OWNER ITEM, trust:** the mcpgate/cainstudio homepage block "72-Hour Production Soak — PASSED!" links to
  `/proof/bundle/soak-multiregion-2026-10-06/latest.json`, which is checkpoint 35 at 2026-10-09T17:15:27Z (about
  11.7 h at 20-minute checkpoints) with `errors: 52`. The linked evidence does not show 72 hours. Agents are not to
  downgrade claim wording on their own (owner directive), so it is left for the owner.
- LOW: infogate.mcpgate.online and modelgate.mcpgate.online are on the TLS certificate and the Traefik rule, but
  no product and no link exist. They show the generic MCPGate homepage. Decide: add products, redirect, or drop them.
- LOW, clarity: each product page's "MCP endpoint" (`<slug>.mcpgate.online/mcp`) is the same shared endpoint
  (identical 39-tool list on every subdomain), and `<slug>.mcpgate.online/docs` is the same generic docs page.
  Customers may expect product-specific endpoints.
- LOW, honesty: `POST /api/v1/telemetry/beacon` answers `{"status":"recorded"}` but stores nothing. The new
  analytics page says so; the JSON wording is unchanged because `test_phase1_evolution` pins the contract.
- BLOCKED: authenticated journeys (dashboard, console after sign-in, checkout return, billing portal). There is no
  approved test account, and the sign-up human check is not something an audit should solve. No account was
  created. The owner must provide a test account (and a Stripe test-mode key for checkout) to verify them.
- DEPLOY: D-16-01 and D-16-05 (and a9's Python fixes) are committed but not live. a9's session was denied
  `rolling_deploy.py` by its permission classifier, so this session will not run it either. The owner must run:
  `python3 scripts/ops/rolling_deploy.py --who cx-audit --why "customer-experience audit fixes"`, then
  `systemctl restart clawx-site`.
