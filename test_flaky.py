import pathlib
import subprocess
import sys
import tempfile
import unittest

TOOL = pathlib.Path(__file__).with_name("flaky.py")


def junit(run, **tests):
    """JUnit XML for one run. Values: 'pass', 'failure', 'error', 'skipped'."""
    cases = "".join(
        f'<testcase classname="t" name="{name}">'
        + ("" if result == "pass" else f"<{result}/>")
        + "</testcase>"
        for name, result in tests.items()
    )
    return f'<testsuites><testsuite timestamp="{run}">{cases}</testsuite></testsuites>'


class FlakyTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)

    def run_tool(self, *args):
        return subprocess.run(
            [sys.executable, str(TOOL), *args], cwd=self.dir, capture_output=True, text=True
        )

    def add(self, xml, tree="aaa"):
        (self.dir / "r.xml").write_text(xml)
        result = self.run_tool("add", "r.xml", *(["--tree", tree] if tree else []))
        self.assertEqual(result.returncode, 0, result.stderr)

    def report(self):
        result = self.run_tool("report")
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def flaky(self):
        """Only the flaky part of the report."""
        return self.report().split("failed every time")[0]

    def git(self, *args):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
            cwd=self.dir, check=True, capture_output=True,
        )

    def test_pass_and_fail_on_same_code_is_flaky(self):
        self.add(junit(1, a="pass", b="pass"))
        self.add(junit(2, a="failure", b="pass"))
        out = self.flaky()
        self.assertIn("t::a", out)
        self.assertNotIn("t::b", out)

    def test_error_counts_as_failure(self):
        self.add(junit(1, a="pass"))
        self.add(junit(2, a="error"))
        self.assertIn("t::a", self.flaky())

    def test_change_between_code_versions_is_not_flaky(self):
        self.add(junit(1, a="pass"), tree="aaa")
        self.add(junit(2, a="failure"), tree="bbb")
        self.assertNotIn("t::a", self.flaky())

    def test_skip_is_ignored(self):
        self.add(junit(1, a="skipped"))
        self.add(junit(2, a="failure"))
        self.assertNotIn("t::a", self.flaky())

    def test_same_report_added_twice_counts_once(self):
        self.add(junit(1, a="pass"))
        self.add(junit(2, a="failure"))
        self.add(junit(2, a="failure"))
        self.assertIn("1 failed / 2 runs", self.report())

    def test_name_listed_twice_in_one_report_is_one_failure(self):
        twice = ('<testsuite><testcase classname="t" name="a"/>'
                 '<testcase classname="t" name="a"><error/></testcase></testsuite>')
        self.add(twice)
        self.assertNotIn("t::a", self.flaky())

    def test_most_failures_listed_first(self):
        self.add(junit(1, a="pass", z="pass"))
        self.add(junit(2, a="failure", z="failure"))
        self.add(junit(3, a="pass", z="failure"))
        out = self.flaky()
        self.assertLess(out.index("t::z"), out.index("t::a"))

    def test_failing_every_time_is_listed_apart_from_flaky(self):
        self.add(junit(1, a="pass", z="failure"))
        self.add(junit(2, a="failure", z="failure"))
        out = self.report()
        self.assertNotIn("t::z", self.flaky())
        self.assertIn("t::z  2 failed / 2 runs", out.split("failed every time")[1])

    def test_report_counts_runs_and_tests(self):
        self.add(junit(1, a="pass", b="pass"))
        self.add(junit(2, a="pass", c="pass"))
        self.assertIn("2 run(s) saved, 3 different test(s)", self.report())

    def test_bad_input_is_refused(self):
        for content in ("not xml", "<html/>"):
            (self.dir / "r.xml").write_text(content)
            result = self.run_tool("add", "r.xml", "--tree", "aaa")
            self.assertEqual(result.returncode, 1, content)
            self.assertNotIn("Traceback", result.stderr)

    def test_tree_hash_comes_from_git(self):
        self.git("init")
        (self.dir / "code.py").write_text("x = 1\n")
        self.git("add", "code.py")
        self.git("commit", "-m", "one")
        self.add(junit(1, a="pass"), tree=None)
        self.git("commit", "--allow-empty", "-m", "same code, new commit")
        self.add(junit(2, a="failure"), tree=None)
        self.assertIn("t::a", self.flaky())

    def test_uncommitted_changes_are_refused(self):
        self.git("init")
        (self.dir / "code.py").write_text("x = 1\n")
        self.git("add", "code.py")
        self.git("commit", "-m", "one")
        (self.dir / "code.py").write_text("x = 2\n")
        (self.dir / "r.xml").write_text(junit(1, a="pass"))
        result = self.run_tool("add", "r.xml")
        self.assertEqual(result.returncode, 1)
        self.assertIn("uncommitted", result.stderr)


if __name__ == "__main__":
    unittest.main()
