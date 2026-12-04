# Accessibility report, 2026-10-13

**Target: WCAG 2.2 AA. This report does not claim conformance.** An automated scan finds roughly a third of WCAG
issues; the manual checks below cover keyboard, focus, menus and target size on the main pages only. Screen-reader
testing with a real screen reader (NVDA, JAWS, VoiceOver) was not done.

## Method

- axe-core 4.10.2, rule tags wcag2a, wcag2aa, wcag21a, wcag21aa, run in headless Chrome 153 on the 136 pages linked
  from the three sites' headers, menus and footers plus the journey pages (`raw/desktop_pages_136.txt`).
  Baseline `raw/desktop_baseline_136.jsonl` (10:25Z); final `raw/desktop_final_136.jsonl` (after deploy
  20261013T111225Z and the clawx restart); later fixes re-checked in `raw/pass3_postfix_recheck.jsonl`.
- Peer session -16 ran axe with wcag22aa, target-size (2.5.8) and overlay/occlusion checks at 390x844 and 1366x900
  (`raw/mobile_390_*`, `raw/peer16_SUMMARY.md`).
- Manual: keyboard Tab order and skip link (3 homepages), focus visibility, phone menu open/close with keyboard,
  FAQ search, 404 recovery, help assistant, form validation messages.
- Static: `tests/test_static_a11y.py` checks every static page of both sites for unnamed form controls, `<html lang>`,
  the hidden ticker copy and focusable scroll boxes (164 checks, pass).

## Results: axe, 136 pages

| Rule | Impact | Baseline pages / elements | Final pages / elements |
|---|---|---|---|
| color-contrast | serious | 47 / 411 | 21 / 63, then 0 on 13 re-checked pages (see below) |
| label | critical | 13 / 23 | 1 / 1 (published evidence page, served byte-exact) |
| link-in-text-block | serious | 19 / 23 | 6 / 7 (app-shell footers; fixed in code, needs deploy) |
| select-name | critical | 11 / 21 | 2 / 4 (marketplace filters; fixed in code, needs deploy) |
| html-has-lang | serious | 13 / 13 | 3 / 3 (`llms.txt`, `security.txt`: plain text, not HTML) |
| document-title | serious | 7 / 7 | 3 / 3 (same plain-text files) |
| scrollable-region-focusable | serious | 9 / 13 | 2 / 3 (fixed after the final pass; archived evidence page left byte-exact) |
| aria-hidden-focus | serious | 9 / 9 | 0 / 0 |
| **Pages with any violation** | | **77 of 136** | **28 of 136**, and fewer after pass 3 |
| **Failing elements** | | **520** | **84**, and fewer after pass 3 |

After the final pass, pass 3 (fa30a205, 77eec3f7, daa0405a) made these axe-clean when re-checked live: cainstudio
homepage, /drift, /proof, /security, /memory, /sentinel, /resilience, /book-demo, /governance, /faq, /pricing,
/budget, /proof/byzantine-cluster, /docs/start, clawx /lab.

**Still failing:**
- `/now.html` (all 3 sites): the soak clock (`#c42-soak-clock`, 3.99:1). It sits in the soak section that is an
  owner decision (DEFECT O-02), so it was left alone.
- `/console`, `/dashboard`, `/observability`: footer text 3.02:1. Fixed in `company.py` (fa30a205); needs a gateway
  deploy.
- `/tools`, `/marketplace`: filter selects without names. Fixed in `company.py`; needs a deploy.
- clawx `/evidence/claims/index.html`: 1 unnamed control. Published evidence, served byte-exact, so not edited.
- Plain-text endpoints: not applicable.

## Manual checks

| Check | Result |
|---|---|
| Skip link is the first Tab stop, visible on focus | PASS on all 3 homepages (8/8 Tab stops had a visible focus style) |
| Phone menu operable by keyboard (2.1.1) | FAIL at baseline (toggle unreachable) -> PASS after fix: Tab reaches it, focus ring, Space opens it; homepages and inner pages |
| Phone menu: Escape closes / aria-expanded | NOT MET: CSS-only toggle has no aria-expanded and Escape does not close it. The checkbox state is announced as "Menu, checkbox, checked/unchecked". Recommend a small script for aria-expanded + Escape. |
| Target size 2.5.8 (AA) | FAIL on login links, FAQ permalinks and footer links -> PASS after D-15/D-16-03 (peer measurement) |
| Content not covered at 390 px | FAIL at baseline (launcher over the last footer link, 122/136 pages) -> PASS 0/136 (D-16-02) |
| Reflow: no horizontal scroll at 390 px | PASS 136/136 (peer); /proof/byzantine-cluster desktop overflow fixed (D-14) |
| Form errors identified in text | PASS: signup shows "Username must be 3-24 characters..." on empty submit; login "Solve the human check to continue."; book-demo uses native required-field messages |
| Reduced motion | Partially checked: the site CSS includes `prefers-reduced-motion` rules (caret, ticker). Not verified with the OS setting. |
| Zoom / text scaling to 200% | NOT TESTED |
| Accessible authentication (3.3.8) | CONCERN: signup, login and password reset require a human-check puzzle (plus proof-of-work). 3.3.8 needs an alternative that is not a cognitive test. Whether the puzzle qualifies (object recognition is allowed at AA) was not assessed. Recommend an audio/alternative path or support-assisted signup. |
| Screen reader | NOT TESTED with a real screen reader |

## Recommendations (ranked)

1. Deploy fa30a205 (footer contrast, marketplace names) so the app shells pass.
2. Assess the signup/login human check against WCAG 2.2 SC 3.3.8 and offer an accessible alternative.
3. aria-expanded + Escape for the phone menu.
4. A screen-reader pass (NVDA + VoiceOver) of signup, pricing, the dashboard and docs/start.
5. Run `tests/test_static_a11y.py` in CI; add axe to the release smoke test (`tools/cdp_audit.py`).
