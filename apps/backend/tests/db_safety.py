import os


def require_test_database_name(configured_name: str | None = None) -> str:
    name = os.environ.get("DATABASE_NAME")
    if not name or not name.endswith("_pytest"):
        raise ValueError("DATABASE_NAME must be explicitly set to a name ending in _pytest")
    if configured_name is not None and configured_name != name:
        raise ValueError("Resolved database name does not match explicit DATABASE_NAME")
    return name


if __name__ == "__main__":
    try:
        require_test_database_name()
    except ValueError as error:
        raise SystemExit(str(error)) from error
