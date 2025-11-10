Create Implementation Plan for Issue: $ARGUMENTS

Follow these steps:

1. Use `gh issue view <issue-number>` to retrieve the issue details and high-level requirements
2. Analyze the requirements and break them down into:
   - Technical approach and architecture decisions
   - Specific tasks/subtasks with estimated effort
   - Dependencies and prerequisites
   - Testing strategy
   - Potential risks and mitigation strategies
3. Structure the implementation plan with clear sections:
   - **Overview**: Summary of the approach
   - **Technical Details**: Architecture, design patterns, technologies
   - **Implementation Steps**: Ordered list of tasks with descriptions
   - **Testing Plan**: Unit tests, integration tests, validation steps
   - **Acceptance Criteria**: How to verify completion
   - **Risks & Considerations**: Potential blockers or edge cases
4. Format the plan in markdown for readability
5. Add the implementation plan to the issue using `gh issue edit <issue-number> --body-file -` or `gh issue comment <issue-number> --body-file -`
6. Optionally add labels like "planned", "ready-for-development" using `gh issue edit <issue-number> --add-label "planned"`
7. Confirm the plan was added successfully with `gh issue view <issue-number>`

Remember to use the GitHub CLI (`gh`) for all GitHub-related tasks.
