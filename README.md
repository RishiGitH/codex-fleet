<p align="center">
  <img src="assets/brand/codex-fleet-logo.svg" alt="Codex Fleet logo" width="96">
</p>

<h1 align="center">codex-fleet</h1>

<p align="center">
  Local control plane for Codex agent fleets.
</p>

<p align="center">
  <a href="https://github.com/RishiGitH/codex-fleet/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/RishiGitH/codex-fleet/ci.yml?branch=main"></a>
  <a href="LICENSE.md"><img alt="License" src="https://img.shields.io/badge/license-source--available-blue"></a>
  <a href="pyproject.toml"><img alt="Python" src="https://img.shields.io/badge/python-3.11%2B-3776AB"></a>
  <a href="package.json"><img alt="Node" src="https://img.shields.io/badge/node-18%2B-5FA04E"></a>
</p>

Codex Fleet gives a repo a local issue-board workflow for agentic coding. You
create a work item, Codex Fleet runs Codex agents in isolated git workspaces,
posts proof back to the board, and waits for a human to move the root task to
`Merge`.

The core loop is intentionally small:

```text
Plane work item -> Codex agent run -> browser/CLI proof -> Needs Human Input -> Merge
```

## Quickstart

```bash
git clone https://github.com/RishiGitH/codex-fleet.git
cd codex-fleet
make up
```

Or launch it from another repo:

```bash
npx github:RishiGitH/codex-fleet up
```

The first run starts a local self-hosted Plane stack when possible, installs the
branded Codex Fleet Plane UI, starts the loopback Codex Fleet API, and opens the
browser. Real agent runs require the local `codex` CLI to be installed and logged
in.

If something is missing, run:

```bash
python -m codex_fleet doctor --repo .
```

## What You Get

- A local Plane board branded for Codex Fleet.
- Root tasks that own branch/worktree state.
- Agent child tasks for planning, implementation, and review.
- Browser proof with preview, screenshots, and Playwright video when a runnable
  target is detected.
- A human approval state before merge or delivery.
- Local-first defaults: no cloud dependency, no deploy by default, no hidden shell
  execution from the UI.

## Install Options

| Path | Use when |
| --- | --- |
| `make up` | You cloned the repo and want the full local dev experience. |
| `npx github:RishiGitH/codex-fleet up` | You want the launcher to create a tool venv inside your target repo. |
| `pipx install ...` / `uv tool install ...` | Future packaged releases after the source-available package metadata is verified. |

See [docs/install.md](docs/install.md) for prerequisites and troubleshooting.

## Documentation

- [Quickstart](docs/quickstart.md)
- [Install](docs/install.md)
- [Concepts](docs/concepts.md)
- [Workflow](docs/workflow.md)
- [Configuration](docs/configuration.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Development](docs/development.md)
- [Releasing](docs/releasing.md)
- [Public launch checklist](docs/public-launch-checklist.md)
- [Security](docs/security.md)
- [License boundary](docs/license-boundary.md)

## Architecture

Codex Fleet runs three local surfaces:

- `codex-fleet-api`: loopback-only API for project setup, run controls, artifacts,
  and daemon state.
- `plane-api`: local Plane API and data.
- `plane-web`: shallow branded Plane fork with Codex Fleet controls.

Plane never shells out directly. It calls the local Codex Fleet API; the daemon
owns worktrees, Codex execution, comments, and deterministic state transitions.

More detail lives in [docs/architecture.md](docs/architecture.md) and
[docs/plane-fork.md](docs/plane-fork.md).

## Development

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
make local-check
```

Useful commands:

```bash
make up
make down
make demo
make package-smoke
make release-check
codex-fleet logs --repo .
codex-fleet api --repo .
```

## Contributing

Contributions are welcome. Start with [CONTRIBUTING.md](CONTRIBUTING.md),
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and
[docs/development.md](docs/development.md).

Good first contributions are small docs fixes, doctor checks, install
improvements, and focused tests around state transitions.

## License

Codex Fleet original code and docs are source-available under the
[Codex Fleet Source Available License v1.0](LICENSE.md). It is free for
individuals, education, research, evaluation, noncommercial use, and
organizations below USD $1,000,000 annual recurring revenue or equivalent annual
revenue.

Commercial production use, managed hosting, resale, embedding in a commercial
product, or use by organizations at or above USD $1,000,000 annual recurring
revenue requires a commercial license.

The Plane fork under `apps/plane/` remains AGPL-3.0. See
[docs/license-boundary.md](docs/license-boundary.md).
