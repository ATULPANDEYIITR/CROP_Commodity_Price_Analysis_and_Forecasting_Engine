# Named-user authentication, RBAC, and investigation cases

## Overview

CROP 1.5.0 uses Streamlit's native OpenID Connect (OIDC) login and PostgreSQL-backed authorization. CROP does not collect or store user passwords. The identity provider authenticates a person; PostgreSQL stores the named account, application role, enabled/disabled state, and case data.

Authentication and authorization are separate:

- OIDC establishes the external identity using the provider's issuer and subject.
- CROP requires a verified email claim and maps the identity to a pre-provisioned PostgreSQL account.
- The PostgreSQL role controls which case operations are permitted.
- The role and case visibility are enforced inside the case-service functions, not only by the Streamlit interface.

The app fails closed when OIDC or PostgreSQL is not configured. The explicit local development bypass is disabled for production and never enables case management.

## 1. Configure PostgreSQL and the bootstrap administrator

Copy the environment template:

~~~powershell
Copy-Item .env.example .env
~~~

Generate two separate URL-safe secrets. Do not use punctuation that requires URL escaping in the PostgreSQL URL:

~~~powershell
python -c "import secrets; print(secrets.token_hex(32))"
~~~

Set values in .env:

- POSTGRES_OWNER_PASSWORD: database owner password used by the database service and migrations.
- CROP_APP_PASSWORD: restricted runtime account password.
- CROP_BOOTSTRAP_ADMIN_EMAIL: the exact email returned as verified by the identity provider.
- CROP_ENV=production
- CROP_AUTH_MODE=oidc

Keep .env out of Git. The .gitignore file excludes it.

The first successful OIDC login whose verified email matches CROP_BOOTSTRAP_ADMIN_EMAIL is created as the initial administrator. Preserve this value securely. Do not set it to a shared mailbox or an address that is not controlled by the intended administrator.

## 2. Configure an OIDC provider

Create an OIDC web application in your identity provider and register the callback URL:

- Local Compose: http://localhost:8501/oauth2callback
- Hosted environment: https://YOUR-CROP-DOMAIN/oauth2callback

The exact redirect URL must match the identity provider registration. For a Google Identity example, the discovery URL is:

https://accounts.google.com/.well-known/openid-configuration

For Microsoft Entra ID or another OIDC provider, use that provider's tenant-specific discovery URL and ensure it returns the required claims.

Create the local secrets file:

~~~powershell
Copy-Item .streamlit/secrets.example.toml .streamlit/secrets.toml
~~~

Edit .streamlit/secrets.toml:

~~~toml
[auth]
redirect_uri = "http://localhost:8501/oauth2callback"
cookie_secret = "REPLACE_WITH_A_LONG_RANDOM_SECRET"
client_id = "YOUR_OIDC_CLIENT_ID"
client_secret = "YOUR_OIDC_CLIENT_SECRET"
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
~~~

The application requires these signed OIDC identity-token claims:

- iss: identity-provider issuer.
- sub: stable subject identifier from that issuer.
- email: user's email address.
- email_verified: must be boolean true.
- iat and exp: valid issued-at and expiration timestamps.

If the provider does not return a verified email claim, configure its optional claims or use an approved OIDC provider that does. CROP will not silently treat an unverified email as a named account.

Never commit .streamlit/secrets.toml. The Docker build context excludes it and Compose mounts it read-only at runtime.

## 3. Start the application

The Compose file starts PostgreSQL 16, waits for database health, and then starts the application. The container runs the Alembic migration step with the database owner account before launching Streamlit. Streamlit itself connects using the restricted crop_app database role.

~~~powershell
docker compose up --build --detach
docker compose ps
docker compose logs --follow crop-engine
~~~

Open http://127.0.0.1:8501, then sign in through the configured identity provider.

The PostgreSQL service is not published on a host port. Its named Docker volume is crop_postgres_data. The application remains bound to localhost by default; use an authenticated HTTPS reverse proxy or identity-aware gateway before remote access.

## 4. Account provisioning

Open Investigation Case Management → User administration as an administrator.

1. Enter the person's exact verified email address.
2. Enter a display name.
3. Select a role.
4. Create the pending account.
5. The person signs in through the OIDC provider.
6. CROP links the pending account to the first verified (issuer, subject) pair for that email.

There is no open self-registration. Unknown email addresses are denied. An email already linked to a different OIDC subject cannot be rebound through normal login. Disabled accounts remain in the database for audit continuity but cannot sign in.

An administrator can change roles or disable an account. CROP prevents disabling or demoting the last enabled administrator and prevents an administrator from disabling their own active account. The bootstrap administrator email can create only the first administrator; it cannot elevate an existing non-admin account or recreate a second bootstrap administrator.

## 5. Role and permission matrix

| Capability | Admin | Investigator | Reviewer | Viewer |
| --- | --- | --- | --- | --- |
| Read all cases | Yes | No | Yes | Yes |
| Read created/assigned cases | Yes | Yes | Yes | Yes |
| Create cases | Yes | Yes | No | No |
| Edit case details | All fields | Own/assigned cases | No | No |
| Change status and priority | Yes | Priority; open/in review status only | Yes | No |
| Assign investigators | Yes | No | Yes | No |
| Add investigation notes | Yes | Yes | Yes | No |
| View notes and audit history | Yes | Yes | Yes | No |
| Provision named users | Yes | No | No | No |
| Change user roles / disable accounts | Yes | No | No | No |
| Archive or restore cases | Yes | No | No | No |

Investigator visibility is limited to cases they created or are assigned. Reviewers and viewers can read the case register across the workspace; viewers cannot view investigation notes or make changes. Assignment targets must be enabled investigators.

## 6. Case lifecycle and data

Cases are assigned a generated CROP case number and have:

- Title and investigation description.
- Status: open, in_review, closed, archived.
- Priority: low, medium, high, critical.
- Optional commodity, market/mandi, price unit, incident date, and source reference.
- Tags, creator, optional investigator assignment, timestamps, and optimistic-lock version.
- Append-only case notes and case-event audit entries.

All case creation, edits, status changes, assignments, and notes are persisted in PostgreSQL. Each meaningful operation records the acting user and event details. Administrator provisioning, role changes, and account enable/disable actions are recorded in a separate user-event table. Archived cases can only be changed by administrators. Notes and audit-event rows are not editable or deletable by the runtime database role.

The current release does not store file attachments, evidence images, or uploaded source CSVs in the case database. Use source references and controlled external records for evidence until a separately reviewed attachment-storage feature is implemented.

## 7. Database migrations and database accounts

Migrations are stored in migrations/ and managed by Alembic. In the Docker Compose deployment, reapply/check them through the one-shot owner-credential migrator service:

~~~bash
docker compose run --rm migrate
docker compose run --rm migrate python -m alembic current
docker compose run --rm migrate python -m alembic check
~~~

For a standalone development database, set DATABASE_URL to a database-owner connection string and run the same Alembic commands locally. The application runtime connection must never be used for migrations.

Compose uses two PostgreSQL accounts:

- crop_owner: owns the application database and is used only by the one-shot migrate service.
- crop_app: runtime account used only by Streamlit. It can read/write user and case records and insert/read notes and audit records, but cannot delete records or alter schema objects.

The migrate service runs Alembic to completion before crop-engine starts. The Streamlit container receives only DATABASE_URL for crop_app; it never receives the owner connection string.

For database backup:

~~~bash
docker compose exec -T db pg_dump -U crop_owner -d crop_engine -Fc > crop_engine_backup.dump
~~~

Restore into a separately prepared database after validating the backup:

~~~bash
cat crop_engine_backup.dump | docker compose exec -T db pg_restore -U crop_owner -d crop_engine --clean --if-exists
~~~

Do not run a restore against the only production copy without a tested recovery procedure. Back up the database volume and verify restore drills periodically.

## 8. Local development without an OIDC provider

For forecasting/dashboard-only development, an explicit local bypass is available:

~~~powershell
$env:CROP_ENV = "development"
$env:CROP_AUTH_MODE = "disabled"
python -m streamlit run app.py
~~~

This bypass is rejected whenever CROP_ENV is not development or test. The investigation case page is unavailable while authentication is disabled. Do not expose this mode on a shared host, preview environment, or public network.

## 9. Security boundaries and operational notes

- OIDC provider tokens are verified by Streamlit's native OIDC flow; CROP separately checks issuer, subject, verified email, and token timestamps before mapping the account.
- PostgreSQL roles are checked on every case-service operation. UI visibility alone is not treated as authorization.
- The database stores no passwords or OIDC client secrets.
- The app account is separate from the database owner/migration account.
- CORS and XSRF protections remain enabled in Streamlit configuration.
- Reverse-proxy authentication, TLS, DNS, and remote access policy must be configured at the hosting layer.
- Case notes and event history are persistent records. Apply your organization's retention, access, and data-classification policies before using real investigation data.

This implementation does not claim ISO 27001, SOC 2, GDPR, or other certification. No identity provider tenant, production credentials, cloud database, public domain, or hosted public deployment is provisioned by the repository change.
