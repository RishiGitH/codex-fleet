# Development

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
```

## Checks

```bash
make local-check
make package-smoke
```

Use `make release-check` before publishing or opening a release PR.

## Principles

- Keep Plane fork changes shallow and rebaseable.
- Keep deterministic state transitions in daemon code, not prompts.
- Keep UI actions behind the loopback Codex Fleet API.
- Add tests for behavior changes.
- Update docs when workflow, install, security, or packaging behavior changes.

## Useful Paths

- `src/codex_fleet/`: Python package and CLI.
- `apps/plane/`: Plane fork, AGPL-3.0.
- `patches/`: branded Plane patch boundary.
- `docs/`: public and maintainer docs.
- `.agents/skills/`: project-local agent skills.
