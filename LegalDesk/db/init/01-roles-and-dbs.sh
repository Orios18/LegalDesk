#!/bin/bash
# Creates the two LegalDesk roles and both databases (research R5, R11).
# legaldesk_owner owns the databases and runs migrations.
# legaldesk_app is the runtime role; it gets table grants from the migrations.
set -euo pipefail

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<-EOSQL
  CREATE ROLE legaldesk_owner LOGIN PASSWORD '${LEGALDESK_OWNER_PASSWORD}';
  CREATE ROLE legaldesk_app LOGIN PASSWORD '${LEGALDESK_APP_PASSWORD}';
  CREATE DATABASE legaldesk OWNER legaldesk_owner;
  CREATE DATABASE legaldesk_test OWNER legaldesk_owner;
  GRANT CONNECT ON DATABASE legaldesk TO legaldesk_app;
  GRANT CONNECT ON DATABASE legaldesk_test TO legaldesk_app;
EOSQL

for db in legaldesk legaldesk_test; do
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$db" <<-EOSQL
    REVOKE CREATE ON SCHEMA public FROM PUBLIC;
    ALTER SCHEMA public OWNER TO legaldesk_owner;
    GRANT USAGE ON SCHEMA public TO legaldesk_app;
EOSQL
done
