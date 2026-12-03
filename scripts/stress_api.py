"""Read-only HTTP load test for the chapter and student-library API.

Local mode creates an isolated fixture and starts a threaded WSGI server.
Remote mode requires an explicit opt-in and only reads a published scene.
No account creation, progress writes, or production data changes occur.
"""

import argparse
import http.client
import json
import math
import os
import platform
import sys
import tempfile
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
MAX_VIRTUAL_USERS = 200


def parse_users(value):
    try:
        levels = [int(item.strip()) for item in value.split(",")]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Use comma-separated integers.") from exc
    if not levels or any(level < 1 or level > MAX_VIRTUAL_USERS for level in levels):
        raise argparse.ArgumentTypeError(
            f"User levels must be between 1 and {MAX_VIRTUAL_USERS}."
        )
    return levels


def percentile(values, fraction):
    if not values:
        return None
    ordered = sorted(values)
    return round(ordered[max(0, math.ceil(len(ordered) * fraction) - 1)], 2)


def summarize(samples, elapsed):
    latencies = [sample["latency_ms"] for sample in samples]
    ok = sum(sample["ok"] for sample in samples)
    statuses = Counter(str(sample["status"]) for sample in samples)
    endpoints = {}
    for name in sorted({sample["endpoint"] for sample in samples}):
        subset = [sample for sample in samples if sample["endpoint"] == name]
        endpoint_latencies = [sample["latency_ms"] for sample in subset]
        endpoints[name] = {
            "requests": len(subset),
            "successful": sum(sample["ok"] for sample in subset),
            "p95_ms": percentile(endpoint_latencies, 0.95),
        }
    return {
        "elapsed_s": round(elapsed, 2),
        "requests": len(samples),
        "successful": ok,
        "errors": len(samples) - ok,
        "error_pct": round(100 * (len(samples) - ok) / len(samples), 2) if samples else None,
        "requests_per_s": round(len(samples) / elapsed, 2) if elapsed else None,
        "p50_ms": percentile(latencies, 0.50),
        "p95_ms": percentile(latencies, 0.95),
        "p99_ms": percentile(latencies, 0.99),
        "max_ms": round(max(latencies), 2) if latencies else None,
        "http_statuses": dict(statuses),
        "endpoints": endpoints,
    }


def request_once(base_url, scene_code, token, endpoint, connection=None):
    if endpoint == "scene":
        path = f"/api/unity/scenes/{scene_code}/"
        headers = {}
        expected_key = "qr_code"
    else:
        path = "/api/student/library/"
        headers = {"Authorization": f"Bearer {token}"}
        expected_key = "assigned_books"
    started = time.perf_counter()
    try:
        if connection is None:
            request = Request(base_url + path, headers=headers)
            with urlopen(request, timeout=8) as response:
                status = response.status
                body = response.read()
        else:
            connection.request("GET", path, headers=headers)
            response = connection.getresponse()
            status = response.status
            body = response.read()
        ok = status == 200 and expected_key in json.loads(body)
    except HTTPError as exc:
        status = exc.code
        ok = False
        exc.close()
    except URLError as exc:
        status = f"URLError: {exc.reason}"
        ok = False
    except (http.client.HTTPException, TimeoutError, OSError, ValueError) as exc:
        status = type(exc).__name__
        ok = False
    return {
        "endpoint": endpoint,
        "status": status,
        "ok": ok,
        "latency_ms": (time.perf_counter() - started) * 1000,
    }


def run_stage(
    base_url, scene_code, token, users, duration, local_port=None,
    abort_on_server_error=False,
):
    start_event = threading.Event()
    stop_event = threading.Event()
    control = {}

    def worker():
        if local_port:
            connection = http.client.HTTPConnection(
                "127.0.0.1", local_port, timeout=8
            )
        else:
            target = urlsplit(base_url)
            connection = http.client.HTTPSConnection(
                target.hostname, target.port or 443, timeout=8
            )
        start_event.wait()
        samples = []
        iteration = 0
        try:
            while time.perf_counter() < control["ends_at"] and not stop_event.is_set():
                endpoint = "library" if token and iteration % 3 == 2 else "scene"
                sample = request_once(
                    base_url, scene_code, token, endpoint, connection=connection
                )
                samples.append(sample)
                if abort_on_server_error and (
                    sample["status"] == 429
                    or isinstance(sample["status"], int) and sample["status"] >= 500
                ):
                    stop_event.set()
                if connection and not sample["ok"] and sample["status"] != 200:
                    connection.close()
                iteration += 1
        finally:
            if connection:
                connection.close()
        return samples

    with ThreadPoolExecutor(max_workers=users) as executor:
        futures = [executor.submit(worker) for _ in range(users)]
        started = time.perf_counter()
        control["ends_at"] = started + duration
        start_event.set()
        samples = [sample for future in futures for sample in future.result()]
        elapsed = time.perf_counter() - started
    result = summarize(samples, elapsed)
    result["aborted_early"] = stop_event.is_set()
    return result


def create_local_fixture():
    # Import Django only after selecting the isolated settings module.
    import django
    from django.core.management import call_command

    django.setup()
    call_command("migrate", interactive=False, verbosity=0)

    from django.utils import timezone as django_timezone
    from catalog.models import Book, Scene, StudentProfile, StudentReadingProgress
    from catalog.student_auth import issue_student_token

    books = [
        Book.objects.create(
            title=f"Libro de carga {number:02d}",
            description="Contenido de ensayo para medir la lectura de la API.",
            is_published=True,
        )
        for number in range(1, 11)
    ]
    scenes = []
    for book in books:
        for order in range(1, 6):
            scenes.append(
                Scene.objects.create(
                    book=book,
                    title=f"Capítulo {order}",
                    order=order,
                    text="Narración de ensayo. " * 20,
                )
            )
    student = StudentProfile.objects.create(full_name="Estudiante de carga")
    student.assigned_books.add(*books)
    for scene in scenes[:5]:
        StudentReadingProgress.objects.create(
            student=student, scene=scene, last_opened_at=django_timezone.now()
        )
    token, _ = issue_student_token(student)
    return scenes[0].qr_code, token


def run_local(levels, duration):
    from django.core.servers.basehttp import ThreadedWSGIServer, WSGIRequestHandler
    from django.core.wsgi import get_wsgi_application

    scene_code, token = create_local_fixture()

    class QuietHandler(WSGIRequestHandler):
        def log_message(self, format_string, *args):
            pass

    server = ThreadedWSGIServer(("127.0.0.1", 0), QuietHandler)
    server.set_app(get_wsgi_application())
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    base_url = f"http://127.0.0.1:{server.server_port}"
    try:
        for endpoint in ("scene", "library"):
            smoke = None
            connection = http.client.HTTPConnection(
                "127.0.0.1", server.server_port, timeout=8
            )
            try:
                for _ in range(30):
                    smoke = request_once(
                        base_url, scene_code, token, endpoint, connection=connection
                    )
                    if smoke["ok"]:
                        break
                    time.sleep(0.1)
            finally:
                connection.close()
            if not smoke["ok"]:
                raise RuntimeError(f"Smoke request failed: {endpoint}: {smoke['status']}")
        stages = []
        for users in levels:
            result = run_stage(
                base_url, scene_code, token, users, duration,
                local_port=server.server_port,
            )
            stages.append({"users": users, **result})
            print(
                f"{users:>3} users | {result['requests_per_s']:>7} req/s | "
                f"p95 {result['p95_ms']:>8} ms | errors {result['errors']}"
            )
        return stages
    finally:
        server.shutdown()
        server.server_close()
        server_thread.join(timeout=5)
        from django.db import connections

        connections.close_all()


def run_remote(base_url, scene_code, levels, duration, stop_p95_ms, stop_error_pct):
    base_url = base_url.rstrip("/")
    target = urlsplit(base_url)
    if (
        target.scheme != "https" or not target.hostname
        or target.path or target.query or target.fragment
    ):
        raise ValueError("Remote mode requires an HTTPS origin without a path.")
    smoke = request_once(base_url, scene_code, None, "scene")
    if not smoke["ok"]:
        raise RuntimeError(f"Remote smoke request failed: {smoke['status']}")
    stages = []
    stop_reason = None
    for users in levels:
        result = run_stage(
            base_url, scene_code, None, users, duration,
            abort_on_server_error=True,
        )
        stages.append({"users": users, **result})
        print(
            f"{users:>3} users | {result['requests_per_s']:>7} req/s | "
            f"p95 {result['p95_ms']:>8} ms | errors {result['errors']}"
        )
        if result["aborted_early"]:
            stop_reason = "HTTP 429 or server error during stage"
        elif result["error_pct"] > stop_error_pct:
            stop_reason = f"Error rate exceeded {stop_error_pct}%"
        elif result["p95_ms"] > stop_p95_ms:
            stop_reason = f"p95 latency exceeded {stop_p95_ms} ms"
        if stop_reason:
            print(f"Stopped ramp: {stop_reason}")
            break
    return stages, stop_reason


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--users", type=parse_users, default=[1, 5, 10, 20])
    parser.add_argument("--duration", type=int, default=10, help="Seconds per stage.")
    parser.add_argument("--output", type=Path, help="Write a JSON results file.")
    parser.add_argument("--base-url", help="HTTPS origin for a remote read-only test.")
    parser.add_argument("--qr-code", help="Published scene QR code for remote mode.")
    parser.add_argument(
        "--stop-p95-ms", type=float, default=1000,
        help="Stop the remote ramp after a stage exceeds this p95 latency (default: 1000 ms).",
    )
    parser.add_argument(
        "--stop-error-pct", type=float, default=1,
        help="Stop the remote ramp after a stage exceeds this error rate (default: 1%%).",
    )
    parser.add_argument(
        "--allow-remote",
        action="store_true",
        help="Explicitly permit load against a remote service.",
    )
    args = parser.parse_args()
    if args.duration < 1 or args.duration > 120:
        parser.error("--duration must be between 1 and 120 seconds.")
    if args.stop_p95_ms <= 0 or not 0 <= args.stop_error_pct <= 100:
        parser.error("Remote stop thresholds must be positive and error percent at most 100.")
    if args.base_url and (not args.allow_remote or not args.qr_code):
        parser.error("Remote mode requires --allow-remote and --qr-code.")
    if not args.base_url and (args.allow_remote or args.qr_code):
        parser.error("--allow-remote and --qr-code require --base-url.")

    result = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "mode": "remote" if args.base_url else "local_isolated",
        "target": args.base_url.rstrip("/") if args.base_url else "127.0.0.1",
        "workload": "scene GET only" if args.base_url else "2 scene GETs : 1 library GET",
        "duration_per_stage_s": args.duration,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "cpu_count": os.cpu_count(),
        "database": "remote deployment" if args.base_url else "temporary SQLite",
        "server": "remote deployment" if args.base_url else "Django threaded local WSGI",
    }
    if args.base_url:
        result["stop_conditions"] = {
            "p95_ms": args.stop_p95_ms,
            "error_pct": args.stop_error_pct,
            "immediate_on_http_429_or_5xx": True,
        }
        result["stages"], result["stop_reason"] = run_remote(
            args.base_url, args.qr_code, args.users, args.duration,
            args.stop_p95_ms, args.stop_error_pct,
        )
    else:
        with tempfile.TemporaryDirectory(prefix="bibliotecaar-load-") as directory:
            os.environ.pop("DATABASE_URL", None)
            os.environ["BIBLIOTECAAR_LOADTEST_DIR"] = directory
            os.environ["DJANGO_SETTINGS_MODULE"] = "config.loadtest_settings"
            os.chdir(ROOT)
            result["stages"] = run_local(args.users, args.duration)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"Results: {args.output}")
    else:
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError) as exc:
        print(f"Load test failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
