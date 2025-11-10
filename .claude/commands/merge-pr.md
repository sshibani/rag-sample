Merge PR and Close Related Issues: $ARGUMENTS.

Follow these steps:

1. Use `gh pr view` to get the PR details and verify it's ready to merge
2. Check PR status, approvals, and CI checks with `gh pr checks`
3. Review all PR comments with `gh pr view --comments` and categorize concerns:
   - Critical/major concerns: Fix immediately in the current branch
   - Minor recommendations: Track as follow-up issues
4. For critical/major concerns found in comments:
   - Implement the fixes in the codebase
   - Write and run tests to verify fixes
   - Commit changes with descriptive message referencing the PR comment
   - Push changes to the PR branch
5. For minor recommendations, create GitHub issues using `gh issue create` with:
   - Descriptive title referencing the recommendation
   - Link back to the original PR and comment
   - Appropriate labels (e.g., "enhancement", "follow-up", "minor")
6. Identify related issues from PR description (look for "Fixes #", "Closes #", etc.)
7. Review the changes with `gh pr diff` if needed
8. Merge the PR using `gh pr merge` with appropriate strategy (merge/squash/rebase)
9. Verify related issues are auto-closed, or manually close with `gh issue close` if needed
10. Confirm successful merge and issue closure with `gh pr view` and `gh issue view`

Remember to use the GitHub CLI (`gh`) for all GitHub-related tasks.