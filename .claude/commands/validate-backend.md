Run Backend Validation

This command runs all backend validation checks: tests, linting, and type checking.

Follow these steps:

1. Display validation plan:
   ```
   Running backend validation:
   - Running tests with pytest
   - Linting with ruff
   - Type checking with mypy
   ```

2. Change to backend directory:
   ```bash
   cd rag-app
   ```

3. Run pytest:
   ```bash
   .venv/bin/python -m pytest -v
   ```
   Capture test count and results

4. Run ruff linting:
   ```bash
   .venv/bin/ruff check src/ tests/
   ```

5. Run mypy type checking:
   ```bash
   .venv/bin/mypy src/
   ```

6. Display summary:
   ```
   Backend Validation Results:
   ✓ Tests: X passed, Y failed
   ✓ Linting: No issues found
   ✓ Type checking: No errors

   Backend validation passed!
   ```

7. If any check fails:
   - Display which check failed
   - Show relevant error output
   - Suggest fixes:
     - For test failures: Show failing test details
     - For linting: Run `ruff check --fix src/ tests/` to auto-fix
     - For type errors: Show specific type violations

8. Return to original directory:
   ```bash
   cd ..
   ```

**Common fixes**:
- Linting: `cd rag-app && .venv/bin/ruff check --fix src/ tests/`
- Formatting: `cd rag-app && .venv/bin/ruff format src/ tests/`
- Type errors: Review mypy output and add type annotations

Remember: All these checks must pass before merging.
