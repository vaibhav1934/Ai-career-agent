import os
import subprocess
import sys
from pathlib import Path

import pytest
from db_safety import require_test_database_name


@pytest.mark.parametrize("name", [None, "", "career_agent", "career_agent_pytest_other"])
def test_unsafe_database_name_stops_pytest_before_collection(name: str | None) -> None:
    env = os.environ.copy()
    if name is None:
        env.pop("DATABASE_NAME", None)
    else:
        env["DATABASE_NAME"] = name
    test = Path(__file__).with_name("test_identity_service.py")
    result = subprocess.run(  # noqa: S603 - fixed pytest child verifies the collection guard
        [
            sys.executable,
            "-m",
            "pytest",
            f"{test}::test_concurrent_first_login_creates_one_identity",
            "-q",
            "-p",
            "no:cacheprovider",
        ],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 4
    assert "DATABASE_NAME must be explicitly set to a name ending in _pytest" in result.stderr
    assert "1 passed" not in result.stdout


def test_database_guard_rejects_resolved_name_mismatch(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_NAME", "isolated_pytest")
    assert require_test_database_name("isolated_pytest") == "isolated_pytest"
    with pytest.raises(ValueError, match="Resolved database name"):
        require_test_database_name("other_pytest")
