# Architecture and operational boundaries

## Runtime components

~~~text
Browser
  |
  v
Streamlit application (app.py)
  |-- OIDC login gate and named-user context
  |-- Forecasting dashboards
  |-- Advanced Decision Intelligence page
  |-- Investigation Case Management page
  |
  +--> Streamlit native OIDC
  |      Issuer, subject, verified email, token time checks
  |
  +--> crop_engine.auth
  |      Identity-to-user mapping and pending-account activation
  |
  +--> crop_engine.permissions
  |      Role permissions and investigator case visibility
  |
  +--> crop_engine.case_service
  |      Case lifecycle, assignments, notes, optimistic locking, audit events
  |
  +--> crop_engine.database
  |      PostgreSQL engine, connection pool, session lifecycle
  |
  +--> crop_engine.data
  |      CSV parsing, canonical fields, validation, byte limit
  |
  +--> crop_engine.forecasting
  |      Resampling, baseline models, holdout evaluation, rolling-origin backtests
  |
  +--> crop_engine.analytics / market_linkage / scenarios
  |      Diagnostics, market comparisons, and transparent what-if paths
  |
  +--> crop_engine.reporting / exports
         Dataset fingerprint, JSON audit report, safe CSV serialization

PostgreSQL
  |-- users
  |-- investigation_cases
  |-- case_notes
  |-- case_events
  +-- alembic_version
~~~

The CLI in main.py and crop_engine.cli uses the same data and forecasting modules. The forecasting engine does not depend on Streamlit.

## Identity and authorization flow

1. Streamlit starts an OIDC login with the configured identity provider. Streamlit handles the OIDC state/nonce flow and provides the verified identity token claims through st.user.
2. CROP checks issuer, subject, verified email, issued-at, and expiration claims.
3. The identity is mapped to a PostgreSQL user by issuer/subject. A pending account may be linked by exact email only when the provider asserts email_verified=true.
4. Unknown identities and disabled users are denied. There is no open self-registration.
5. Each page invokes the same authentication gate. Each case-service operation independently checks the user role and case visibility.
6. Case writes, assignments, notes, and status changes create PostgreSQL case-event records. Administrator provisioning, role changes, and account enable/disable actions create user-event records. The application database role cannot update or delete case/user audit records.

OIDC authenticates the person but does not assign CROP permissions. The database role is the authorization source of truth.

## Role boundaries

- admin: all case operations, account provisioning, role changes, and account disabling.
- investigator: creates cases and reads/updates only created or assigned cases; can add notes.
- reviewer: reads all cases, changes case status/priority, assigns investigators, and adds notes.
- viewer: reads the case register only.

Investigator ownership/assignment filtering is applied in query construction and repeated for individual case reads and writes. Streamlit controls are not the authorization boundary.

## Data flow

1. The user selects synthetic demonstration data or provides a CSV.
2. The shared reader enforces dashboard byte limits, parses the CSV, maps known column aliases, validates dates and labels, requires positive finite prices, and rejects duplicate observation keys.
3. The forecasting module selects one commodity, market, and price unit, then resamples observations and compares transparent baselines.
4. Market linkage uses a complete calendar grid for lag calculations and does not forward-fill missing market prices.
5. Forecast exports pass through spreadsheet-safe CSV serialization. Audit JSON contains metadata and model outputs, not the raw uploaded table.
6. Investigation records, notes, and event history are stored in PostgreSQL. CSV upload contents are not automatically attached to a case.

## Persistence and database roles

PostgreSQL is the system of record for user accounts, case records, notes, and case-event history. A named Docker volume persists database data in the Compose deployment.

Two database accounts are used:

- crop_owner owns the database and is supplied only to the short-lived `migrate` service that runs Alembic.
- crop_app is the runtime account. It has schema usage and table DML rights but cannot create or alter database objects.

The interactive Streamlit process receives only the crop_app connection string. A separate one-shot migrator receives crop_owner; the owner credential is never injected into the Streamlit container.

Uploaded price CSV files are held in the active Streamlit session and are not persisted. Case file attachments and evidence uploads are not implemented in this release.

## Security boundaries

- Streamlit native OIDC performs login. CROP checks identity claims and maps only pre-provisioned accounts.
- User roles and case scope are enforced in Python service functions on every operation.
- PostgreSQL stores no application passwords or OIDC client secrets.
- OIDC client secrets are supplied through Streamlit secrets, not baked into the container image.
- The app uses a restricted PostgreSQL runtime account.
- The Docker app runs as a non-root UID/GID with read-only root filesystem, dropped Linux capabilities, localhost binding, and no-new-privileges.
- HTTPS, external authentication gateway policy, DNS, and remote ingress rules remain hosting-layer responsibilities.

## Forecasting interpretation

The models are transparent baselines, not a trained proprietary crop-econometric system. Auto selection uses chronological rolling-origin MAE when sufficient history exists. Holdout residual bands are empirical diagnostics, not guaranteed probabilistic prediction intervals. Market correlations and lead/lag values are descriptive, not causal. Scenario shock profiles are explicit sensitivity assumptions, not estimates of crop supply-demand elasticities or shock likelihoods.

## Scaling boundaries

The app recomputes analytics during Streamlit reruns. It is suitable for interactive exploratory datasets within its upload and compute limits. PostgreSQL stores case and identity records, but case attachments, job queues, scheduled ingestion, and multi-tenant isolation are not implemented. Before increasing concurrent users or data volume, benchmark representative workloads and add caching/background processing only when supported by measurements. No throughput or latency target has been measured by this repository.
