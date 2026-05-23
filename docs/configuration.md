# Configuration

Codex Fleet stores project configuration in `.codex-fleet.yml` and local runtime
state under `.codex-fleet/`.

Common settings:

- Plane workspace, project, and API connection.
- Workflow mode: `execute_only`, `plan_only`, `plan_execute`, or `full_auto`.
- Model and reasoning settings.
- Delivery mode.
- Workspace and branch policy.

Secrets should live in `.codex-fleet/secrets.env` or the user's environment, not
inside tracked configuration files.

Run:

```bash
python -m codex_fleet doctor --repo .
```

to check whether the local project is configured correctly.
