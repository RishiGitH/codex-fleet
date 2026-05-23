# Public Launch Checklist

Use this checklist before making the repository public or cutting a release.

## Required

- README explains what Codex Fleet does in the first screen.
- Quickstart works from a fresh clone.
- License language says `source-available`, not OSI open source.
- `apps/plane/` remains AGPL-3.0 and is not relicensed.
- `$1,000,000` revenue threshold is visible in the license summary.
- `LICENSE`, `LICENSE.md`, `NOTICE.md`, and `THIRD_PARTY_NOTICES.md` exist.
- GitHub community files exist: contributing, code of conduct, security, support,
  governance, roadmap, issue templates, PR template, and CODEOWNERS.
- CI runs lint, typecheck, tests, license boundary, and package smoke.
- Python sdist/wheel do not bundle `apps/plane/`.
- Package smoke proves the installed `codex-fleet` command imports and starts.
- Counsel reviews the source-available license before commercial enforcement.

## Command

```bash
make release-check
```

For package boundary inspection:

```bash
rm -rf dist
python -m build
tar -tzf dist/codex_fleet-*.tar.gz | rg '^codex_fleet-.*/apps/plane' || true
```

The package-boundary command should print nothing for `apps/plane`.
