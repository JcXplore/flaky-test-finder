# Looking for flaky tests in watchdog

**Result:** [watchdog](https://github.com/gorakhargosh/watchdog) retries 11 of its tests because they are known to be flaky. I ran its whole test suite 40 times on Linux with those retries turned off, half of the rounds on a single CPU core. None of its 605 tests failed even once.

That is a null result, so most of this page is about whether it can be trusted: the first attempt looked clean too, and it was not.

## The tool

[flaky.py](flaky.py) reads JUnit XML test reports into a local SQLite file and lists tests that both passed and failed on identical code. "Identical code" is the git tree hash, not the commit, so a rebase or an empty commit still counts as the same code. This follows GitHub's [Reducing flaky builds by 18x](https://github.blog/engineering/infrastructure/reducing-flaky-builds-by-18x/), which matched builds by tree hash.

## Why watchdog

watchdog tells programs when files change, and it is widely used (about 7,500 stars). Its tests wait for the operating system to report file events, so their timing varies, and its tracker has flaky-test reports such as [#1128](https://github.com/gorakhargosh/watchdog/issues/1128) and [#1290](https://github.com/gorakhargosh/watchdog/issues/1290). It marks 11 tests with `@pytest.mark.flaky`, which runs a failing test up to 3 or 5 times in total and keeps the build green if any attempt passes. Those reruns would hide exactly what the tool looks for, so I left the retry plugin out.

## Setup

[watchdog.yml](.github/workflows/watchdog.yml), on a GitHub-hosted Ubuntu runner:

- watchdog at one fixed commit, [`83687ba`](https://github.com/gorakhargosh/watchdog/tree/83687ba379bb4c8283baf38e669bf1ac7fbfab78), so every round tests identical code
- Python 3.12, pytest 9.2.0 and watchdog's other pinned test tools, without the `flaky` retry plugin
- each test limited to 120 seconds
- 20 rounds per run, each writing one JUnit report

## Runs

| Run | Setting | Tests seen | Failed every round | Flaky | Time |
|---|---|---|---|---|---|
| [1](https://github.com/JcXplore/flaky-test-finder/actions/runs/49120596833) | all cores | 489 | 1 | 0 | 36 min |
| [2](https://github.com/JcXplore/flaky-test-finder/actions/runs/49126196950) | all cores, setup fixed | 605 | 0 | 0 | 48 min |
| [3](https://github.com/JcXplore/flaky-test-finder/actions/runs/49131764763) | one CPU core (`taskset -c 0`) | 605 | 0 | 0 | 47 min |

"Tests seen" leaves out skipped tests.

### Run 1 was broken, and the tool could not tell

The tool's report said "no flaky tests". Only after downloading the 20 reports did I see the problem:

- one test, `test_tricks_example[tricks.json]`, failed in every round with `ModuleNotFoundError: No module named 'yaml'`
- watchdog's command-line tests never ran at all, including 3 of the 11 tests marked flaky

The cause was mine: those tests need watchdog's `watchmedo` extra, which installs PyYAML, and I had installed watchdog without it. The tool ignored the always-failing test correctly, since a test that never passes is not flaky, but it said nothing about it, and it never said how many tests it had seen.

Two fixes:

- **Setup:** install `watchdog[watchmedo]`. Run 2 saw 116 more tests and no failures.
- **Tool:** the report now lists tests that failed every time and how many runs and tests it saw. Replaying run 1's reports through the new report names the PyYAML failure at once.

### Runs 2 and 3

Both were clean: 605 tests × 40 rounds is about 24,200 test runs with no failure. Limiting the tests to one core, the setting from [#823](https://github.com/gorakhargosh/watchdog/issues/823), changed nothing, not even the run time, which suggests the tests mostly wait on timers rather than compute.

## What it means

- **It does not show watchdog's retry marks are unneeded.** The reports and fixes behind them involve Windows, macOS, Python 3.14 and a single-core virtual machine, none of which I tested.
- **It bounds how often these tests fail here.** If a test failed independently in a fraction *p* of rounds, 40 clean rounds make *p* above about 7.5% unlikely (the "rule of three": 3/40, at 95% confidence). Rarer flakes could easily go unseen.
- **Flakiness belongs to a test and its environment together.** The same code that needs retries elsewhere never failed on an idle Linux runner.

## Limits

- Linux, CPython 3.12 and one watchdog commit only.
- On one core, the tests still had that core to themselves. A small machine under load is a harder test.
- I confirmed run 1's details from its downloaded reports. For runs 2 and 3 I read only the report summaries, so I did not check individually that the 3 command-line tests marked flaky were among the 605.

## What I learned

- A clean result needs evidence that the tests actually ran. That is now part of the tool's report.
- Retries hide flakiness by design, so measuring it means turning them off.
- Fixing the run identity (tree hash, one pinned commit) made results comparable across rounds and runs.

## Next

- Keep the one core busy with another program while the tests run.
- Run on Windows and macOS, and on newer Python versions.
- More rounds, to catch rarer failures.
