## Summary
<!-- What does this PR do? Link the Trello card. -->
- Trello Card: 

## Module(s) Touched
- [ ] `backend/app/modules/...`
- [ ] `frontend/src/features/...`

## Checklist
- [ ] **Nothing hardcoded:** Roles, permissions, departments, schedules, catalogs, triage rules, and notification templates are DB/seed-driven (no hardcoded constants).
- [ ] **Module boundaries:** No direct writes to another module's database tables.
- [ ] **Access control & audit:** Endpoints declare `require_permission(...)` and state changes use `TransitionEngine` / `write_audit_log`.
- [ ] **Migrations:** Only 1 Alembic head (`alembic heads`); no schema edits via Supabase dashboard.
- [ ] **Checks pass:** `ruff check .`, `pytest`, `npm run typecheck`, `npm run lint`, and `npm run build` are green.
