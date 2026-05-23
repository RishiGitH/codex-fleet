# License Boundary

Codex Fleet is a mixed-license repository.

## Codex Fleet Original Materials

The Python package, local CLI, docs, packaging scripts, and brand assets are
licensed under the Codex Fleet Source Available License v1.0.

That license allows broad free use but restricts commercial production use and
enterprise use at or above USD $1,000,000 annual recurring revenue or equivalent
annual revenue.

## Plane Fork

Everything under `apps/plane/` is Plane-derived and remains AGPL-3.0.

Codex Fleet must not:

- relicense Plane-derived files under the Codex Fleet Source Available License;
- add noncommercial restrictions to Plane-derived files;
- remove Plane copyright or license notices;
- hide source obligations that come from AGPL-3.0.

## Packaging Boundary

The Python wheel should include only the Codex Fleet Python package and license
notices. It should not bundle `apps/plane/`.

The npm launcher may include docs, scripts, assets, patches, and package metadata,
but maintainers should review every packaged path before publishing.

## Public Language

Use `source-available` for Codex Fleet. Do not call the restricted license OSI
open source.
