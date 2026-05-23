# Contributing to Codex Fleet

Thanks for helping build Codex Fleet.

## Start Here

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
make local-check
```

For the product flow, also read:

- [docs/concepts.md](docs/concepts.md)
- [docs/workflow.md](docs/workflow.md)
- [docs/development.md](docs/development.md)
- [docs/license-boundary.md](docs/license-boundary.md)

## Pull Request Checklist

Before opening a PR, run:

```bash
ruff check .
mypy src/codex_fleet
pytest
python -m codex_fleet doctor --repo .
python -m codex_fleet budget --repo .
scripts/check-license-boundary
```

Run `make package-smoke` when touching packaging, the CLI, or install docs.

## Contribution Style

- Keep PRs focused.
- Add tests for behavior changes.
- Update docs when changing user-facing behavior, install flow, security policy,
  state transitions, or architecture.
- Keep the Plane fork shallow and rebaseable.
- Do not vendor large upstream projects unless an architecture decision approves
  it.

## License Boundary

Codex Fleet original code is source-available. Plane-derived code under
`apps/plane/` is AGPL-3.0. Do not relicense Plane files or add noncommercial
restrictions to them.

## Architecture Decisions

For major choices, add a short file in `docs/decisions/`:

```markdown
# Decision: short title

## Context

## Decision

## Consequences
```
