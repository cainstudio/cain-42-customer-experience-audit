# Signed-in customer journeys: session -16, 2026-10-13

The owner authorized five test accounts ("make 5 test accounts and test everything"). They were created through the
real signup page, not an admin path: `cxaudit1013_1` … `cxaudit1013_5` (emails `cxaudit1013-N@cainstudio.online`).
Credentials are in a root-only file outside the repository and appear in no evidence file (scanned). All runs are
against live production. No payment was made, no email was sent, and no real agent action was executed (decisions
were requested, nothing was run).

| # | Journey | Sites | Result | Evidence |
|---|---------|-------|--------|----------|
| 1 | Sign up through the UI (form, tile puzzle, proof-of-work), receive API key + 10 recovery codes | CS x1, MP x2, CX x2 | **5/5 PASS**, 4.5–13.2 s each | driver `peer16_drivers/signup.js` (output not stored: it holds credentials) |
| 2 | Sign in through the UI → lands on /dashboard → all 16 console views render → sign out → dashboard asks to sign in again | CS desktop, MP desktop, MP 390px | **PASS**: 0 JS errors, 0 failed requests, 0 overflow | `signedin_console_cainstudio_desktop.json`, `signedin_console_mcpgate_desktop.json`, `signedin_console_mcpgate_mobile.json` |
| 3 | Same on clawx.click | CX desktop + 390px | **FAIL then FIXED**: Products and Moats views said "Could not load this view" (`/cain-products.json` 404, `/catalog` JSON redirected cross-origin). Fix e2f4bfa4, live: 0 errors, Products view 41,161 chars | `signedin_console_clawx_desktop_BEFORE_fix.json`, `…_after_fix.json`, `signedin_console_clawx_mobile_BEFORE_fix.json` |
| 4 | Account features and cross-account authorization: profile edit, works, comments, messages, follows; B cannot edit/delete A's work (403); a third account cannot read A↔B messages; missing or forged token 401 | CS | **19/19 PASS** | `signedin_account_features_isolation.json` |
| 5 | Password reset with a recovery code (the only reset path while email is not delivered): reset → new password signs in → old password refused → used code refused → wrong code refused | CX | **5/5 PASS** | `signedin_recovery_code_reset.json` |
| 6 | Governance loop as two tenants: no key or made-up key 401; agent key; first action HELD; another tenant cannot see, read or approve it (404); the agent cannot approve itself (403); owner approves → ALLOWED; approval is single-use; a changed payload is not covered; deny keeps it blocked; signed record + integrity; kill switch on (everything blocked), another tenant unaffected, off; revoked agent key refused | CS and MP | **32/32 PASS on each** (the one "non-PASS" row in each file is a script artifact: the integrity check's own `result` field overwrote the PASS marker; its data shows `intact: true, digest_matches: true`) | `signedin_governance_cainstudio.json`, `signedin_governance_mcpgate.json` |
| 7 | Rotate the API key | MP then CS | **FAIL then FIXED**: rotation dropped the 7-day trial (5,000,000 → 10,000 decisions, 500 → 3 agents), orphaned agent keys, and the old key was told 402 "no active subscription". Fix e8afc421, live: trial and limits kept, agent key still listed and working, old key 401 "This key was replaced by a newer one". 0 real customers were affected (read-only count) | `signedin_key_rotation_BEFORE_fix.json`, `signedin_key_rotation_after_fix.json` |
| 8 | Click the console's controls: playground run + code snippets, key reveal/copy, register/revoke agent, kill switch on/off, tool-rule tests, certificate verify, Q&A search, webhook form | CS | **PASS with 2 defects FIXED** (ec9c3173): (a) a held action the owner created from the Playground could be neither approved nor denied (403 on both; a dead end); the requester can now withdraw it, self-approval is still refused, and the console explains it; (b) validation errors showed "Request failed (422)". Webhook to 127.0.0.1 correctly refused | `signedin_console_clickthrough_cainstudio.json` (pre-fix run; the "tour step 2-6" and "Approve one" timeouts in it are script selector errors, not site failures) |

## Not verified

- **Checkout / upgrade / billing portal / cancellation**: not yet exercised. Only a live Stripe key is configured;
  reaching the Stripe page is safe, completing a payment is not authorized.
- **Email verification and email password reset**: cannot complete, because no SMTP is configured (`/accounts/email-status`
  says so: `can_deliver: false`). This is an owner action.
- **Guided first run (console `#/tour`)**: step 1 ran in the click-through (agent key created); steps 2–6 were not
  driven correctly by the script and need a re-run. The equivalent API loop is journey 6.
- Team/member tokens, the Policy lab, Destinations (egress) and Settings views were loaded (journey 2) but their controls
  were not clicked.

## Advisory (not a defect)

- A held action returns `verdict: REQUIRE_APPROVAL`, `outcome: pending`, **`blocked: false`** (by design: pending is not
  failed). The SDK's `.allowed` and the docs gate on the verdict. A raw-HTTP integrator who checks only `blocked` would
  proceed. Consider adding `"allowed": false` to the response.
- Test data left in place: the five accounts, their decisions and approvals (tenant-scoped), two revoked agent keys, and
  one withdrawn/denied approval set. Account 3's trial was lost by the pre-fix rotation (test account only).

## Addendum, 13:15Z (after session a9's reports were committed in 2138b18a)

| # | Journey | Result | Evidence |
|---|---------|--------|----------|
| 8b | Approvals self-request fix (ec9c3173), re-run live on both instances | **6/6 PASS**: the Playground says the hold is your own request; Approvals shows Withdraw (not Approve) and explains the two-person rule; Withdraw succeeds; the webhook form names the problem | `signedin_approvals_withdraw_after_fix.json` |
| 9 | Checkout entry: signed in → Plan & billing → Upgrade | **PASS**: lands on the live Stripe Checkout page "Subscribe to CAIN-42 Professional $19.75 per month" with the account email prefilled; 0 HTTP errors; no card entered, nothing charged | `signedin_checkout_entry.json` (no session id stored) |
| 9b | Plan names at the moment of payment | **FAIL then FIXED** (fcd56c76, live): the console said "Upgrade to Starter" / "You are on full" while pricing, billing and Stripe say Professional / Enterprise | verified live: "You are on Enterprise", "Upgrade to Professional" |

Still UNVERIFIED: completing a payment, the billing portal and cancellation (live Stripe key only; paying is not
authorized), and email verification/reset by email (no SMTP; owner).

Session -16 defect total for 2026-10-13: **9 found, 9 fixed and live** (D-16-01..05, e2f4bfa4, e8afc421, ec9c3173,
fcd56c76). Final deploy: `deploy/20261013T130937Z`, both instances on 2138b18a with no uncommitted code.
