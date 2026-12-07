# Verified Windows environment

Milestone A records the environment that reproduced the offline baseline. It does not replace the Linux evaluation in `docs/evaluation.md` or the historical artifacts `docs/test_output.txt`, `docs/demo_output.txt`, and `docs/demo_results.json`.

## Machine

- Operating system: Windows.
- Python: 3.14.10, from `.venv\Scripts\python.exe`.
- SQLite: 3.50.4, from the standard-library `sqlite3` module.
- Git: 2.56.1.windows.2.
- Branch: `development`.
- Stable branch: `main`, at the same commit as development when Milestone A started.
- Baseline commit: `af954ca` (`af954ca8f40bf08399e43315092b8eabba2fbe61`).
- Baseline tag: `v1.0-offline-baseline`, pointing at that commit.
- Remote name: `galatiq-invoice-agent`. Submission of that repository has not been approved.

## Packages verified in this virtual environment

Direct pins in `requirements.txt`:

- pydantic 2.14.4
- pypdf 6.21.4
- defusedxml 0.7.1
- pytest 9.2.0

Milestone F adds streamlit 1.68.0. The four pins above stay at the Milestone A versions. The lock file now also records Streamlit's dependency set for this Python 3.14 environment.

The complete installed set, including transitive packages, is `requirements.lock.txt`. Reproduce this environment with:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
```

`requirements.txt` is the short list of direct dependencies at the same verified versions. The December Linux run used pydantic 2.13.5, pypdf 5.9.0, and pytest 9.0.2. Those results remain the historical record. This Windows set is the set Milestone A verified.

Phase 0, before these documentation edits, reported `46 passed in 7.13s` and demo `Expected dispositions: 6/6`. The Milestone A rerun is appended below after the commands in this milestone.

## Proposed runtime directory

This repository is stored under OneDrive. SQLite ledgers and preserved invoice bytes should not use a synced folder once persistent runtime storage is intentionally relocated.

Recommended path, not yet selected by configuration:

```text
%LOCALAPPDATA%\acme-invoice-agent\runtime
```

For the current Windows user that is:

```text
C:\Users\<user>\AppData\Local\acme-invoice-agent\runtime
```

`config.example.json` still sets `runtime_dir` to `runtime`. Milestone A leaves that value in place so the default CLI path does not change. A later authorized milestone can point the example config at the local path and warn when a resolved runtime directory contains `OneDrive`.

## Milestone A command log

Commands run from the repository root on 3 December 2026, after the documentation and pin edits. No application modules were part of the diff.

```text
.\.venv\Scripts\python.exe -m pip check
No broken requirements found.

.\.venv\Scripts\python.exe -m pytest -q
..............................................                           [100%]
46 passed in 7.64s

.\.venv\Scripts\python.exe demo.py
ACME / OFFLINE MOCK DEMO — no bank or model API calls
FILE                 STATUS                MS  REASONS
clean.txt            paid_mock         129.31  -
clean.csv            paid_mock          48.73  -
clean.xml            paid_mock          45.56  -
clean.pdf            paid_mock          48.08  -
mismatch.json        rejected           35.25  stock_mismatch
clean.txt            duplicate          17.47  -
Expected dispositions: 6/6
```

An earlier pass of the same commands in this milestone reported 46 passed in 10.69s and the same six dispositions with different millisecond timings. The log above is the latest rerun.

All three commands exited 0. `git status` showed documentation, pins, `AGENTS.md`, the Cursor rule, and `requirements.lock.txt` only. `git diff --stat` for tracked edits was 81 insertions and 10 deletions across `README.md`, `docs/evaluation.md`, `docs/requirements.md`, and `requirements.txt`. No `acme/`, `main.py`, `demo.py`, or `tests/` file changed. Nothing was committed or pushed.
