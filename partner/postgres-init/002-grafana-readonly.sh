#!/bin/sh
# Grafana veritabanına yalnızca okuma yetkisiyle bağlanır (grafana_ro). Panolar uygulamanın sunucusu üzerinden
# herkese açılacağı için, bir ziyaretçinin Grafana'dan SQL çalıştırması bile veriyi değiştirememeli.
# Yalnızca veritabanı ilk kurulurken çalışır; mevcut veritabanında aynı komutlar elle uygulanır (README.md, "Grafana read-only user").
set -e
: "${GRAFANA_PG_PASSWORD:?GRAFANA_PG_PASSWORD tanımlı değil}"
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" <<SQL
DO \$\$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'grafana_ro') THEN
    CREATE ROLE grafana_ro LOGIN PASSWORD '${GRAFANA_PG_PASSWORD}';
  ELSE
    ALTER ROLE grafana_ro PASSWORD '${GRAFANA_PG_PASSWORD}';
  END IF;
END \$\$;
GRANT CONNECT ON DATABASE "$POSTGRES_DB" TO grafana_ro;
GRANT USAGE ON SCHEMA public TO grafana_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO grafana_ro;
ALTER DEFAULT PRIVILEGES FOR ROLE "$POSTGRES_USER" IN SCHEMA public GRANT SELECT ON TABLES TO grafana_ro;
ALTER ROLE grafana_ro SET default_transaction_read_only = on;
SQL
