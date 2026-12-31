# Fixture order in Allure Report

[Issue #929](https://github.com/allure-framework/allure-python/issues/929) · [Base ce9048c](https://github.com/allure-framework/allure-python/commit/ce9048cc87d057474b94cd3fd7118cd5bd64e7e1) · [Patch 7b3b48c](https://github.com/Ateo13/allure-python/commit/7b3b48caaa48831c423c1af7cd36a90e614c9b65)

All 1,000 synthetic tests passed on both versions. The table counts tests where at least one setup or teardown was displayed out of order in Allure Report 2.46.2. Each test used ten fixtures. A test with both errors counts once.

| Scenario | Cases | Base mismatches | Patched | Patched with two xdist workers |
| --- | ---: | ---: | ---: | ---: |
| All starts within one millisecond | 250 | 250 | 0 | 0 |
| Mix of equal and distinct starts | 510 | 510 | 0 | 0 |
| All five fixture scopes | 240 | 192 | 0 | 0 |
| Total | 1,000 | 952 | 0 | 0 |

[Compare each case in cases.csv](cases.csv). Letters A through J stand for fixtures fx_01 through fx_10. Read each sequence from left to right. The pytest columns record execution order. The base and patch columns record the order in the generated report. The last three columns indicate agreement in both phases.

The generator uses seed 929. The mixed group covers all 510 ways to make some of the nine gaps between consecutive starts zero and others positive. The scope group covers 126 allocations across five nonempty scopes, including 48 control cases with distinct starts. The clock is controlled at the adapter and reporter boundaries. Fixtures within a test run sequentially.

The verifier compares fixture events and callbacks against the raw containers and the generated report. It also checks durations for 20,000 fixture stages and 20,000 nested steps per run. In the patched run, absolute start times moved by −9 to +10 ms. Durations were preserved. The number of mismatches in the base run can vary when timestamps tie.

## Reproduce the comparison

Use Python 3.14.6 in a fresh virtual environment with Allure CLI 2.46.2 on PATH. Run the following in a fresh copy of this directory, outside the adapter checkout. The commands create local worktrees and result directories.

```sh
git clone https://github.com/Ateo13/allure-python.git adapter
git -C adapter worktree add --detach ../base-src ce9048cc87d057474b94cd3fd7118cd5bd64e7e1
git -C adapter worktree add --detach ../patch-src 7b3b48caaa48831c423c1af7cd36a90e614c9b65
python -m pip install pytest==9.2.0 pytest-xdist==3.9.0
python -m pip install ./base-src/allure-python-commons ./base-src/allure-pytest
sh run.sh baseline
python -m pip install --force-reinstall --no-deps ./patch-src/allure-python-commons ./patch-src/allure-pytest
sh run.sh patched
sh run.sh workers
```

Each run writes a summary.csv with both sequences, durations counted and the range of timestamp shifts. The baseline mode records order mismatches without treating them as test failures. The other modes assert exact order.

## Adapter suite

The adapter suite was run separately with Python 3.14.6. Both expected failures concern pytest-lazy-fixture compatibility with pytest 8 and later.

| pytest | Passed | Expected failures | Log |
| --- | ---: | ---: | --- |
| 7.4.4 | 312 | 0 | [pytest 7](pytest-7.txt) |
| 8.4.2 | 310 | 2 | [pytest 8](pytest-8.txt) |
| 9.2.0 | 310 | 2 | [pytest 9](pytest-9.txt) |
