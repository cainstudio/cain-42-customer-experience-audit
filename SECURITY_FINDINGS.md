# Security and customer-trust findings (non-destructive), 2026-10-13

Scope: the customer-facing surface of cainstudio.online, mcpgate.online (+ subdomains) and clawx.click. Only GET
requests, harmless invalid inputs and unauthenticated probes were used; no exploit was attempted, no customer data
was accessed, no account was created by this session. This file is internal; it contains no exploit details.

## Verified controls (held)

| Check | Result | Evidence |
|---|---|---|
| TLS | Let's Encrypt certificates valid to 2026-12-19 / 2026-12-27 on cainstudio, www, mcpgate, verifygate, clawx; HTTP answers 301 to HTTPS | `openssl s_client`, curl |
| Security headers | CSP with a per-request nonce (gateway) or hash allow-list (clawx), `frame-ancestors 'none'`, HSTS 1 y, nosniff, X-Frame-Options DENY, Referrer-Policy, Permissions-Policy, COOP | `curl -I` on 5 hosts |
| Authentication boundary | protected APIs answer 401 with no key and with an invalid key (`/fabric/decisions`, `/accounts/me`); messages do not leak internals | raw probes |
| Bot defence fails closed | signup, login and forgot-password refuse without a solved proof-of-work + puzzle (400) | raw probes |
| SDK fail-closed | `@cainstudio.guard` with no key raises ConfigurationError, with an invalid key AuthenticationError; the guarded function never ran | isolated venv run |
| Governance demo | 20/20 `/fabric/try` scenarios matched their stated expectation; deny scenarios blocked by the named stage; unknown trust held at REQUIRE_APPROVAL, never ALLOW; with the risk services unreachable (test env) the injection scenario is held (REQUIRE_APPROVAL), not allowed | `raw/fabric_try_scenarios.txt`, `test_browser_views.py` |
| MCP enforcement | unauthenticated `tools/call` of an unknown tool on 17/17 MCPGate product subdomains denied (-32042, UNPROFILED_TOOL) | `raw/mcpgate_sub_functional.txt` (peer -16) |
| Exposure probes | `/.env`, `/.git/config`, `/.git/HEAD`, `/server.py`, `/main.py`, `/docker-compose.yml`, `/backup.sql`, `/config.json`, traversal: none answered 200 on any site | curl loop |
| Downloads | SDK wheels 0.6.0 / 0.6.1: sha256 equals the published `.sha256` and the pip index; archives intact | `dl/` checks |
| External links | 0 `target=_blank` links without `rel=noopener` on 136 pages | `raw/desktop_baseline_136.jsonl` |

## Findings

| ID | Severity | Finding | Status |
|---|---|---|---|
| SEC-01 | HIGH | Runtime packages with published advisories (list and fixed versions in DEFECT_REGISTER O-04; `raw/pip_audit_host.json`). The services run on the host interpreter, not the versions in `requirements.txt`. Exploitability not assessed. | OPEN (owner/infra) |
| SEC-02 | HIGH (trust) | Homepage claims not supported by evidence (72-hour soak "PASSED", "Appraised at $15.4M-$26.7M"). A customer relying on them would be misled. | OPEN (owner decision; agents may not downgrade statuses) |
| SEC-03 | MEDIUM (privacy) | Account API 422 errors echoed submitted values, including passwords. | FIXED in code (c9762841, test added); **not live** until cainaccounts restarts |
| SEC-04 | MEDIUM | Older Stripe checkout sessions hold plaintext API keys in metadata (new sessions store a hash since 005ab06d). | OPEN (owner scrub) |
| SEC-05 | LOW | `/fabric/try` accepted a non-JSON body and ran a different scenario than intended (no permission impact). | FIXED, live |
| SEC-06 | INFO | Product "Live now" panels reported working products as unreachable because the CSP blocked the probe (D-16-01). Integrity of the claim, not a vulnerability. | FIXED, live |

Not tested here (needs an account or authorization): cross-tenant isolation with two real accounts, session fixation and
logout invalidation, rate-limit behaviour under load, stored XSS through profile fields. Session -16 is testing signed-in
journeys with owner-authorized test accounts (results in `raw/signedin_*`).
