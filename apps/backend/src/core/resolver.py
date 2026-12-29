import json
import os
import subprocess
import sys
from ipaddress import ip_address
from pathlib import Path
from time import monotonic

from psycopg import OperationalError

_CHILD = Path(__file__).with_name("_resolver_child.py")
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
    "LD_LIBRARY_PATH",
    "LD_PRELOAD",
    "DYLD_LIBRARY_PATH",
}


def _is_ip_address(value: str) -> bool:
    try:
        ip_address(value)
    except ValueError:
        return False
    return True


def _plan(host: str) -> list[tuple[str, str | None]]:
    """Pair each libpq host with a known address, "" for local sockets, or None for DNS.

    Mirrors libpq/psycopg 3.3 attempt planning for a host list and the PGHOSTADDR environment
    variable, so hostnames are only ever resolved inside the bounded child process.
    """
    hosts = host.split(",")
    inherited = os.environ.get("PGHOSTADDR")
    addresses = inherited.split(",") if inherited else []
    if addresses and len(addresses) != len(hosts):
        raise OperationalError("readiness resolution failed")
    plan: list[tuple[str, str | None]] = []
    for index, name in enumerate(hosts):
        address = addresses[index] if addresses else ""
        if address:
            plan.append((name, address))
        elif _is_ip_address(name):
            plan.append((name, name))
        elif not name or name.startswith(("/", "@")) or name[1:2] == ":":
            plan.append((name, ""))
        else:
            plan.append((name, None))
    return plan


def _resolve_in_child(names: list[str], port: int, deadline: float) -> list[list[str] | None]:
    environment = {
        key: value
        for key, value in os.environ.items()
        if key.upper() in _RESOLVER_ENVIRONMENT or key.upper().startswith(("LC_", "RESOLV_"))
    }
    try:
        process = subprocess.Popen(  # noqa: S603 - fixed Python child; DNS inputs use stdin
            [sys.executable, "-I", str(_CHILD)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            env=environment,
            close_fds=True,
        )
        try:
            output, _ = process.communicate(
                json.dumps({"queries": [[name, str(port)] for name in names]}),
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
        results = json.loads(output)["results"]
        if not isinstance(results, list) or len(results) != len(names):
            raise TypeError("invalid resolver output")
        for item in results:
            if item is not None and not (
                isinstance(item, list) and all(isinstance(address, str) for address in item)
            ):
                raise TypeError("invalid resolver output")
    except (ValueError, KeyError, TypeError) as error:
        raise OperationalError("readiness resolver returned invalid output") from error
    return results


def resolve_for_readiness(host: str, port: int, deadline: float) -> tuple[str, str]:
    if deadline - monotonic() <= 0:
        raise OperationalError("readiness resolution deadline exceeded")

    plan = _plan(host)
    names = list(dict.fromkeys(name for name, address in plan if address is None))
    resolved: dict[str, list[str] | None] = {}
    if names:
        resolved = dict(zip(names, _resolve_in_child(names, port, deadline), strict=True))

    hosts: list[str] = []
    addresses: list[str] = []
    for name, address in plan:
        for item in [address] if address is not None else resolved[name] or []:
            hosts.append(name)
            addresses.append(item)
    if not hosts:
        raise OperationalError("readiness resolution failed")
    return ",".join(hosts), ",".join(addresses)
