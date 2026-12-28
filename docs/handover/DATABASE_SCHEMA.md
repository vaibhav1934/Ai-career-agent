# Database Schema

The F02 PostgreSQL container has no application schema or migrations. F02 persistence was validated with a temporary test-only sentinel table, removed after verification.

PostgreSQL 17.12 runs in a container with a Compose named volume mounted at `/var/lib/postgresql/data`. F03 introduces application schema/migrations.

F03 initialized Alembic with empty baseline revision `0c7a2f6b1d4e`. It creates no application or business tables. Migration execution is explicit and is not run at application startup.

F06 revalidated the empty baseline on an isolated migration database: upgrade twice, downgrade to base, and zero business tables. No migration or database table was added in F06. The persistent development volume remained present and was not used for migration tests.
