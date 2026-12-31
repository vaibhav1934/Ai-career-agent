import logging
import subprocess
from collections.abc import Mapping, Sequence
from threading import Lock, Thread
from time import monotonic
from typing import IO

_LOG = logging.getLogger(__name__)
_REAP_TIMEOUT = 0.25


def _close_pipe(pipe: IO[str]) -> None:
    try:
        pipe.close()
    except OSError:
        _LOG.warning("Subprocess pipe cleanup failed")


def _cleanup(process: subprocess.Popen[str]) -> None:
    try:
        process.kill()
    except OSError:
        _LOG.warning("Subprocess termination failed")
    for pipe in (process.stdin, process.stdout, process.stderr):
        if pipe is not None:
            Thread(target=_close_pipe, args=(pipe,), daemon=True).start()
    try:
        process.wait(timeout=_REAP_TIMEOUT)
    except subprocess.TimeoutExpired:
        _LOG.warning("Subprocess reaping exceeded cleanup deadline")
    except OSError:
        _LOG.warning("Subprocess reaping failed")


def run_with_deadline(
    args: Sequence[str], input_text: str, deadline: float, environment: Mapping[str, str]
) -> tuple[str, int]:
    """Run an isolated child without blocking the caller on startup or cleanup."""
    if deadline - monotonic() <= 0:
        raise TimeoutError("subprocess deadline exceeded")

    lock = Lock()
    cancelled = False
    process: subprocess.Popen[str] | None = None
    cleanup_started = False
    result: tuple[str, int] | None = None
    failure: BaseException | None = None

    def cancel() -> None:
        nonlocal cancelled, cleanup_started
        with lock:
            cancelled = True
            child = process
            start_cleanup = child is not None and not cleanup_started
            if start_cleanup:
                cleanup_started = True
        if start_cleanup and child is not None:
            Thread(target=_cleanup, args=(child,), daemon=True).start()

    def work() -> None:
        nonlocal process, result, failure
        try:
            if deadline - monotonic() <= 0:
                raise TimeoutError("subprocess deadline exceeded")
            child = subprocess.Popen(  # noqa: S603 - fixed executable and arguments at call sites
                args,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                env=environment,
                close_fds=True,
            )
            with lock:
                process = child
                was_cancelled = cancelled
            if was_cancelled:
                cancel()
                return
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise TimeoutError("subprocess deadline exceeded")
            output, _ = child.communicate(input=input_text, timeout=remaining)
            if child.returncode is None:
                raise RuntimeError("subprocess did not exit")
            result = (output, child.returncode)
        except subprocess.TimeoutExpired:
            failure = TimeoutError("subprocess deadline exceeded")
            cancel()
        except BaseException as error:  # noqa: BLE001 - propagate worker failures to the caller
            failure = error
            cancel()

    worker = Thread(target=work, daemon=True)
    worker.start()
    worker.join(timeout=max(0.0, deadline - monotonic()))
    if worker.is_alive() or monotonic() >= deadline:
        cancel()
        raise TimeoutError("subprocess deadline exceeded")
    if failure is not None:
        raise failure
    if result is None:
        raise TimeoutError("subprocess deadline exceeded")
    return result
