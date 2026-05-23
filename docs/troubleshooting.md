# Troubleshooting

## Browser Says The Local API Is Disconnected

Keep the terminal running and check:

```bash
python -m codex_fleet api --repo .
```

The default API is `http://127.0.0.1:18790`.

## Plane Opens But The Board Looks Wrong

Run:

```bash
python -m codex_fleet plane-bootstrap --repo .
```

Then refresh the browser.

## No Playwright Video Appears

Codex Fleet records browser proof only when it can detect or start a runnable
browser target. Check the run comment for `transcript_only` or proof warnings.

## Docker Is Not Running

Start Docker Desktop or your local Docker engine, then run:

```bash
make up
```

## Reset Local Runtime State

Stop services first:

```bash
make down
```

Then inspect `.codex-fleet/` before deleting anything. It may contain worktrees,
artifacts, tokens, and runtime databases.
