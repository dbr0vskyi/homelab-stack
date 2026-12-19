-- Runs once, when the Postgres data volume is first created.
-- The database and its owner come from POSTGRES_DB and POSTGRES_USER.
DO $$
BEGIN
    EXECUTE format('ALTER DATABASE %I SET timezone TO %L', current_database(), 'Europe/Warsaw');
    RAISE NOTICE 'PostgreSQL initialized for the homelab stack';
END $$;
