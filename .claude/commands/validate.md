Run Full Validation Suite

This command runs all validation checks for both backend and frontend.

Follow these steps:

1. Display validation plan:
   ```
   Running full validation suite:
   - Backend: pytest, ruff, mypy
   - Frontend: build, lint, type check
   ```

2. Run backend validation:
   ```bash
   cd rag-app
   .venv/bin/python -m pytest
   .venv/bin/ruff check src/ tests/
   .venv/bin/mypy src/
   ```

3. Run frontend validation:
   ```bash
   cd web
   npm run build
   npm run lint
   npx tsc --noEmit
   ```

4. Collect results and display summary:
   ```
   ✓ Backend tests passed (X tests)
   ✓ Backend linting passed
   ✓ Backend type checking passed
   ✓ Frontend build passed
   ✓ Frontend linting passed
   ✓ Frontend type checking passed

   All validation checks passed!
   ```

5. If any check fails:
   - Display clear error message
   - Show which check failed
   - Display relevant error output
   - Suggest fix if obvious

6. Exit with appropriate status code:
   - 0 if all checks pass
   - 1 if any check fails

**Use this command before**:
- Creating a PR
- Pushing to remote
- Requesting code review
- Merging to main

Remember: This runs the same checks that CI will run.
