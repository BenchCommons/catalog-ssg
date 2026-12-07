#!/usr/bin/env python3
"""Check that the versions written in prose match the pinned ones (spec: docs/specs/008-measured-version-policy).

Python 3 standard library only.

    python3 tools/check_doc_versions.py              # exit 1 and list every stale mention
    python3 tools/check_doc_versions.py --root DIR

For every generator `<Lang>/<id>/` two things are verified:

1. The pinned (measured) version, the same one `tools/build_index.py` puts in `generators.json`,
   appears in the generator's `README.md`.
2. Every `<package> <version>` mention in `README.md` and in the `notes` of `generator.json` whose
   package is a direct dependency pinned in the lockfile (npm, Bundler or pip) names the locked
   version. Mentions of packages that are not direct dependencies are not checked.

The check reads files only. It never rewrites docs: a measured version changes together with its
index entry and its docs in one maintainer-reviewed commit.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_index as bi  # noqa: E402

# Three numeric parts at least: "Bridgetown 2.2" names a release line, not a pin.
# SemVer: x.y.z, then an optional -prerelease and an optional +build. Each is dot-separated identifiers of
# [0-9A-Za-z-], so "1.0.0-rc.1-2" is one version, while a sentence period after it is not part of it.
_IDENTS = r"[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*"
VERSION = rf"v?(\d+\.\d+\.\d+(?:-{_IDENTS})?(?:\+{_IDENTS})?)"


def _norm(name):
    """'@sveltejs/adapter-static' -> 'sveltejsadapterstatic'; 'Next.js' -> 'next'; 'markdown-it' -> 'markdownit'."""
    name = name.lower()
    name = re.sub(r"\.js$", "", name)
    return re.sub(r"[^a-z0-9]", "", name)


def direct_dependencies(gen_dir):
    """{package name: pinned version} for the direct dependencies of one generator."""
    gen_dir = Path(gen_dir)
    found = {}
    manifest = bi._read(gen_dir / "package.json")
    if manifest is not None:
        data = json.loads(manifest)
        for key in ("dependencies", "devDependencies"):
            for name in data.get(key, {}):
                version = bi._from_npm(gen_dir, name)
                if version:
                    found[name] = version
    gemfile = bi._read(gen_dir / "Gemfile")
    if gemfile is not None:
        for name in re.findall(r"^\s*gem\s+[\"']([^\"']+)[\"']", gemfile, re.M):
            version = bi._from_gem(gen_dir, name)
            if version:
                found[name] = version
    requirements = bi._read(gen_dir / "requirements.txt")
    if requirements is not None:
        for line in requirements.splitlines():
            m = re.match(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*==\s*([^\s;#]+)", line)
            if m:
                found[m.group(1)] = m.group(2)
    return found


def _mentions(text, deps):
    """Yield (package, version written) for every '<package> <version>' mention of a known dependency."""
    by_norm = {}
    for name, version in deps.items():
        by_norm.setdefault(_norm(name), (name, version))
    name_re = r"[A-Za-z@][A-Za-z0-9@/._-]*?"
    for m in re.finditer(rf"(?<![\w@/.-])`?({name_re})`?\s*\(?\s*{VERSION}(?![\w]|\.\d)(?!\s*\(\d{{4}}-)", text):
        key = _norm(m.group(1))
        if key in by_norm:
            yield by_norm[key][0], m.group(2)


def _has_version(text, version):
    # The pin must be the whole version: "1.2.3" is not stated by "1.2.30", "1.2.3.4", "1.2.3_x", the
    # prerelease "1.2.3-beta.1" or "1.2.3+build5", and "1.0.0-rc.1" is not stated by "1.0.0-rc.1-2".
    return re.search(rf"(?<![0-9A-Za-z_.])v?{re.escape(version)}(?![0-9A-Za-z_+]|-[0-9A-Za-z]|\.\d)", text) is not None


def check_generator(gen_dir):
    """Return the list of problems of one generator directory."""
    gen_dir = Path(gen_dir)
    rel = gen_dir.name
    problems = []
    readme = bi._read(gen_dir / "README.md")
    if readme is None:
        return [f"{rel}: README.md is missing"]
    for name in ("generator.json", "package.json", "package-lock.json"):
        text = bi._read(gen_dir / name)
        if text is not None:
            try:
                json.loads(text)
            except json.JSONDecodeError as exc:
                return [f"{rel}/{name}: invalid JSON ({exc})"]
    meta = json.loads(bi._read(gen_dir / "generator.json") or "{}")
    measured = bi.extract_version(gen_dir, gen_dir.name, meta.get("versionFrom"))
    if measured and not _has_version(readme, measured):
        problems.append(f"{rel}/README.md: does not state the pinned version {measured}")
    deps = direct_dependencies(gen_dir)
    for where, text in (("README.md", readme), ("generator.json notes", meta.get("notes", ""))):
        for name, written in _mentions(text, deps):
            if written != deps[name]:
                problems.append(f"{rel}/{where}: says {name} {written}, the lockfile pins {deps[name]}")
    return problems


def check(root):
    root = Path(root)
    problems = []
    for gen_dir in bi.discover(root):
        problems += [f"{gen_dir.parent.name}/{p}" for p in check_generator(gen_dir)]
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = parser.parse_args(argv)
    problems = check(args.root)
    for p in problems:
        print(p)
    if problems:
        print(f"{len(problems)} stale version mention(s). Update the docs together with the pin "
              f"and run: python3 tools/build_index.py", file=sys.stderr)
        return 1
    print("ok: README and generator.json versions match the pinned ones")
    return 0


if __name__ == "__main__":
    sys.exit(main())
