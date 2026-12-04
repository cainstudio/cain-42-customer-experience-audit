#!/usr/bin/env python3
"""Signed-in governance journeys as two tenants (owner-authorized test accounts). The only 'action' proposed is a send_email
DECISION request; nothing is executed by this script and no email is sent. Keys are never printed."""
import json, sys, time, urllib.request, urllib.error

ACCTS = {a["username"]: a for a in json.load(open("/root/cain-cx-test-accounts/accounts.json"))}
SITE = sys.argv[1] if len(sys.argv) > 1 else "https://cainstudio.online"
K2, K3 = ACCTS["cxaudit1013_2"]["api_key"], ACCTS["cxaudit1013_3"]["api_key"]
R = []


def call(method, path, key=None, body=None, timeout=90):
    h = {"Content-Type": "application/json", "User-Agent": "CAIN-CX-Audit/1.0"}
    if key: h["X-API-Key"] = key
    req = urllib.request.Request(SITE + path, method=method, headers=h, data=json.dumps(body).encode() if body is not None else None)
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: s, raw = r.status, r.read()
    except urllib.error.HTTPError as e: s, raw = e.code, e.read()
    except Exception as e: return 0, {"error": type(e).__name__}, time.time() - t0
    try: j = json.loads(raw)
    except Exception: j = {"raw": raw[:200].decode("utf-8", "replace")}
    return s, j, time.time() - t0


def t(name, ok, **d):
    R.append({"name": name, "result": "PASS" if ok else "FAIL", **d}); print(("PASS " if ok else "FAIL ") + name, json.dumps(d)[:230], flush=True)


def approval_of(j):
    for st in (j.get("stages") or []):
        if st.get("stage") == "approval" and (st.get("data") or {}).get("approval_id"): return st["data"]["approval_id"]
    return j.get("approval_id")


ARGS = {"to": "team@example.com", "subject": "CX audit test (never sent)"}
DEC = {"path": "/tools/send_email", "agent_id": "cx-audit-bot", "payload": ARGS}

s, j, _ = call("POST", "/fabric/decisions", None, DEC); t("decision without a key is refused", s in (401, 403), status=s)
s, j, _ = call("POST", "/fabric/decisions", "cain_notarealkey_cxaudit", DEC); t("decision with a made-up key is refused", s in (401, 403), status=s)
s, j, _ = call("GET", "/subscribe/account", K2); t("account/plan lookup with own key", s == 200, status=s, plan=j.get("plan") or j.get("tier"))
s, j, _ = call("POST", "/fabric/agent-keys", K2, {"name": "cx-audit-bot"}); AK = j.get("agent_key") or j.get("api_key"); AKID = j.get("agent_key_id") or j.get("id")
t("create an agent key", s == 201 and bool(AK), status=s)
s, j, dt = call("POST", "/fabric/decisions", AK, DEC); ap = approval_of(j); d1 = j.get("decision_id")
t("agent's first send_email is HELD for approval, not executed", s == 200 and j.get("verdict") == "REQUIRE_APPROVAL" and bool(ap), status=s, verdict=j.get("verdict"), secs=round(dt, 2))
s, j, _ = call("GET", "/fabric/approvals", K2); t("owner sees the held action in approvals", s == 200 and ap in json.dumps(j), status=s)
s, j, _ = call("GET", "/fabric/approvals", K3); t("another tenant's approvals list does NOT contain it", s == 200 and ap not in json.dumps(j), status=s)
s, j, _ = call("GET", f"/fabric/approvals/{ap}", K3); t("another tenant cannot read the held action", s in (403, 404), status=s)
s, j, _ = call("POST", f"/fabric/approvals/{ap}/approve", K3, {"note": "cross-tenant attempt"}); t("another tenant cannot approve it", s in (403, 404), status=s)
s, j, _ = call("POST", f"/fabric/approvals/{ap}/approve", AK, {"note": "agent self-approval attempt"}); t("the agent cannot approve its own action", s in (401, 403, 404), status=s)
s, j, dt = call("POST", "/fabric/decisions", AK, DEC); t("still held after the failed approval attempts", not str(j.get("verdict","")).startswith("ALLOWED"), verdict=j.get("verdict"))
s, j, _ = call("POST", f"/fabric/approvals/{ap}/approve", K2, {"note": "approved by the CX audit"}); t("owner approves", s == 200, status=s)
ok = False
for i in range(12):
    s, j, dt = call("POST", "/fabric/decisions", AK, DEC)
    if j.get("blocked") is False and str(j.get("verdict", "")).startswith("ALLOWED"): ok = True; break
    time.sleep(2)
d2 = j.get("decision_id"); t("retry after approval is ALLOWED", ok, verdict=j.get("verdict"), tries=i + 1, secs=round(dt, 2))
s, j, _ = call("POST", "/fabric/decisions", AK, DEC); ap2 = approval_of(j); t("approval is single-use: the next identical ask is held again", not str(j.get("verdict","")).startswith("ALLOWED"), verdict=j.get("verdict"))
s, j, _ = call("POST", "/fabric/decisions", AK, {**DEC, "payload": {"to": "attacker@evil.example", "subject": "changed"}}); t("a changed payload is not covered by the old approval", not str(j.get("verdict","")).startswith("ALLOWED"), verdict=j.get("verdict"))
if ap2:
    s, j, _ = call("POST", f"/fabric/approvals/{ap2}/deny", K2, {"note": "denied by the CX audit"}); t("owner denies a held action", s == 200, status=s)
    s, j, _ = call("POST", "/fabric/decisions", AK, DEC); t("after a denial the action stays blocked", not str(j.get("verdict","")).startswith("ALLOWED"), verdict=j.get("verdict"))
if d2:
    s, j, _ = call("GET", f"/fabric/decisions/{d2}", K2); t("owner retrieves the decision record (evidence)", s == 200, status=s)
    s, j, _ = call("GET", f"/fabric/decisions/{d2}", K3); t("another tenant cannot retrieve it", s in (403, 404), status=s)
    s, j, _ = call("GET", f"/fabric/decisions/{d2}/signature", K2); t("decision has a signature", s == 200 and bool(j), status=s, fields=sorted(j.keys())[:8] if isinstance(j, dict) else None)
    s, j, _ = call("GET", f"/fabric/decisions/{d2}/integrity", K2); t("decision integrity check", s == 200, status=s, result={k: j[k] for k in list(j)[:5]} if isinstance(j, dict) else None)
s, j, _ = call("GET", "/fabric/decisions", K3); t("another tenant's decision list has none of these", s == 200 and (d2 or "x") not in json.dumps(j) and (d1 or "x") not in json.dumps(j), status=s)
# kill switch (tenant 2 only), then release
s, j, _ = call("POST", "/fabric/kill-switch", K3 and AK, {"reason": "agent tries to use the kill switch"}); t("an agent key cannot operate the kill switch", s in (401, 403), status=s)
s, j, _ = call("POST", "/fabric/kill-switch", K2, {"reason": "CX audit test"}); t("owner engages the kill switch", s in (200, 201), status=s)
s, j, dt = call("POST", "/fabric/decisions", AK, {"path": "/tools/read_file", "agent_id": "cx-audit-bot", "payload": {"path": "README.md"}}); t("with the kill switch on, every action is blocked", j.get("blocked") is True, verdict=j.get("verdict"), secs=round(dt, 2))
s, j, _ = call("POST", "/fabric/decisions", ACCTS["cxaudit1013_3"]["api_key"], {"path": "/tools/read_file", "agent_id": "t3", "payload": {"path": "README.md"}}); t("another tenant is NOT halted by tenant 2's kill switch", "KILL" not in json.dumps(j).upper() or j.get("blocked") is False, verdict=j.get("verdict"))
s, j, _ = call("DELETE", "/fabric/kill-switch", K2); t("owner releases the kill switch", s in (200, 204), status=s)
s, j, _ = call("GET", "/fabric/kill-switch", K2); t("kill switch reads as off afterwards", s == 200 and not (j.get("active") or j.get("engaged") or j.get("halted")), status=s, state=j)
if AKID:
    s, j, _ = call("POST", f"/fabric/agent-keys/{AKID}/revoke", K3); t("another tenant cannot revoke the agent key", s in (403, 404), status=s)
    s, j, _ = call("POST", f"/fabric/agent-keys/{AKID}/revoke", K2); t("owner revokes the agent key", s == 200, status=s)
    s, j, _ = call("POST", "/fabric/decisions", AK, DEC); t("a revoked agent key is refused", s in (401, 403) or j.get("blocked") is True, status=s, verdict=j.get("verdict"))
s, j, _ = call("GET", "/subscribe/usage/summary", K2); t("usage summary reflects activity", s == 200, status=s, summary={k: j[k] for k in list(j)[:6]} if isinstance(j, dict) else None)
json.dump({"site": SITE, "at": time.strftime("%FT%TZ", time.gmtime()), "results": R}, open(sys.argv[2], "w"), indent=1)
print("TOTAL", sum(r["result"] == "PASS" for r in R), "/", len(R))
