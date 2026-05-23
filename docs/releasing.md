# Releasing

Codex Fleet is not ready to publish until the release checks pass from a clean
clone.

## Preflight

```bash
make release-check
```

This must run lint, tests, doctor, package smoke, and the license boundary check.
The public release checklist lives in
[docs/public-launch-checklist.md](public-launch-checklist.md).

## Clean Clone Smoke

```bash
tmpdir="$(mktemp -d)"
git clone https://github.com/RishiGitH/codex-fleet.git "$tmpdir/codex-fleet"
cd "$tmpdir/codex-fleet"
make package-smoke
```

## Versioning

1. Update `pyproject.toml`.
2. Update `package.json`.
3. Add release notes.
4. Tag the release.
5. Let GitHub Actions build artifacts.

## Publishing Policy

Do not publish to PyPI or npm until:

- the source-available license text has counsel review;
- package metadata no longer says the old Apache license identifier;
- Plane-derived code is not accidentally bundled in the Python wheel;
- `THIRD_PARTY_NOTICES.md` is current.
