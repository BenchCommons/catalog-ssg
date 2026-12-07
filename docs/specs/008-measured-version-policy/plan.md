# Measured Version Policy: Plan

Spec: `spec.md`. Tasks: `tasks.md`.

## Check design (`tools/check_doc_versions.py`)

Python 3 standard library only, like `tools/build_index.py`, whose helpers it imports (`discover`, `extract_version`, `_from_npm`, `_from_gem`, `_read`). It reads files and never writes.

For each `<Lang>/<id>/`:

1. **Measured version.** `extract_version(gen_dir, id, versionFrom)` gives the pin. The README must contain it as a whole token: not preceded by a digit, letter, `_` or dot, and not followed by a letter, digit, `_`, `+`, `-letter-or-digit` or `.digit`. A leading `v` is allowed. So `1.2.3` does not match `1.2.30`, `11.2.3` or the prerelease `1.2.3-beta.1`, and `1.0.0-beta.60` is a different version from `1.0.0`. A version follows SemVer: an optional `-prerelease` and `+build`, each dot-separated identifiers of `[0-9A-Za-z-]`, so `1.0.0-rc.1-2` is one version and the period that ends a sentence is not part of it. An underscore after the number (`1.2.3_x`) is not SemVer, so it never states `1.2.3`.
2. **Direct dependencies.** `{package: pinned version}` from `package.json` plus the lockfile (`_from_npm`), the `Gemfile` plus `Gemfile.lock` (`_from_gem`), and every `name==version` line of `requirements.txt`.
3. **Mentions.** In `README.md` and in `generator.json` `notes`, find `<name> <x.y.z>` where `<name>` may be wrapped in backticks and the version in parentheses. The name is normalized: lower case, a trailing `.js` removed, everything but letters and digits dropped, so `Next.js` is `next` and `@sveltejs/adapter-static` is `sveltejsadapterstatic`. The scope stays in the key, so `Vue 3.5.43` is compared with `vue`, never with `@unhead/vue`.
4. A mention is a problem when the package is a direct dependency and the written version differs from the pinned one. Mentions followed by a date in parentheses (`1.0.0 (2016-10-25)`) are release history and are skipped. Names that are not direct dependencies (`Node 24.21.0`, `hyperfine 1.20.0`) are not compared.

Exit status 1 and one line per problem on stdout, a summary on stderr.

## CI

`.github/workflows/metadata.yml` gets one step after `build_index.py --check`: `python3 tools/check_doc_versions.py`. The job keeps `permissions: contents: read` and runs on `pull_request` with the default token, as before. Dependabot PRs that bump a measured version fail at the first step (stale index), as intended by spec decision 2.

## Adoption procedure for a measured-version PR

Run by a maintainer, on a local checkout:

```bash
gh pr checkout <N>                     # the Dependabot branch
python3 tools/build_index.py           # regenerates generators.json
python3 tools/check_doc_versions.py    # lists every README / notes line to update
$EDITOR <Lang>/<id>/README.md <Lang>/<id>/generator.json
python3 tools/build_index.py           # again if generator.json notes changed
python3 -m pytest tests/metadata -q
git commit -S -am "chore(<id>): adopt <package> <version>"
```

Then either push to the Dependabot branch (Dependabot stops rebasing a branch with foreign commits) or push a new branch, open a PR that links the Dependabot PR, and close the Dependabot PR after merge. If a benchmark round is in progress, leave the PR open and red.

## Tests

`tests/metadata/test_check_doc_versions.py` builds generators in `tmp_path` and covers: matching docs, missing measured version, token boundaries, stale README and notes mentions, scoped packages, release history, unknown packages, `versionFrom`, Bundler and pip generators, a missing README, invalid JSON reported as a problem instead of a traceback, the exit codes of `main`, and a guard that the repository's own docs pass. `tests/metadata/test_build_index.py` asserts the hint of R-6.

## Risks

- **False positives** on prose that names an old version on purpose. Rephrase it as a release line (`2.2`) or add the date form used for release history.
- **False negatives** for names that differ from the package name. Accepted and listed in the spec as out of scope.
