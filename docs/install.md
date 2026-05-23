# Install

Codex Fleet is currently distributed from source. Packaged releases are planned
after package smoke tests and license metadata are stable.

## Source Install

```bash
git clone https://github.com/RishiGitH/codex-fleet.git
cd codex-fleet
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
codex-fleet --help
```

## One-Command Local Run

```bash
make up
```

## npx Launcher

From any target repo:

```bash
npx github:RishiGitH/codex-fleet up
```

The launcher creates `.codex-fleet/tooling/codex-fleet-venv` in the target repo
and installs Codex Fleet there.

## Future Package Targets

- `pipx install codex-fleet`
- `uv tool install codex-fleet`
- `npx codex-fleet up`
- Homebrew tap after the release flow is stable

Do not publish these channels until `make package-smoke` and
`make release-check` pass from a clean clone.
