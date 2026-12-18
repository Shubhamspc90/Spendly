---
description: Commit, push, create PR, review, squash merge, and safely clean up after a feature is complete.
allowed-tools: Read, Bash, mcp__github__create_pull_request, mcp__github__merge_pull_request, mcp__github__delete_branch, mcp__github__list_pull_requests, mcp__github__get_pull_request_status
---

# /ship-feature

Complete the Git workflow for the current feature branch:

Commit → Push → Create PR → Verify → Confirm → Squash Merge → Cleanup.

## General Rules

1. Never commit directly to `main`.
2. Always use squash merge.
3. Never merge if PR creation fails.
4. Never assume an operation succeeded without verifying its actual result.
5. Never discard, overwrite, or modify unrelated user changes.
6. Never force-push.
7. Never delete a branch before verifying that its PR was successfully merged.
8. Stop immediately if any step fails.
9. Report the exact error and wait for instructions when a step fails.
10. Do not claim tests passed unless their execution confirms success.
11. Do not invent PR numbers, URLs, commit hashes, or tool results.
12. Use the actual registered GitHub MCP tool names and their schemas.
13. Never substitute an unavailable MCP tool with an invented tool name.

## Step 1 — Identify Current Branch

Run:

```bash
git branch --show-current
```

Store the result as `CURRENT_BRANCH`.

Rules:

- If the current branch is `main`, stop.
- Never perform this workflow directly on `main`.
- Confirm that the feature branch exists.
- Confirm that `main` exists locally.

Report the current branch.

## Step 2 — Check Git Status

Run:

```bash
git status --short
git status
git diff --stat
git diff --staged --stat
```

Check for:

- Uncommitted changes.
- Staged changes.
- Untracked files.
- Unrelated modifications.
- Existing user changes.

Do not discard or overwrite existing changes.

If unrelated changes are present, stop and ask the user how to handle them.

## Step 3 — Review Changes and Specification

Run:

```bash
git diff --staged
git diff
git log main..HEAD --oneline
```

Read the relevant feature specification from:

```text
.claude/specs/
```

Identify:

- Feature overview.
- Files changed.
- Definition of done.
- Testing instructions.

Review the actual implementation against the specification.

Do not assume the feature is complete without reviewing the changes.

## Step 4 — Generate Commit Message

Generate a Conventional Commit message.

Allowed types:

- `feat:` New feature.
- `fix:` Bug fix.
- `chore:` Configuration or tooling.
- `docs:` Documentation only.
- `test:` Test-related changes.
- `refactor:` Code restructuring.

Rules:

- Lowercase.
- No period at the end.
- Under 72 characters.
- Describe user-visible functionality rather than internal implementation.

Good:

`feat: add expense editing with validation`

Bad:

`feat: added update route in app.py`

Display the proposed commit message.

## Step 5 — Commit Changes

Stage only the intended feature files.

Do not blindly use `git add .` when unrelated changes or untracked files are present.

Run:

```bash
git add <intended-files>
git diff --cached
git commit -m "<generated-message>"
```

Verify:

```bash
git log -1 --oneline
git status --short
```

If commit fails, stop.

Report:

`✓ Committed — <commit-hash>`

## Step 6 — Push Feature Branch

Run:

```bash
git push -u origin CURRENT_BRANCH
```

Replace `CURRENT_BRANCH` with the actual branch name.

If the push fails because no upstream is configured, retry using:

```bash
git push -u origin CURRENT_BRANCH
```

Do not force-push.

Verify that the remote branch contains the expected commit.

If push fails, stop.

Report:

`✓ Pushed — CURRENT_BRANCH`

## Step 7 — Check Existing Pull Requests

Use:

`mcp__github__list_pull_requests`

Find PRs matching:

- Head: `CURRENT_BRANCH`
- Base: `main`
- Repository: `Shubhamspc90/Spendly`

Check both open and closed PRs.

Rules:

- If an open PR already exists, reuse it.
- Never create duplicate PRs.
- If a previously merged PR exists, stop and report it.
- If a closed but unmerged PR exists, stop and ask the user.

## Step 8 — Create Pull Request

If no existing PR exists, use:

`mcp__github__create_pull_request`

Create a PR from:

- Head: `CURRENT_BRANCH`
- Base: `main`

Title:

Use a plain English feature name.

Example:

`Add edit expense functionality`

Description:

```markdown
## What this PR does

<One paragraph from the feature specification overview.>

## Changes

- <File 1>: <Description>
- <File 2>: <Description>

## Definition of Done

- [x] <Completed requirement>
- [x] <Completed requirement>

## How to Test

1. Run `python app.py`.
2. Log in using the appropriate test account.
3. Follow the feature-specific testing instructions.
```

Rules:

- Include every relevant changed file.
- Copy the actual Definition of Done from the specification.
- Mark an item `[x]` only if it has been verified.
- Never invent test results.
- Do not expose passwords, API keys, or secrets in the PR description.

Verify that the PR was successfully created.

Store:

- PR number.
- PR URL.
- Head branch.
- Base branch.

Report:

`✓ PR created — <PR URL>`

If PR creation fails, stop immediately.

## Step 9 — Verify Pull Request

Use:

`mcp__github__get_pull_request_status`

Check:

1. PR is open.
2. Head branch matches `CURRENT_BRANCH`.
3. Base branch is `main`.
4. Required CI checks pass.
5. No merge conflicts exist.
6. Required reviews are satisfied.

If required checks are pending or failing, stop.

Do not merge a PR with failing required checks.

Report the PR status and check results.

## Step 10 — Ask for Merge Confirmation

Before merging, show:

- PR number and URL.
- PR title.
- Changed files.
- CI status.
- Merge method: Squash.

Ask:

"PR is ready to merge using squash merge. Shall I proceed?"

Wait for explicit user confirmation.

Do not merge before confirmation.

## Step 11 — Squash Merge

After confirmation, use:

`mcp__github__merge_pull_request`

Parameters:

- `pull_number`: Verified PR number.
- `merge_method`: `squash`.

Verify that GitHub confirms successful merging.

If merging fails, stop.

Report:

`✓ PR merged to main`

## Step 12 — Verify Merge

Use GitHub MCP to verify:

- PR state is closed.
- PR is marked as merged.
- Merge timestamp or merge confirmation is available.

Do not continue if merge cannot be verified.

## Step 13 — Delete Remote Feature Branch

Only after successful merge verification, use:

`mcp__github__delete_branch`

Delete:

`CURRENT_BRANCH`

Verify that the remote branch deletion succeeded.

Report:

`✓ Remote branch deleted`

## Step 14 — Switch to Main and Pull

Check that the working tree is safe to switch branches.

Run:

```bash
git checkout main
git pull --ff-only origin main
```

Verify:

```bash
git status
git log -1 --oneline
```

If checkout or pull fails, stop.

Do not use destructive reset commands to force synchronization.

Report:

`✓ Switched to main — up to date`

## Step 15 — Delete Local Feature Branch

Only after:

- PR merge is verified.
- Remote branch deletion is verified.
- Main is successfully updated.

Run:

```bash
git branch -D CURRENT_BRANCH
```

Verify:

```bash
git branch
```

Report:

`✓ Local branch deleted`

## Final Summary

Display:

--------------------------------------------------
/ship-feature complete ✓

✓ Committed — <commit-hash>
✓ Pushed — <branch-name>
✓ PR created — <PR URL>
✓ PR squash merged
✓ Remote branch deleted
✓ Switched to main — up to date
✓ Local branch deleted

Next: run /create-spec for the next feature.
--------------------------------------------------

## Failure Handling

If any operation fails:

1. Stop the workflow immediately.
2. Do not execute subsequent steps.
3. Report the exact failed command or MCP operation.
4. Explain the failure briefly.
5. Preserve existing commits and user changes.
6. Wait for user instructions.

If GitHub MCP is disconnected or its tools are unavailable, stop and report:

"GitHub MCP is not connected or its required tools are unavailable. Run /mcp to check the connection and available tools."

Never claim that a PR was created, merged, or deleted without verified confirmation.