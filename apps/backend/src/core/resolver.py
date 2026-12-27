import json
import os
import subprocess
import sys
from ipaddress import ip_address
from pathlib import Path
from time import monotonic

from psycopg import OperationalError

_RESOLVER_ENVIRONMENT = {
    "SYSTEMROOT",
    "WINDIR",
    "SYSTEMDRIVE",
    "PATH",
    "HOME",
    "TMP",
    "TEMP",
    "TMPDIR",
    "LANG",
    "LANGUAGE",
    "LOCALDOMAIN",
    "RES_OPTIONS",
    "HOSTALIASES",
    "PGHOSTADDR",
    "LD_LIBRARY_PATH",
    "LD_PRELOAD",
    "DYLD_LIBRARY_PATH",
}


def resolve_for_readiness(host: str, port: int, deadline: float) -> tuple[str, str]:
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise OperationalError("readiness resolution deadline exceeded")

    environment = {
        key: value
        for key, value in os.environ.items()
        if key.upper() in _RESOLVER_ENVIRONMENT or key.upper().startswith(("LC_", "RESOLV_"))
    }
    try:
        process = subprocess.Popen(
            [sys.executable, "-I", str(Path(__file__))],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            env=environment,
            close_fds=True,
        )
        try:
            output, _ = process.communicate(
                json.dumps({"host": host, "port": str(port)}),
                timeout=max(0.0, deadline - monotonic()),
            )
        except subprocess.TimeoutExpired as error:
            process.kill()
            process.communicate()
            raise OperationalError("readiness resolution deadline exceeded") from error
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate()
    except OSError as error:
        raise OperationalError("readiness resolver process failed") from error

    if process.returncode:
        raise OperationalError("readiness resolution failed")
    try:
        resolved = json.loads(output)
        hosts, addresses = resolved["hosts"], resolved["addresses"]
        if not isinstance(hosts, str) or not isinstance(addresses, str):
            raise TypeError("invalid resolver output")
    except (ValueError, KeyError, TypeError) as error:
        raise OperationalError("readiness resolver returned invalid output") from error
    return hosts, addresses


def _main() -> None:
    from psycopg._conninfo_attempts import conninfo_attempts
    from psycopg._conninfo_utils import get_param
    from psycopg.abc import ConnDict

    params = json.load(sys.stdin)
    attempts = conninfo_attempts(params)

    def address(attempt: ConnDict) -> str:
        hostaddr = get_param(attempt, "hostaddr")
        if hostaddr:
            return hostaddr
        host = get_param(attempt, "host") or ""
        try:
            ip_address(host)
        except ValueError:
            return ""
        return host

    print(
        json.dumps(
            {
                "hosts": ",".join(get_param(attempt, "host") or "" for attempt in attempts),
                "addresses": ",".join(address(attempt) for attempt in attempts),
            }
        )
    )


if __name__ == "__main__":
    _main()
