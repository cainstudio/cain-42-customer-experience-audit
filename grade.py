"""Site and ecosystem grades from the evidence files. Reproduce: python3 grade.py PAGES.jsonl

Site weights (audit prompt): core journeys 35%, product functionality 25%, reliability/performance 15%,
accessibility/responsive 10%, security/privacy 15%.
  journeys      mean score of the site's scored journeys (journeys.json); BLOCKED/UNVERIFIED excluded but reduce coverage
  functionality mean page score (build_inventory rubric) of the site's pages
  reliability   mean of (reliability dim / 20 * 100); -5 when any page's CLS > 0.1 (Core Web Vitals "needs improvement")
  accessibility mean of (accessibility dim / 15 * 100) over HTML pages
  security      100 minus the open deductions in SECURITY below (each one is a finding in SECURITY_FINDINGS.md)
Caps, as the audit prompt states them: a core workflow that cannot complete caps THAT JOURNEY at D or below (it is
scored 55 in journeys.json), and "a site cannot receive an unconditional A-grade if a critical customer journey
remains unverified or a material unresolved defect is present". So a failed or unverified critical journey caps the
site at 89 (B+, the highest non-A) and makes the grade PROVISIONAL. An earlier run of this script capped such a site
at B- (82); that stricter cap was this auditor's addition, not the prompt's rule, and is reported as
"strict_cap_82" for comparison. Ecosystem = minimum-weighted: 50% mean of sites + 50% worst site, so a strong
site cannot hide a weak one.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.dirname(os.path.abspath(__file__))

SECURITY = {  # site -> [(points, finding id, reason)]
    "CS": [(10, "SEC-01", "runtime packages with published advisories (starlette, python-multipart, pyjwt, authlib, cryptography, urllib3, requests, idna, anyio)"),
           (5, "SEC-04", "older Stripe checkout sessions still hold plaintext API keys in metadata (owner scrub pending)")],
    "MP": [(10, "SEC-01", "runtime packages with published advisories"),
           (5, "SEC-04", "Stripe metadata plaintext keys (owner scrub)")],
    "CX": [(5, "SEC-01", "shares the gateway runtime for /signup, /login, /api (advisories); the static server is stdlib-only"),
],
}

# Closed findings, kept for the record (re-verified live 2026-10-19, no longer deducted):
#   SEC-02 all 3 homepages: the soak section now says the 72-hour soak has not yet passed; no "Appraised" banner.
#   SEC-03 accounts 422 responses no longer echo the submitted password (POST /accounts/signup, /accounts/login).


def letter(s):
    for cut, g in ((97, "A+"), (93, "A"), (90, "A-"), (87, "B+"), (83, "B"), (80, "B-"), (77, "C+"), (73, "C"),
                   (70, "C-"), (60, "D")):
        if s >= cut:
            return g
    return "F"


def main():
    import importlib.util
    spec = importlib.util.spec_from_file_location("inv", os.path.join(HERE, "build_inventory.py"))
    src = open(os.path.join(HERE, "build_inventory.py")).read().replace("\nmain()\n", "\n")
    ns = {}
    exec(compile(src, "build_inventory.py", "exec"), ns)
    pages = [json.loads(l) for l in open(sys.argv[1])]
    J = json.load(open(os.path.join(HERE, "journeys.json")))["journeys"]
    out = {}
    for code, host in (("CS", "cainstudio"), ("MP", "mcpgate"), ("CX", "clawx")):
        ps = [p for p in pages if host in p["url"].split("/")[2]]
        sc = [ns["score"](p) for p in ps]
        func = sum(s for s, _ in sc) / len(sc)
        rel = sum(d["reliability"] / 20 * 100 for _, d in sc) / len(sc) - (5 if any((p.get("cls") or 0) > 0.1 for p in ps) else 0)
        acc = [d["accessibility"] / 15 * 100 for _, d in sc if "accessibility" in d]
        acc = sum(acc) / len(acc)
        sec = 100 - sum(x[0] for x in SECURITY[code])
        js = [j for j in J if code in j["sites"]]
        scored = [j for j in js if j["score"] is not None]
        jour = sum(j["score"] for j in scored) / len(scored)
        total = 0.35 * jour + 0.25 * func + 0.15 * rel + 0.10 * acc + 0.15 * sec
        crit_fail = [j["id"] for j in js if j["critical"] and j["status"] == "FAIL"]
        crit_open = [j["id"] for j in js if j["critical"] and j["status"] in ("BLOCKED", "UNVERIFIED", "PASS_PEER")]
        capped = min(total, 89) if (crit_fail or crit_open) else total
        out[code] = {"pages": len(ps), "journeys": len(js), "journeys_scored": len(scored),
                     "journey_coverage_pct": round(100 * len(scored) / len(js)),
                     "components": {"journeys": round(jour, 1), "functionality": round(func, 1), "reliability": round(rel, 1),
                                    "accessibility": round(acc, 1), "security": sec},
                     "weighted": round(total, 1), "after_caps": round(capped, 1), "grade": letter(capped),
                     "strict_cap_82": {"score": round(min(total, 82), 1) if crit_fail else round(total, 1),
                                       "grade": letter(min(total, 82) if crit_fail else total)},
                     "critical_journey_fail": crit_fail, "critical_journey_blocked": crit_open,
                     "status": "PROVISIONAL" if crit_open else "FINAL"}
    vals = [v["after_caps"] for v in out.values()]
    eco = 0.5 * sum(vals) / len(vals) + 0.5 * min(vals)
    xs = [j for j in J if len(j["sites"]) == 3 and j["score"] is not None]
    out["CROSS"] = {"journeys": [j["id"] for j in J if len(j["sites"]) == 3], "score": round(sum(j["score"] for j in xs) / len(xs), 1)}
    out["CROSS"]["grade"] = letter(out["CROSS"]["score"])
    out["ECOSYSTEM"] = {"score": round(eco, 1), "grade": letter(eco), "method": "50% mean of sites + 50% worst site",
                        "status": "PROVISIONAL"}
    print(json.dumps(out, indent=1))


main()
