# Quickstart

This path is for someone trying Codex Fleet from a fresh clone.

## Prerequisites

- macOS or Linux
- Python 3.11+
- Node.js 18+
- Git
- Docker Desktop or compatible Docker engine
- Local `codex` CLI installed and signed in for real agent runs

## Start Codex Fleet

```bash
git clone https://github.com/RishiGitH/codex-fleet.git
cd codex-fleet
make up
```

Codex Fleet creates a local Python environment, starts local Plane when needed,
installs the branded Plane UI, starts the loopback API, and opens the browser.

## Try The Fake Smoke Path

Use this when you want to verify the product shell without spending Codex tokens:

```bash
make demo
```

## Verify The Install

```bash
python -m codex_fleet doctor --repo .
```

If the browser says the local API is disconnected, keep the terminal running and
check that the API URL is `http://127.0.0.1:18790`.

## Stop Everything

```bash
make down
```
