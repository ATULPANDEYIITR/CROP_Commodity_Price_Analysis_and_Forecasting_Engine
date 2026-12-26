#!/bin/sh
set -eu

: "${CROP_APP_PASSWORD:?CROP_APP_PASSWORD must be provided to create the least-privilege runtime role}"

psql --set=ON_ERROR_STOP=1 \
    --username "$POSTGRES_USER" \
    --dbname "$POSTGRES_DB" \
    --set=app_password="$CROP_APP_PASSWORD" \
    --set=database_name="$POSTGRES_DB" <<'SQL'
CREATE ROLE crop_app WITH LOGIN PASSWORD :'app_password';
GRANT CONNECT ON DATABASE :"database_name" TO crop_app;
GRANT USAGE ON SCHEMA public TO crop_app;
SQL
