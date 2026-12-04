"""Render CUSTOMER_JOURNEY_RESULTS.md from journeys.json (single source for the journey matrix and the grades)."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
d = json.load(open(os.path.join(HERE, "journeys.json")))
J = d["journeys"]
SITE = {"CS": "CAIN Studio", "MP": "MCPGate", "CX": "ClawX"}


def letter(s):
    if s is None:
        return "-"
    for cut, g in ((97, "A+"), (93, "A"), (90, "A-"), (87, "B+"), (83, "B"), (80, "B-"), (77, "C+"), (73, "C"),
                   (70, "C-"), (60, "D")):
        if s >= cut:
            return g
    return "F"


counts = {}
for j in J:
    counts[j["status"]] = counts.get(j["status"], 0) + 1
lines = ["# Customer journey results, 2026-10-13", "",
         "Generated from `journeys.json` by `render_journeys.py`; the grades in EXECUTIVE_REPORT.md use the same file.",
         "", d["_rubric"], "",
         "Summary: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) + f" (of {len(J)} journeys).", "",
         "| ID | Sites | Critical | Journey | Status | Score | Grade | Evidence |", "|---|---|---|---|---|---|---|---|"]
for j in J:
    lines.append("| {id} | {s} | {c} | {n} | **{st}** | {sc} | {g} | {e} |".format(
        id=j["id"], s=", ".join(SITE[x] for x in j["sites"]), c="yes" if j["critical"] else "no", n=j["name"],
        st=j["status"], sc=j["score"] if j["score"] is not None else "-", g=letter(j["score"]),
        e=j["evidence"].replace("|", "/")))
lines += ["", "## How to read this", "",
          "- PASS means the audit watched the outcome happen live, not just that a page loaded or a button responded.",
          "- BLOCKED means the audit could not complete the journey without breaking its own rules (solving a human "
          "check, paying, messaging the owner). It is not counted as a pass.",
          "- A FAIL on a critical journey caps every affected site's grade (see grade.py).",
          "- Signed-in journeys: session -16 was authorized by the owner to create test accounts and is testing them; "
          "its results land in `raw/signedin_*` and update this file when present."]
open(os.path.join(HERE, "CUSTOMER_JOURNEY_RESULTS.md"), "w").write("\n".join(lines) + "\n")
print("wrote", len(J), "journeys")
