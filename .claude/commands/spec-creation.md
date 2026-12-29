---
description: Create a feature branch and generate a detailed feature specification under .claude/specs/ for a given feature name.
argument-hint: <feature_name>
allowed-tools: Read, Glob, Grep, Bash (ls:*, mkdir:*, git:*), Write
---
Arguments: `$ARGUMENTS`

Expected form: `<feature_name>` (one feature name, free text, e.g. `user registration and login` or `budget alerts`).

If `$ARGUMENTS` is empty, stop and print the usage line above. Do not guess a feature name.

Your job is to create a feature branch and write one Markdown specification file in `.claude/specs/`. Do not modify any application code. The only file you create or write is the spec. Creating the branch does not change any file.

## Step 0: Create the feature branch

Do this before anything else. If any check here fails, stop and report the problem. Do not create the specification file.

1. Record the starting state: `git branch --show-current` and `git status --porcelain`. If there are uncommitted changes, list them in the final report, since they will carry over onto the new branch.
2. Build the branch name: `feature/<slug>`, where `<slug>` is built from the feature name as described in Step 1, item 2. Example: `user registration and login` becomes `feature/user-registration-login`.
3. Make the name unique. Check both local and remote-tracking refs:
   - `git show-ref --verify --quiet refs/heads/<branch>`
   - `git show-ref --verify --quiet refs/remotes/origin/<branch>`

   If either exists, try `<branch>-2`, `<branch>-3`, and so on, until neither exists. Never switch to or reuse an existing branch. Do not run `git fetch` here, since it needs the network. Mention in the report that remote state was checked from local refs only.
4. Create and switch to the branch with `git switch -c <branch>`. This command fails if the branch exists, which is a second safety check. If it fails, stop and report the exact git error message.
5. Confirm with `git branch --show-current` that the current branch equals `<branch>`. If it does not, stop and report the mismatch.

Branch creation starts from the current `HEAD`. Report the base branch name in the final report.

## Step 1: Prepare the output location and filename

1. Create the directory if it does not exist: `mkdir -p .claude/specs`.
2. Build a slug from the feature name: lowercase, spaces and punctuation replaced with `-`, repeated dashes collapsed, no leading or trailing dash. Example: `User Registration & Login` becomes `user-registration-login`.
3. Check for an existing file with that slug (`ls .claude/specs/`). If `<slug>.md` already exists, do not overwrite it. Use `<slug>-2.md`, `<slug>-3.md`, and so on, until the name is free.
4. Use the resulting path for all later steps.

## Step 2: Analyze the codebase before drafting

Read enough of the project to write a spec that matches how it is actually built. At minimum:

- `CLAUDE.md`, `README.md`, and any files in `.claude/specs/` and `.claude/plans/` that relate to the feature. Existing specs show the expected style and may define dependencies.
- The project layout (`ls`, `Glob`). Identify the entry point, routes or controllers, templates, data access layer, and database schema (for example `database/db.py` and `spendly.db`).
- Existing features that the new feature touches or resembles: their routes, models, templates, and validation. Use `Grep` to find the names and terms related to the feature.
- Existing conventions for errors, validation, password handling, sessions, and naming, so the spec reuses them instead of inventing new ones.
- `git log --oneline -20` to see recent related work.

Note what is already present and what is missing. Base the spec on what you found, not on assumptions. If something important cannot be determined from the code, record it under "Open Questions" in the spec instead of guessing.

## Step 3: Write the specification

Write the file with these sections, in this order. Every section must be filled in with concrete content. Write "Not applicable" only when that is genuinely true, and say why.

### Feature Overview
What the feature is, who uses it, and where it sits in the app. Two to four short paragraphs.

### Problem Statement
The problem it solves and why it is needed now. Describe the current behavior or gap, citing existing code where relevant.

### Goals & Expected Outcomes
A bulleted list of what the feature should achieve, with a measurable or observable outcome for each goal.

### Functional Requirements
Numbered requirements (FR-1, FR-2, ...). Each one is a specific behavior that must be implemented, written so it can be checked. Name the screens, routes, forms, fields, and messages involved.

### Technical Requirements
- **Components**: the files and modules to create or change, with their paths.
- **Routes / APIs**: method, path, request inputs, response or redirect, and status codes.
- **Data models**: table and column definitions (SQL), including constraints, indexes, and foreign keys. Note any schema change and how existing data is migrated.
- **Services & integrations**: external services, libraries, or internal helpers used. Name the exact existing helpers to reuse.
- **Security**: how passwords are hashed, how sessions are managed, and what input is escaped or validated.

### User Flow
A numbered, step-by-step walk-through of the main path, then the alternative paths. For each step, state what the user sees and does and what the system does in response.

### Edge Cases & Error Handling
A table or list of failure scenarios and boundary conditions. For each one, state the trigger, the expected system behavior, and the message or status shown to the user. Cover at least: empty input, invalid input, duplicates, missing records, unauthorized access, and server or database errors.

### Validation & Business Rules
Every constraint, with the exact rule. Examples: field lengths, allowed characters, format checks, uniqueness, minimum password length, and rules that depend on the state of other records. State where each rule is enforced (client, server, or database).

### Acceptance Criteria
A checklist (`- [ ]`) of testable conditions. Each item must be verifiable by running the app or a test. The feature is complete only when every item passes.

### Testing Requirements
- **Unit tests**: functions and validators to cover, with example inputs and expected outputs.
- **Integration / route tests**: request scenarios and expected responses.
- **Manual checks**: the user-facing steps to try in the browser.
- Name the test file paths that should be created or extended, following existing test conventions. If the project has no test setup, say so and describe the minimum needed.

### Dependencies & Considerations
- Existing features and code this depends on, and any that it could break.
- New dependencies (packages) and why they are needed. Prefer existing dependencies.
- Migration, rollout, and backward-compatibility concerns.
- Performance, privacy, and logging considerations.

### Open Questions
Anything you could not determine from the code that the implementer should confirm. Leave this section in the file even if it is empty ("None.").

## Step 4: Quality bar

Before you finish, check the draft against these rules:

- Another developer or AI coding agent could implement the feature from this document alone, without asking follow-up questions.
- Every file path, route, table, and helper name mentioned exists in the codebase or is explicitly marked as new.
- Requirements use precise words such as "must", "must not", and exact values. Avoid "should be nice" or "etc."
- No section is a placeholder.

## Step 5: Report

When the file is written, reply with:

- The branch that was created and switched to, with the base branch it started from. Note any name change made to avoid a collision.
- Any uncommitted changes that carried over onto the new branch, from Step 0.
- The full path of the spec file that was created.
- A short list of its section names.
- The number of functional requirements and acceptance criteria.
- Any open questions the user should answer before implementation starts.

Do not modify any file other than the new spec. Do not change application code, schema, tests, or other commands. Do not commit, push, or delete branches.
