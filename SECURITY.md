# Security Policy

Codex Fleet runs local automation against real repositories. Please report
security issues privately.

## Supported Versions

Security fixes target the latest `main` branch until versioned public releases
exist.

## Reporting

Do not open a public issue for a vulnerability. Email or privately contact the
maintainers listed by the repository owner. Include:

- affected version or commit;
- reproduction steps;
- impact;
- whether secrets, filesystem access, Docker, or Plane/Codex tokens are involved.

## Security Boundaries

- The local API binds to loopback by default.
- The Plane UI must call the Codex Fleet API and must not shell out directly.
- Secrets must not be printed in logs, Plane comments, or docs.
- Workspace paths must be validated before filesystem operations.
- Docker mounts must stay narrow and project-scoped.

See [docs/security.md](docs/security.md) for engineering notes.
