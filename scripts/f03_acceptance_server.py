"""Test-only ASGI wrapper; run only on an isolated network with synthetic data."""

import json
import threading
import time

import main
import uvicorn

records = {}
durations = []
lock = threading.Lock()
active = 0
peak = 0
started = 0
submitted = 0
original_query = main.ReadinessCheck._query
original_get = main.ReadinessCheck.get


def measured_query(self):
    global active, peak, started
    before = time.perf_counter()
    with lock:
        active += 1
        started += 1
        peak = max(peak, active)
    try:
        return original_query(self)
    finally:
        with lock:
            active -= 1
            durations.append((time.perf_counter() - before) * 1000)


def measured_get(self):
    global submitted
    previous = self.pending
    result = original_get(self)
    if result is not previous:
        submitted += 1
    return result


main.ReadinessCheck._query = measured_query
main.ReadinessCheck.get = measured_get


async def app(scope, receive, send):
    global peak, started, submitted
    if scope["type"] != "http":
        await main.app(scope, receive, send)
        return
    path = scope["path"]
    if path == "/__reset":
        records.clear()
        with lock:
            durations.clear()
            peak = active
            started = 0
            submitted = 0
        payload = b"{}"
    elif path == "/__metrics":
        with lock:
            result = {
                "records": records.copy(),
                "check_durations_ms": list(durations),
                "active": active,
                "peak": peak,
                "started": started,
                "submitted": submitted,
                "checked_out": main.engine.pool.checkedout(),
            }
        payload = json.dumps(result).encode()
    else:
        request_id = dict(scope.get("headers", [])).get(b"x-probe-id", b"").decode()
        before = time.perf_counter()
        try:
            await main.app(scope, receive, send)
        finally:
            if request_id:
                records[request_id] = (time.perf_counter() - before) * 1000
        return
    await send(
        {
            "type": "http.response.start",
            "status": 200,
            "headers": [(b"content-length", str(len(payload)).encode())],
        }
    )
    await send({"type": "http.response.body", "body": payload})


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="warning")
