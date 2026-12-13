"""Find tests that both passed and failed on identical code."""
import argparse
import hashlib
import sqlite3
import subprocess
import sys
import xml.etree.ElementTree as ET

DB = "flaky.db"


def git(*args):
    try:
        return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        sys.exit("error: could not ask git about this folder; run inside a repository or pass --tree")


def current_tree():
    # shortcut: untracked files are not checked (reports and flaky.db are untracked),
    # so an uncommitted new source file goes unnoticed; check them if that bites.
    if git("status", "--porcelain", "--untracked-files=no"):
        sys.exit("error: uncommitted changes, so these results do not match any commit; commit or pass --tree")
    return git("rev-parse", "HEAD^{tree}")


def read_report(path):
    """Return (run id, {test name: 1 if it failed else 0})."""
    try:
        with open(path, "rb") as f:
            data = f.read()
        root = ET.fromstring(data)
    except (OSError, ET.ParseError) as e:
        sys.exit(f"error: cannot read {path}: {e}")

    cases = list(root.iter("testcase")) if root.tag in ("testsuites", "testsuite") else []
    if not cases:
        sys.exit(f"error: no test results in {path}; is it a JUnit XML report?")
    outcomes = {}
    for case in cases:
        if case.find("skipped") is not None:
            continue
        name = f"{case.get('classname', '')}::{case.get('name', '')}"
        failed = int(case.find("failure") is not None or case.find("error") is not None)
        outcomes[name] = max(failed, outcomes.get(name, 0))
    return hashlib.sha256(data).hexdigest(), outcomes


def add(db, paths, tree):
    tree = tree or current_tree()
    reports = [read_report(p) for p in paths]  # read all first, so a bad file saves nothing
    for run, outcomes in reports:
        db.executemany(
            "INSERT OR IGNORE INTO results VALUES (?, ?, ?, ?)",
            [(run, tree, test, failed) for test, failed in outcomes.items()],
        )
    print(f"added {len(reports)} report(s) for code {tree[:12]}")


def report(db):
    rows = db.execute(
        """
        SELECT test, SUM(fails), SUM(runs), COUNT(*)
        FROM (SELECT test, SUM(failed) AS fails, COUNT(*) AS runs
              FROM results GROUP BY test, tree
              HAVING fails > 0 AND fails < runs)
        GROUP BY test
        ORDER BY SUM(fails) DESC, COUNT(*) DESC, test
        """
    ).fetchall()
    print("flaky tests:" if rows else "no flaky tests found")
    for test, fails, runs, versions in rows:
        print(f"{test}  {fails} failed / {runs} runs, {versions} code version(s)")

    # a test that never passes is not flaky, but often means a broken setup
    always = db.execute(
        "SELECT test, COUNT(*) FROM results GROUP BY test HAVING SUM(failed) = COUNT(*) ORDER BY COUNT(*) DESC, test"
    ).fetchall()
    if always:
        print("failed every time (not flaky; check the test or your setup):")
    for test, runs in always:
        print(f"{test}  {runs} failed / {runs} runs")

    runs, tests = db.execute("SELECT COUNT(DISTINCT run), COUNT(DISTINCT test) FROM results").fetchone()
    print(f"{runs} run(s) saved, {tests} different test(s)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    add_parser = commands.add_parser("add", help="save the results from JUnit XML report(s)")
    add_parser.add_argument("reports", nargs="+")
    add_parser.add_argument("--tree", help="ID of the tested code (default: git tree hash of HEAD)")
    commands.add_parser("report", help="list flaky tests, worst first")
    args = parser.parse_args()

    db = sqlite3.connect(DB)
    try:
        with db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS results"
                "(run TEXT, tree TEXT, test TEXT, failed INTEGER, PRIMARY KEY (run, test))"
            )
            if args.command == "add":
                add(db, args.reports, args.tree)
            else:
                report(db)
    finally:
        db.close()


if __name__ == "__main__":
    main()
