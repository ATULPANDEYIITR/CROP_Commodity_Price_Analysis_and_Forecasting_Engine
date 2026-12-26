# Deployment guide

## Deployment profile

CROP is a Streamlit application with named-user OIDC login, PostgreSQL-backed roles, and persistent investigation cases. The repository provides a Docker Compose deployment profile that starts PostgreSQL and the application together.

The deployment is not a public launch by itself. You must configure an OIDC provider, deploy behind an HTTPS authentication-aware reverse proxy or approved access gateway, and supply real secrets outside Git.

## 1. Prepare configuration

Copy the environment example:

~~~bash
cp .env.example .env
~~~

Generate two separate URL-safe passwords:

~~~bash
openssl rand -hex 32
openssl rand -hex 32
~~~

Set POSTGRES_OWNER_PASSWORD and CROP_APP_PASSWORD in .env with different values. Set CROP_BOOTSTRAP_ADMIN_EMAIL to the exact verified email address of the initial administrator. Keep CROP_ENV=production and CROP_AUTH_MODE=oidc.

Create OIDC secrets:

~~~bash
cp .streamlit/secrets.example.toml .streamlit/secrets.toml
~~~

Configure the OIDC client ID, client secret, discovery URL, redirect URI, and a strong cookie_secret in .streamlit/secrets.toml. Register the exact redirect URI with the identity provider. See [the authentication and cases guide](authentication-and-cases.md).

Both .env and .streamlit/secrets.toml are excluded from Git. The Docker build context excludes the live secrets file and Compose mounts it read-only.

## 2. Start PostgreSQL and CROP

Requirements:

- Docker Engine or Docker Desktop with Docker Compose v2.
- A free host TCP port 8501.
- An OIDC provider and configured client credentials.
- A URL-safe PostgreSQL owner password and a separate application password.

Build and start:

~~~bash
docker compose up --build --detach
~~~

Inspect services and logs:

~~~bash
docker compose ps
docker compose logs --follow crop-engine
docker compose logs --follow db
~~~

Open the application at:

~~~text
http://127.0.0.1:8501
~~~

The first successful sign-in for CROP_BOOTSTRAP_ADMIN_EMAIL creates the initial admin account. After that, the administrator provisions named users in the Investigation Case Management page.

## 3. Container and database security

The application container:

- Runs as UID/GID 10001, not root.
- Uses a read-only root filesystem and a small writable /tmp.
- Drops Linux capabilities and enables no-new-privileges.
- Binds to host localhost only by default.
- Waits for PostgreSQL health, runs Alembic in a separate one-shot migrator container using `crop_owner`, then starts Streamlit with only the restricted `crop_app` connection.
- Uses crop_app for runtime PostgreSQL access.

The PostgreSQL container uses crop_owner for database initialization. A database initialization script creates crop_app as a separate login role. A short-lived `migrate` service receives the crop_owner URL and applies Alembic upgrades. The long-running `crop-engine` service receives only the crop_app URL; the migration credential is not in its environment. The migration grants schema usage and table DML to crop_app; it does not grant that runtime account schema ownership or migration privileges.

The database port is not published on the host. A named Docker volume, crop_postgres_data, persists PostgreSQL data between container replacements.

If you change the database initialization script or database passwords after the named volume has already been initialized, PostgreSQL will not automatically recreate roles or rotate stored credentials. Apply password/role changes through a controlled database administration procedure.

## 4. Remote production ingress

Do not expose port 8501 directly to the public internet. For remote use, place a maintained HTTPS reverse proxy or identity-aware access gateway in front of the localhost-bound Compose service.

Configure the gateway to:

- Require authentication before forwarding requests.
- Terminate TLS and redirect HTTP to HTTPS.
- Preserve WebSocket upgrade traffic used by Streamlit.
- Set request-body limits consistent with the 25 MB upload limit.
- Forward client and scheme information using the proxy's documented headers.
- Apply access logs, rate limits, and host/security updates.

Streamlit CORS/XSRF protections and OIDC login are enabled, but these do not replace HTTPS, network policy, identity-provider configuration, or host monitoring.

For a hosted environment, update OIDC redirect_uri to the production URL and register the same callback URL at the provider. Do not reuse local cookie secrets or client secrets in other environments.

## 5. Database migrations

The one-shot `migrate` service uses DATABASE_URL pointed at crop_owner. The Streamlit process uses DATABASE_URL pointed at crop_app. The application role has SELECT/INSERT/UPDATE on users and cases and SELECT/INSERT on notes and audit events; it has no DELETE privilege and no access to alembic_version. To explicitly rerun or inspect migrations, use the one-shot Compose migrator; the database port is intentionally not published to the host:

~~~bash
docker compose run --rm migrate
docker compose run --rm migrate python -m alembic current
docker compose run --rm migrate python -m alembic check
~~~

The migrator receives the owner connection internally. Never put the owner credential into the Streamlit runtime's DATABASE_URL.

## 6. Database backup and restore

Back up PostgreSQL:

~~~bash
docker compose exec -T db pg_dump -U crop_owner -d crop_engine -Fc > crop_engine_backup.dump
~~~

Restore into a separately prepared database after validating the backup:

~~~bash
cat crop_engine_backup.dump | docker compose exec -T db pg_restore -U crop_owner -d crop_engine --clean --if-exists
~~~

Do not restore over the only live copy without a tested recovery procedure. Keep backup encryption, off-host storage, retention, and periodic restore verification under the deployment operator's control.

## 7. Local development without OIDC

For dashboard/forecasting development only:

~~~powershell
$env:CROP_ENV = "development"
$env:CROP_AUTH_MODE = "disabled"
python -m streamlit run app.py
~~~

This bypass is rejected in production and case management remains unavailable in this mode. Do not use it on a shared host, preview environment, or public network.

## 8. CI validation

GitHub Actions validates Python 3.11, 3.12, and 3.13 against a PostgreSQL 16 service. Each matrix job creates the restricted application role, applies Alembic migrations, checks migration/model consistency, executes the test suite, and verifies that the runtime account can access the migrated schema.

The container workflow builds the production image, starts the full Compose profile, verifies the non-root UID, read-only filesystem, dropped capabilities, PostgreSQL schema, restricted runtime DB identity, and Streamlit HTTP health endpoint.

A green CI run verifies the tested container and database startup path. It does not verify a particular cloud provider, DNS record, external identity provider tenant, TLS certificate, or production workload.

## 9. Stop and update

Stop the application and database containers while retaining the persistent data volume:

~~~bash
docker compose down
~~~

Pull and rebuild after updating the repository:

~~~bash
git pull
docker compose up --build --detach
~~~

Do not add --volumes to the normal shutdown command. It deletes the persistent PostgreSQL volume and all stored case/user records.

## 10. Production acceptance checklist

- [ ] Set up an organization-approved OIDC application and verified email claim.
- [ ] Register the production callback URI and set real secrets.
- [ ] Configure the bootstrap administrator email.
- [ ] Place the app behind authenticated HTTPS ingress.
- [ ] Confirm the initial administrator can sign in and provision users.
- [ ] Verify each role against the permission matrix and case visibility rules.
- [ ] Validate database backups and a restore drill.
- [ ] Configure host monitoring, log retention, and database availability alerts.
- [ ] Agree case-data retention and evidence-reference policies.
- [ ] Record release image digest and rollback owner.

Until these environment-specific checks are completed, treat this as a deployment-ready application package, not as a completed public production launch.
