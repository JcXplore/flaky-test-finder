"""Try flaky.py on made-up tests: two flaky on purpose, one stable, one always broken.

It writes JUnit-style XML itself, so it needs nothing installed.
Run: python demo.py
"""
import pathlib
import random
import subprocess
import sys
import tempfile

TOOL = pathlib.Path(__file__).with_name("flaky.py")
FAIL_CHANCE = {"stable": 0.0, "sometimes": 0.3, "rarely": 0.1, "always_broken": 1.0}

with tempfile.TemporaryDirectory() as tmp:
    random.seed(1)  # same output every time
    for run in range(30):
        cases = "".join(
            f'<testcase classname="demo" name="{name}">'
            + ("<failure/>" if random.random() < chance else "")
            + "</testcase>"
            for name, chance in FAIL_CHANCE.items()
        )
        xml = f'<testsuite timestamp="{run}">{cases}</testsuite>'
        pathlib.Path(tmp, f"run{run}.xml").write_text(xml)
    reports = [f"run{run}.xml" for run in range(30)]
    subprocess.run([sys.executable, TOOL, "add", "--tree", "demo", *reports], cwd=tmp, check=True)
    subprocess.run([sys.executable, TOOL, "report"], cwd=tmp, check=True)
