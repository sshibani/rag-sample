Create Implementation Plan for Issue: $ARGUMENTS

Follow these steps:

1. Use `gh issue view <issue-number>` to retrieve the issue details and requirements

2. Analyze the requirements and break them down into:
   - Technical approach and architecture decisions
   - Specific tasks/subtasks with estimated effort
   - Dependencies and prerequisites
   - Testing strategy
   - Potential risks and mitigation strategies

3. Structure the implementation plan with clear sections:
   ```markdown
   ## Implementation Plan

   ### Overview
   [Summary of the approach]

   ### Technical Details
   - Architecture decisions
   - Design patterns to use
   - Technologies/libraries needed

   ### Implementation Steps
   1. Task 1 with description
   2. Task 2 with description
   3. Task 3 with description

   ### Testing Plan
   - Unit tests: [what to test]
   - Integration tests: [what to test]
   - Manual testing: [steps to verify]

   ### Acceptance Criteria
   (From issue)
   - [ ] Criterion 1
   - [ ] Criterion 2

   ### Risks & Considerations
   - Potential blocker 1 and mitigation
   - Edge case 2 and handling

   **Estimated Effort**: X hours
   ```

4. Post the plan as a comment:
   ```bash
   gh issue comment <issue-number> --body "$(cat <<'EOF'
   <plan content>
   EOF
   )"
   ```

5. Optionally add label "status/planned":
   ```bash
   gh issue edit <issue-number> --add-label "status/planned"
   ```

6. Confirm the plan was added with `gh issue view <issue-number>`

Remember to use the GitHub CLI (`gh`) for all GitHub-related tasks.
