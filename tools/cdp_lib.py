import json, os, shutil, subprocess, time, urllib.request, websocket
HERE = os.path.dirname(os.path.abspath(__file__))
CHROME = "/root/.cache/ms-playwright/chromium_headless_shell-1243/chrome-headless-shell-linux64/chrome-headless-shell"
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



def launch(port, mobile=False):
    ud = os.path.join(HERE, f"chrome-ud-{port}"); shutil.rmtree(ud, ignore_errors=True)
    proc = subprocess.Popen([CHROME, "--no-sandbox", "--disable-gpu", f"--remote-debugging-port={port}",
        f"--remote-allow-origins=http://127.0.0.1:{port}", f"--user-data-dir={ud}", "--window-size=1366,900", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        try: tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json")); break
        except Exception: time.sleep(0.2)
    t = Tab(websocket.create_connection([x for x in tabs if x["type"] == "page"][0]["webSocketDebuggerUrl"], timeout=60, suppress_origin=True))
    for d in ("Runtime", "Log", "Page", "Network"): t.send(d + ".enable")
    t.proc = proc; t.ud = ud
    t.mobile(mobile)
    return t

def _mobile(self, on):
    if on:
        self.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True})
        self.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
    else:
        self.send("Emulation.setDeviceMetricsOverride", {"width": 1366, "height": 900, "deviceScaleFactor": 1, "mobile": False})
        self.send("Emulation.setTouchEmulationEnabled", {"enabled": False})
Tab.mobile = _mobile

def _go(self, url, settle=2.0):
    self.events = []
    self.send("Page.navigate", {"url": url}); self.pump(30, until="Page.loadEventFired"); self.pump(settle)
Tab.go = _go

def _errors(self):
    out = []
    for m in self.events:
        k, p = m["method"], m["params"]
        if k == "Runtime.exceptionThrown": out.append("exception: " + (p["exceptionDetails"].get("exception", {}).get("description") or "")[:160])
        elif k == "Runtime.consoleAPICalled" and p["type"] == "error": out.append("console.error: " + " ".join(str(a.get("value", a.get("description", "")))[:120] for a in p["args"]))
        elif k == "Log.entryAdded" and p["entry"]["level"] == "error": out.append("log: " + p["entry"]["text"][:160])
    return out
Tab.errors = _errors

def _close(self):
    try: self.proc.kill(); self.proc.wait()
    finally: shutil.rmtree(self.ud, ignore_errors=True)
Tab.close = _close
