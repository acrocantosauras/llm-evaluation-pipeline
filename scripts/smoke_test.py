#!/usr/bin/env python3
"""End-to-end smoke test for a running deployment (stdlib only).

Exercises: health/readiness, admin-protected bootstrap, API-key auth, a sync
evaluation, an async batch processed by the worker, quality-gate execution,
baseline creation, regression detection, and (optionally) the dashboard proxy,
Prometheus scraping and Grafana.

Configuration (environment variables):
  API_URL              default http://127.0.0.1:8000
  ADMIN_API_TOKEN      required - same value the API was started with
  JOB_TIMEOUT          seconds to wait for the worker (default 600; first run
                       downloads ML models)
  DASHBOARD_URL        optional, e.g. http://127.0.0.1:3000
  DASHBOARD_USER / DASHBOARD_PASSWORD   required if DASHBOARD_URL is set
  PROMETHEUS_URL       optional, e.g. http://127.0.0.1:9090
  GRAFANA_URL          optional, e.g. http://127.0.0.1:3001
  GRAFANA_USER / GRAFANA_PASSWORD       required if GRAFANA_URL is set

Exit code 0 only if every executed check passed. Secrets are never printed.
"""

from __future__ import annotations

import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request

API = os.environ.get("API_URL", "http://127.0.0.1:8000").rstrip("/")
ADMIN = os.environ.get("ADMIN_API_TOKEN", "")
JOB_TIMEOUT = float(os.environ.get("JOB_TIMEOUT", "600"))

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    results.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""), flush=True)
    return ok


def http(method: str, url: str, body=None, headers=None, timeout: float = 30.0):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            status = resp.status
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        status = exc.code
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
        # Transient network failure (e.g. timeout while a service is busy loading
        # models): report status 0 so callers retry/poll instead of crashing.
        return 0, {"error": type(exc).__name__}
    try:
        return status, json.loads(raw) if raw else None
    except ValueError:
        return status, raw.decode(errors="replace")


def basic(user: str, pw: str) -> dict:
    return {"Authorization": "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode()}


CONTEXT = [{"id": "c1", "text": "Ibuprofen can cause stomach upset, nausea and dizziness. It is an NSAID."}]
GOOD = {
    "conversation": {
        "question": "What are the side effects of ibuprofen?",
        "model_response": "Ibuprofen can cause stomach upset, nausea and dizziness.",
        "input_tokens": 40,
        "output_tokens": 15,
    },
    "context": CONTEXT,
}
BAD = {
    "conversation": {
        "question": "What are the side effects of ibuprofen?",
        "model_response": "The Eiffel Tower was completed in Paris in 1889 by a team of French engineers.",
        "input_tokens": 40,
        "output_tokens": 15,
    },
    "context": CONTEXT,
}


def core_flow() -> dict | None:
    s, body = http("GET", f"{API}/health")
    check("API /health", s == 200 and body == {"status": "healthy"}, f"status={s}")
    s, body = http("GET", f"{API}/ready")
    check("API /ready (database)", s == 200 and body.get("database") == "connected", f"status={s}")

    s, _ = http("GET", f"{API}/api/v1/runs")
    check("Unauthenticated request rejected (401)", s == 401, f"status={s}")
    s, _ = http("POST", f"{API}/api/v1/projects", {"name": "x"})
    check("Admin endpoint without token rejected", s in (401, 503), f"status={s}")
    s, _ = http("POST", f"{API}/api/v1/projects", {"name": "x"}, {"X-Admin-Token": "wrong-token"})
    check("Admin endpoint with wrong token rejected", s in (401, 503), f"status={s}")

    adm = {"X-Admin-Token": ADMIN}
    s, proj = http("POST", f"{API}/api/v1/projects", {"name": f"smoke-{int(time.time())}"}, adm)
    if not check("Create project (admin token)", s == 201, f"status={s}"):
        return None
    s, key = http("POST", f"{API}/api/v1/projects/{proj['id']}/api-keys", {"name": "smoke"}, adm)
    if not check("Create project API key", s == 201 and key.get("key"), f"status={s}"):
        return None
    h = {"X-API-Key": key["key"]}

    s, _ = http("GET", f"{API}/api/v1/runs", headers=h)
    check("API key authenticates", s == 200, f"status={s}")

    s, prof = http("GET", f"{API}/api/v1/profiles", headers=h)
    check("List profiles", s == 200, f"status={s}")

    # --- Sync evaluation -------------------------------------------------
    s, good = http("POST", f"{API}/api/v1/evaluations", GOOD, h, timeout=300)
    ok = s == 201 and isinstance(good, dict) and 0.0 <= (good["results"].get("relevance") or -1) <= 1.0
    check("Sync evaluation returns valid relevance in [0,1]", ok, f"status={s}")
    if not ok:
        return None
    check(
        "Hallucination report present",
        isinstance(good["results"].get("hallucination"), dict)
        and 0 <= good["results"]["hallucination"]["fraction_supported"] <= 1,
    )
    s, bad = http("POST", f"{API}/api/v1/evaluations", BAD, h, timeout=300)
    check("Sync evaluation of off-topic answer", s == 201, f"status={s}")
    if s == 201:
        check(
            "Off-topic answer scores lower relevance than grounded answer",
            bad["results"]["relevance"] < good["results"]["relevance"],
            f"good={good['results']['relevance']:.3f} bad={bad['results']['relevance']:.3f}",
        )

    # --- Baseline + regression detection --------------------------------
    s, base = http("POST", f"{API}/api/v1/baselines?run_id={good['run_id']}", {"name": "smoke-baseline"}, h)
    check("Create baseline from run", s == 201, f"status={s}")
    if s == 201 and bad and "run_id" in bad:
        s, cmp_same = http("GET", f"{API}/api/v1/runs/{good['run_id']}/compare/{base['baseline_id']}", headers=h)
        check(
            "Compare run to its own baseline: no regressions", s == 200 and not cmp_same["regressions"], f"status={s}"
        )
        s, cmp_bad = http("GET", f"{API}/api/v1/runs/{bad['run_id']}/compare/{base['baseline_id']}", headers=h)
        check(
            "Regression detected for degraded run",
            s == 200 and len(cmp_bad["regressions"]) > 0,
            f"status={s} overall={cmp_bad.get('overall') if isinstance(cmp_bad, dict) else None}",
        )

    # --- Async batch via worker + quality gate --------------------------
    s, gate = http(
        "POST",
        f"{API}/api/v1/quality-gates",
        {
            "name": "smoke-gate",
            "thresholds": {"relevance": {"min": 0.0}, "hallucination_fraction_unsupported": {"max": 1.0}},
        },
        h,
    )
    check("Create quality gate", s == 201, f"status={s}")
    strict_s, strict = http(
        "POST",
        f"{API}/api/v1/quality-gates",
        {"name": "smoke-strict", "thresholds": {"relevance": {"min": 1.01}}},
        h,
    )
    items = [GOOD, GOOD]
    s, job = http(
        "POST",
        f"{API}/api/v1/evaluations/async",
        {"items": items, "quality_gate_id": gate["gate_id"] if s == 201 else None},
        h,
    )
    if not check("Submit async job (202)", s == 202, f"status={s}"):
        return {"headers": h}
    deadline = time.time() + JOB_TIMEOUT
    status = None
    while time.time() < deadline:
        s, j = http("GET", f"{API}/api/v1/jobs/{job['job_id']}", headers=h)
        status = j.get("status") if isinstance(j, dict) else None
        if status in ("completed", "failed", "cancelled"):
            break
        time.sleep(3)
    check("Worker processed job to completion", status == "completed", f"final status={status}")
    if status == "completed":
        prog = j.get("progress") or {}
        check("All batch items succeeded", prog.get("completed") == len(items) and prog.get("failed") == 0, str(prog))
        s, qg = http("GET", f"{API}/api/v1/jobs/{job['job_id']}/quality-gate", headers=h)
        check(
            "Quality gate evaluated for job (lenient gate passes)",
            s == 200 and qg.get("status") == "pass",
            f"status={s} {qg}",
        )
        if strict_s == 201:
            s, job2 = http(
                "POST", f"{API}/api/v1/evaluations/async", {"items": [GOOD], "quality_gate_id": strict["gate_id"]}, h
            )
            deadline = time.time() + JOB_TIMEOUT
            st2 = None
            while s == 202 and time.time() < deadline:
                _, j2 = http("GET", f"{API}/api/v1/jobs/{job2['job_id']}", headers=h)
                st2 = j2.get("status")
                if st2 in ("completed", "failed", "cancelled"):
                    break
                time.sleep(3)
            if st2 == "completed":
                s, qg2 = http("GET", f"{API}/api/v1/jobs/{job2['job_id']}/quality-gate", headers=h)
                check("Quality gate fails for impossible threshold", s == 200 and qg2.get("status") == "fail", f"{qg2}")
            else:
                check("Second async job completed", False, f"status={st2}")
    return {"headers": h, "key": key["key"]}


def dashboard_flow(key: str | None):
    url = os.environ["DASHBOARD_URL"].rstrip("/")
    user, pw = os.environ.get("DASHBOARD_USER", ""), os.environ.get("DASHBOARD_PASSWORD", "")
    s, _ = http("GET", f"{url}/healthz")
    check("Dashboard /healthz open", s == 200, f"status={s}")
    s, _ = http("GET", f"{url}/")
    check("Dashboard requires credentials (401)", s == 401, f"status={s}")
    s, body = http("GET", f"{url}/", headers=basic(user, pw))
    check("Dashboard serves index with credentials", s == 200 and "<html" in str(body).lower(), f"status={s}")
    s, body = http("GET", f"{url}/api/v1/runs", headers=basic(user, pw))
    check(
        "Dashboard proxy -> API returns runs (needs EVAL_API_KEY configured)",
        s == 200 and isinstance(body, dict) and "runs" in body,
        f"status={s}",
    )


def prometheus_flow():
    url = os.environ["PROMETHEUS_URL"].rstrip("/")
    deadline = time.time() + 90
    up: dict[str, str] = {}
    while time.time() < deadline:
        s, body = http("GET", f"{url}/api/v1/targets")
        if s == 200:
            up = {t["labels"]["job"]: t["health"] for t in body["data"]["activeTargets"]}
            if up and all(v == "up" for v in up.values()):
                break
        time.sleep(5)
    check(
        "Prometheus targets api+worker UP",
        up.get("llm-eval-api") == "up" and up.get("llm-eval-worker") == "up",
        str(up),
    )
    for q in ("llm_eval_api_requests_total", "llm_eval_jobs_completed_total"):
        s, body = http("GET", f"{url}/api/v1/query?query={q}")
        has = s == 200 and len(body["data"]["result"]) > 0
        check(f"Prometheus has series {q}", has)


def grafana_flow():
    url = os.environ["GRAFANA_URL"].rstrip("/")
    s, body = http("GET", f"{url}/api/health")
    check("Grafana /api/health", s == 200 and body.get("database") == "ok", f"status={s}")
    s, _ = http("GET", f"{url}/api/datasources")
    check("Grafana API requires login", s in (401, 403), f"status={s}")
    h = basic(os.environ.get("GRAFANA_USER", "admin"), os.environ.get("GRAFANA_PASSWORD", ""))
    s, ds = http("GET", f"{url}/api/datasources", headers=h)
    check(
        "Grafana Prometheus datasource provisioned",
        s == 200 and any(d["type"] == "prometheus" for d in ds),
        f"status={s}",
    )
    s, found = http("GET", f"{url}/api/search?query=LLM", headers=h)
    check("Grafana dashboard provisioned", s == 200 and len(found) > 0, f"status={s}")


def main() -> int:
    if not ADMIN:
        print("ADMIN_API_TOKEN is required", file=sys.stderr)
        return 2
    ctx = core_flow()
    if os.environ.get("DASHBOARD_URL"):
        dashboard_flow(ctx.get("key") if ctx else None)
    if os.environ.get("PROMETHEUS_URL"):
        prometheus_flow()
    if os.environ.get("GRAFANA_URL"):
        grafana_flow()
    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
