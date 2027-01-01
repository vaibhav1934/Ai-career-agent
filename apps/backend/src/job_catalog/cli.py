import argparse
import json
import sys
from uuid import UUID

from core.config import get_settings
from core.database import create_database_engine, session_factory
from core.observability import configure_logging
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from job_catalog.egress import EgressFailure
from job_catalog.repository import CatalogConflict, SourceNotPermitted
from job_catalog.service import CatalogService


def _manual_fallback() -> int:
    print(
        json.dumps(
            {
                "status": "manual_fallback",
                "message": "Ingestion failed; use the approved manual source-page fallback.",
            }
        ),
        file=sys.stderr,
    )
    return 1


def main() -> int:
    configure_logging()
    parser = argparse.ArgumentParser(description="Ingest one registered and approved job source.")
    parser.add_argument("source_id", type=UUID)
    args = parser.parse_args()
    try:
        engine = create_database_engine(get_settings())
    except ValidationError:
        return _manual_fallback()
    try:
        result = CatalogService(session_factory(engine)).ingest_greenhouse(args.source_id)
    except (EgressFailure, CatalogConflict, SourceNotPermitted, SQLAlchemyError):
        return _manual_fallback()
    finally:
        engine.dispose()
    print(
        json.dumps(
            {
                "processed_count": result.processed_count,
                "rejected_url_count": result.rejected_url_count,
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
