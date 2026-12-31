---
description: Test a feature end to end. Runs test-case-creator to write its test cases, then test-case-runner to check which pass and fail.
argument-hint: <feature-name>
allowed-tools: Agent, Read, Glob, Grep, Bash(git status:*), Bash(git diff:*)
---
Arguments: `$ARGUMENTS`

Expected form: `<feature-name>` (one feature name, free text, e.g. `login` or `profile page`).

Usage: `/test-feature <feature-name>`

If `$ARGUMENTS` is empty, stop and print the usage line above, followed by the features that have a spec in `.claude/specs/`. Do not guess a feature name.

Your job is to coordinate two sub-agents, one after the other. Do not write tests, run tests or fix code yourself.

## Step 1: Find the feature

1. Match the feature name to a spec in `.claude/specs/`, ignoring case, punctuation and numeric prefixes. Partial matches count: `login` matches `login-and-logout.md`.
2. Find its existing test file in `tests/`, if any. Names can differ from the spec: `login-and-logout.md` is tested by `tests/test_login.py`.
3. Decide:
   - One match: continue.
   - Several matches: stop, list them, and ask which one is meant.
   - No spec, but the feature clearly exists in `app.py`: continue, and say in the report that there was no spec to test against.
   - No spec and no code: stop, say so, and list the available specs.
4. Record `git status --porcelain`, so that changes made by the sub-agents can be told apart from earlier ones.

## Step 2: Create the test cases

Start the `test-case-creator` sub-agent. Give it the feature name, the spec path (or that there is none) and the existing test file (or that there is none). Ask it to add only the missing cases, and to return its case table with the exact test names and file path.

Wait for its final report before going on. Never start the two sub-agents in parallel: the runner needs the finished tests.

If it fails, or stops with a question, stop here and report that. If it finds nothing to add because coverage is already complete, continue.

## Step 3: Run the test cases

Start the `test-case-runner` sub-agent. Give it the feature name, the spec path, the test file, and the list of cases and test names from Step 2. Ask it to check each listed case, run the whole feature test file, and then run the full suite for regressions.

Do not pass on the creator's pass or fail results or its bug suspicions. The runner should reach its own verdict.

Wait for its final report.

## Step 4: Check what changed

Run `git status --porcelain` again and compare it with Step 1. Only files under `tests/` should be new or changed. Report anything else as unexpected; do not revert it.

## Step 5: Report

Use the runner's results for every pass or fail. Keep it short:

1. **Verdict:** one line, such as "Profile page: 48 of 50 passed, 2 failed", plus the full suite's result.
2. **Test cases:** a table of case, test name, new or existing, and result. Group parametrized variations in one row.
3. **Failures:** for each, expected and actual results, the runner's classification, the likely cause with `file:line`, and a suggested fix. Leave this out if there are none.
4. **Files changed:** the test files added or edited.
5. **Not covered:** missing cases, browser checks and spec ambiguities.

If the two sub-agents disagree about a result or its cause, say so.

Do not fix failures, change application code or commit. If there are failures, end by asking whether to fix them.
