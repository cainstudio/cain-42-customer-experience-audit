"""Dogfood the public demo tools: on each page click every visible demo/run button (default inputs) and record what the
customer sees. Public, rate-limited demo endpoints only; no form that creates accounts, pays or sends messages."""
import json, sys, time
sys.path.insert(0, __import__("os").path.dirname(__file__))
from cdp_lib import launch

PAGES = sys.argv[2:] or []
RUN = r"run|scan|verify|check|analy|test|send|evaluat|demo|simulat|try|execute|drill|trip|compute|generate|predict|audit|classify|walk|replay|score|inspect|sanitiz|attest|fetch|load|apply|plan|trace|search"
SKIP = r"sign in|sign up|log in|get started|subscribe|create (a )?free|book|contact|delete|remove|revoke|rotate|pay|buy|checkout|submit finding|start learning|learn cain|copy|download|new puzzle|close|menu|ask cain"
out = []
t = launch(9444)
try:
    t.send("Network.setCacheDisabled", {"cacheDisabled": True})
    for url in PAGES:
        t.go(url, 3)
        final = t.ev("location.href")
        btns = t.ev(f"""(() => {{ const run = new RegExp({json.dumps(RUN)}, 'i'), skip = new RegExp({json.dumps(SKIP)}, 'i');
          window.__db = [...document.querySelectorAll('button, input[type=button], [role=button]')].filter(b => {{
            const r = b.getBoundingClientRect(); const n = (b.innerText || b.value || b.getAttribute('aria-label') || '').trim();
            return r.width > 0 && r.height > 0 && !b.disabled && !b.closest('.ctw, [class*=teacher], header, nav, footer') && run.test(n) && !skip.test(n); }}).slice(0, 14);
          return window.__db.map(b => (b.innerText || b.value || b.getAttribute('aria-label') || '').trim().slice(0, 50)); }})()""") or []
        rec = {"url": url, "final_url": final, "buttons": [], "page_errors": t.errors()[:3]}
        for i, name in enumerate(btns):
            t.events = []
            before = t.ev("document.body.innerText.length + '|' + document.querySelectorAll('*').length")
            snap = t.ev("document.body.innerText")
            r = t.ev(f"(() => {{ const b = window.__db[{i}]; if (!b || !b.isConnected) return 'GONE'; b.scrollIntoView({{block:'center'}}); b.click(); return 'clicked'; }})()")
            t.pump(3.5)
            after_txt = t.ev("document.body.innerText") or ""
            changed = after_txt != snap
            bad = []; calls = 0
            for m in t.events:
                if m["method"] == "Network.responseReceived":
                    calls += 1; s = m["params"]["response"]["status"]
                    if s >= 400: bad.append(f"{s} {m['params']['response']['url'].split('//',1)[-1][:90]}")
            errs = t.errors()
            # the new text the customer sees (first differing region)
            new = ""
            if changed:
                j = 0
                while j < min(len(snap), len(after_txt)) and snap[j] == after_txt[j]: j += 1
                new = after_txt[j:j + 160].replace("\n", " / ")
            rec["buttons"].append({"button": name, "click": r, "page_changed": changed, "requests": calls, "failed": bad[:4],
                                   "js_errors": errs[:3], "new_text": new})
            if t.ev("location.href") != final:   # the button navigated: go back for the next one
                t.go(url, 3); t.ev("0")
                t.ev(f"""(() => {{ const run = new RegExp({json.dumps(RUN)}, 'i'), skip = new RegExp({json.dumps(SKIP)}, 'i');
                  window.__db = [...document.querySelectorAll('button, input[type=button], [role=button]')].filter(b => {{
                    const r = b.getBoundingClientRect(); const n = (b.innerText || b.value || b.getAttribute('aria-label') || '').trim();
                    return r.width > 0 && r.height > 0 && !b.disabled && !b.closest('.ctw, [class*=teacher], header, nav, footer') && run.test(n) && !skip.test(n); }}).slice(0, 14); return 1; }})()""")
        out.append(rec)
        dead = [b["button"] for b in rec["buttons"] if b["click"] == "clicked" and not b["page_changed"] and not b["requests"]]
        fail = [(b["button"], b["failed"] or b["js_errors"]) for b in rec["buttons"] if b["failed"] or b["js_errors"]]
        print(f"{url.split('//')[1]:45} buttons={len(btns):2} no-effect={dead} problems={json.dumps(fail)[:300]}", flush=True)
finally:
    t.close()
json.dump(out, open(sys.argv[1], "w"), indent=1)
