# Remediation log, 2026-10-13

Baseline: HEAD `9271cdb8`, live build `1074b653` (deploy/20261013T031518Z), recorded 10:22:59Z.
All changes are the smallest fix in the existing code; no redesign, no new dependencies, no security control weakened.

| Time (UTC) | Commit | Author session | What | Defects |
|---|---|---|---|---|
| 10:44 | b3937835 | a9 | FAQ linkify, FAQ /downloads text, browser views for /catalog /services /metrics /what-cain-does-not-do, clawx branded 404, mobile menu keyboard access (homepages + inner menu), beta-banner CSP, console input labels, cain42.css ?v= | D-01..D-07, D-19 |
| 10:44 | (inside b3937835) | -16 | CSP connect-src `*.mcpgate.online` (picked up by a9's path commit; see Incidents) | D-16-01 |
| 10:5x | c703bdb5 | -16 | test for D-16-01 | |
| 10:5x | 03e63401 | a9 | cain42.css token in index.html (private-index commit; other uncommitted lines in that file left alone) | D-07 |
| 11:02 | f71cfb83 | -16 | launcher no longer covers footer links at 390 px; 24 px login targets | D-16-02, D-16-03 |
| 11:02 | c9762841 | a9 | contrast tokens, underlined in-text links, ticker tab order, lang, demo labels, pre overflow, FAQ/footer targets, forgot-password notice, accounts 422 no-echo, /fabric/try 400 | D-08..D-18 |
| 11:03 | 5af64038 | a9 | the same fixes in the cainstudio homepage (private-index commit) | D-08, D-10, D-12 |
| 11:03 | 884b45ef | -16 | soak evidence button contrast | D-16-04 |
| 11:0x | d88b5909 | -16 | analytics.mcpgate.online HTML view | D-16-05 |
| 11:0x | 9229cfb4 | unknown, committed with owner approval in -16 | proof API: 5 dead links | (not in this audit's register) |
| 11:10 | 50653fc2 | a9 | footer link colour independent of host page | D-08 |
| 11:12 | deploy/20261013T111225Z | owner via -16 | rolling deploy at 50653fc2 (green 43.2 s, blue 42.7 s) + clawx-site restart | all Python fixes above |
| 11:2x | 94d21708, 5f16d8b4 | a9 | 106 unnamed form controls named, scroll boxes focusable, remaining contrast rules | D-08, D-12, D-13 |

## Before / after

| Defect | Before | After |
|---|---|---|
| D-01 FAQ links | 25 hrefs ending in "." in the rendered page; ~50 FAQ links answered 404/401/405 in the crawl | 158 links probed live on both hosts, all reach 200 (`raw/faq_live_postdeploy.txt`) |
| D-02 menu pages | `/catalog` in a browser: `{"services":[...` | HTML page with title, lang, h1, table of 105 services + status; `curl /catalog` still JSON (both instances) |
| D-04 mobile menu | Tab never reached the toggle (0 of 12 stops) on 3 sites | toggle reached (7th stop; 18th on the cainstudio homepage), focus ring shown, Space opens 7/7/8 items |
| D-05 clawx 404 | title "Error response", 0 links | "Page not found / CLAWX", header/footer, links home, status 404 |
| D-06 clawx banner | 2 CSP console errors on every inner page | 0 (local server and live after restart) |
| D-08 contrast | e.g. /pricing 3 failures, mcpgate homepage 6, clawx homepage 5, /docs/start 1 | 0 / 1 / 0 / 0 (`raw/contrast_postfix.jsonl`) |
| D-10 ticker | axe aria-hidden-focus on 9 pages | 0 |
| D-12 names | 99 unnamed controls in static pages (+7 homepage demos) | 0 (`tests/test_static_a11y.py`, 164 checks) |
| D-14 overflow | /proof/byzantine-cluster scrollWidth 2,742 px at 1,366 px | 0 overflow at 1,366 and 390 px |
| D-17 /fabric/try | malformed body -> 200 safe-read | 400 "request body is not valid JSON" |
| Axe, 23 re-tested pages | 170 failing elements | 114 (then the contrast batch; final numbers in ACCESSIBILITY_REPORT.md) |

## Incidents during remediation (disclosed)

1. **Static files went live on save.** The gateway and the clawx server serve HTML/CSS/JS from the working tree,
   so every static edit was live the moment it was written, before its browser verification. Each was verified
   immediately after (see the evidence column of DEFECT_REGISTER). No static change caused an error in any re-run.
2. **A peer's hunk swept into b3937835.** Session -16 edited `main.py` (CSP connect-src) between a9's diff check and
   its `git commit -- main.py`. -16 confirmed the change was intended; its test followed in c703bdb5.
3. **Stale entries in the shared git index** for `index.html` and `mcpgate_home.html` would have reverted homepage
   fixes on a plain `git commit`; both entries were reset to HEAD (no working-tree change).
4. **Deploy blocked for this session.** a9's `rolling_deploy.py` run was refused by the harness (production deploy);
   a9 did not route around it. The owner later ran the deploy through session -16.
5. A `pkill -f` pattern matched a9's own shell and ended that command; only a finished audit process was affected.

## Not remediated (see DEFECT_REGISTER "Open")

O-01 SMTP, O-02 homepage claims, O-03 licence purchase entry, O-04 dependency upgrades, O-05 Stripe metadata scrub,
O-06 CLS on /docs/start, O-07 stale accounts tests, O-08 scenario labels; and D-18 (fixed in code) is not live until
cainaccounts restarts.
