Check Issue Status: $ARGUMENTS

Follow these steps:

1. If issue number provided, use it directly
2. If no issue number, detect from current branch name:
   ```bash
   git branch --show-current
   ```
   Extract issue number from branch name pattern: `<type>/<slug>-<number>`

3. Fetch issue details:
   ```bash
   gh issue view <issue-number>
   ```

4. Check additional context:
   - Issue state (open/closed)
   - Labels (especially status/* labels)
   - Assignees
   - Comments count
   - Related PRs with `gh pr list --search "issue:<issue-number>"`

5. Display summary:
   - Issue title and number
   - Current state and labels
   - Last activity
   - Linked PRs (if any)
   - Key acceptance criteria status

6. If issue is linked to current branch, show branch status:
   ```bash
   git status --short --branch
   ```

Remember to use the GitHub CLI (`gh`) for all GitHub-related tasks.
