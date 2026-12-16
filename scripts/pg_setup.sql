-- Run from the repository root as the PostgreSQL superuser.
--   sudo -u postgres psql -X -d postgres -f scripts/pg_setup.sql
--
-- Set the new roles' passwords from an interactive psql session with
-- \password profile_store and \password profile_store_test.
-- Existing role passwords are preserved on reruns.

\set ON_ERROR_STOP on

-- ---- Application role + database -----------------------------------------
SELECT 'CREATE ROLE profile_store LOGIN'
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'profile_store')
\gexec

SELECT 'CREATE DATABASE profile_store OWNER profile_store'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'profile_store')
\gexec

-- ---- Test role + database (used by the pytest suite) ---------------------
SELECT 'CREATE ROLE profile_store_test LOGIN'
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'profile_store_test')
\gexec

SELECT 'CREATE DATABASE profile_store_test OWNER profile_store_test'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'profile_store_test')
\gexec

-- ---- Grants (idempotent) --------------------------------------------------
GRANT ALL PRIVILEGES ON DATABASE profile_store TO profile_store;
GRANT ALL PRIVILEGES ON DATABASE profile_store_test TO profile_store_test;

-- The app and test roles need to create tables and test schemas.
\connect profile_store
ALTER SCHEMA public OWNER TO profile_store;
GRANT ALL ON SCHEMA public TO profile_store;

\connect profile_store_test
ALTER SCHEMA public OWNER TO profile_store_test;
GRANT ALL ON SCHEMA public TO profile_store_test;
