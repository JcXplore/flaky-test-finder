# flaky

Lists tests that both passed and failed on identical code. A learning project: Python and git, no other installs.

## Try it

    python demo.py

## Use it on your project

Run from inside the project's git repository, once per test run:

    pytest --junitxml=report.xml
    python path/to/flaky.py add report.xml

Then:

    python path/to/flaky.py report

Results are saved in `flaky.db` in the current folder. "Identical code" means the same git tree hash, so a new commit with the same files still counts. When adding reports later, from another commit, pass `--tree <hash>` for the code that was actually tested.

## Run it on GitHub

[.github/workflows/flaky.yml](.github/workflows/flaky.yml) runs on every push: it tests the tool, runs the flaky tests in [examples/](examples/) 10 times, and writes the report to the run's summary page. To use it on your own tests, change `examples` to your test folder.

[.github/workflows/watchdog.yml](.github/workflows/watchdog.yml) tries the tool on a real project: it runs the test suite of [watchdog](https://github.com/gorakhargosh/watchdog), at one fixed version, 20 times with its retry plugin left out, and compares what it finds with the tests watchdog already marks as flaky. The first run left out PyYAML, so watchdog's command-line tests never ran and one test failed every time; the report now lists tests that fail every time and how many tests ran, so a broken setup shows up at once.

With that fixed ([run 2](https://github.com/JcXplore/flaky-test-finder/actions/runs/49126196950)), all 605 tests ran in 20 rounds on Linux with Python 3.12 and none failed even once, including the 11 that watchdog marks as flaky. The workflow now runs the tests on a single CPU core, the setting watchdog [issue #823](https://github.com/gorakhargosh/watchdog/issues/823) points to.

## Test the tool

    python -m unittest test_flaky

## What it gets wrong

- A test that fails rarely may not fail in the runs you collected.
- If your test runner retries a failure and records only the final pass, the flake is invisible.
- Renaming a test starts its history over.
- A failure caused by the machine (network, disk) is reported as a flaky test.
- New files you haven't committed are not noticed when it decides which code was tested.
- Not yet tried with retry plugins such as `pytest-rerunfailures`, or in GitHub Actions.

## Checked against real pytest

pytest 9.2.0, 20 runs of a small project with four flaky tests (random, parametrized, inside a class, failing cleanup) plus passing, always-failing, skipped and expected-to-fail tests. The report listed the four flaky tests and nothing else.
