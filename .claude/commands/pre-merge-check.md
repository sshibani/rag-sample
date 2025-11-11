Pre-Merge Validation Checklist: $ARGUMENTS

This command verifies all merge criteria are met before merging a PR, analyzes review comments, and automatically handles fixes.

Follow these steps:

1. Extract PR number from arguments or detect from current branch:
   ```bash
   git branch --show-current
   # Extract issue number and find linked PR
   gh pr list --search "head:<branch-name>"
   ```

2. Fetch PR and issue details:
   ```bash
   gh pr view <pr-number> --json title,state,isDraft,mergeable,reviews
   gh pr checks <pr-number>
   ```

3. Analyze PR review comments for priority labels:
   ```bash
   gh api repos/{owner}/{repo}/pulls/<pr-number>/comments
   ```

   Look for priority markers in review comments:
   - **P0 / must fix before merge**: Critical issues blocking merge
   - **P1 / should fix soon**: Important issues to track
   - **P2 / nice to have**: Optional improvements

   For each P0 comment found:
   - Extract the issue description and file/line context
   - Implement the fix on the current branch
   - Run relevant tests to verify fix
   - Commit with message: `fix: address P0 review comment - <summary> (#<pr-number>)`

   For each P1 comment found:
   - Create a new GitHub issue with:
     - Title: `[P1 Follow-up] <summary from review comment>`
     - Body: Include context from PR #<pr-number>, file/line reference, and reviewer's suggestion
     - Labels: `type/enhancement`, `priority/high`, `needs-triage`
     - Reference: `Follow-up from PR #<pr-number> review`
   - Post comment on original PR linking to the new issue

   Example workflow:
   ```bash
   # Fetch review comments
   gh api repos/OWNER/REPO/pulls/40/comments --jq '.[] | select(.body | test("P0|must fix")) | {path, line, body}'

   # For P0 fixes:
   # 1. Make the code change
   # 2. Test the fix
   git add <files>
   git commit -m "fix: address P0 review comment - <summary> (#40)"
   git push

   # For P1 issues:
   gh issue create --title "[P1 Follow-up] <summary>" \
     --body "Follow-up from PR #40 review by @reviewer\n\n<comment-body>\n\nFile: <path>:<line>" \
     --label "type/enhancement,priority/high,needs-triage"

   # Link back to PR
   gh pr comment 40 --body "Created follow-up issue #<new-issue-number> for P1 item"
   ```

4. Run validation checklist:

   **Issue Linkage**
   - [ ] PR is linked to issue via `Fixes #N` or `Closes #N`
   - [ ] PR title follows convention: `type(scope): description`
   - [ ] All commits reference issue number `(#N)`

   **Code Quality**
   - [ ] Backend tests pass: `cd rag-app && .venv/bin/python -m pytest`
   - [ ] Backend linting passes: `cd rag-app && .venv/bin/ruff check src/ tests/`
   - [ ] Backend type checking passes: `cd rag-app && .venv/bin/mypy src/`
   - [ ] Frontend build passes: `cd web && npm run build`
   - [ ] Frontend linting passes: `cd web && npm run lint`

   **Documentation**
   - [ ] CLAUDE.md updated if API/architecture changed
   - [ ] README updated if user-facing features added
   - [ ] Environment variables in `.env.example`
   - [ ] PR description includes implementation summary

   **GitHub Status**
   - [ ] PR is not in draft mode
   - [ ] All CI checks passing
   - [ ] No merge conflicts
   - [ ] Required reviews approved

   **Acceptance Criteria**
   - [ ] Fetch issue and check all acceptance criteria marked complete

   **Review Comment Analysis**
   - [ ] All P0 (must fix) comments addressed and committed
   - [ ] P1 (should fix soon) issues created and linked
   - [ ] P2 (nice to have) comments acknowledged

5. For each failed check:
   - Display clear error message
   - Show what needs to be fixed
   - Suggest corrective action

6. Display final summary:
   ```
   Pre-Merge Check Results:
   ✓ All validation checks passed
   ✓ Documentation updated
   ✓ CI checks passing
   ✓ Acceptance criteria met
   ✓ Review comments analyzed:
     - P0 fixes: 2 addressed and committed
     - P1 issues: 3 created (#X, #Y, #Z)
     - P2 comments: 1 acknowledged

   Ready to merge!
   ```

   Or if failures:
   ```
   Pre-Merge Check Failed:
   ✗ Backend tests failing (3 failures)
   ✗ CLAUDE.md not updated
   ✗ 2 acceptance criteria not met
   ✗ 1 P0 review comment not addressed

   Please address these issues before merging.
   ```

   If P0 comments remain unfixed:
   ```
   🚨 BLOCKING: P0 Review Comments Not Addressed

   The following must be fixed before merge:

   1. [file.py:123] Reviewer @username:
      "P0: This could cause a race condition..."

      Action: Implement proper locking mechanism
      File: src/module/file.py:123

   Please fix these issues and run /pre-merge-check again.
   ```

7. If all checks pass, suggest:
   ```
   Ready to merge! Run:
   /squash-merge <pr-number>
   ```

Remember:
- All checks must pass before merging to maintain code quality
- P0 (must fix) comments are BLOCKING and must be resolved
- P1 (should fix soon) comments become tracked issues for follow-up
- Review comments are analyzed automatically on each run
