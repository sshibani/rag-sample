Start Work on Issue: $ARGUMENTS

Follow these steps:

1. Parse the issue number from arguments

2. Fetch issue details to extract title:
   ```bash
   gh issue view <issue-number> --json title,labels
   ```

3. Determine branch type from issue labels:
   - `type/feature` → `feature/`
   - `type/bug` or `type/fix` → `fix/`
   - `type/chore` → `chore/`
   - `type/docs` → `docs/`
   - `type/refactor` → `refactor/`
   - Default → `feature/`

4. Generate short slug from issue title:
   - Convert to lowercase
   - Replace spaces with hyphens
   - Remove special characters
   - Limit to 3-4 words
   - Example: "Add admin controls for datastore" → "admin-controls"

5. Create branch name: `<type>/<slug>-<issue-number>`
   Example: `feature/admin-controls-42`

6. Ensure on latest main:
   ```bash
   git checkout main
   git pull origin main
   ```

7. Create and checkout new branch:
   ```bash
   git checkout -b <branch-name>
   ```

8. Optionally add label "status/in-progress" to issue:
   ```bash
   gh issue edit <issue-number> --add-label "status/in-progress"
   ```

9. Display success message with:
   - Branch name created
   - Issue link
   - Reminder to use `/commit` for commits with auto-issue linking

Remember to use the GitHub CLI (`gh`) for all GitHub-related tasks.
