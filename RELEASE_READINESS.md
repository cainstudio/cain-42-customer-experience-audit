# Release readiness: CAIN-42 three-site customer experience, 2026-10-13

## Decision: **BLOCKED**

Rationale (the audit prompt's definitions): no critical functional, security or authorization failure was
demonstrated, so not FAIL. But a required workflow and two material items are unresolved or unverified, so not
PASS_WITH_LIMITATIONS:

1. **Email verification after signup cannot complete** (critical journey JRN-ACT-04): no SMTP is configured, so
   verification and password-reset mail is never delivered. Customers can still sign up (verification is not
   required to log in), and a recovery-code reset exists, but a customer who loses their codes has no self-service
   recovery. Owner action, no code change.
2. **Checkout, upgrade, billing portal and cancellation are unverified** (only a live Stripe key exists; no payment
   was authorized). All other signed-in journeys passed with session -16's evidence in `raw/signedin_*`.
3. **Public homepage claims are contradicted by the repository's own evidence** ("72-Hour Soak PASSED",
   "Appraised at $15.4M-$26.7M"). Owner decision (agents may not downgrade claims).

This is a customer-experience release gate, separate from the CAIN-42 runtime release gates published on the sites.

## Gate status

| Gate (A+++ brief) | Status | Evidence / blocker |
|---|---|---|
| A Inventory | PASS within the declared scope | 136 linked pages + 20 journeys + 14 platform features have a verification state (`MASTER_FEATURE_INVENTORY.csv`); 7,500 URLs crawled. Not every one of the ~9,000 library/explorer pages was browser-tested |
| B Critical journeys | **BLOCKED** | JRN-ACT-04 FAIL (SMTP); signup, console, governance PASS (session -16 evidence); checkout UNVERIFIED |
| C Interaction correctness | PASS within scope | 0 inert controls (listener check on every visible button/role=button/href=# on 136 pages); forms validate; repeated submission and loading states checked only on signup/login |
| D Accessibility | PASS with limitations | 520 -> 84 failing axe elements, then more fixed; no critical barrier left on main pages after the deploy of fa30a205; screen-reader and 200% zoom not tested; human-check puzzle vs WCAG 3.3.8 not assessed |
| E Security and privacy | PASS with open HIGH items | no authorization bypass; SEC-01 dependency advisories and SEC-03 (fix not live) open |
| F Reliability | PASS | 136/136 pages load, LCP p95 <= 420 ms (lab, from the host), both gateway instances verified after the deploy |
| G Recovery | PARTIAL | 404s recover on 3 sites; forgot-password states the email limitation up front; email recovery itself unavailable |
| H Customer evidence | **NOT MET** | no customer feedback, survey or field telemetry exists; grades rest on tests, not on customers |
| I Regression | PASS | every fix has a passing test; 477 targeted tests pass; full-directory comparison shows identical results to the pre-audit baseline (10 pre-existing failures, none new) |
| J Release readiness | this file | |

## Tests executed (final)

| Suite | Result |
|---|---|
| platform-gateway: test_faq_links, test_browser_views, test_csp, test_mobile_cx | 242 passed, 5 skipped |
| tests/test_static_a11y.py + tests/test_clawx_site.py | 204 passed (164 + 40) |
| cainaccounts/tests/test_validation_no_echo.py | 2 passed |
| tests/test_site_profiles.py, tests/test_unified_trio.py, test_html_rewrite_cache | 30 passed |
| Regression comparison vs baseline 9271cdb8, 11 files that failed in a single-process full run | identical pass/fail counts now and at baseline (10 pre-existing failures: adversarial-engine handlers 7, test_fabric 1, test_gateway 2) |
| Pre-existing, not caused by this audit | cainaccounts/tests/test_accounts_phase1.py 6 failed on HEAD and on the original code (stale vs the puzzle flow) |

## Owner actions that change the result

| Action | Effect (projected with grade.py, other evidence unchanged) |
|---|---|
| Configure SMTP for cainaccounts | JRN-ACT-04 and JRN-REC-01 can pass: sites B+ -> A- (about 91-92) |
| Deploy fa30a205/77eec3f7 (gateway), restart clawx-site (17136c87) and cainaccounts (c9762841) | closes D-18 and the last app-shell contrast/name findings |
| Upgrade the runtime packages in O-04 (staging first) and decide O-02 | security component 65-75 -> 90+: sites about A (94) |
| Decide O-03 (sell licences or stop advertising them) | removes a FAIL journey |
| Add privacy-respecting feedback + field Web Vitals | needed before any customer-satisfaction claim (Gate H) |
