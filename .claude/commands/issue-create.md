Create GitHub Issue: $ARGUMENTS

Follow these steps:

1. Parse the arguments to extract:
   - Area (frontend, backend, infra, docs)
   - Type (feature, bug, chore, enhancement)
   - Title/description from user input

2. Use the GitHub issue template from CLAUDE.md to structure the issue:
   ```markdown
   ## Context
   [Why is this needed? What problem does it solve?]

   ## Requirements
   [What needs to be built or changed?]
   - Requirement 1
   - Requirement 2

   ## Out of Scope
   [What is explicitly NOT included in this issue?]

   ## Acceptance Criteria
   [How will we know this is complete?]
   - [ ] Criterion 1: Specific, testable condition
   - [ ] Criterion 2: Specific, testable condition

   ## Test Plan
   [How should this be tested?]
   - [ ] Unit tests added for X
   - [ ] Manual testing: steps to verify

   ## Impact & Risk
   **Impact**: [High/Medium/Low - who/what is affected?]
   **Risk**: [High/Medium/Low - what could go wrong?]
   **Rollback Plan**: [How to revert if needed]

   ## Links & References
   - Related issue: #XXX
   ```

3. Create the issue using:
   ```bash
   gh issue create \
     --title "[Area] Title" \
     --body "$(cat <<'EOF'
   <issue body>
   EOF
   )" \
     --label "area/<area>,type/<type>,status/ready"
   ```

4. Confirm creation with `gh issue view <number>`

5. Display the issue URL and number to the user

Remember to use the GitHub CLI (`gh`) for all GitHub-related tasks.
