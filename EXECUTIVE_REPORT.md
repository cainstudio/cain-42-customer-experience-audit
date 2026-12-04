# CAIN-42 customer-experience audit: executive report

Date 2026-10-13 (UTC). Sites: cainstudio.online, mcpgate.online (+ product subdomains), clawx.click.
Auditors: Claude Code session a8813c03 ("a9", these reports) with session -16 (subdomains, 390 px mobile pass,
signed-in journeys). Baseline HEAD 9271cdb8, live build 1074b653. Fixes deployed by the owner at
`deploy/20261013T111225Z` (HEAD 50653fc2) + clawx-site restart; later static fixes are live on save.

**This is the measured state, not the target.** The owner's goal is an A+++ (or "A++++") experience for every
customer. The letters below are the audit rubric applied to evidence; they are not a certification.

## Scorecard

Updated after the dogfood round, the signed-in evidence from session -16 and deploy/20261013T125216Z.

| Site or area | Letter grade | Score | Coverage | Critical defects | Status |
|---|---|---|---|---|---|
| CAIN Studio | **B+** | 89 (weighted 90.1, capped) | 91 pages; 23 of 24 journeys scored | 0 | PROVISIONAL (developer-journey evidence file from -2c not in raw/) |
| MCPGate | **B+** | 89 (weighted 90.1, capped) | 30 pages + 17 product subdomains; 21 of 22 journeys | 0 | PROVISIONAL (same) |
| ClawX | **B+** | 89 (weighted 90.0, capped) | 15 pages; 15 of 15 journeys | 0 | FINAL for the tested scope |
| Cross-site journeys | **B+** | 89.6 | journeys spanning all 3 sites | 0 | |
| Overall CAIN-42 ecosystem | **B+** | 89.0 (50% site mean + 50% worst site) | 170+ inventory items; 7,500 URLs crawled; 26 journeys | 0 | **BLOCKED** release gate (see RELEASE_READINESS.md) |

Component scores (out of 100; weights 35/25/15/10/15):

| | Journeys | Product functionality | Reliability | Accessibility | Security & trust |
|---|---|---|---|---|---|
| CAIN Studio | 88.8 | 99.0 | 95.0 | 95.1 | 70 |
| MCPGate | 88.1 | 99.1 | 100.0 | 97.2 | 65 |
| ClawX | 88.3 | 95.2 | 100.0 | 90.2 | 75 |

**Why the sites stop at B+:** their weighted scores are 90.0-90.1 (A- territory), but the critical journey "verify
your email after signup" still fails (no SMTP), and the audit prompt does not allow an A while a critical journey
fails. Grade history today: B- at the first report (my own, stricter cap of 82; withdrawn as not in the prompt's
rules, still shown as `strict_cap_82` in grades_final.json), B+ under the prompt's rule. With SMTP configured the
sites project to A- (about 91-92); with the security items also closed, about A (94).
Reproduce: `python3 grade.py raw/desktop_final_136.jsonl`.

## 1. Overall verdict

The public sites work: 136 of 136 tested pages load, with no JavaScript errors and no failed requests or broken
images on any page, apart from my deliberate 404 probes and one archived evidence page (since fixed). Navigation,
pricing, the FAQ, the help assistant, the no-signup governance demo, SDK install and the 404 pages all do what
they say. Authorization held everywhere it was tested. What keeps the experience from A is outside the page code:
email is not delivered, signed-in journeys still need verification, two homepage claims are not backed by the
published evidence, and runtime dependencies carry published advisories.

## 2. Highest-risk customer-facing failures (open)

1. **No email delivery** (O-01, HIGH): verification and reset emails never arrive.
2. **Homepage claims not supported by evidence** (O-02, HIGH, trust): "72-Hour Soak PASSED" (no 72 h soak has
   passed; the linked evidence ends at about 11.7 h with 52 errors; the 2026-10-12 run stopped at 9.0 h) and
   "Appraised at $15.4M-$26.7M" (no appraisal exists) on the mcpgate and clawx homepages, plus a soak "PASSED"
   section on cainstudio. Left unchanged under the owner's no-downgrade directive.
3. **Advertised but unbuyable** (O-03, HIGH): the FAQ and help assistant sell $499 / $199 self-hosted licences;
   no live page has a buy button.
4. **Runtime dependency advisories** (O-04, HIGH): starlette, python-multipart, pyjwt, authlib, cryptography,
   urllib3, requests, idna, anyio on the production interpreter.

## 3. What passed (verified live)

Discovery and menus on 3 sites, cross-site links and click-through, branded 404s, pricing consistent with billing
($0 / $19.75 / $49.75), FAQ (158 links, all reach 200), help assistant (price, cancellation, recovery answers
correct), `/fabric/try` (20/20 scenarios match their stated outcome, never ALLOW without authority), SDK install
from the pip index (hashes match; guard fails closed), signup/login/reset fail closed without the human check,
401 on protected APIs, TLS and security headers on 5 hosts, mobile menu and layout at 390 px, 17 MCPGate product
subdomains (unknown MCP tools denied).

## 4. What failed or is not verified

FAIL: email verification (SMTP), licence purchase entry, homepage claims. PARTIAL: password recovery (email part),
subscribe (checkout itself not exercised), book-a-demo (valid submission not sent; it would message the owner).
Signed-in journeys now PASS with session -16's evidence (signup 5/5, console on 3 sites, isolation 19/19, governance 32/32 on CS and MP, recovery-code reset 5/5, key rotation and console defects fixed live).
UNVERIFIED: cancellation/refund in the dashboard.

## 5. Repairs implemented and verified

Dogfood round (using the products as a customer): frontier lab failed every second request with two instances (fixed, 10/10); the hallucination guard answered ALLOW at 'high' risk (fixed, DENY); the budget demo was exhausted for every visitor (fixed); 13 empty required demo fields (prefilled); cainstudio first screen buried the product (orientation line); /docs/start layout shift 0.159 -> 0. Session -16 fixed key rotation (trial lost, agent keys orphaned), the clawx console Products view, and a held action its creator could not resolve. Session -2c fixed 7 developer-API error/contract defects.


24 audit fixes plus 5 from session -16 (DEFECT_REGISTER.md, REMEDIATION_LOG.md), among them: about 50 dead FAQ
links; 4 main-menu items that showed raw JSON/text/Markdown; the phone menu that keyboards could not open (all
3 sites); the bare clawx 404; product pages that called working products "unreachable" (CSP); the launcher
covering footer links on 122 pages; 106 unnamed form controls; contrast failures (520 -> 84 failing elements
in the final pass, then more); keyboard traps in the ticker; missing `lang`; a page 2,742 px wide; the
forgot-password page now says up front that email is unavailable; account errors that echoed passwords (fixed
in code, needs a restart); `/fabric/try` silently ignoring malformed input.

## 6. Repairs not completed, and the exact blocker

| Item | Blocker |
|---|---|
| SMTP | owner credentials (`SMTP_HOST`, `SMTP_USERNAME`, `SMTP_PASSWORD`) |
| Homepage claims | owner decision (no-downgrade directive) |
| Licence buy button | owner commercial decision |
| Dependency upgrades | production host package upgrades + restarts (infra/owner); staging run first |
| Live: footer contrast, marketplace labels (fa30a205), clawx archive styling (17136c87), password-echo fix (c9762841) | gateway deploy, clawx-site restart, cainaccounts restart: the harness blocks this session from deploying |
| Stripe metadata scrub | owner (Stripe objects not editable by API) |

## 7. Customer impact

Before the fixes, a beginner who opened the FAQ hit dead links in about a third of its link targets; four menu items
showed machine output; phone keyboard users could not open the menu; product pages called live products down.
Those are fixed and verified live. A new customer today can sign up and use the product; they will not get a
verification or reset email, and they will read a soak/appraisal claim that the published evidence does not support.

## 8. Remaining security and reliability risks

SEC-01 dependency advisories (exploitability not assessed); SEC-02 trust claims; SEC-03 password echo until the
restart; SEC-04 plaintext keys in old Stripe sessions. Host memory is tight (swap full at the start); one host
serves all three sites.

## 9. Coverage and limitations

Tested: 136 pages (desktop) + 136 pages (390 px, peer), 7,500 crawled URLs, 20 journeys, 14 platform features.
Not tested: the ~9,000 generated library/explorer pages beyond the crawl's HTTP check; paid checkout (live Stripe key only); email; real screen readers; 200% zoom; real-user performance
(lab numbers from the host itself); customer satisfaction (no feedback data exists).

## 10. Next actions, ranked by customer impact

1. Configure SMTP (unblocks verification and reset; lifts the grade cap).
2. Decide the homepage soak/appraisal wording, and the licence buy button.
3. Deploy fa30a205 and restart clawx-site and cainaccounts.
4. Upgrade the runtime packages in staging, then production.
5. Finish signed-in journey evidence (session -16), then add privacy-respecting feedback and field Web Vitals.

Reports: DEFECT_REGISTER.md, CUSTOMER_JOURNEY_RESULTS.md, MASTER_FEATURE_INVENTORY.csv, ACCESSIBILITY_REPORT.md,
PERFORMANCE_REPORT.md, SECURITY_FINDINGS.md, REMEDIATION_LOG.md, REGRESSION_TEST_GUIDE.md, RELEASE_READINESS.md;
evidence in `raw/`, screenshots in `screenshots/`, drivers in `tools/`.
