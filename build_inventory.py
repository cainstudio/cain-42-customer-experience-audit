"""Build MASTER_FEATURE_INVENTORY.csv from the raw browser evidence (no hand-assigned page scores).

Page score (prompt rubric, 100 points):
  Functional correctness 40: main document 200 (or the deliberate 404 for a missing-page probe) = 40; -10 per JS
      exception/console error (max -30); -10 if any sub-request answered >= 400; -10 if any broken image.
  Reliability 20: load event fired = 10; LCP <= 2500 ms = 10 (<= 4000 ms = 5).
  Usability 15: visible h1 = 5; <title> = 5; no dead (#/javascript:) links and no inert controls = 5.
  Accessibility 15: 15 minus 4 per critical axe rule, 3 per serious, 1 per moderate/minor (min 0); -3 if no lang.
  Security/trust 10: 10 minus 5 per page with CSP violations (the shared security headers were verified separately).
Non-HTML endpoints (llms.txt, security.txt) are excluded from usability/a11y and normalised over the rest.
Letter grades follow the audit prompt's A+..F scale.

usage: python3 build_inventory.py BEFORE.jsonl AFTER.jsonl OUT.csv
"""
import csv
import json
import sys


def letter(s):
    for cut, g in ((97, "A+"), (93, "A"), (90, "A-"), (87, "B+"), (83, "B"), (80, "B-"), (77, "C+"), (73, "C"),
                   (70, "C-"), (60, "D")):
        if s >= cut:
            return g
    return "F"


def score(r):
    url = r["url"]
    plain = url.endswith(".txt")
    probe404 = "does-not-exist" in url
    st = r.get("main_status")
    f = 40 if (st == 200 or (probe404 and st == 404)) else 0
    errs = [e for e in r.get("console_errors", []) if not (probe404 and "status of 404" in e)]
    f -= min(30, 10 * len(errs))
    bad = [x for x in r.get("failed_responses", []) if not (probe404 and x["url"].rstrip("/") == url.rstrip("/"))]
    if bad:
        f -= 10
    if r.get("broken_images"):
        f -= 10
    f = max(f, 0)
    rel = (10 if r.get("load_event") else 0) + (10 if (r.get("lcp_ms") or 99999) <= 2500 else 5 if (r.get("lcp_ms") or 99999) <= 4000 else 0)
    sec = max(0, 10 - (5 if r.get("csp_violations") else 0))
    if plain:
        return round((f + rel + sec) * 100 / 70), {"functional": f, "reliability": rel, "security": sec, "note": "plain-text endpoint: usability/a11y not applicable, normalised"}
    use = (5 if r.get("h1") else 0) + (5 if r.get("title") else 0) + (5 if not r.get("hash_links") and not r.get("inert_candidates") else 0)
    pen = {"critical": 4, "serious": 3}
    a = 15 - sum(pen.get(v.get("impact"), 1) for v in (r.get("axe") or []))
    if not r.get("lang"):
        a -= 3
    a = max(a, 0)
    return f + rel + use + a + sec, {"functional": f, "reliability": rel, "usability": use, "accessibility": a, "security": sec}


def site_code(url):
    h = url.split("/")[2]
    return "CS" if h.startswith("cainstudio") else "CX" if h.startswith("clawx") else "MP"


def main():
    before = {json.loads(l)["url"]: json.loads(l) for l in open(sys.argv[1])}
    after = {json.loads(l)["url"]: json.loads(l) for l in open(sys.argv[2])}
    rows, n = [], {}
    for url, b in before.items():
        a = after.get(url)
        code = site_code(url)
        n[code] = n.get(code, 0) + 1
        sb, _ = score(b)
        sa, dims = score(a) if a else (None, {})
        axe_b = ";".join(f"{v['id']}({v['nodes']})" for v in b.get("axe") or [])
        axe_a = ";".join(f"{v['id']}({v['nodes']})" for v in (a or {}).get("axe") or []) if a else "NOT RE-MEASURED"
        rows.append({
            "ID": f"{code}-PAGE-{n[code]:03d}", "Site": url.split("/")[2], "Route": "/" + url.split("/", 3)[3] if url.count("/") > 2 else "/",
            "Feature": (b.get("title") or "")[:70], "Expected Behavior": "page loads, no JS errors or failed requests, accessible, navigable",
            "Test Method": "headless Chrome 153 over CDP, 1366x900, cache disabled; axe-core 4.10.2 wcag2a/aa+21a/aa",
            "Actual Result": f"status {b.get('main_status')}->{(a or {}).get('main_status')}; console errors {b.get('n_console_errors')}->{(a or {}).get('n_console_errors')}; "
                             f"axe before [{axe_b or 'none'}] after [{axe_a or 'none'}]; LCP {b.get('lcp_ms')}ms",
            "Evidence": "raw/desktop_baseline_136.jsonl; raw/desktop_final_136.jsonl",
            "Severity": "none" if (sa or 0) >= 90 else "low" if (sa or 0) >= 80 else "medium",
            "Score Before": sb, "Grade Before": letter(sb),
            "Score After": sa if sa is not None else "UNVERIFIED", "Grade After": letter(sa) if sa is not None else "UNVERIFIED",
            "Dimensions After": json.dumps(dims), "Status": "VERIFIED-LIVE" if a else "UNVERIFIED",
        })
    with open(sys.argv[3], "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    for code in ("CS", "MP", "CX"):
        sel = [r for r in rows if r["ID"].startswith(code) and isinstance(r["Score After"], int)]
        selb = [r for r in rows if r["ID"].startswith(code)]
        print(code, "pages", len(selb), "mean before", round(sum(r["Score Before"] for r in selb) / len(selb), 1),
              "mean after", round(sum(r["Score After"] for r in sel) / max(1, len(sel)), 1),
              "min after", min((r["Score After"] for r in sel), default=None))


main()
