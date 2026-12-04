# Performance and reliability, 2026-10-13

**Laboratory measurements only. No field (real-user) data exists:** the sites collect no Core Web Vitals from visitors.
Measured from the production host itself (the same VPS that serves the sites), so network latency to real customers
is NOT included. Read these as server and front-end efficiency, not as customer-perceived speed from other regions.

Tooling: headless Chrome 153 (chrome-headless-shell 1243) over CDP, 1366x900, cache disabled, no CPU/network
throttling, one sample per page, 136 pages (`raw/desktop_baseline_136.jsonl`). INP cannot be measured without real
interaction; no lab proxy (TBT) was collected. No load or stress test was run (an earlier same-day session measured
throughput: about 93 req/s on the homepage, p95 359 ms, through Traefik).

## Page metrics (baseline pass, n = 136)

| Site | Pages | LCP p50 | LCP p95 | LCP max | TTFB p50 / p95 | HTML (decoded) p50 / max | JS transferred p50 / max | CLS max |
|---|---|---|---|---|---|---|---|---|
| cainstudio.online | 91 | 92 ms | 324 ms | 1,172 ms (/faq) | 11 / 38 ms | 39 KB / 642 KB (homepage) | 13 / 34 KB | 0.159 (/docs/start, /start) |
| mcpgate.online (+2 subdomains) | 30 | 112 ms | 376 ms | 428 ms | 12 / 45 ms | 30 KB / 564 KB (changelog) | 13 / 34 KB | 0.507 once (/signup), not reproducible (0.006, 0) |
| clawx.click | 15 | 112 ms | 420 ms | 420 ms | 9 / 33 ms | 27 KB / 412 KB | 13 / 34 KB | 0.032 |

Transfer size per page (document + resources) p50 38 KB, max 284 KB. Brotli at the edge: the 642 KB homepage
transfers as 107 KB. 0 failed requests and 0 broken images on all 136 pages. All values are well inside the
"good" thresholds (LCP <= 2.5 s, CLS <= 0.1), except CLS 0.159 on the two beginner-guide pages (DEFECT O-06).

## Response times (5 samples each, from the host, compressed)

| URL | Times (s) |
|---|---|
| /health | 0.023 0.020 0.020 0.019 0.020 |
| cainstudio.online/ | 0.032 0.033 0.033 0.032 0.034 |
| mcpgate.online/ | 0.036 0.037 0.030 0.041 0.034 |
| clawx.click/ | 0.041 0.034 0.032 0.027 0.028 |
| /pricing | 0.036 0.035 0.043 0.036 0.036 |
| POST /fabric/try (demo decision) | 0.049; the 20 scenarios took 0.02-1.30 s |

## Reliability observations

- Both gateway instances (blue :8088, green :8098) were verified separately after the deploy. Blue took about 40 s to
  answer after its restart; the rolling deploy drains each instance first, so public traffic kept flowing (6/6 public
  requests answered during verification).
- `systemctl is-active`: cain-platform-gateway, -green, clawx-site, cain-billing all active; no OOM in `dmesg`
  during the audit.
- Host memory is tight: swap 7.7/7.7 GB was full at the start of the audit (see the launch-day notes). It is a
  capacity risk, not a defect a customer saw today.
- Graceful degradation: `/fabric/try` without the risk services (test environment) holds actions for approval
  instead of allowing them; billing outages fall back to the in-process rate card.

## Recommendations

1. Collect field Core Web Vitals (privacy-preserving, aggregate only) before claiming customer-perceived speed.
2. Render the /docs/start guided panel server-side (CLS 0.159 -> ~0).
3. The 642 KB homepage HTML is mostly inline demo widgets; lazy-render below-the-fold demos to cut parse time on
   phones.
