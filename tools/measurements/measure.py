"""Bounded loopback HTTP evidence collection; no production target option."""
from __future__ import annotations

import argparse
import ast
import base64
from collections import Counter
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import socket
import statistics
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]


def equivalent(actual, expected):
    if isinstance(expected, (float, int)) and not isinstance(expected, bool):
        # Serialized symbolic numeric results can be strings.
        try:
            return math.isclose(float(actual), expected, rel_tol=1e-9, abs_tol=1e-9)
        except (ValueError, TypeError):
            return False
    if isinstance(expected, list):
        return isinstance(actual, list) and len(actual) == len(expected) and all(
            equivalent(a, b) for a, b in zip(actual, expected))
    return actual == expected


def declared_maps():
    """Static map entries, not a claim that all operations execute correctly."""
    rows = []
    for path in sorted((ROOT / "routes").glob("*_routes.py")):
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        for node in tree.body:
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict):
                keys = [k.value for k in node.value.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)]
                if keys:
                    rows.append({"file": str(path.relative_to(ROOT)), "map": ast.unparse(node.targets[0]), "operations": keys})
    return rows


def run(args):
    output = Path(args.output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    checks, requests = [], []
    def check(name, passed, **details):
        checks.append(dict(name=name, passed=bool(passed), **details))

    def git(*parts):
        return subprocess.check_output(["git", *parts], cwd=ROOT, text=True).strip()

    # Bind a free loopback port, then start our own one-worker process.
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = dict(os.environ, MPLBACKEND="Agg", PYTHONHASHSEED="0")
    log_path = output.with_suffix(".server.log")
    report = {"schemaVersion": 1, "utc": datetime.now(timezone.utc).isoformat(),
        "environment": {"commit": git("rev-parse", "HEAD"), "dirty": bool(git("status", "--porcelain")),
            "python": sys.version, "os": platform.platform(), "processors": os.cpu_count(),
            "layer": "loopback Uvicorn HTTP; one worker; Agg plotting backend", "samplesPerWorkload": args.samples,
            "dependencies": {p: importlib.metadata.version(p) for p in ("fastapi", "uvicorn", "numpy", "sympy", "matplotlib", "pydantic")},
            "sourceSha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in [ROOT / "main.py", ROOT / "state.py", *sorted((ROOT / "routes").glob("*.py")),
                          *sorted((ROOT / "services").glob("*.py")), *sorted((ROOT / "utils").glob("*.py")),
                          *sorted((ROOT / "tools/measurements").glob("*.py")),
                          *sorted((ROOT / "tools/measurements").glob("*.mjs")),
                          ROOT / "frontend/src/features/calculator/calculatorConfig.js", ROOT / "frontend/src/utils/parsers.js"]},
        }, "checks": checks, "requests": requests,
        "limitations": ["Representative checks, not all-operation accuracy or full UI parity.",
            "Local single-worker timings, not production capacity or before/after improvement.",
            "History/settings are process-global, in-memory and not multi-user persistence.",
            "PNG signature/structure checks are not visual chart review or automatic Plotly-error failover.",
            "Request timing includes connection, response consumption and server work; excludes client JSON decoding.",
            "Plot timings combine computation and PNG encoding; component times and browser rendering are not measured."]}
    base = f"http://127.0.0.1:{port}"
    def call(path, body=None, method="POST", record=False):
        req = Request(base + path, data=None if body is None else json.dumps(body).encode(),
                      headers={"Content-Type": "application/json"}, method=method)
        start = time.perf_counter_ns()
        try:
            with urlopen(req, timeout=30) as response:
                status, raw = response.status, response.read()
        except HTTPError as error:
            status, raw = error.code, error.read()
        elapsed = (time.perf_counter_ns() - start) / 1e6
        try:
            result = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            result = {"nonJsonBody": raw[:400].decode(errors="replace")}
        row = dict(path=path, method=method, input=body, status=status, milliseconds=elapsed, responseBytes=len(raw))
        if record:
            requests.append(row)
        return status, result, row

    def case(name, path, body, expected=None, status=200):
        observed, data, row = call(path, body)
        actual = data.get("result") if isinstance(data, dict) else data
        passed = observed == status and (status != 200 or equivalent(actual, expected))
        check(name, passed, path=path, input=body, expectedStatus=status, actualStatus=observed,
              expected=expected, actual=actual if observed == 200 else data)

    proc = None
    try:
        with log_path.open("w", encoding="utf-8") as log:
            proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1",
                "--port", str(port), "--workers", "1", "--no-access-log", "--log-level", "error"], cwd=ROOT, env=env, stdout=log, stderr=log)
            deadline = time.monotonic() + 40
            while True:
                if proc.poll() is not None:
                    raise RuntimeError(f"Server exited; see {log_path}")
                try:
                    _, schema, _ = call("/openapi.json", method="GET")
                    break
                except OSError:
                    if time.monotonic() > deadline:
                        raise RuntimeError("Server startup timed out")
                    time.sleep(.1)
            routes = [{"method": method.upper(), "path": path} for path, methods in schema["paths"].items()
                      for method in methods if method in {"get", "post", "put", "patch", "delete"}]
            report["scope"] = {"declaredRoutes": routes, "declaredRouteCount": len(routes),
                "routeCategories": dict(Counter("history" if r["path"].startswith("/history") else "settings" if r["path"].startswith("/settings") else "root" if r["path"] == "/" else "mathOrPlot" for r in routes)),
                "declaredOperationMaps": declared_maps()}
            call("/settings/reset")
            call("/history/clear")
            cases = [
                ("add signed values", "/arithmetic/binary", dict(operation="add", value1=-2, value2=5), 3),
                ("divide", "/arithmetic/binary", dict(operation="divide", value1=7, value2=2), 3.5),
                ("integer power", "/arithmetic/power", dict(operation="power", base=2, exponent=10), 1024),
                ("factorial", "/arithmetic/other", dict(operation="factorial", value1=5), 120),
                ("sine degrees", "/trig/basic", dict(operation="sin", value=30), .5),
                ("right triangle", "/trig/triangle-helpers", dict(operation="hypotenuse", value1=3, value2=4), 5),
                ("square area", "/geometry-2d/single-input", dict(operation="square_area", value=3), 9),
                ("cube volume", "/geometry-3d/single-input", dict(operation="cube_volume", value=3), 27),
                ("expand polynomial", "/expressions/manipulate", dict(operation="expand", expr="(x+2)*(x-2)"), "x**2 - 4"),
                ("substitution and implicit multiplication", "/expressions/evaluate", dict(operation="evaluate", expr="2x+1", variables={"x": 3}), 7),
                ("derivative", "/expressions/calculus/derivative", dict(operation="derivative", expr="x^3", variable="x", order=1), "3*x**2"),
                ("definite integral", "/expressions/calculus/integral", dict(operation="integral", expr="x", variable="x", lower_bound=0, upper_bound=2), 2),
                ("dot product", "/linear/vector-pair", dict(operation="vector_dot_product", vector_1=[1,2,3], vector_2=[4,5,6]), 32),
                ("matrix multiply", "/linear/matrix-pair", dict(operation="matrix_multiply", matrix_1=[[1,2],[3,4]], matrix_2=[[2,0],[0,2]]), [[2,4],[6,8]]),
                ("matrix determinant", "/linear/matrix-single", dict(operation="matrix_determinant", matrix=[[1,2],[3,4]]), -2),
                ("non-square transpose", "/linear/matrix-single", dict(operation="matrix_transpose", matrix=[[1,2,3],[4,5,6]]), [[1,4],[2,5],[3,6]]),
                ("linear system known solution", "/linear/solve-system", dict(operation="solve_linear_system", coefficient_matrix=[[2,0],[0,4]], constant_vector=[6,8]), [3,2]),
                ("sample mean", "/stats/single-array", dict(operation="mean", data=[1,2,3,4]), 2.5),
                ("sample median", "/stats/single-array", dict(operation="median", data=[1,2,8,9]), 5),
                ("combinations", "/stats/combinatorics", dict(operation="combinations", total_items=5, selected_items=2), 10),
            ]
            for item in cases:
                case(*item)
            for name, path, body, expected_status in [
                ("divide by zero", "/arithmetic/binary", dict(operation="divide", value1=1, value2=0), 400),
                ("unknown operation", "/arithmetic/binary", dict(operation="missing", value1=1, value2=2), 400),
                ("missing field", "/arithmetic/binary", dict(operation="add", value1=1), 422),
                ("bad numeric type", "/arithmetic/binary", dict(operation="add", value1="oops", value2=1), 422),
                ("singular inverse", "/linear/matrix-single", dict(operation="matrix_inverse", matrix=[[1,2],[2,4]]), 400),
                ("non-square determinant", "/linear/matrix-single", dict(operation="matrix_determinant", matrix=[[1,2,3],[4,5,6]]), 400),
                ("ragged matrix", "/linear/matrix-single", dict(operation="matrix_transpose", matrix=[[1,2],[3]]), 400),
                ("empty statistics", "/stats/single-array", dict(operation="mean", data=[]), 400),
            ]:
                case(name, path, body, status=expected_status)
            call("/history/clear")
            original = dict(operation="sin", value=90)
            call("/trig/basic", original)
            status, replay, _ = call("/history/replay/0")
            check("replay returns stored request, not precomputed result", status == 200 and replay == {"endpoint": "/trig/basic", "request": original}, actual=replay)
            call("/settings/update", dict(category="general", setting="angle_mode", value="radians"))
            if status == 200 and replay.get("endpoint") == "/trig/basic":
                case("replay executes with current radians setting", replay["endpoint"], replay["request"], .8939966636005579)
            _, history, _ = call("/history/", method="GET")
            check("re-execution appends history", len(history.get("history", [])) == 2, entries=len(history.get("history", [])))
            call("/history/0", method="DELETE")
            status, entry, _ = call("/history/0", method="GET")
            check("deletion shifts indexed history", status == 200 and equivalent(entry.get("output"), .8939966636005579), actual=entry)
            status, data, _ = call("/history/999", method="GET")
            check("invalid history index returns client error", status in (400,404,422), actualStatus=status, actual=data)
            call("/history/clear")
            _, data, _ = call("/history/", method="GET")
            check("clear empties history", data == {"history": []}, actual=data)
            call("/settings/reset")
            # Fixed points/range; whole response timing includes PNG rendering.
            plot_input = dict(operation="function", expr="x^2", variable="x")
            _, plot_result, plot_row = call("/plot/function", plot_input)
            result = plot_result.get("result", {})
            coords = result.get("plot_data", {})
            xs, ys = coords.get("x", []), coords.get("y", [])
            try:
                png = base64.b64decode(result.get("png", ""), validate=True)
            except ValueError:
                png = b""
            check("quadratic plot coordinates", plot_row["status"] == 200 and len(xs) == len(ys) == 500 and equivalent(xs[0], -10) and equivalent(xs[-1], 10) and all(equivalent(y,x*x) for x,y in zip(xs,ys)), pointsReturned=len(xs))
            check("plot includes PNG representation", png.startswith(b"\x89PNG\r\n\x1a\n"), decodedPngBytes=len(png))
            report["plot"] = dict(input=plot_input, pointsRequested=500, pointsReturned=len(xs), range=[-10,10], responseBytes=plot_row["responseBytes"], pngBytes=len(png), base64Characters=len(result.get("png", "")), settings="defaults", validation="coordinates and PNG signature; no browser or visual failover test")
            for expr, name, predicate in [
                ("3", "constant function plot", lambda x,y: equivalent(y,3)),
                ("1/x", "reciprocal plot finite sampled coordinates", lambda x,y: x != 0 and math.isfinite(y) and equivalent(y,1/x)),
            ]:
                status, data, _ = call("/plot/function", dict(operation="function", expr=expr, variable="x"))
                coords = data.get("result", {}).get("plot_data", {})
                xs, ys = coords.get("x", []), coords.get("y", [])
                check(name, status == 200 and len(xs) == len(ys) == 500 and all(predicate(x,y) for x,y in zip(xs,ys)),
                      actualStatus=status, pointsReturned=len(xs), limitation="Coordinate checks only; no visual discontinuity-rendering assertion.")
            workloads = [
                ("addition", cases[0][1], cases[0][2], cases[0][3]),
                ("polynomial_derivative", cases[10][1], cases[10][2], cases[10][3]),
                ("matrix_multiply_20x20", "/linear/matrix-pair", dict(operation="matrix_multiply", matrix_1=[[int(i==j) for j in range(20)] for i in range(20)], matrix_2=[[i+j for j in range(20)] for i in range(20)]), [[i+j for j in range(20)] for i in range(20)]),
                ("mean_1000_values", "/stats/single-array", dict(operation="mean", data=list(range(1000))), 499.5),
                ("quadratic_plot_500_points", "/plot/function", plot_input, None),
            ]
            summaries = {}
            for label, path, body, expected in workloads:
                call("/history/clear")
                warm_status, _, _ = call(path, body)
                values = []
                statuses = []
                for _ in range(args.samples):
                    status, data, row = call(path, body, record=True)
                    row["workload"] = label
                    valid = status == 200 and (equivalent(data.get("result"), expected) if expected is not None else len(data.get("result", {}).get("plot_data", {}).get("x", [])) == 500)
                    row["outputValidated"] = valid
                    statuses.append(status)
                    if valid:
                        values.append(row["milliseconds"])
                ordered = sorted(values)
                summaries[label] = dict(attempts=args.samples, validatedSuccesses=len(values), failures=args.samples-len(values), warmupStatus=warm_status,
                    medianMs=statistics.median(values) if values else None,
                    p95Ms=ordered[math.ceil(.95*len(ordered))-1] if ordered else None,
                    statuses=dict(Counter(statuses)), historyPolicy="clear before workload; one retained untimed warmup; samples append history")
            report["timings"] = summaries
            # Pure JavaScript configuration/parser checks; this is not browser UI verification.
            frontend = subprocess.run(["node", str(Path(__file__).with_name("frontend-scope.mjs")), str(ROOT)], cwd=ROOT, capture_output=True, text=True)
            if frontend.returncode:
                report["frontend"] = {"error": frontend.stderr[-2000:]}
                check("frontend inventory/parser runner executes", False, error=frontend.stderr[-2000:])
            else:
                report["frontend"] = json.loads(frontend.stdout)
                for item in report["frontend"]["parserChecks"]:
                    check("frontend: " + item["name"], item["passed"], details=item)
                for form in report["frontend"]["forms"]:
                    spec = schema["paths"].get(form["endpoint"], {}).get("post", {})
                    ref = spec.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema", {}).get("$ref", "")
                    model = schema.get("components", {}).get("schemas", {}).get(ref.split("/")[-1], {})
                    form["missingRequiredFields"] = sorted(set(model.get("required", [])) - {"operation"} - set(form["fields"]))
                    form["optionalApiFieldsNotExposed"] = sorted(set(model.get("properties", {})) - set(model.get("required", [])) - set(form["fields"]))
                    form["postRouteExists"] = bool(spec)
                check("configured forms match POST routes and required field names",
                      all(f["postRouteExists"] and not f["missingRequiredFields"] for f in report["frontend"]["forms"]),
                      limitation="Schema/name check only; does not establish all-operation execution or browser parity.")
            report["summary"] = {"checks": len(checks), "passed": sum(c["passed"] for c in checks),
                "failed": sum(not c["passed"] for c in checks), "measuredRequests": len(requests),
                "validatedTimingFailures": sum(v["failures"] for v in summaries.values()),
                "testedMathRouteOperationPairs": len({(c[1],c[2]["operation"]) for c in cases})}
    except Exception as error:
        report["fatalError"] = repr(error)
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill(); proc.wait()
        output.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps({"output": str(output), "summary": report.get("summary"), "fatalError": report.get("fatalError")}, indent=2))
    return 1 if report.get("fatalError") or any(not c["passed"] for c in checks) or report.get("summary", {}).get("validatedTimingFailures") else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=30)
    parser.add_argument("--output", default="measurement-results/baseline-01.json")
    args = parser.parse_args()
    if not 2 <= args.samples <= 200:
        parser.error("--samples must be 2..200")
    raise SystemExit(run(args))
