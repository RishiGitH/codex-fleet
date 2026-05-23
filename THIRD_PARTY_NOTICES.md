# Third-Party Notices

This file summarizes the major third-party components that matter for public
redistribution. It is not a replacement for each dependency's own license text.

## Plane

- Path: `apps/plane/`
- Upstream: https://github.com/makeplane/plane
- License: GNU Affero General Public License v3.0
- Local license file: `apps/plane/LICENSE.txt`

Codex Fleet keeps Plane-derived code under Plane's AGPL-3.0 license. Do not apply
the Codex Fleet Source Available License to Plane-derived files.

## Python and Node dependencies

Runtime and development dependencies are declared in `pyproject.toml`,
`package.json`, and Plane's package manifests. Before a public release, run the
license boundary check and package smoke tests described in `docs/releasing.md`.
