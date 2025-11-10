## Next Command

markdownCreate Detailed Implementation Plan in Issue: $ARGUMENTS.

Follow these steps:

1. Retrieve the target issue  
   * Use `gh issue view $ISSUE --json number,title,body,url,labels,assignees` to confirm the issue and gather context

2. Extract and structure high-level requirements  
   * Parse the issue body to list requirements as bullets (e.g., “Requirements:” section)  
   * If not present, summarize from the body and comments with `gh issue view $ISSUE --comments`

3. Draft a detailed implementation plan locally  
   * Create a plan with: scope, assumptions, architecture/approach, tasks and sub-tasks, data model changes, APIs, acceptance criteria, risks, and rollout plan  
   * Break work into actionable, checkable tasks with owners and estimates

4. Add the plan to the issue as a comment  
   * Use `gh issue comment $ISSUE --body-file plan.md` (recommended) or `--body "..."` if short

5. Optionally update the issue body to include a “Plan” section  
   * Use `gh issue edit $ISSUE --body-file updated_issue.md` if you want the plan embedded in the main description

6. Cross-link related work  
   * Reference PRs or other issues: “Related: #123, #456” using `gh issue comment`

7. Assign, label, and set milestones  
   * Use `gh issue edit $ISSUE --add-label "implementation-plan","ready" --assignee $OWNER --milestone "vX.Y"`

8. Confirm updates  
   * Run `gh issue view $ISSUE --comments` to verify the plan is visible and formatted correctly

Action points

| Step | Command | Notes |
|---|---|---|
| 1 | gh issue view $ISSUE --json number,title,body,url,labels,assignees | Validate target issue |
| 2 | gh issue view $ISSUE --comments | Gather extra context |
| 3 | n/a (author plan locally as plan.md) | Include tasks, AC, risks |
| 4 | gh issue comment $ISSUE --body-file plan.md | Attach the plan |
| 5 | gh issue edit $ISSUE --body-file updated_issue.md | Optional: embed in issue body |
| 6 | gh issue comment $ISSUE --body "Related: #ID1 #ID2" | Cross-links |
| 7 | gh issue edit $ISSUE --add-label "implementation-plan","ready" --assignee $OWNER --milestone "vX.Y" | Triage |
| 8 | gh issue view $ISSUE --comments | Verify outcome |

Template for plan.md

```md
# Implementation Plan: <Issue Title> (#<Issue Number>)

## Scope
* In-scope:
    * ...
* Out-of-scope:
    * ...

## Assumptions
* ...

## Approach / Architecture
* High-level design
* Components and responsibilities
* Data model changes (schemas/migrations)
* APIs (endpoints, methods, request/response, status codes)
* Config/feature flags
* Observability (logs/metrics/traces)

## Tasks
* Core
    * [ ] Task 1 (Owner: @user, Est: 0,5d)
    * [ ] Task 2 (Owner: @user, Est: 1d)
* QA
    * [ ] Test plan and cases
    * [ ] Automated tests (unit/integration/e2e)
* Docs
    * [ ] Update README/ADR/Changelog

## Acceptance Criteria
* [ ] Criterion 1
* [ ] Criterion 2

## Risks & Mitigations
* Risk: ...
    * Mitigation: ...

## Rollout
* Environment changes
* Migration/Backfill steps
* Feature flag rollout plan
* Monitoring and rollback strategy

## References
* Issue: <issue URL>
* Related: #..., PR: #...
```

Inline version (no file)

* gh issue comment $ISSUE --body "$(cat << 'EOF'
    <paste the plan content here>
EOF
  )"

