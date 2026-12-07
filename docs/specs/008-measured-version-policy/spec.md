# Measured Version Policy

- **Repo:** `BenchCommons/catalog-ssg`
- **Date:** 2026-11-28
- **Status:** proposed (draft PR for #243; the maintainer confirms the decisions below in review)
- **Siblings:** `plan.md` (how), `tasks.md` (checklist)
- **Issue:** #243. Related: #242 (Dependabot alerts and `dependabot.yml`), #244 (branch protection), #245 (CI pins)

## Context

A generator's *measured version* is the version `tools/build_index.py` writes to `generators.json` (`version`). It is read from the dockerfile `ARG`, or from the lockfile (`package-lock.json`, `Gemfile.lock`, `requirements.txt`, `composer.lock`), or from `versionFrom` in `generator.json` (spec 004). Benchmark results are published against that number.

Dependabot bumps the lockfile of a generator without touching anything else. When the bumped package is the measured one, three things drift:

- `generators.json` becomes stale, so the `metadata` job fails. This happened to #234, #236, #237, #238, #239 and #248.
- The README and the `notes` in `generator.json` still state the old version. `metadata` passes on such PRs, for example #240 (Next.js 16.3.8 to 16.4.6 under Nextra), so a green check was misleading.
- Bumps of other packages named in the README drifted after merge: #206 (Vite in Analog), #209 and #235 (Vite and `adapter-static` in SvelteKit). Both READMEs were wrong on `master` until this spec.

The org rules ask for pinned versions and for results reported with their environment, so a measured version must not change as a side effect of an automated lockfile update.

## Decisions

1. **A measured version changes only in a maintainer-reviewed commit** that contains the new pin, the regenerated `generators.json`, and the README and `generator.json` text that states it. CI makes this checkable; no workflow edits PR branches.
2. **A Dependabot PR that changes a measured version stays red on `metadata` until a maintainer adopts it.** The failing check is correct: merging the PR as it is would publish an index that disagrees with the lockfile. The procedure is in `plan.md`. Closing the PR is an equally valid outcome, for example when a benchmark round is running.
3. **Transitive and development bumps stay automated.** They only need green CI and a maintainer merge. If such a PR changes a version that the docs name (for example Vite), the new docs check fails and the docs are fixed in the same PR by a maintainer.
4. **No write token for PR workflows.** The workflows keep `permissions: contents: read`. There is no bot that pushes regenerated files to Dependabot branches, and no `pull_request_target` workflow.
5. **No `dependabot.yml` in this change.** Adding it turns on version updates for all 63 generators, and the documented behaviour of `ignore` for security updates is not verified here. The file, its grouping and its ignore rules belong to #242, which must follow decision 2.
6. **Vendored upstream sources** (today only Quartz, `generator.json` notes "v5.0.0 sources are vendored into `src/`"): the label is the upstream tag. Dependency bumps inside the vendored `package.json` are allowed for security fixes only, are reviewed like a measured version change, and the README says that the locked dependencies differ from the tag. Version-only bumps of unused dependencies (for example `toml`) are closed, not merged.

## Requirements

- **R-1** `python3 tools/check_doc_versions.py` exits 1 when the measured version of a generator is not written in its `README.md`.
- **R-2** It exits 1 when `README.md` or the `generator.json` `notes` name a direct dependency of the generator with a version other than the one its lockfile pins. A name is a direct dependency when it is in `package.json` (`dependencies`, `devDependencies`), in the `Gemfile`, or pinned in `requirements.txt`.
- **R-3** It reports file and package for every stale mention, and never rewrites files.
- **R-4** Release history (`firstRelease from npm next 1.0.0 (2016-10-25)`) and release lines (`Bridgetown 2.2`) are not pins and are ignored. A version needs three numeric parts.
- **R-5** The `metadata` workflow runs the check with `contents: read` only.
- **R-6** `build_index.py --check` points to this spec when the index is stale.
- **R-7** The documentation of every generator on `master` passes the check.

## Out of scope

- `.github/dependabot.yml`, `SECURITY.md` and the alert backlog (#242).
- Branch protection (#244) and pinning the toolset and actions in CI (#245).
- Rewriting versions in docs automatically. A maintainer decides what the text should say.
- Dependencies that the docs mention by a name that differs from the package name (`Nuxt Content` for `@nuxt/content`). The measured version is covered by R-1; other names need an exact package name or `Name x.y.z` to be checked.
