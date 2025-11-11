Generate Changelog Entry: $ARGUMENTS

This command generates a changelog entry from current branch commits.

Follow these steps:

1. Get current branch name:
   ```bash
   git branch --show-current
   ```

2. Extract issue number from branch name

3. Fetch all commits from current branch:
   ```bash
   git log main..HEAD --pretty=format:"%s"
   ```

4. Analyze commits to categorize changes:
   - **Features**: Commits starting with `feat(`
   - **Fixes**: Commits starting with `fix(`
   - **Refactoring**: Commits starting with `refactor(`
   - **Documentation**: Commits starting with `docs(`
   - **Tests**: Commits starting with `test(`
   - **Chores**: Commits starting with `chore(`

5. Get issue details for context:
   ```bash
   gh issue view <issue-number> --json title,labels
   ```

6. Generate changelog entry in format:
   ```markdown
   ## [Unreleased]

   ### Added
   - Feature 1 from commits (#issue)
   - Feature 2 from commits (#issue)

   ### Fixed
   - Bug fix 1 (#issue)
   - Bug fix 2 (#issue)

   ### Changed
   - Refactoring 1 (#issue)
   - Improvement 1 (#issue)

   ### Documentation
   - Documentation update (#issue)
   ```

7. For CLAUDE.md changelog (top of file):
   ```markdown
   - **YYYY-MM-DD**: Brief summary of change
   ```

8. Display generated changelog to user

9. Offer to:
   - Add to CLAUDE.md changelog section
   - Add to CHANGELOG.md if it exists
   - Copy to clipboard for PR description

**Changelog best practices**:
- Group by change type (Added, Fixed, Changed, Removed)
- Use present tense ("Add" not "Added")
- Reference issue numbers
- Focus on user-facing changes
- Keep descriptions concise

Example output:
```
Changelog Entry for Issue #42:

- **2025-11-11**: Implement admin controls for datastore management

Details:
### Added
- Admin statistics component showing collection overview
- Admin actions for flush/recreate/delete operations
- Admin debug search for vector query testing
- Admin documents browser with pagination
- 9 new admin API proxy routes in frontend

Would you like to add this to CLAUDE.md?
```

Remember: Changelogs help users understand what changed!
