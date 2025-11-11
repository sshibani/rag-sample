Create Pull Request: $ARGUMENTS

Follow these steps:

1. Extract issue number from current branch:
   ```bash
   git branch --show-current
   ```

2. Ensure branch is pushed to remote:
   ```bash
   git push -u origin <branch-name>
   ```

3. Fetch issue details for PR context:
   ```bash
   gh issue view <issue-number> --json title,body,labels
   ```

4. Generate PR title from issue:
   - Format: `type(scope): descriptive summary`
   - Extract type from branch name or issue labels
   - Example: `feat(web): Admin controls for datastore management`

5. Build PR body using template from CLAUDE.md:
   ```markdown
   Fixes #<issue-number>

   ## Summary
   [1-2 sentence description]

   ## Scope of Change
   - [ ] Backend changes
   - [ ] Frontend changes
   - [ ] Database/infrastructure changes
   - [ ] API changes (breaking/non-breaking)

   ## Implementation Details
   ### What Was Implemented
   - Feature/fix 1 with rationale
   - Feature/fix 2 with rationale

   ### Files Changed
   **Created (N files)**
   - `path/to/file` - Purpose

   **Modified (N files)**
   - `path/to/file` - What changed

   ### Design Decisions
   1. **Decision**: Rationale
   2. **Alternative**: Why rejected

   ## Testing
   - [ ] Unit tests added/updated
   - [ ] Integration tests added/updated
   - [ ] Manual testing performed
   - [ ] All tests pass locally
   - [ ] Build succeeds without errors

   ## Breaking Changes
   [List breaking changes or "None"]

   ## Rollback Plan
   [How to revert if needed]

   ## Acceptance Criteria
   (From issue #<issue-number>)
   - [ ] Criterion 1
   - [ ] Criterion 2
   ```

6. Analyze recent commits to populate implementation details:
   ```bash
   git log main..HEAD --oneline
   ```

7. List changed files:
   ```bash
   git diff main..HEAD --name-status
   ```

8. Create PR:
   ```bash
   gh pr create \
     --title "type(scope): title" \
     --body "$(cat <<'EOF'
   <pr body>
   EOF
   )"
   ```

9. Display PR URL and remind user to:
   - Verify all acceptance criteria are met
   - Run `/pre-merge-check` before merging

Remember to use the GitHub CLI (`gh`) for all GitHub-related tasks.
