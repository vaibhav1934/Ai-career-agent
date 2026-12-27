"""F03 outage timing probe using dedicated asyncio TCP connections, without HTTPX."""

import asyncio
import json
import math
import socket
import statistics
import sys
import time

REQUESTS = 80
LIMIT_MS = 3750


def stats(values):
    ordered = sorted(values)
    if not ordered:
        return None

    def percentile(value):
        return ordered[math.ceil(len(ordered) * value) - 1]

    return {
        "n": len(ordered),
        "min": round(ordered[0], 2),
        "median": round(statistics.median(ordered), 2),
        "p95": round(percentile(0.95), 2),
        "p99": round(percentile(0.99), 2),
        "max": round(ordered[-1], 2),
    }


async def response(reader):
    headers = await reader.readuntil(b"\r\n\r\n")
    lines = headers.decode("ascii").split("\r\n")
    status = int(lines[0].split()[1])
    length = next(
        int(line.split(":", 1)[1])
        for line in lines[1:]
        if line.lower().startswith("content-length:")
    )
    return status, json.loads(await reader.readexactly(length))


async def close(writer):
    writer.close()
    await asyncio.wait_for(writer.wait_closed(), 5)


async def control(address, port, path):
    reader, writer = await asyncio.wait_for(asyncio.open_connection(address, port), 10)
    try:
        writer.write(f"GET {path} HTTP/1.1\r\nHost: test\r\nConnection: close\r\n\r\n".encode())
        await writer.drain()
        return await asyncio.wait_for(response(reader), 10)
    finally:
        await close(writer)


async def run():
    host, port_arg, mode, cycle, origin = sys.argv[1:]
    if mode not in ("cold", "warm"):
        raise ValueError("mode must be cold or warm")
    port = int(port_arg)
    resolve_start = time.perf_counter()
    address = (
        await asyncio.get_running_loop().getaddrinfo(
            host, port, family=socket.AF_INET, type=socket.SOCK_STREAM
        )
    )[0][4][0]
    resolve_ms = (time.perf_counter() - resolve_start) * 1000
    conns = []
    warm_connect_ms = []
    if mode == "warm":

        async def open_and_warm():
            started = time.perf_counter()
            reader, writer = await asyncio.wait_for(asyncio.open_connection(address, port), 10)
            connected = time.perf_counter()
            writer.write(
                b"GET /health/live HTTP/1.1\r\nHost: test\r\nConnection: keep-alive\r\n\r\n"
            )
            await writer.drain()
            if await asyncio.wait_for(response(reader), 10) != (200, {"status": "ok"}):
                raise RuntimeError("warmup liveness failed")
            return (reader, writer), (connected - started) * 1000

        warmed = await asyncio.gather(*(open_and_warm() for _ in range(REQUESTS)))
        conns = [item[0] for item in warmed]
        warm_connect_ms = [item[1] for item in warmed]

    if await control(address, port, "/__reset") != (200, {}):
        raise RuntimeError("metrics reset failed")
    event = asyncio.Event()
    release = 0.0
    items = [{"id": index} for index in range(REQUESTS)]

    async def request(index):
        await event.wait()
        entered = time.perf_counter()
        writer = None
        result = items[index]
        result["schedule_ms"] = (entered - release) * 1000
        try:
            async with asyncio.timeout(15):
                connect_start = time.perf_counter()
                if mode == "cold":
                    reader, writer = await asyncio.open_connection(address, port)
                else:
                    reader, writer = conns[index]
                connected = time.perf_counter()
                result["connect_ms"] = (connected - connect_start) * 1000 if mode == "cold" else 0
                send_start = time.perf_counter()
                writer.write(
                    f"GET /health/ready HTTP/1.1\r\nHost: test\r\nX-Probe-Id: {index}\r\n"
                    "Connection: close\r\n\r\n".encode()
                )
                await writer.drain()
                result["write_ms"] = (time.perf_counter() - send_start) * 1000
                status, body = await response(reader)
                result["valid"] = status == 503 and body == {"status": "unavailable"}
                result["status"] = status
        finally:
            result["e2e_ms"] = (time.perf_counter() - release) * 1000
            if writer is not None:
                try:
                    await close(writer)
                except (OSError, TimeoutError) as error:
                    result["cleanup_error"] = type(error).__name__

    tasks = [asyncio.create_task(request(i)) for i in range(REQUESTS)]
    await asyncio.sleep(0)
    release = time.perf_counter()
    event.set()
    await asyncio.sleep(0.2)
    live_started = time.perf_counter()
    live_status, live_body = await control(address, port, "/health/live")
    live_ms = (time.perf_counter() - live_started) * 1000
    outcomes = await asyncio.gather(*tasks, return_exceptions=True)
    for item, outcome in zip(items, outcomes, strict=True):
        if isinstance(outcome, BaseException):
            item["error"] = type(outcome).__name__
    _, metrics = await control(address, port, "/__metrics")
    for _ in range(60):
        if len(metrics["records"]) == REQUESTS and metrics["active"] == 0:
            break
        await asyncio.sleep(0.05)
        _, metrics = await control(address, port, "/__metrics")

    errors = [item for item in items if "error" in item or "cleanup_error" in item]
    bad_responses = sum(not item.get("valid", False) for item in items)
    records = metrics["records"]
    matched = [item for item in items if str(item["id"]) in records]
    failures = sum(item["e2e_ms"] > LIMIT_MS for item in items)
    result = {
        "origin": origin,
        "mode": mode,
        "cycle": int(cycle),
        "requests": len(items),
        "errors": errors,
        "bad_responses": bad_responses,
        "over_3750_ms": failures,
        "batch_e2e_ms": stats([item["e2e_ms"] for item in items]),
        "schedule_ms": stats([item["schedule_ms"] for item in items]),
        "connect_ms": stats([item["connect_ms"] for item in items if "connect_ms" in item]),
        "warm_setup_connect_ms": stats(warm_connect_ms),
        "write_to_local_transport_ms": stats(
            [item["write_ms"] for item in items if "write_ms" in item]
        ),
        "server_ms": stats([records[str(item["id"])] for item in matched]),
        "db_checks_ms": stats(metrics["check_durations_ms"]),
        "client_dns_before_batch_ms": round(resolve_ms, 2),
        "client_pool_wait_ms": "not applicable: dedicated connections",
        "live_status": live_status,
        "live_ms": round(live_ms, 2),
        "checks_submitted": metrics["submitted"],
        "checks_started": metrics["started"],
        "checks_peak": metrics["peak"],
        "checks_active": metrics["active"],
        "checked_out": metrics["checked_out"],
    }
    print(json.dumps(result), flush=True)
    if (
        errors
        or bad_responses
        or live_status != 200
        or live_body != {"status": "ok"}
        or len(matched) != REQUESTS
        or metrics["peak"] != 1
        or metrics["active"] != 0
        or metrics["checked_out"] != 0
        or metrics["started"] != metrics["submitted"]
        or not metrics["check_durations_ms"]
    ):
        return 1
    return 2 if failures else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(run()))
