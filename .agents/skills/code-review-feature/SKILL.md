
---
name: code-review-feature
description: Runs parallel security and quality code review for a specific Spendly feature. Pass the spec name, e.g. $code-review-feature 03-login.
---

Run the full code review pipeline for the feature
specified in the user's invocation.
Refer to the argument as SPEC_NAME.

If no argument is provided, stop immediately and say:
"Please provide a spec name. Usage: $code-review-feature
<spec-name> e.g. $code-review-feature 03-login"

## Pre-flight Check

Verify that `.agents/specs/<SPEC_NAME>.md` exists.
If not, report the missing spec file and stop.

Before spawning any subagents, collect the diff:
- Run `git diff` for unstaged changes
- Run `git diff --staged` for staged changes
- Combine both into a single diff

If both are empty, stop immediately and say:
"No changes detected. Implement the feature before
running code review."

---

## Step 1: Parallel Review

Spawn both custom subagents using Codex's native
subagent functionality with the same context:

**spendly-security-reviewer** receives:
- The combined diff from the pre-flight check
- Spec file: `.agents/specs/<SPEC_NAME>.md`
- Source files to reference: `app.py` and
  `database/` directory
- Instruction: Review only the changed code for
  security vulnerabilities. Do not comment on quality
  or style.

**spendly-quality-reviewer** receives:
- The combined diff from the pre-flight check
- Spec file: `.agents/specs/<SPEC_NAME>.md`
- Source files to reference: `app.py`, `database/`
  directory, and `templates/` directory
- Instruction: Review only the changed code for quality,
  Flask best practices, and maintainability. Do not
  comment on security concerns.

Spawn both subagents before waiting for either.
Both must run in parallel.

---

## Step 2: Unified Report

Once both subagents have completed, combine their
findings into a single unified report. De-duplicate
overlapping findings. If both agents flagged the
same line for different reasons, merge them into one
finding with both perspectives noted.

Structure the combined report as:

# Code Review Report — <SPEC_NAME>

## Security Findings
[spendly-security-reviewer output]

## Quality Findings
[spendly-quality-reviewer output]

## Combined Action Plan

Ordered checklist prioritized by severity:

1. Critical/High security findings
2. Quality CHANGES REQUESTED items
3. Medium/Low security findings
4. Quality APPROVED WITH SUGGESTIONS items

## Overall Verdict

- APPROVED — ready to commit
- APPROVED WITH SUGGESTIONS — can commit, address
  suggestions in future steps
- CHANGES REQUESTED — must fix before committing,
  see action plan above

Determine the verdict from the combined findings.

---

## Step 3: Ask for Approval

After presenting the unified report, ask:

"Do you want me to implement the action plan now?"

Wait for explicit user confirmation before making
any changes. Do not touch any files until the user
approves.

---

## Rules

- Do NOT edit any files before user approval.
- Both reviewers must run in parallel.
- Do NOT skip the pre-flight diff check.
- Do NOT proceed if the spec file at
  `.agents/specs/<SPEC_NAME>.md` does not exist.
- If either subagent fails or returns no output,
  report it and do not present a partial review
  as complete.
- Respect Codex sandbox and approval rules.
