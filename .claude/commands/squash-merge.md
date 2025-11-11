Squash Merge Pull Request: $ARGUMENTS

This command performs a squash merge with proper commit message format.

Follow these steps:

1. Parse PR number from arguments or detect from current branch

2. Fetch PR details:
   ```bash
   gh pr view <pr-number> --json title,body,headRefName,number
   ```

3. Extract issue number from PR body (look for `Fixes #N` or `Closes #N`)

4. Verify PR is ready to merge:
   ```bash
   gh pr checks <pr-number>
   ```
   Ensure all checks pass

5. Get commit summary from branch:
   ```bash
   git log main..HEAD --oneline
   ```

6. Build squash commit message:
   ```
   type(scope): PR title (#PR_NUMBER)

   Fixes #<issue-number>

   - Summary point 1 from commits
   - Summary point 2 from commits
   - Summary point 3 from commits

   All acceptance criteria met.
   Build and tests passing.
   ```

7. Perform squash merge:
   ```bash
   gh pr merge <pr-number> --squash --delete-branch --body "$(cat <<'EOF'
   <squash commit message>
   EOF
   )"
   ```

8. Verify merge succeeded:
   ```bash
   gh pr view <pr-number>
   ```

9. Verify issue was auto-closed:
   ```bash
   gh issue view <issue-number>
   ```

10. Display post-merge actions:
    ```
    ✓ PR #X merged successfully
    ✓ Issue #Y automatically closed
    ✓ Branch deleted

    Post-merge actions:
    - Update local main: git checkout main && git pull
    - Delete local branch: git branch -d <branch-name>
    - Update CLAUDE.md if needed
    - Tag release if applicable
    ```

11. Optionally clean up local branch:
    ```bash
    git checkout main
    git pull origin main
    git branch -d <branch-name>
    ```

**Important**: Only use this command after `/pre-merge-check` passes.

Remember to use the GitHub CLI (`gh`) for all GitHub-related tasks.
