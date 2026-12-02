# Math Engine measurement tools

Run from the repository root using the project's Python environment and Node.js:

```powershell
.venv\Scripts\python.exe tools\measurements\measure.py --samples 30 --output measurement-results\baseline-01.json
```

No new Python packages are required beyond the app dependencies. Node imports the existing calculator configuration and pure parser functions; no npm install or browser build is required for these checks.

The harness starts its own loopback Uvicorn process on a temporary port with one worker and the noninteractive Matplotlib Agg backend. It cannot target a hosted server. It resets only that process's fictional in-memory history/settings and terminates its own process on completion. Existing running instances are unaffected. Startup and warmups are excluded from the latency summaries. There is a small free-port allocation race; startup errors are retained as failures rather than attaching to another server intentionally.

## Evidence collected

- Live OpenAPI method/path inventory, excluding documentation endpoints, grouped into root/history/settings/math-or-plot. Static operation-map keys and frontend configuration counts are separate inventories, not proof all operations work.
- Twenty independently specified known-answer cases across arithmetic, trigonometry, 2D/3D geometry, symbolic manipulation/calculus, linear algebra and statistics. Numeric comparisons use relative/absolute tolerance 1e-9; lists are checked recursively and selected symbolic forms match explicit expected strings. A narrow set of examples is not general mathematical accuracy.
- Eight invalid-input cases, plus replay payload/re-execution with changed settings, append/delete/index/clear behavior. Invalid history indexes are expected to produce a client error; existing server errors remain failed checks.
- Quadratic coordinates and returned PNG signature/size, constant function and sampled reciprocal coordinates. Does not verify browser rendering, PNG appearance, discontinuity visualization or automatic frontend error failover.
- Pure JavaScript parser checks, including malformed lists and ragged matrices. Configuration field names are compared with API-required fields; optional API inputs missing from forms are listed. This is not full UI/API migration parity.
- Repeated HTTP timings for addition, polynomial differentiation, a 20x20 identity-matrix multiplication, mean of 1,000 integers and a 500-point quadratic plot. Each workload clears history, retains one untimed warmup, then appends sample requests. Full inputs and per-request status, elapsed time, response bytes and output-validation result are retained.
- Git revision/dirty state, source SHA256 fingerprints, Python/dependency/OS/processor information. No secrets or machine environment variables are dumped.

Timing uses `time.perf_counter_ns` around HTTP send/receive and includes response consumption, not client JSON decoding. The standard-library client does not provide a sustained pooled-load benchmark. Successful validated samples supply median and nearest-rank p95; failed samples remain in the raw report. Plot timing combines math, rendering, encoding and HTTP serialization. No before/after speedup or production-capacity claim is supported.

## Results and failures

JSON is written even when a known-answer or validation check fails. Exit code 1 means a check, measured output validation or harness execution failed: inspect `summary`, failed `checks`, `timings`, `frontend` and `fatalError`. A failing check must not silently become a success to make the report green. The accompanying `.server.log` retains server exceptions. Results are local and ignored by Git until deliberately archived.

This adds evidence tools only. Application defects, optional UI features, multi-user history/persistence, SQL and automatic Plotly-to-PNG failover are not implemented. Repeat runs, additional calculator families/operations, browser parity, component-level plot timings and hosted measurements remain optional follow-ups.
