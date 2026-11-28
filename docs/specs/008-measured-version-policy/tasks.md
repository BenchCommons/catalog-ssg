# Measured Version Policy: Tasks

**Spec:** `spec.md`. **Plan:** `plan.md`. Read both first.

## Global constraints

- Python 3 standard library only in `tools/`. pytest is a dev-only dependency (`tools/requirements-dev.txt`).
- Never run `./ssgberk` or docker for this spec.
- Do not change the head of a Dependabot PR from this work.

## Task 1: Spec

- [x] Write `spec.md`, `plan.md` and `tasks.md`.

## Task 2: Check and tests

- [x] Add `tools/check_doc_versions.py` (R-1 to R-4).
- [x] Add `tests/metadata/test_check_doc_versions.py`.
- [x] Make `build_index.py --check` point to the spec when the index is stale (R-6) and test it.

## Task 3: CI and docs

- [x] Run the check in `.github/workflows/metadata.yml` with read-only permissions (R-5).
- [x] Link the policy from the README CI section.

## Task 4: Docs on `master` (R-7)

- [x] `JavaScript/analog/README.md`: Vite 8.3.2 to 8.3.3.
- [x] `JavaScript/sveltekit/README.md`: `adapter-static` 4.0.0 to 4.0.1 and Vite 8.3.2 to 8.3.5.

## Follow-ups, not part of this change

- [ ] #243 decision 2: adopt or close #234, #236, #237, #238, #239 and #248, and fix the README and notes of #240 and #246 (Next.js and Astro versions) when they are adopted.
- [ ] #242: `dependabot.yml` that respects decision 2 (verify how `ignore` applies to security updates before relying on it).
- [ ] Maintainer: confirm decision 6 for Quartz, and remove or justify the unused `toml` dependency (#226 is the bump; `toml` is not imported under `src/quartz`).
