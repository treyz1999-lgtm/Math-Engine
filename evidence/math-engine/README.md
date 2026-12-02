# Math Engine — measurement and evidence review

December 2, 2026. Tools implemented on `feature/measurement-tools`. No application behavior changed. Collection occurred before committing the tooling; no deployment or live KB ingestion is established by this report.

## Findings

- **54 declared application method/path pairs**: 45 math/plot, six history, two settings, one root. Documentation endpoints are excluded. Declaration is not execution proof.
- **45 configured calculator forms and 120 configured operation entries**. Every configured form matches a POST route and includes the API-required field names. This does not verify every operation or complete browser parity.
- Twenty independently specified known-answer cases passed across arithmetic, trigonometry, geometry, symbolic calculus, linear algebra and statistics. Numeric comparisons use 1e-9 relative/absolute tolerance. These cover 20 distinct route/operation pairs, not the full portfolio of operations.
- **43/45 checks passed**: the two failures are recorded below. The check count includes parser, schema, plotting, history and invalid-input cases, not 45 independent mathematical algorithms.
- **150/150 measured requests returned validated successful outputs**, 30 each across five workloads. Failures in separate validation scenarios remain visible and must not be hidden behind this timing success count.
- Quadratic plot returned **500 points**, a **49,079-byte JSON response**, and a **22,822-byte decoded PNG** (30,432 base64 characters). Verified coordinates and PNG signature, not visual correctness or frontend failover.
- Constant-function and finite reciprocal sampled-coordinate checks passed. No claim that a discontinuity is drawn correctly in a browser.
- Replay returns stored endpoint/request data; re-execution honors current angle settings and appends a new history entry. Deletion shifts list indexes. This is indexed in-memory history, not a stack, database persistence or multi-user isolation.

## Local baseline timings

| Workload | Validated successes | Median ms | p95 ms |
| --- | --- | --- | --- |
| Signed-number addition | 30/30 | 0.87 | 24.31 |
| Derivative of x^3 | 30/30 | 1.39 | 23.41 |
| 20x20 identity matrix multiplied by a known matrix | 30/30 | 1.18 | 18.31 |
| Mean of integers 0–999 | 30/30 | 1.15 | 16.99 |
| Quadratic plot, 500 points plus PNG | 30/30 | 82.28 | 104.18 |

Rounded figures; raw JSON is authoritative. The tails vary substantially from the medians; do not replace p95 with a blanket sub-millisecond claim or infer a root cause from this run.

Actual loopback Uvicorn HTTP, one worker, Python 3.14.6, FastAPI 0.138.0, NumPy 2.5.0rc1, SymPy 1.14.0, Matplotlib 3.11.0, noninteractive Agg backend. Dependency versions describe the existing environment, not newly introduced dependencies. History is cleared before each workload; one untimed warmup is retained, followed by 30 sequential samples. Timing includes HTTP/response consumption and excludes client JSON decoding. Plot timing includes computation, rendering, encoding and serialization together. No deployed capacity, speedup percentage or sustained-load claim.

## Unresolved findings

1. `GET /history/999` returns HTTP 500 because the invalid index raises an untranslated exception. Record as a failed validation case. A future repair can map invalid index errors to a suitable client response across read/delete/replay paths.
2. The frontend numeric-list parser converts `1,,3` into `[1,0,3]`. The malformed-input rejection check fails. A future repair can reject blank elements rather than silently inserting zero; equivalent matrix parsing merits review.
3. The expression-evaluation form does not expose the optional API `variables` field. The domain form does not expose optional `math_set`. These are explicit UI/API scope differences, not proof of broken required-field submission.
4. Automatic Plotly-error-to-PNG switching is still not verified/implemented. Returning two representations supports the existing design story; it does not prove the browser catches rendering errors.

## Evidence and next steps

Repository evidence: `evidence/math-engine/baseline-01.json`; harness: `tools/measurements/measure.py`; frontend checks: `tools/measurements/frontend-scope.mjs`; command/definitions: `tools/measurements/README.md`.

Collection used source base `de65102397f7b62a794e574b48bf928ef258a963` with dirty=true. Raw evidence contains source fingerprints and records uncommitted tooling. Existing untracked `.ai/` and nested `Math-Engine/` folders were left intact. Do not relabel this as a clean-revision run.

- [x] Implement and execute repeatable evidence tools and bounded baseline.
- [x] Inventory routes/forms separately from executed scope.
- [x] Collect known-answer, validation, replay, plot/payload and representative latency evidence.
- [ ] Decide whether to repair the two failed cases; preserve baseline evidence before doing so.
- [ ] Review/promote qualified findings into live KB/context separately when requested.
- Optional: repeated baseline/variation, additional calculator/operation checks, browser parity, restart-state verification, plot-stage timings, image review and deployed measurements. No SQL task is needed for this project.

Useful bullet material now includes reusable configuration across 45 forms, adapting symbolic/numeric computation behind validated API contracts, replay through stored request payloads, and verified plotting representations. Keep counts tied to declared versus tested scope; metrics supplement those mechanisms rather than substitute for them.

