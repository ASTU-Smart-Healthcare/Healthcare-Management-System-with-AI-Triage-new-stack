# Team Workflow & Contribution Rules

## Owners
<!-- To be assigned in Sprint 1 -->
- **Core & Migrations:** _TBD_
- **Modules:** _TBD_

## Rules
1. **1 Trello Card = 1 Module = 1 PR.**
2. **Never write directly to another module's tables.** Call its `service.py` interface or emit a domain event.
3. **Never hardcode** roles, permissions, departments, catalogs, triage rules, or notification templates.
4. **Migrations:** Keep a single Alembic head (`alembic heads`). Never edit schemas through the Supabase dashboard.
5. **Before opening a PR:**
   - Backend: `ruff check .` and `pytest` must pass.
   - Frontend: `npm run lint`, `npm run typecheck`, and `npm run build` must pass.
