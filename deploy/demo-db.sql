-- The dashboard's own login: it can read the simulated data, and change nothing.
CREATE ROLE grafana LOGIN PASSWORD 'read-only-demo';
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO grafana;
