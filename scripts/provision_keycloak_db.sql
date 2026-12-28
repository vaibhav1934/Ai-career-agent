\set QUIET 1
\getenv keycloak_db KEYCLOAK_DB
\getenv keycloak_user KEYCLOAK_DB_USER
\getenv keycloak_password KEYCLOAK_DB_PASSWORD
\o /dev/null

SELECT format(
    'CREATE ROLE %I LOGIN PASSWORD %L',
    :'keycloak_user',
    :'keycloak_password'
)
WHERE NOT EXISTS (
    SELECT 1 FROM pg_roles WHERE rolname = :'keycloak_user'
)
\gexec

SELECT format(
    'ALTER ROLE %I WITH LOGIN PASSWORD %L',
    :'keycloak_user',
    :'keycloak_password'
)
\gexec

SELECT format('CREATE DATABASE %I OWNER %I', :'keycloak_db', :'keycloak_user')
WHERE NOT EXISTS (
    SELECT 1 FROM pg_database WHERE datname = :'keycloak_db'
)
\gexec

SELECT format('ALTER DATABASE %I OWNER TO %I', :'keycloak_db', :'keycloak_user')
\gexec

SELECT format('REVOKE ALL ON DATABASE %I FROM PUBLIC', :'keycloak_db')
\gexec

\o
\echo 'Keycloak database role and database are ready.'
