"""Interactive customer-journey checks (headless Chrome over CDP). Non-consequential only:
no checkout completion, no human-check solving, no message sending, no account creation."""
import json, sys, time
sys.path.insert(0, __import__("os").path.dirname(__file__))
from cdp_lib import launch

R = []
def rec(jid, site, name, ok, detail, method="live-browser"):
    R.append({"id": jid, "site": site, "journey": name, "result": ok, "detail": detail, "method": method,
              "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    print(f"{jid:14} {ok:10} {name}: {json.dumps(detail)[:400]}", flush=True)

def click(t, js_selector_expr):
    return t.ev(f"(() => {{ const e = {js_selector_expr}; if (!e) return 'NOT_FOUND'; e.click(); return 'clicked'; }})()")

t = launch(9412)
try:
    # --- pricing CTAs while signed out (both sites) ---
    for site in ("cainstudio.online", "mcpgate.online"):
        for tier in ("starter", "full"):
            t.go(f"https://{site}/pricing")
            r = click(t, f"document.querySelector('button[data-tier=\"{tier}\"]')")
            t.pump(4)
            url = t.ev("location.href"); txt = t.ev("document.body.innerText.slice(0,300)")
            ok = "PASS" if r == "clicked" and ("/signup" in url or "/login" in url) else ("FAIL" if r == "clicked" else "UNVERIFIED")
            rec(f"JRN-PRICE-{tier[:4].upper()}", site, f"Subscribe ({tier}) while signed out -> account step, not checkout",
                ok, {"click": r, "landed": url, "errors": t.errors()[:3], "text": txt[:160]})
        t.go(f"https://{site}/pricing")
        r = click(t, "document.getElementById('freeBtn')"); t.pump(3)
        url = t.ev("location.href")
        rec("JRN-PRICE-FREE", site, "Create a free account CTA", "PASS" if "/signup" in url else "FAIL", {"click": r, "landed": url})

    # --- mcpgate pricing: licences visible? ---
    t.go("https://mcpgate.online/pricing")
    body = t.ev("document.body.innerText")
    rec("JRN-PRICE-LIC", "mcpgate.online", "Self-hosted licence prices shown on MCPGate pricing",
        "PASS" if ("499" in body or "199" in body) else "FAIL",
        {"mentions_licence": "licen" in body.lower(), "has_499": "499" in body, "has_199": "199" in body})

    # --- signup page: challenge loads, client validation on empty submit ---
    for site in ("cainstudio.online", "mcpgate.online", "clawx.click"):
        t.go(f"https://{site}/signup", 4)
        info = t.ev("""(() => { const f = document.querySelector('form'); const ins = f ? [...f.querySelectorAll('input,select,textarea')].map(i => i.name || i.id || i.type) : [];
          const puzzle = document.body.innerText.match(/puzzle|human check|bot check|prove/i);
          return {url: location.href, form: !!f, fields: ins, puzzle_text: puzzle && puzzle[0], h1: (document.querySelector('h1')||{}).innerText}; })()""")
        sub = click(t, "document.querySelector('form button[type=submit], form button:not([type]), form input[type=submit]')"); t.pump(2)
        after = t.ev("""(() => { const inv = [...document.querySelectorAll('form :invalid')].map(i => (i.name||i.id) + ': ' + i.validationMessage);
           const msgs = [...document.querySelectorAll('[role=alert],.error,.err,#msg,#status,.msg')].map(e => e.innerText.trim()).filter(Boolean);
           return {invalid: inv.slice(0,6), messages: msgs.slice(0,4), url: location.href}; })()""")
        ok = "PASS" if info.get("form") and (after["invalid"] or after["messages"]) else ("FAIL" if info.get("form") else "UNVERIFIED")
        rec("JRN-SIGNUP-VAL", site, "Signup form loads and rejects an empty submission", ok, {"page": info, "after_empty_submit": after, "errors": t.errors()[:3]})
        hc = t.ev("""(() => { const t = document.body.innerText; return {challenge_ui: /puzzle|human|bot/i.test(t),
             img: [...document.images].filter(i => /puzzle|captcha/i.test(i.src + i.alt)).length,
             puzzle_q: ((t.match(/[^\\n]*(puzzle|human check)[^\\n]*/i) || [''])[0]).slice(0, 160)}; })()""")
        rec("JRN-SIGNUP-HC", site, "Signup human check renders (not solved by the audit)", "PASS" if hc["challenge_ui"] else "FAIL", hc)

    # --- login with wrong password (human check unsolved): customer sees a clear error ---
    t.go("https://cainstudio.online/login", 3)
    filled = t.ev("""(() => { const u = document.querySelector('input[name=username_or_email],input[name=username],input[type=email],#username,#user');
        const p = document.querySelector('input[type=password]'); if (!u || !p) return 'NO_FIELDS';
        const set = (e, v) => { Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(e, v); e.dispatchEvent(new Event('input', {bubbles: true})); };
        set(u, 'cxaudit_nonexistent'); set(p, 'wrong-password-123'); return 'filled'; })()""")
    click(t, "document.querySelector('form button[type=submit], form button:not([type])')"); t.pump(4)
    msg = t.ev("""[...document.querySelectorAll('[role=alert],.error,.err,#msg,#status,.msg,.notice,output')].map(e => e.innerText.trim()).filter(Boolean).slice(0,3)""")
    rec("JRN-LOGIN-NEG", "cainstudio.online", "Wrong-credential sign-in stays signed out with a visible message",
        "PASS" if msg and "/dashboard" not in t.ev("location.href") else "FAIL", {"fill": filled, "messages": msg, "url": t.ev("location.href"), "errors": t.errors()[:3]})

    # --- forgot password page: what the customer is told ---
    t.go("https://cainstudio.online/forgot-password", 3)
    fp = t.ev("document.body.innerText.slice(0, 1200)")
    rec("JRN-FORGOT", "cainstudio.online", "Forgot-password page explains how a customer recovers access",
        "PARTIAL" if "recovery code" in fp.lower() else "FAIL", {"mentions_recovery_code": "recovery code" in fp.lower(),
        "mentions_email": "email" in fp.lower(), "text": fp[:500]})

    # --- FAQ search ---
    for site in ("cainstudio.online", "mcpgate.online"):
        t.go(f"https://{site}/faq", 2)
        before = t.ev("[...document.querySelectorAll('details')].filter(d => d.offsetParent !== null).length")
        typed = t.ev("""(() => { const s = document.querySelector('input[type=search], input#faqSearch, input[name=q]'); if (!s) return 'NO_SEARCH';
            s.value = 'refund'; s.dispatchEvent(new Event('input', {bubbles: true})); return 'typed'; })()"""); t.pump(1)
        after = t.ev("[...document.querySelectorAll('details')].filter(d => d.offsetParent !== null).length")
        rec("JRN-FAQ-SEARCH", site, "FAQ search filters questions", "PASS" if typed == "typed" and 0 < after < before else "FAIL",
            {"typed": typed, "visible_before": before, "visible_after": after})

    # --- 404 recovery ---
    for site in ("cainstudio.online", "mcpgate.online", "clawx.click"):
        t.go(f"https://{site}/this-page-does-not-exist-cxaudit", 2)
        info = t.ev("""({title: document.title, h1: (document.querySelector('h1')||{}).innerText, links: [...document.querySelectorAll('a[href]')].length,
            home: !!document.querySelector('a[href=\"/\"], a[href=\"https://' + location.host + '/\"]')})""")
        rec("JRN-404", site, "Unknown URL shows a branded 404 with a way home", "PASS" if info["home"] and info["links"] > 2 else "FAIL", info)

    # --- browser back/forward ---
    t.go("https://cainstudio.online/", 2); t.go("https://cainstudio.online/pricing", 2)
    t.ev("history.back()"); t.pump(4); u1 = t.ev("location.href")
    t.ev("history.forward()"); t.pump(4); u2 = t.ev("location.href")
    rec("JRN-HISTORY", "cainstudio.online", "Back/forward between home and pricing", "PASS" if u1.rstrip('/') == "https://cainstudio.online" and u2.endswith("/pricing") else "FAIL", {"back": u1, "forward": u2})

    # --- cross-site strip ---
    for site in ("cainstudio.online", "mcpgate.online", "clawx.click"):
        t.go(f"https://{site}/", 2)
        strip = t.ev("""[...document.querySelectorAll('nav a[href^=\"https://\"]')].map(a => a.href).filter(h => /cainstudio\\.online\\/$|mcpgate\\.online\\/$|clawx\\.click\\/$/.test(h)).slice(0,3)""")
        others = [h for h in ("cainstudio.online", "mcpgate.online", "clawx.click") if h != site]
        rec("JRN-XSITE", site, "Cross-site links to the other two sites", "PASS" if all(any(o in s for s in strip) for o in others) else "FAIL", {"strip": strip})
    for target in ("mcpgate.online", "clawx.click"):
        t.go("https://cainstudio.online/", 2)
        click(t, f"document.querySelector('nav a[href=\"https://{target}/\"]')"); t.pump(5)
        rec("JRN-XSITE-NAV", "cainstudio.online", f"Click through to {target}", "PASS" if target in t.ev("location.host") else "FAIL", {"landed": t.ev("location.href")})

    # --- book-demo form (inspect only; a valid submission would message the owner) ---
    t.go("https://cainstudio.online/book-demo", 3)
    bd = t.ev("""(() => { const f = document.querySelector('form'); if (!f) return {form: false};
        return {form: true, action: f.getAttribute('action'), method: f.method, fields: [...f.elements].map(e => (e.name || e.id || e.type) + (e.required ? '*' : '')).slice(0, 15)}; })()""")
    click(t, "document.querySelector('form button[type=submit], form button:not([type]), form input[type=submit]')"); t.pump(2)
    inv = t.ev("[...document.querySelectorAll('form :invalid')].map(i => (i.name||i.id) + ': ' + i.validationMessage).slice(0,6)")
    rec("JRN-BOOKDEMO", "cainstudio.online", "Book-a-demo form validates; valid submission NOT sent (would contact the owner)",
        "PARTIAL" if bd.get("form") and inv else "FAIL", {"form": bd, "invalid_on_empty": inv, "errors": t.errors()[:3]})

    # --- chatbot / teacher widget ---
    t.go("https://cainstudio.online/docs/start", 4)
    w = t.ev("""(() => { const b = [...document.querySelectorAll('button,[role=button]')].find(e => /ask|help|chat|teacher/i.test((e.innerText||'') + (e.getAttribute('aria-label')||'')));
        if (!b) return {found: false}; b.click(); return {found: true, label: (b.innerText || b.getAttribute('aria-label')).trim().slice(0,40)}; })()"""); t.pump(2)
    asked = t.ev("""(() => { const i = [...document.querySelectorAll('textarea,input[type=text]')].filter(e => e.offsetParent !== null).pop(); if (!i) return 'NO_INPUT';
        const set = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(i), 'value').set; set.call(i, 'How much does the Professional plan cost?');
        i.dispatchEvent(new Event('input', {bubbles: true}));
        i.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true}));
        const f = i.closest('form'); if (f) f.requestSubmit ? f.requestSubmit() : f.submit(); return 'asked'; })()"""); t.pump(6)
    ans = t.ev("document.body.innerText.slice(-1500)")
    rec("JRN-CHATBOT", "cainstudio.online", "Help assistant answers a pricing question", "PASS" if "19.75" in (ans or "") else "FAIL",
        {"widget": w, "asked": asked, "has_19_75": "19.75" in (ans or ""), "tail": (ans or "")[-300:]})

    # --- keyboard: first focusable is a skip link; focus is visible ---
    for site in ("cainstudio.online", "mcpgate.online", "clawx.click"):
        t.go(f"https://{site}/", 2)
        seq = []
        for i in range(8):
            t.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": "Tab", "code": "Tab", "windowsVirtualKeyCode": 9})
            t.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": "Tab", "code": "Tab", "windowsVirtualKeyCode": 9})
            seq.append(t.ev("""(() => { const e = document.activeElement; const s = getComputedStyle(e);
                const vis = (s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0) || (s.boxShadow && s.boxShadow !== 'none');
                return {tag: e.tagName, text: (e.innerText || e.getAttribute('aria-label') || '').trim().slice(0, 30), focus_visible_style: vis}; })()"""))
        skip = bool(seq) and "skip" in (seq[0]["text"] or "").lower()
        vis = sum(1 for s in seq if s["focus_visible_style"])
        rec("A11Y-KEYBOARD", site, "Tab order starts with a skip link and focus is visibly styled",
            "PASS" if skip and vis >= 6 else ("PARTIAL" if vis >= 4 else "FAIL"), {"skip_link_first": skip, "visible_focus": f"{vis}/8", "seq": seq})

    # --- mobile menu ---
    t.mobile(True)
    for site in ("cainstudio.online", "mcpgate.online", "clawx.click"):
        t.go(f"https://{site}/", 3)
        m = t.ev("""(() => { const b = [...document.querySelectorAll('button,[role=button],summary')].filter(e => e.offsetParent !== null)
            .find(e => /menu|nav/i.test((e.getAttribute('aria-label')||'') + (e.innerText||'') + (e.getAttribute('aria-controls')||'') + e.className));
            if (!b) return {toggle: false};
            const before = [...document.querySelectorAll('nav a')].filter(a => a.offsetParent !== null && a.getBoundingClientRect().height > 0).length;
            b.click();
            return new Promise(res => setTimeout(() => res({toggle: true, label: ((b.getAttribute('aria-label') || b.innerText) || '').trim().slice(0,30),
               expanded: b.getAttribute('aria-expanded'), visible_nav_links_before: before,
               visible_nav_links_after: [...document.querySelectorAll('nav a')].filter(a => a.offsetParent !== null && a.getBoundingClientRect().height > 0).length,
               overflow_px: Math.max(0, document.documentElement.scrollWidth - innerWidth)}), 600)); })()""")
        ok = "PASS" if m.get("toggle") and m["visible_nav_links_after"] > m["visible_nav_links_before"] else ("FAIL" if m.get("toggle") else "UNVERIFIED")
        rec("RESP-MOBILE-MENU", site, "Mobile (390px) menu opens and reveals navigation", ok, m)
    t.mobile(False)
finally:
    t.close()
json.dump(R, open(sys.argv[1] if len(sys.argv) > 1 else "journeys.json", "w"), indent=1)
