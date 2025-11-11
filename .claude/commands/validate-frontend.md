Run Frontend Validation

This command runs all frontend validation checks: build, linting, and type checking.

Follow these steps:

1. Display validation plan:
   ```
   Running frontend validation:
   - Building with Next.js
   - Linting with ESLint
   - Type checking with TypeScript
   ```

2. Change to frontend directory:
   ```bash
   cd web
   ```

3. Run Next.js build:
   ```bash
   npm run build
   ```
   This validates:
   - TypeScript compilation
   - All imports resolve correctly
   - No runtime errors in pages
   - Build optimization succeeds

4. Run ESLint:
   ```bash
   npm run lint
   ```

5. Run TypeScript type checking (if not covered by build):
   ```bash
   npx tsc --noEmit
   ```

6. Display summary:
   ```
   Frontend Validation Results:
   ✓ Build: Successful
   ✓ Linting: No issues found
   ✓ Type checking: No errors

   Frontend validation passed!
   ```

7. If any check fails:
   - Display which check failed
   - Show relevant error output
   - Suggest fixes:
     - For build failures: Check import paths, TypeScript errors
     - For linting: Run `npm run lint -- --fix` to auto-fix
     - For type errors: Show specific type violations

8. Return to original directory:
   ```bash
   cd ..
   ```

**Common fixes**:
- Linting: `cd web && npm run lint -- --fix`
- Type errors: Review TypeScript output and fix type issues
- Build errors: Check console for specific error messages

Remember: The build must succeed for deployment.
