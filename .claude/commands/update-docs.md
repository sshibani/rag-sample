Update Documentation: $ARGUMENTS

This command helps update CLAUDE.md with API changes, architecture updates, or workflow modifications.

Follow these steps:

1. Determine what changed based on arguments or current branch:
   ```bash
   git diff main..HEAD --name-only
   ```

2. Analyze changes for documentation impact:
   - **API Changes**: New endpoints, modified request/response schemas
   - **Architecture Changes**: New modules, design patterns, flow changes
   - **Configuration Changes**: New environment variables, settings
   - **Workflow Changes**: New commands, process updates
   - **Dependencies**: New packages or version updates

3. Read current CLAUDE.md:
   ```bash
   cat CLAUDE.md
   ```

4. Identify sections to update:
   - **API Endpoints** - For new/modified endpoints
   - **Environment Variables** - For new config
   - **Architecture** - For structural changes
   - **Development Commands** - For new scripts/commands
   - **Key Implementation Details** - For logic changes
   - **Testing Strategy** - For new test patterns
   - **Changelog** - Add entry at top with date

5. For new API endpoints, add to relevant section:
   ```markdown
   - `POST /new-endpoint`: Description (JSON)
     - Body: `RequestSchema` with fields
     - Returns: `ResponseSchema` with fields
     - Example: `{"field": "value"}`
   ```

6. For new environment variables, add to relevant .env section:
   ```markdown
   - `NEW_VAR`: Description (default: `value`)
   ```

7. Update changelog at top of CLAUDE.md:
   ```markdown
   **Changelog:**
   - **YYYY-MM-DD**: Brief description of change
   ```

8. Make the updates to CLAUDE.md using the Edit tool

9. Verify updates are correct:
   ```bash
   git diff CLAUDE.md
   ```

10. Suggest commit:
    ```bash
    git add CLAUDE.md
    git commit -m "docs(core): update CLAUDE.md with <change description> (#issue)"
    ```

**Common documentation patterns**:
- Always update changelog first (top of file)
- Keep descriptions concise but complete
- Include examples for complex features
- Cross-reference related sections
- Update table of contents if structure changed

Remember: Good documentation prevents future confusion!
