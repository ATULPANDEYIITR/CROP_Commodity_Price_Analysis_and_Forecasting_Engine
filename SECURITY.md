# Security policy

## Supported application version

The active development line is version 1.5.0. The project has no formal long-term-support or patch-release policy yet.

## Reporting a vulnerability

Do not post credentials, private datasets, exploit details, or unpatched vulnerability reports in public issues. Use GitHub's private vulnerability reporting or security-advisory channel when it is enabled for this repository. Otherwise contact the repository maintainer through a private channel and include:

- Affected commit or release.
- Component and deployment mode.
- Minimal reproduction steps that do not contain real customer data.
- Potential impact and any known mitigations.

## Authentication and account lifecycle

- Use the built-in OIDC login with a supported identity provider.
- CROP requires issuer, subject, email, email_verified=true, iat, and exp claims before account mapping.
- Unknown accounts are denied. Administrators must provision pending accounts by verified email before first sign-in.
- The first verified login matching CROP_BOOTSTRAP_ADMIN_EMAIL is the bootstrap administrator.
- Disable accounts rather than deleting them. The service prevents disabling or demoting the last enabled administrator.
- Do not use CROP_AUTH_MODE=disabled outside an explicitly isolated development/test environment. The application rejects that mode when CROP_ENV is production.

CROP does not store application passwords. Streamlit native OIDC handles the authentication redirect and identity cookie; CROP maps the signed identity to the role stored in PostgreSQL.

## Authorization

The case-service layer is the authorization boundary. UI controls are not relied on to protect records. Investigators can access only cases they created or are assigned. Reviewers can review all cases and assign investigators. Viewers are read-only. Administrators can manage cases and user accounts.

Review code changes to role permissions and case visibility as security-sensitive changes. Add authorization regression tests whenever permission rules change.

## Deployment requirements

- Keep the app behind HTTPS and an authenticated network path before remote exposure.
- Do not expose the unauthenticated Streamlit port directly to the public internet.
- Use the provided Docker Compose profile as a localhost-only starting point.
- Keep .env and .streamlit/secrets.toml out of Git, container build contexts, and public logs.
- Keep the database owner/migration credential separate from the restricted crop_app runtime credential.
- Apply host, Python, PostgreSQL, and dependency security updates regularly.
- Back up PostgreSQL and test restores before operating with important case records.

## Data handling

Price CSV uploads are processed in the active Streamlit session and are not persisted to PostgreSQL. Investigation cases, notes, named users, roles, and case-event history are persisted. The current release does not support case file attachments or evidence uploads.

Case notes and events may contain sensitive investigation information. Apply the organization's data classification, retention, access review, and backup policies before storing real investigation data.

CSV exports neutralize common spreadsheet formula prefixes in text cells. This is a defense for downloadable CSV files; it does not replace validation or output encoding in other contexts.

## Database and operational boundaries

The application runtime role has table DML privileges and schema usage; it is not the database owner. Alembic migrations use the database owner connection at startup. The app role is shared by the application, so row-level access restrictions are enforced in the trusted service layer rather than PostgreSQL RLS.

No file attachment store, object storage, independent audit archive, or disaster-recovery replica is provisioned by the repository.

## Scope

The repository does not claim certification or compliance with ISO 27001, SOC 2, GDPR, or other standards. No application-level password authentication, external identity-provider tenant, production credential, public hosting account, DNS, or TLS certificate is provisioned by the code change.
