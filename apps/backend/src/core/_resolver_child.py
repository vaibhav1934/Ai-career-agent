"""Readiness DNS child process: resolve hostnames with the system resolver only.

Runs as an isolated standalone script so the readiness deadline can kill a stalled lookup
without importing the database driver.
"""

import json
import socket
import sys


def main() -> None:
    queries = json.load(sys.stdin)["queries"]
    results: list[list[str] | None] = []
    for host, port in queries:
        try:
            answers = socket.getaddrinfo(
                host, port, proto=socket.IPPROTO_TCP, type=socket.SOCK_STREAM
            )
        except OSError:
            results.append(None)
        else:
            results.append([str(answer[4][0]) for answer in answers])
    json.dump({"results": results}, sys.stdout)


if __name__ == "__main__":
    main()
