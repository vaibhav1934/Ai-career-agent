"""Verify readiness TLS behavior against the isolated synthetic TLS database."""

import os
import socket

import main
from core import database
from sqlalchemy.exc import SQLAlchemyError


def main_probe() -> None:
    check = main.ReadinessCheck(main.engine)
    original = database.resolve_for_readiness
    try:
        check._query()
        with main.engine.connect() as connection:
            assert connection.exec_driver_sql(
                "SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()"
            ).scalar_one()
        print("verify_full_correct_hostname=success encrypted=true", flush=True)

        main.engine.dispose()
        address = socket.getaddrinfo(
            os.environ["DATABASE_HOST"], 5432, family=socket.AF_INET, type=socket.SOCK_STREAM
        )[0][4][0]
        os.environ["PGHOSTADDR"] = address
        check._query()
        print("verify_full_inherited_hostaddr=success", flush=True)
        del os.environ["PGHOSTADDR"]

        main.engine.dispose()
        os.environ["PGTARGETSESSIONATTRS"] = "prefer-standby"
        check._query()
        print("prefer_standby_primary_fallback=success", flush=True)
        del os.environ["PGTARGETSESSIONATTRS"]

        def multiple_addresses(host: str, port: int, deadline: float) -> tuple[str, str]:
            hosts, addresses = original(host, port, deadline)
            return f"{hosts.split(',')[0]},{hosts}", f"127.0.0.2,{addresses}"

        main.engine.dispose()
        database.resolve_for_readiness = multiple_addresses
        check._query()
        print("verify_full_multiple_address_fallback=success", flush=True)

        def wrong_name(host: str, port: int, deadline: float) -> tuple[str, str]:
            hosts, addresses = original(host, port, deadline)
            return ",".join("incorrect.invalid" for _ in hosts.split(",")), addresses

        main.engine.dispose()
        database.resolve_for_readiness = wrong_name
        try:
            check._query()
        except SQLAlchemyError as error:
            message = str(error).lower()
            assert "certificate" in message and ("match" in message or "name" in message)
            print("verify_full_wrong_hostname=rejected", flush=True)
        else:
            raise AssertionError("incorrect TLS hostname was accepted")
    finally:
        database.resolve_for_readiness = original
        main.engine.dispose()


if __name__ == "__main__":
    main_probe()
