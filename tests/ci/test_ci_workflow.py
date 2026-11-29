"""Static checks of .github/workflows/ci.yml (issue #285).

The smoke job must benchmark the catalog checked out under test, not the catalog that the
tools-benchmark launcher would fetch from its lock, and the tools-benchmark revision must be an
immutable commit defined in one place.

Run: python3 -m unittest discover -s tests/ci -p "test_*.py"
Standard library only; the jq test is skipped where jq is not installed.
"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

CI = (Path(__file__).resolve().parents[2] / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
LOCK = "0" * 39 + "1"
CHECKOUT = "f" * 40


def smoke_job():
    return CI[CI.index("\n  smoke:"):]


class TestToolsBenchmarkPin(unittest.TestCase):
    def test_ref_is_a_full_commit_defined_once(self):
        found = re.findall(r"^\s*TOOLS_BENCHMARK_REF:\s*(\S+)\s*$", CI, re.M)
        self.assertEqual(len(found), 1, "define the pin in one place")
        self.assertRegex(found[0], r"^[0-9a-f]{40}$", "pin an immutable commit, not a branch or tag")

    def test_every_tools_benchmark_checkout_uses_the_pin(self):
        repos = [m for m in re.finditer(r"^(\s*)repository:\s*(\S+)\s*$", CI, re.M)]
        self.assertEqual(len(repos), 2, "the changed and smoke jobs each check tools-benchmark out")
        for m in repos:
            self.assertEqual(m.group(2), "BenchCommons/tools-benchmark")
            following = CI[m.end():].lstrip("\n").splitlines()[0].strip()
            self.assertEqual(following, "ref: ${{ env.TOOLS_BENCHMARK_REF }}")

    def test_no_moving_ref_or_old_name(self):
        self.assertNotRegex(CI, r"ref:\s*(master|main|chore/\S+)\b")
        self.assertNotIn("ssgberk/benchmark-tool", CI)


class TestCheckouts(unittest.TestCase):
    """Credentials are not persisted into any checkout (tools-benchmark#61 review).

    The runner reports `dirty: null`, not `false`, for a catalog checkout whose git config holds more
    than plain keys, and `actions/checkout` writes an auth header there unless told not to.
    """

    @staticmethod
    def checkout_blocks():
        blocks = re.split(r"(?m)^(?=\s*- )", CI)
        return [b for b in blocks if re.match(r"\s*- uses: actions/checkout@", b)]

    def test_every_checkout_drops_credentials(self):
        blocks = self.checkout_blocks()
        self.assertEqual(len(blocks), 5, "checks, changed (frameworks and bt) and smoke (bt and frameworks)")
        for block in blocks:
            self.assertRegex(block, r"(?m)^\s+persist-credentials:\s*false\s*$", block)

    def test_both_frameworks_checkouts_and_both_tools_benchmark_checkouts_are_covered(self):
        blocks = self.checkout_blocks()
        for marker in ("path: frameworks", "path: bt", "repository: BenchCommons/tools-benchmark"):
            hits = [b for b in blocks if marker in b]
            self.assertTrue(hits, marker)
            for b in hits:
                self.assertIn("persist-credentials: false", b)
        self.assertEqual(sum("path: frameworks" in b for b in blocks), 2)


class TestContributorDocs(unittest.TestCase):
    def test_readme_example_benchmarks_the_checked_out_catalog(self):
        readme = (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8")
        runs = [l for l in readme.splitlines() if "./ssgberk" in l and "<name>" in l]
        self.assertTrue(runs, "the contributor steps show how to run ./ssgberk")
        for line in runs:
            self.assertIn("--catalog-dir frameworks", line)


class TestSelectedCatalog(unittest.TestCase):
    def test_every_runner_invocation_selects_the_checkout(self):
        lines = [l.strip() for l in CI.splitlines() if "./ssgberk" in l and l.strip().startswith("- run:")]
        self.assertTrue(lines, "the smoke job runs ./ssgberk")
        for line in lines:
            self.assertIn("--catalog-dir frameworks", line)

    def test_smoke_compares_the_benchmarked_commit_with_the_checkout(self):
        smoke = smoke_job()
        self.assertIn("git -C frameworks rev-parse HEAD", smoke)
        self.assertIn(".catalog.commit == $c", smoke)
        self.assertIn(".catalog.dirty == false", smoke)


    def test_smoke_proves_the_run_left_the_checkout_clean_and_results_outside_it(self):
        smoke = smoke_job()
        self.assertIn('git -C frameworks status --porcelain', smoke)
        self.assertIn('"$(realpath frameworks)"/*', smoke)
        # the status check comes after the benchmark ran, not before it
        self.assertLess(smoke.index("./ssgberk"), smoke.index("git -C frameworks status --porcelain"))

    def test_the_catalog_checkout_stays_at_frameworks(self):
        self.assertRegex(smoke_job(), r"path: frameworks")


@unittest.skipUnless(shutil.which("jq"), "jq is not installed")
class TestCommitAssertion(unittest.TestCase):
    """The jq filter of the workflow, run on recorded results.json shapes."""

    @staticmethod
    def filter():
        line = next(l for l in CI.splitlines() if ".catalog.commit == $c" in l)
        return re.search(r"jq -e --arg c \"\$expected\" '([^']+)'", line).group(1)

    def run_filter(self, catalog, expected):
        proc = subprocess.run(["jq", "-e", "--arg", "c", expected, self.filter()],
                              input=json.dumps({"catalog": catalog}), capture_output=True, text=True)
        return proc.returncode

    def catalog(self, **over):
        c = {"name": "ssg", "commit": CHECKOUT, "contractVersion": 1, "lock": "unlocked",
             "lockedCommit": LOCK, "dirty": False}
        c.update(over)
        return c

    def test_checkout_commit_passes_even_when_it_differs_from_the_lock(self):
        self.assertEqual(self.run_filter(self.catalog(), CHECKOUT), 0)

    def test_the_locked_default_fails_when_the_checkout_is_another_commit(self):
        # what an unselected run would record: the lock's commit instead of the branch under test
        self.assertNotEqual(self.run_filter(self.catalog(commit=LOCK, lock="locked"), CHECKOUT), 0)

    def test_unknown_commit_dirty_tree_and_other_catalog_fail(self):
        self.assertNotEqual(self.run_filter(self.catalog(commit=None), CHECKOUT), 0)
        self.assertNotEqual(self.run_filter(self.catalog(dirty=True), CHECKOUT), 0)
        self.assertNotEqual(self.run_filter(self.catalog(name="algorithms"), CHECKOUT), 0)


if __name__ == "__main__":
    unittest.main()
