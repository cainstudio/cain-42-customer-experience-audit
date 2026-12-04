"""Minimal CDP page auditor (headless Chrome, no Playwright).

usage: cdp_audit.py URLS_FILE OUT_JSONL [--mobile] [--shots DIR] [--port N] [--no-axe]
Per URL records: status, redirects, console/JS errors, failed requests, broken images,
inert-control candidates, a11y (axe-core wcag2a/aa + 21a/aa), overflow, LCP/CLS/timing, bytes.
Read-only: it only navigates and reads; it never clicks or submits.
"""
import base64, json, os, shutil, subprocess, sys, time, urllib.request
import websocket

HERE = os.path.dirname(os.path.abspath(__file__))
CHROME = "/root/.cache/ms-playwright/chromium_headless_shell-1243/chrome-headless-shell-linux64/chrome-headless-shell"
args = sys.argv[1:]
urls = [u.strip() for u in open(args[0]) if u.strip() and not u.startswith("#")]
out_path = args[1]
MOBILE = "--mobile" in args
AXE = "--no-axe" not in args
SHOTS = args[args.index("--shots") + 1] if "--shots" in args else None
PORT = int(args[args.index("--port") + 1]) if "--port" in args else 9411
AXE_SRC = open(os.environ.get("AXE_JS", os.path.join(HERE, "vendor/axe.min.js"))).read()  # axe-core 4.10.2 from cdnjs

COLLECT = r"""
(async () => {
  const vis = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const name = e => (e.getAttribute('aria-label') || e.innerText || e.textContent || e.getAttribute('title') || e.value ||
    (e.querySelector('img[alt]') || {}).alt || (e.querySelector('svg title') || {}).textContent || '').trim();
  const links = [...document.querySelectorAll('a')];
  const btns = [...document.querySelectorAll('button,[role=button],input[type=button],input[type=submit]')];
  const inputs = [...document.querySelectorAll('input:not([type=hidden]),select,textarea')];
  const unlabeled = inputs.filter(i => !(i.labels && i.labels.length) && !i.getAttribute('aria-label') &&
    !i.getAttribute('aria-labelledby') && !i.getAttribute('title')).map(i => i.outerHTML.slice(0, 120));
  const imgs = [...document.images];
  let lcp = null, cls = 0;
  try {
    await new Promise(res => { new PerformanceObserver(l => { const e = l.getEntries(); if (e.length) lcp = e[e.length-1].startTime; })
      .observe({type: 'largest-contentful-paint', buffered: true}); setTimeout(res, 300); });
    await new Promise(res => { new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) cls += e.value; })
      .observe({type: 'layout-shift', buffered: true}); setTimeout(res, 300); });
  } catch (e) {}
  const nav = performance.getEntriesByType('navigation')[0] || {};
  const res = performance.getEntriesByType('resource');
  const js = res.filter(r => r.initiatorType === 'script');
  const heads = [...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].filter(vis).map(h => +h.tagName[1]);
  let skips = 0; for (let i = 1; i < heads.length; i++) if (heads[i] > heads[i-1] + 1) skips++;
  return {
    final_url: location.href, title: document.title, lang: document.documentElement.lang || '',
    viewport_meta: !!document.querySelector('meta[name=viewport]'),
    h1: [...document.querySelectorAll('h1')].filter(vis).map(h => h.innerText.trim().slice(0, 80)),
    heading_skips: skips,
    n_links: links.length, n_buttons: btns.length, n_forms: document.forms.length, n_inputs: inputs.length,
    hash_links: links.filter(a => vis(a) && /^(#|javascript:)?$/i.test((a.getAttribute('href') || '').trim()) )
      .map(a => name(a).slice(0, 50) || a.outerHTML.slice(0, 100)).slice(0, 30),
    no_href_links: links.filter(a => vis(a) && !a.hasAttribute('href') && !a.getAttribute('role')).length,
    unnamed_links: links.filter(a => vis(a) && !name(a)).map(a => a.outerHTML.slice(0, 120)).slice(0, 10),
    unnamed_buttons: btns.filter(b => vis(b) && !name(b)).map(b => b.outerHTML.slice(0, 120)).slice(0, 10),
    blank_no_noopener: links.filter(a => a.target === '_blank' && !/noopener|noreferrer/.test(a.rel)).length,
    unlabeled_inputs: unlabeled.slice(0, 10), n_unlabeled_inputs: unlabeled.length,
    broken_images: imgs.filter(i => i.complete && i.naturalWidth === 0 && (i.currentSrc || i.src)).map(i => i.currentSrc || i.src).slice(0, 10),
    imgs_no_alt: imgs.filter(i => vis(i) && !i.hasAttribute('alt')).length,
    overflow_px: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
    lcp_ms: lcp && Math.round(lcp), cls: Math.round(cls * 1000) / 1000,
    ttfb_ms: Math.round(nav.responseStart || 0), dcl_ms: Math.round(nav.domContentLoadedEventEnd || 0),
    load_ms: Math.round(nav.loadEventEnd || 0), doc_transfer: nav.transferSize || 0, doc_decoded: nav.decodedBodySize || 0,
    n_resources: res.length, res_transfer: res.reduce((a, r) => a + (r.transferSize || 0), 0),
    js_transfer: js.reduce((a, r) => a + (r.transferSize || 0), 0), js_decoded: js.reduce((a, r) => a + (r.decodedBodySize || 0), 0),
    text_len: (document.body && document.body.innerText || '').length,
  };
})()
"""

# controls that look interactive; we check whether any click-ish listener can reach them
CONTROLS = r"""(() => { const vis = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
 window.__ctl = [...document.querySelectorAll('button,[role=button],a[href="#"],a:not([href]),[onclick]')].filter(vis).slice(0, 120);
 return window.__ctl.length; })()"""


class Tab:
    def __init__(self, ws):
        self.ws, self.n, self.events = ws, 0, []

    def send(self, method, params=None, timeout=60):
        self.n += 1; my = self.n
        self.ws.send(json.dumps({"id": my, "method": method, "params": params or {}}))
        end = time.time() + timeout
        while time.time() < end:
            self.ws.settimeout(max(0.1, end - time.time()))
            m = json.loads(self.ws.recv())
            if m.get("id") == my:
                if "error" in m:
                    raise RuntimeError(f"{method}: {m['error']}")
                return m.get("result", {})
            if "method" in m:
                self.on_event(m)
        raise TimeoutError(method)

    def on_event(self, m):
        self.events.append(m)
        if m["method"] == "Page.javascriptDialogOpening":
            self.n += 1
            self.ws.send(json.dumps({"id": self.n, "method": "Page.handleJavaScriptDialog", "params": {"accept": False}}))

    def pump(self, seconds, until=None):
        end = time.time() + seconds
        while time.time() < end:
            self.ws.settimeout(max(0.05, end - time.time()))
            try:
                m = json.loads(self.ws.recv())
            except (websocket.WebSocketTimeoutException, TimeoutError):
                return False
            if "method" in m:
                self.on_event(m)
                if until and m["method"] == until:
                    return True
        return False

    def ev(self, js, timeout=60):
        r = self.send("Runtime.evaluate", {"expression": js, "awaitPromise": True, "returnByValue": True}, timeout)
        if "exceptionDetails" in r:
            return {"__error__": r["exceptionDetails"].get("exception", {}).get("description", "")[:300]}
        return r.get("result", {}).get("value")


def summarize_events(evts, host):
    errs, failed, statuses, redirects, csp = [], [], {}, [], 0
    for m in evts:
        p, k = m["params"], m["method"]
        if k == "Runtime.exceptionThrown":
            d = p["exceptionDetails"]
            errs.append("exception: " + (d.get("exception", {}).get("description") or d.get("text", ""))[:200])
        elif k == "Runtime.consoleAPICalled" and p["type"] == "error":
            errs.append("console.error: " + " ".join(str(a.get("value", a.get("description", "")))[:150] for a in p["args"]))
        elif k == "Log.entryAdded" and p["entry"]["level"] == "error":
            t = p["entry"]["text"]
            if "Content Security Policy" in t or "Content-Security-Policy" in t:
                csp += 1
            errs.append("log: " + t[:200] + " " + p["entry"].get("url", "")[:100])
        elif k == "Network.responseReceived":
            r = p["response"]; statuses[r["url"]] = r["status"]
        elif k == "Network.requestWillBeSent" and p.get("redirectResponse"):
            redirects.append([p["redirectResponse"]["url"], p["redirectResponse"]["status"], p["request"]["url"]])
        elif k == "Network.loadingFailed" and not p.get("canceled"):
            failed.append({"error": p.get("errorText"), "blocked": p.get("blockedReason"), "id": p["requestId"]})
    bad = [{"url": u[:200], "status": s} for u, s in statuses.items() if s >= 400]
    return errs, bad, failed, redirects, csp


def main():
    ud = os.path.join(HERE, f"chrome-ud-{PORT}"); shutil.rmtree(ud, ignore_errors=True)
    proc = subprocess.Popen([CHROME, "--no-sandbox", "--disable-gpu", f"--remote-debugging-port={PORT}",
                             f"--remote-allow-origins=http://127.0.0.1:{PORT}", f"--user-data-dir={ud}",
                             "--window-size=1366,900", "--js-flags=--max-old-space-size=512", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    out = open(out_path, "a")
    try:
        for _ in range(100):
            try:
                tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json")); break
            except Exception:
                time.sleep(0.2)
        page = [t for t in tabs if t["type"] == "page"][0]
        t = Tab(websocket.create_connection(page["webSocketDebuggerUrl"], timeout=60, suppress_origin=True))
        for d in ("Runtime", "Log", "Page", "Network", "DOM"):
            t.send(d + ".enable")
        t.send("Network.setCacheDisabled", {"cacheDisabled": True})
        if MOBILE:
            t.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True})
            t.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
            t.send("Network.setUserAgentOverride", {"userAgent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1 cx-audit"})
        else:
            t.send("Emulation.setDeviceMetricsOverride", {"width": 1366, "height": 900, "deviceScaleFactor": 1, "mobile": False})
            t.send("Network.setUserAgentOverride", {"userAgent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/153.0 Safari/537.36 cx-audit"})
        for i, url in enumerate(urls):
            rec = {"url": url, "profile": "mobile-390x844" if MOBILE else "desktop-1366x900", "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
            t.events = []
            try:
                t.send("Page.navigate", {"url": url})
                rec["load_event"] = t.pump(30, until="Page.loadEventFired")
                t.pump(2.5)
                rec["main_status"] = next((m["params"]["response"]["status"] for m in t.events if m["method"] == "Network.responseReceived"
                                           and m["params"].get("type") == "Document"), None)
                rec.update(t.ev(COLLECT) or {})
                # inert-control candidates
                n = t.ev(CONTROLS) or 0
                doc = t.send("Runtime.evaluate", {"expression": "document"})["result"]["objectId"]
                deleg = {l["type"] for l in t.send("DOMDebugger.getEventListeners", {"objectId": doc})["listeners"]}
                win = t.send("Runtime.evaluate", {"expression": "window"})["result"]["objectId"]
                deleg |= {l["type"] for l in t.send("DOMDebugger.getEventListeners", {"objectId": win})["listeners"]}
                inert = []
                for j in range(n):
                    oid = t.send("Runtime.evaluate", {"expression": f"window.__ctl[{j}]"})["result"].get("objectId")
                    if not oid:
                        continue
                    lis = t.send("DOMDebugger.getEventListeners", {"objectId": oid, "depth": 0})["listeners"]
                    if any(l["type"] in ("click", "pointerdown", "pointerup", "mousedown", "touchstart", "keydown") for l in lis):
                        continue
                    info = t.ev(f"""(() => {{ const e = window.__ctl[{j}]; let a = e.parentElement, d = 0, hit = false;
                       const form = e.closest('form'); const sub = (e.tagName === 'BUTTON' && (e.type || 'submit') === 'submit') || e.type === 'submit';
                       return {{ html: e.outerHTML.slice(0, 140), name: (e.innerText || e.getAttribute('aria-label') || '').trim().slice(0, 50),
                         inform: !!form && sub, summary: !!e.closest('summary,label,details > summary'), onclick: e.hasAttribute('onclick') }}; }})()""")
                    if info.get("inform") or info.get("summary") or info.get("onclick"):
                        continue
                    # ancestor listeners (delegation)
                    anc = t.send("Runtime.evaluate", {"expression": f"(() => {{ const r = []; let a = window.__ctl[{j}].parentElement; for (let d = 0; a && d < 8; d++, a = a.parentElement) r.push(a); return r; }})()"})["result"]["objectId"]
                    props = t.send("Runtime.getProperties", {"objectId": anc, "ownProperties": True})["result"]
                    hit = False
                    for pr in props:
                        if pr["name"].isdigit() and pr.get("value", {}).get("objectId"):
                            ls = t.send("DOMDebugger.getEventListeners", {"objectId": pr["value"]["objectId"], "depth": 0})["listeners"]
                            if any(l["type"] == "click" for l in ls):
                                hit = True; break
                    if not hit:
                        info["doc_click_delegation"] = "click" in deleg
                        inert.append(info)
                rec["inert_candidates"] = inert
                if AXE:
                    t.send("Runtime.evaluate", {"expression": AXE_SRC})
                    ax = t.ev("""axe.run(document, {runOnly: {type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa']}, resultTypes: ['violations']})
                      .then(r => r.violations.map(v => ({id: v.id, impact: v.impact, nodes: v.nodes.length, sample: v.nodes.slice(0,2).map(n => n.target.join(' ')).join(' | ').slice(0,160)})))""", 120)
                    rec["axe"] = ax
                if SHOTS:
                    shot = t.send("Page.captureScreenshot", {"format": "jpeg", "quality": 45})
                    fn = f"{'m' if MOBILE else 'd'}-{i:03d}.jpg"
                    open(os.path.join(SHOTS, fn), "wb").write(base64.b64decode(shot["data"])); rec["screenshot"] = fn
            except Exception as e:
                rec["audit_error"] = f"{type(e).__name__}: {e}"[:300]
            errs, bad, failed, redirects, csp = summarize_events(t.events, url)
            rec.update(console_errors=errs[:25], n_console_errors=len(errs), csp_violations=csp,
                       failed_responses=bad[:20], failed_loads=failed[:20], redirects=redirects[:10])
            out.write(json.dumps(rec) + "\n"); out.flush()
            print(f"[{i+1}/{len(urls)}] {rec.get('main_status')} err={len(errs)} bad={len(bad)} inert={len(rec.get('inert_candidates', []))} "
                  f"axe={len(rec.get('axe') or [])} lcp={rec.get('lcp_ms')} {url}", flush=True)
    finally:
        proc.kill(); proc.wait(); shutil.rmtree(ud, ignore_errors=True)


main()
