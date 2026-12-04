import json, urllib.request, urllib.error, datetime
B = "https://cainstudio.online"
def req(m, p, body=None, h=None):
    r = urllib.request.Request(B+p, data=body, method=m, headers=h or {})
    try:
        with urllib.request.urlopen(r, timeout=30) as x: return x.status, x.read(2_000_000).decode("utf-8","replace")
    except urllib.error.HTTPError as e: return e.code, e.read(20000).decode("utf-8","replace")
checks = []
def chk(name, ok, status, snippet): checks.append({"check": name, "pass": bool(ok), "status": status, "body": snippet[:240]})
s,b = req("GET","/fabric/openapi.json"); 
try: o=json.loads(b) if s==200 else {}
except Exception: o={}
chk("openapi.json served", s==200 and "paths" in (o or {}) , s, b[:120])
s,b = req("POST","/fabric/decisions", b"{}", {"content-type":"application/json"}); chk("no key -> 401 naming the X-API-Key header + signup", s==401 and "X-API-Key" in b, s, b)
s,b = req("POST","/fabric/decisions", b"{}", {"content-type":"application/json","Authorization":"Bearer cain_badkey"}); chk("key sent in Authorization -> hint to use X-API-Key", s==401 and "not from Authorization" in b, s, b)
s,b = req("GET","/fabric/no-such-route-xyz"); chk("unknown /fabric route -> 404 with message", s==404 and len(b)>10, s, b)
s,b = req("POST","/fabric/try", b'{"action":"read"}'); chk("JSON without Content-Type accepted or clear error", s in (200,400,401,422) and "Internal" not in b, s, b)
s,b = req("POST","/fabric/decisions", b"x"*(1100*1024), {"content-type":"application/json"}); chk("1 MiB body cap -> 413", s==413, s, b)
s,b = req("GET","/quickstart"); chk("quickstart page", s==200, s, "")
json.dump({"at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "base": B, "checks": checks}, open("dev01_evidence.json","w"), indent=1)
for c in checks: print("PASS" if c["pass"] else "FAIL", c["status"], c["check"], "|", c["body"][:140].replace("\n"," "))
