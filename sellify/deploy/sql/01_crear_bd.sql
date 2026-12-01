-- Sellify — creación de rol y base de datos (Fase 0)
-- Ejecutar UNA vez en el VPS como superusuario de Postgres:
--
--   sudo -u postgres psql -v pass="'<contraseña-larga-aleatoria>'" -f 01_crear_bd.sql
--
-- (genera la contraseña con: openssl rand -base64 32 | tr -d '/+=')
--
-- Convive con Hatchway en el mismo cluster: rol y base propios, sin acceso
-- a otras bases, y CONNECTION LIMIT para no agotar conexiones del servidor.

\set ON_ERROR_STOP on

CREATE ROLE sellify LOGIN PASSWORD :pass CONNECTION LIMIT 10;

CREATE DATABASE sellify OWNER sellify ENCODING 'UTF8' TEMPLATE template0;

-- Nadie más (PUBLIC) puede conectarse a la base de Sellify.
REVOKE CONNECT ON DATABASE sellify FROM PUBLIC;
GRANT CONNECT ON DATABASE sellify TO sellify;

-- Tiempos de seguridad: ninguna consulta o transacción colgada de Sellify
-- puede retener locks o conexiones indefinidamente.
ALTER ROLE sellify SET statement_timeout = '10s';
ALTER ROLE sellify SET idle_in_transaction_session_timeout = '30s';
ALTER ROLE sellify SET timezone = 'UTC';

\connect sellify
-- Postgres 15+: el esquema public ya no es escribible por todos; lo hacemos explícito.
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT ALL ON SCHEMA public TO sellify;
