# Security policy

## Supported application version

The active development line is version 1.4.0. The project has no formal long-term-support or patch-release policy yet.

## Reporting a vulnerability

Do not post credentials, private datasets, exploit details, or unpatched vulnerability reports in public issues. Use GitHub's private vulnerability reporting or security-advisory channel when it is enabled for this repository. Otherwise contact the repository maintainer through a private channel and include:

- Affected commit or release.
- Component and deployment mode.
- Minimal reproduction steps that do not contain real customer data.
- Potential impact and any known mitigations.

## Deployment requirements

- Keep the app behind authentication and HTTPS before exposing it to a remote network.
- Do not expose the unauthenticated Streamlit port directly to the public internet.
- Use the provided Docker Compose profile as a local, loopback-only starting point.
- Keep uploaded data and credentials out of Git, container build contexts, and public logs.
- Use the current host's secret manager for credentials if integrations are added.
- Apply host, Python, and dependency security updates regularly.

## Data handling

The application does not persist uploaded CSV files to a database. Uploaded data is processed in the active Streamlit session and may be present in process memory while the session is active. Users must verify that they are authorized to process each dataset and must not upload confidential or regulated information to an unapproved deployment.

CSV exports neutralize common spreadsheet formula prefixes in text cells. This is a defense for downloadable CSV files; it does not replace validation or output encoding in other contexts.

## Scope

The repository does not claim certification or compliance with ISO 27001, SOC 2, GDPR, or other standards. No application-level user authentication, role-based access control, database encryption, or audit event store is currently implemented.
