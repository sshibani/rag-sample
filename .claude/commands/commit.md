Make Conventional Commit: $ARGUMENTS

Follow these steps:

1. Extract issue number from current branch:
   ```bash
   git branch --show-current
   ```
   Parse pattern: `<type>/<slug>-<number>`

2. Parse commit arguments:
   - Type: feat, fix, refactor, docs, test, chore, style
   - Scope: web, api, core, infra, deps
   - Message: Description of change

3. If type/scope not provided, prompt user for:
   - Commit type (feat/fix/refactor/etc.)
   - Scope (web/api/core/etc.)
   - Commit message

4. Stage changes if not already staged:
   ```bash
   git add .
   ```
   Or prompt user for specific files to stage

5. Create commit with format: `type(scope): message (#issue-number)`
   Example: `feat(web): add admin controls (#42)`
   ```bash
   git commit -m "type(scope): message (#issue-number)"
   ```

6. Display commit summary:
   ```bash
   git log -1 --oneline
   ```

7. Remind user to push when ready:
   ```bash
   git push origin <branch-name>
   ```

**Common scopes**:
- `web` - Frontend changes
- `api` - Backend API changes
- `core` - Core library/logic changes
- `infra` - Infrastructure/deployment changes
- `deps` - Dependency updates

**Commit types**:
- `feat` - New feature
- `fix` - Bug fix
- `refactor` - Code refactoring
- `docs` - Documentation changes
- `test` - Test additions/modifications
- `chore` - Build process or auxiliary tool changes
- `style` - Code style changes (formatting)

Remember: Always include issue number `(#N)` at the end of the commit message.
