# Deployment guide

## Deployment status

The repository contains a container build and a Docker Compose deployment definition. These files make the application reproducibly buildable and runnable, but they do not create a cloud account, domain, identity provider, managed database, or public endpoint.

The application is currently a stateless Streamlit analytics workspace. Uploaded CSV files are processed in the active app session; they are not persisted in a database. The built-in demonstration dataset is synthetic.

## 1. Local Docker deployment

Requirements:

- Docker Engine or Docker Desktop with Docker Compose v2.
- Git, to clone and update the repository.
- A free TCP port 8501 on the host.

Build and start:

```bash
docker compose up --build --detach
```

Inspect health and logs:

```bash
docker compose ps
docker compose logs --follow crop-engine
```

Open the app at:

```text
http://127.0.0.1:8501
```

The Compose file binds the application to localhost only. This is intentional: it prevents an unauthenticated Streamlit service from being exposed directly on every network interface. The container runs as UID/GID 10001, uses a read-only root filesystem, drops Linux capabilities, enables no-new-privileges, and uses a small writable temporary filesystem.

Stop the application:

```bash
docker compose down
```

Update to a newer repository revision:

```bash
git pull
docker compose up --build --detach
```

No user-uploaded files or database records are stored by this container, so replacing it does not migrate application data.

## 2. Direct Docker run

To build a versioned image:

```bash
docker build --pull --tag crop-engine:1.4.0 .
```

To start it with the same core runtime restrictions as Compose:

```bash
docker run --detach \
  --name crop-engine \
  --publish 127.0.0.1:8501:8501 \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --security-opt no-new-privileges \
  --cap-drop ALL \
  crop-engine:1.4.0
```

The image includes a Docker health check at Streamlit's `/_stcore/health` endpoint. Check status with:

```bash
docker inspect --format '{{.State.Health.Status}}' crop-engine
docker logs --follow crop-engine
```

Remove the container when finished:

```bash
docker rm --force crop-engine
```

## 3. Streamlit Community Cloud

For a managed Streamlit deployment:

1. Sign in to Streamlit Community Cloud and connect the GitHub account that can read this repository.
2. Create an app from the intended repository and branch.
3. Set the application entry point to `app.py`.
4. Select Python 3.12 or another supported version in the repository's Python range.
5. Use `requirements.txt` for application dependencies.
6. Deploy and confirm that the app opens and the synthetic-data warning is visible.
7. Test a small, non-sensitive CSV before accepting operational data.

Community-hosted deployment is not a substitute for an identity and data-governance design. Verify the host's current access, privacy, resource, retention, and upload policies before using it. Do not upload confidential or regulated price datasets to a public app.

## 4. Production reverse proxy and access control

The Compose service binds to host loopback. For a remote server, place a maintained HTTPS reverse proxy or identity-aware access gateway in front of it. Configure that gateway to:

- Require authentication before forwarding requests.
- Terminate TLS and redirect HTTP to HTTPS.
- Preserve WebSocket upgrade traffic used by Streamlit.
- Set request-body limits consistent with the 25 MB CSV upload limit.
- Forward client and scheme information using the proxy's documented headers.
- Apply access logs, rate limits, and security updates at the proxy layer.

Do not change the Compose binding to `0.0.0.0:8501:8501` on an internet-facing host unless a separate access-control layer protects the service. Streamlit's CORS and XSRF settings are explicitly enabled, but they are not user authentication.

## 5. Configuration

The current application needs no API keys and has no required external service. Streamlit settings are kept in `.streamlit/config.toml`.

- Maximum uploaded CSV size: 25 MB.
- CORS: enabled.
- XSRF protection: enabled.
- Anonymous usage statistics: disabled.

If an integration is added later, inject its credentials through the hosting platform's secret manager. Do not commit `.env`, Streamlit secrets, passwords, or tokens.

## 6. CI validation

GitHub Actions validates the Python package on Python 3.11, 3.12, and 3.13. The container workflow validates Compose configuration, builds and starts the actual Compose service, verifies UID/GID 10001, confirms a read-only root filesystem and dropped Linux capabilities, and waits for the Streamlit health endpoint to respond.

A green CI run verifies the build and startup smoke test. It does not verify a particular cloud provider, TLS certificate, DNS record, identity policy, production workload, or external data feed.

## 7. Operations, backups, and rollback

The app has no server-side database or durable file store. Back up source datasets in the authoritative system from which they came; the app is not the system of record. Keep source provenance and licensing information with those source datasets.

For a release, build and retain an image tagged with the Git commit SHA. Roll back by restarting the previous known-good image tag. Check container health and application logs after either deployment or rollback.

## 8. Production acceptance checklist

- [ ] Decide the hosting provider and region.
- [ ] Establish a private HTTPS access path and verify authentication externally.
- [ ] Confirm the data owner has approved the datasets and their use.
- [ ] Verify current host resource limits against the expected data size and concurrent users.
- [ ] Run the container smoke test and dashboard upload/export checks on the target host.
- [ ] Configure monitoring and log retention without recording uploaded source rows.
- [ ] Define source-data backups and a rollback owner.
- [ ] Validate the deployment URL and access policy with intended users.

Until these environment-specific checks are completed, treat the container as a deployment-ready build artifact and the Compose configuration as a secure local deployment profile, not as a completed public production launch.
