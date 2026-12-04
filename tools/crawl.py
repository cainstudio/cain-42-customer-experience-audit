import asyncio, re, sys, json, time
from urllib.parse import urljoin, urlparse, urldefrag
import httpx
SITES=["https://cainstudio.online","https://mcpgate.online","https://clawx.click"]
MAXP=int(sys.argv[1]) if len(sys.argv)>1 else 1500
HREF=re.compile(r'''(?:href|src)\s*=\s*["']([^"'#][^"']*)["']''',re.I)
async def main():
    res={}; refs={}
    lim=httpx.Limits(max_connections=8)
    async with httpx.AsyncClient(timeout=20,follow_redirects=True,limits=lim,headers={"User-Agent":"cain-dogfood-crawler/1.0"}) as c:
        for site in SITES:
            host=urlparse(site).netloc
            seen=set(); q=asyncio.Queue()
            for p in ["/","/sitemap.xml","/robots.txt"]:
                q.put_nowait((site+p,"seed")); seen.add(site+p)
            async def worker():
                while True:
                    try: u,src=await asyncio.wait_for(q.get(),5)
                    except asyncio.TimeoutError: return
                    try:
                        r=await c.get(u); st=r.status_code; ct=r.headers.get("content-type","")
                        body=r.text if ("html" in ct or "xml" in ct) and len(r.content)<3_000_000 else ""
                    except Exception as e:
                        st=f"ERR {type(e).__name__}"; body=""
                    res[u]=st
                    if body and len(seen)<MAXP:
                        links=HREF.findall(body)+re.findall(r"<loc>([^<]+)</loc>",body)
                        for l in links:
                            l=urldefrag(urljoin(u,l.strip()))[0]
                            pu=urlparse(l)
                            if pu.netloc!=host or pu.scheme not in("http","https"): continue
                            refs.setdefault(l,src if src!="seed" else u) if l not in refs else None
                            if l not in seen and len(seen)<MAXP:
                                seen.add(l); refs[l]=u; q.put_nowait((l,u))
            await asyncio.gather(*[worker() for _ in range(8)])
    bad={u:(s,refs.get(u)) for u,s in res.items() if s!=200}
    json.dump({"total":len(res),"bad":bad},open(sys.argv[2],"w"),indent=1)
    print("total",len(res),"bad",len(bad))
asyncio.run(main())
