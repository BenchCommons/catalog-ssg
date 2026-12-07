"""Tests for tools/check_doc_versions.py (spec docs/specs/008-measured-version-policy).

Run: python3 -m pytest tests/metadata -q
"""
import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("check_doc_versions", REPO / "tools" / "check_doc_versions.py")
cdv = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cdv)


def npm_generator(root, name="alpha", *, readme, notes="", deps=None, lock=None, version_from=None):
    """Create <root>/JavaScript/<name>/ with a package.json, a lockfile, README.md and generator.json."""
    deps = deps or {"alpha": "1.2.3", "vite": "8.3.5", "@unhead/vue": "2.1.17", "vue": "3.5.43"}
    lock = lock or deps
    gen = root / "JavaScript" / name
    gen.mkdir(parents=True)
    (gen / "package.json").write_text(json.dumps({"dependencies": deps}))
    (gen / "package-lock.json").write_text(json.dumps({
        "packages": {"": {}, **{f"node_modules/{k}": {"version": v} for k, v in lock.items()}}}))
    (gen / "README.md").write_text(readme)
    meta = {"id": name, "notes": notes}
    if version_from:
        meta["versionFrom"] = version_from
    (gen / "generator.json").write_text(json.dumps(meta))
    return gen


def test_matching_docs_pass(tmp_path):
    gen = npm_generator(tmp_path, readme="alpha 1.2.3 (Vite 8.3.5, `vue` 3.5.43) on Node 24.21.0.")
    assert cdv.check_generator(gen) == []


def test_readme_must_state_the_pinned_version(tmp_path):
    gen = npm_generator(tmp_path, readme="alpha is benchmarked here.")
    problems = cdv.check_generator(gen)
    assert problems == ["alpha/README.md: does not state the pinned version 1.2.3"]


def test_measured_version_with_longer_number_is_not_a_match(tmp_path):
    gen = npm_generator(tmp_path, readme="alpha 1.2.30 and 11.2.3 only.")
    assert any("does not state the pinned version 1.2.3" in p for p in cdv.check_generator(gen))


def test_sentence_period_is_not_part_of_a_prerelease_version(tmp_path):
    deps = {"alpha": "1.2.3", "statiq": "1.0.0-beta.60"}
    gen = npm_generator(tmp_path, readme="alpha 1.2.3 uses Statiq 1.0.0-beta.60. Done.", deps=deps)
    assert cdv.check_generator(gen) == []
    gen = npm_generator(tmp_path, "beta", readme="beta 1.2.3 uses Statiq 1.0.0-beta.59. Done.", deps=deps)
    assert cdv.check_generator(gen) == ["beta/README.md: says statiq 1.0.0-beta.59, the lockfile pins 1.0.0-beta.60"]


def test_prerelease_is_not_the_stable_pin(tmp_path):
    # The pin is stable 1.2.3: "1.2.3-beta.1" does not state it, "1.2.3." does.
    gen = npm_generator(tmp_path, readme="Release 1.2.3-beta.1 and 1.2.3+build5.")
    assert cdv.check_generator(gen) == ["alpha/README.md: does not state the pinned version 1.2.3"]
    gen = npm_generator(tmp_path, "beta", readme="beta 1.2.3. Next line.")
    assert cdv.check_generator(gen) == []


def test_stable_mention_is_not_the_prerelease_pin(tmp_path):
    deps = {"alpha": "1.2.3-rc.1", "vite": "8.3.5"}
    gen = npm_generator(tmp_path, readme="Release 1.2.3 is out.", deps=deps)
    assert cdv.check_generator(gen) == ["alpha/README.md: does not state the pinned version 1.2.3-rc.1"]
    gen = npm_generator(tmp_path, "beta", readme="beta 1.2.3-rc.1 on Vite 8.3.5-rc.1.", deps=deps)
    assert cdv.check_generator(gen) == ["beta/README.md: says vite 8.3.5-rc.1, the lockfile pins 8.3.5"]


def test_prerelease_identifiers_may_contain_hyphens(tmp_path):
    # SemVer allows [0-9A-Za-z-] in each dot-separated identifier: "1.0.0-rc.1-2" is one version.
    deps = {"alpha": "1.2.3", "statiq": "1.0.0-rc.1-2"}
    gen = npm_generator(tmp_path, readme="alpha 1.2.3 uses Statiq 1.0.0-rc.1-2. Done.", deps=deps)
    assert cdv.check_generator(gen) == []
    gen = npm_generator(tmp_path, "beta", readme="beta 1.2.3 uses Statiq 1.0.0-rc.1-3.", deps=deps)
    assert cdv.check_generator(gen) == ["beta/README.md: says statiq 1.0.0-rc.1-3, the lockfile pins 1.0.0-rc.1-2"]
    # A pin of 1.0.0-rc.1 is not stated by its longer sibling 1.0.0-rc.1-2, nor the other way round.
    pin = {"gamma": "1.0.0-rc.1", "vite": "8.3.5"}
    gen = npm_generator(tmp_path, "gamma", readme="Release 1.0.0-rc.1-2 is out.", deps=pin)
    assert cdv.check_generator(gen) == ["gamma/README.md: does not state the pinned version 1.0.0-rc.1"]


def test_underscore_is_not_part_of_a_semver_pin(tmp_path):
    gen = npm_generator(tmp_path, readme="Release 1.2.3_x and v1.2.3_ are not SemVer.")
    assert cdv.check_generator(gen) == ["alpha/README.md: does not state the pinned version 1.2.3"]
    gen = npm_generator(tmp_path, "beta", readme="beta 1.2.3 (Vite 8.3.2_x) and my_1.2.3.")
    # An underscore suffix makes "8.3.2_x" no version at all, so it is not compared with the Vite pin.
    assert cdv.check_generator(gen) == []


def test_stale_dependency_version_in_readme(tmp_path):
    gen = npm_generator(tmp_path, readme="alpha 1.2.3 (Vite 8.3.2) on Node 24.21.0.")
    assert cdv.check_generator(gen) == ["alpha/README.md: says vite 8.3.2, the lockfile pins 8.3.5"]


def test_stale_dependency_version_in_notes(tmp_path):
    gen = npm_generator(tmp_path, readme="alpha 1.2.3.", notes="Built with Vite 8.3.2 and ESM.")
    assert cdv.check_generator(gen) == ["alpha/generator.json notes: says vite 8.3.2, the lockfile pins 8.3.5"]


def test_scoped_package_is_matched_by_its_full_name(tmp_path):
    gen = npm_generator(tmp_path, readme="alpha 1.2.3 (`@unhead/vue` 2.1.0).")
    assert cdv.check_generator(gen) == ["alpha/README.md: says @unhead/vue 2.1.0, the lockfile pins 2.1.17"]


def test_scoped_package_does_not_capture_the_bare_name(tmp_path):
    # "Vue 3.5.43" is the `vue` pin; `@unhead/vue` (2.1.17) must not be compared with it.
    gen = npm_generator(tmp_path, readme="alpha 1.2.3 (Vue 3.5.43).")
    assert cdv.check_generator(gen) == []


def test_release_history_and_release_lines_are_not_pins(tmp_path):
    gen = npm_generator(tmp_path, readme="alpha 1.2.3. Vite 8.3 is needed.",
                        notes="firstRelease from npm vite 1.0.0 (2016-10-25).")
    assert cdv.check_generator(gen) == []


def test_unknown_packages_are_ignored(tmp_path):
    gen = npm_generator(tmp_path, readme="alpha 1.2.3 on Node 24.21.0 with hyperfine 1.20.0.")
    assert cdv.check_generator(gen) == []


def test_version_from_override_is_used(tmp_path):
    gen = npm_generator(tmp_path, readme="Beta 8.3.5 here.",
                        version_from={"source": "npm", "name": "vite"})
    assert cdv.check_generator(gen) == []


def test_gem_and_pip_dependencies(tmp_path):
    gem = tmp_path / "Ruby" / "gamma"
    gem.mkdir(parents=True)
    (gem / "Gemfile").write_text('source "https://rubygems.org"\ngem "gamma", "2.0.1"\ngem "rack"\n')
    (gem / "Gemfile.lock").write_text("GEM\n  specs:\n    gamma (2.0.1)\n    rack (3.2.8)\n")
    (gem / "README.md").write_text("gamma 2.0.1 on Rack 3.2.7.")
    (gem / "generator.json").write_text(json.dumps({"id": "gamma"}))
    assert cdv.check_generator(gem) == ["gamma/README.md: says rack 3.2.7, the lockfile pins 3.2.8"]

    py = tmp_path / "Python" / "delta"
    py.mkdir(parents=True)
    (py / "requirements.txt").write_text("delta==4.5.6\nPillow==13.0.0\n")
    (py / "README.md").write_text("delta 4.5.6 with Pillow 12.3.0.")
    (py / "generator.json").write_text(json.dumps({"id": "delta"}))
    assert cdv.check_generator(py) == ["delta/README.md: says Pillow 12.3.0, the lockfile pins 13.0.0"]


def test_missing_readme_is_reported(tmp_path):
    gen = npm_generator(tmp_path, readme="alpha 1.2.3.")
    (gen / "README.md").unlink()
    assert cdv.check_generator(gen) == ["alpha: README.md is missing"]


@pytest.mark.parametrize("name", ["generator.json", "package.json", "package-lock.json"])
def test_invalid_json_is_reported_not_raised(tmp_path, name):
    gen = npm_generator(tmp_path, readme="alpha 1.2.3.")
    (gen / name).write_text("{bad")
    problems = cdv.check_generator(gen)
    assert len(problems) == 1 and problems[0].startswith(f"alpha/{name}: invalid JSON (")


def test_check_walks_every_generator_and_main_exit_codes(tmp_path, capsys):
    npm_generator(tmp_path, "alpha", readme="alpha 1.2.3.")
    (tmp_path / "JavaScript" / "alpha" / "benchmark_config.json").write_text("{}")
    assert cdv.main(["--root", str(tmp_path)]) == 0
    (tmp_path / "JavaScript" / "alpha" / "README.md").write_text("alpha 1.2.3 (Vite 8.3.2).")
    assert cdv.main(["--root", str(tmp_path)]) == 1
    out = capsys.readouterr()
    assert "JavaScript/alpha/README.md: says vite 8.3.2" in out.out
    assert "stale version mention" in out.err


def test_repository_docs_match_the_lockfiles():
    """Every README and generator.json in this repo states the versions its lockfile pins."""
    assert cdv.check(REPO) == []
