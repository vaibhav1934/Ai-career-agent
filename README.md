# AI Career Agent

The repository contains the approved design baseline and staged foundation implementation. The Source of Truth governs product scope; other documents are subordinate. Never upload credentials or real candidate data.

## Local development (M01-F02)

Requirements: Docker Desktop with Docker Compose, and the pinned Node/pnpm and uv/Python toolchains for host-side checks.

1. Copy `.env.example` to `.env` and replace `POSTGRES_PASSWORD` with a local-only value. `.env` is ignored by Git.
2. Start PostgreSQL, backend and web with `docker compose up --build -d`.
3. Open the web app at `http://localhost:3000`. The backend listens at `http://localhost:8000`; database port 5432 is not published to the host.
4. Stop containers with `docker compose down`. This preserves the named PostgreSQL data volume.

F02 provides minimal service bootstraps only. Health endpoints, database session wiring and migrations are deferred to F03. PostgreSQL data is local development data; never use production credentials.
