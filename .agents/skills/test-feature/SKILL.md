
---
name: test-feature
description: Writes and runs tests for a specific Spendly feature. Pass the spec name, e.g. $test-feature 05-backend-connection.
---

Run the full testing pipeline for the feature specified
in the user's invocation. Refer to the argument as SPEC_NAME.

If no argument is provided, stop immediately and say:
"Please provide a spec name. Usage:
$test-feature <spec-name>"

If `.agents/specs/<SPEC_NAME>.md` does not exist,
stop immediately and report the missing spec file.

---

## Step 1: Write Tests

Spawn the **spendly-test-writer** custom subagent
with the following context:

- Spec file: `.agents/specs/<SPEC_NAME>.md`
- Source files to read for structure:
  - `app.py`
  - `database/` directory
- Output test file: `tests/test_<SPEC_NAME>.py`
- Instruction: Write tests based on what the spec
  says the feature SHOULD do. Do NOT derive test
  logic from the implementation. Cover happy paths,
  edge cases, auth guards, validation errors,
  and DB side effects.

Wait for spendly-test-writer to fully complete
and confirm the test file exists before Step 2.

---

## Step 2: Run Tests

Spawn the **spendly-test-runner** custom subagent
with the following context:

- Test file: `tests/test_<SPEC_NAME>.py`
- Spec file: `.agents/specs/<SPEC_NAME>.md`
- Source files for failure diagnosis:
  - `app.py`
  - `database/` directory
- Run command:
  `python -m pytest tests/test_<SPEC_NAME>.py -v`
- Instruction: Run ONLY the specified test file.
  Analyze failures against the tests, specification,
  and source files. Classify failures as bugs or
  missing features.

Wait for the test runner to complete.

---

## Handoff Rules

- Do NOT start Step 2 until Step 1 is complete.
- Do NOT attempt to fix application code.
- Do NOT run tests beyond the specified test file.
- If the test writer fails, stop and report why.
- Do NOT modify the real application database.
- Respect Codex sandbox and approval rules.

---

## Final Output

### Testing Pipeline Report — <SPEC_NAME>

**Step 1 — Tests Written**
- List each test with a one-line description
  of the spec requirement it validates.

**Step 2 — Test Results**
- Mirror the spendly-test-runner's structured report.

**Verdict**
- Ready for code review — all tests pass.
- Needs fixes — list failing tests and root causes.
- Blocked — testing could not be completed.
