# AGENTS.md — Sekeh AI

Instructions for AI coding agents working in this repository.

Read this file before making changes. For entity fields, feature layout, and how new pieces are introduced, also read [`docs/architecture-for-agents.md`](docs/architecture-for-agents.md). Workflow mode contracts live in [`docs/workflows.md`](docs/workflows.md).

---

## 1. Project snapshot

Sekeh (سکه) is a Persian job-seeking assistant monorepo:

| Area | Path | Stack |
|------|------|--------|
| Frontend | `frontend/` | React 19, TypeScript, Vite, Tailwind 4, TanStack Query, Zustand, i18next |
| Backend | `backend/` | Flask, SQLAlchemy, Flask-JWT-Extended, PostgreSQL + pgvector |
| Shared docs | `docs/` | Agent guides, workflow API contracts |
| Scripts | `scripts/` | Local dev helpers, error-catalog sync check |

Two frontend apps share one codebase:

- `frontend/src/apps/user/` — landing, auth, chat, resume, bookmarks, profile, contact
- `frontend/src/apps/admin/` — dashboard, users, jobs
- `frontend/src/shared/` — API client, UI, hooks, i18n, theme, types

Backend app factory: `backend/chat_api/__init__.py`. Layers: `routes/` → `service/` → `models/`.

**Critical product invariant:** creating a chat, picking attachments, navigating, or refreshing must never call an LLM, compute embeddings, start an interview, or deduct coins. Execution starts only when the user sends a message.

---

## 2. Git conventions (required)

### Branch names

```text
[scope]/[type]/[job]
```

| Segment | Allowed values | Meaning |
|---------|----------------|---------|
| `scope` | `frontend` or `backend` | Which side of the monorepo the work targets |
| `type` | `refactor`, `develop`, or `hotfix` | Kind of change |
| `job` | kebab-case short description | What the branch delivers |

Examples:

```text
frontend/develop/resume-details-dialog
backend/refactor/error-key-system
frontend/hotfix/chat-sse-reconnect
```

Rules:

- One primary scope per branch. Cross-cutting work uses separate branches (or sequential PRs) when possible.
- Use `develop` for new behavior, `refactor` for structure/cleanup without intended product change, `hotfix` for urgent production fixes.
- Keep `job` short, lowercase, hyphen-separated. No spaces or underscores.

### Commit messages

First line is the branch name prefixed with `#`. Body is a bullet list of what changed and why:

```text
#[branch name]

- Message 1
- Message 2
- etc
```

Examples:

```text
#frontend/refactor/custom-query-hooks

- Route data fetching through useCustomQuery/useCustomMutation
- Centralize API error toasts and dedupe noisy failures
```

```text
#backend/develop/independent-chat-modes

- Add mode and workflow_status columns on chats
- Introduce draft context and idempotent message sends
```

Rules:

- Match the commit header to the current branch name.
- Prefer imperative, outcome-focused bullets (“Add…”, “Fix…”, “Wire…”).
- Do not commit secrets, `.env`, credentials, or large generated artifacts.
- Do not amend pushed history or force-push `main` unless explicitly requested.

---

## 3. Ground rules (all agents)

1. **Look nearby first.** Before inventing structure, UX, or control flow, open the closest sibling feature/route/service and mirror it. Same folder layout, same hook shape, same dialog/footer patterns, same response helpers.
2. **Match existing patterns.** Copy local naming, imports, and response shapes. Do not invent parallel architectures or one-off utilities when a shared one already exists.
3. **Minimal diff.** Change only what the task needs. No drive-by refactors, unrelated renames, or opportunistic dependency upgrades.
4. **No secrets.** Never hardcode API keys, JWT secrets, or connection strings. Use env vars already documented in the README / `config.py`.
5. **Ownership & auth.** User-owned resources (chats, resumes, bookmarks) must filter by `user_id` / JWT identity. Admin routes require role checks.
6. **Errors are catalogued.** Backend returns `errorKey` / `errorCode` from `backend/chat_api/errors/catalog.py`. Frontend maps keys via `frontend/src/shared/i18n/locales/{en,fa}/errors.json`. Keep them in sync (`python scripts/check_error_catalog_sync.py`).
7. **i18n.** User-facing strings go through i18next (`fa` / `en`). Do not hardcode UI copy in components except rare non-user-facing debug text.
8. **RTL-safe UI.** Persian is primary; layouts must work RTL and LTR. Prefer logical properties (`ms`/`me`, `ps`/`pe`, `start`/`end`) over raw `left`/`right` when touching layout.
9. **Stay on the design system.** Always use the project color palette and shared UI primitives (see §4). No raw hex/rgb in components, no new visual language.
10. **Tests & checks.** Prefer extending existing tests. Frontend: `npm run lint` / `npm test` in `frontend/`. Backend: relevant pytest modules under `backend/tests/`.
11. **Docs stay truthful.** If behavior changes, update `docs/workflows.md` or these agent guides when contracts or structures change.
12. **Ask when unclear.** Prefer a short clarifying question over guessing product behavior for billing, modes, or auth.

### Mirror-nearby checklist (do this every time)

| You are building… | Read first… |
|-------------------|-------------|
| A new user feature page | A similar feature under `apps/user/features/` (e.g. resume ↔ marks ↔ profile) |
| An admin CRUD screen | `apps/admin/features/jobs` or `users` (page + hook + delete/edit dialogs) |
| A confirm/delete dialog | Nearby `*Dialog.tsx` + `DialogFooterActions` / shared `Dialog` |
| A form field | Same feature’s existing form + `useXPage` validation pattern |
| A new REST route | Sibling route in the same blueprint folder + its service + Swagger YAML |
| A new model field | That model’s existing columns + latest migration style in `backend/migrations/` |
| An error path | How a sibling endpoint calls `api_error_from_key` + matching locale keys |
| Chat mode UI/logic | Existing chat hooks/components **and** `docs/workflows.md` |

If two nearby implementations disagree, follow the newer / more shared one (`shared/` hooks and components beat one-off feature copies).

---

## 4. Frontend coding rules

### Feature layout

Place work under the correct app feature:

```text
apps/<user|admin>/features/<feature>/
  components/   # presentational UI for this feature
  hooks/        # page/feature logic (prefer useXPage.ts)
  pages/        # route-level screens
  service/      # API wrappers (axios via shared client)
  types/        # feature-local types
  utils/        # pure helpers (optional)
  store/        # Zustand only when needed (e.g. profile)
```

Shared, reusable pieces belong in `frontend/src/shared/` (api, components, hooks, i18n, lib, theme, types). Do not duplicate shared UI inside a feature.

### Color palette (required)

Source of truth: `frontend/src/app/styles/palette.css` (light + `.dark`, exposed to Tailwind via `@theme`).

**Always** style with these tokens (Tailwind color names map 1:1). **Never** hardcode hex/rgb/hsl in TSX/CSS for product UI. **Never** invent new brand colors for a single screen.

| Token | Role |
|-------|------|
| `background` | Page / app chrome background |
| `surface` | Panels, cards, raised regions, hover washes |
| `border` | Dividers and control outlines |
| `primary-text` | Main readable text |
| `primary-action` | Filled primary actions / strong chrome |
| `text-muted` | Secondary / helper text |
| `accent` / `accent-hover` / `accent-soft` | Links, focus rings, selected / highlight states |
| `informational` / `informational-soft` | Neutral info chips / callouts |
| `match` / `match-soft` | Success / match scores / positive states |
| `warning` / `warning-soft` | Warnings / caution |
| `primary-green` / `primary-red` | Strong positive / destructive accents |
| `on-accent` | Text/icons on filled accent or primary actions |

Examples of correct usage: `bg-background`, `text-primary-text`, `border-border`, `bg-accent-soft`, `text-match`, `hover:bg-surface`. Prefer existing variants on shared `Button` (`default` | `outline` | `destructive` | `ghost`) instead of hand-rolled button colors.

Theme behavior (light/dark/system) is owned by `frontend/src/shared/theme/`. Do not bypass it with ad-hoc `dark:` color hexes.

### UI primitives & visual consistency

Reuse shared components before creating new ones:

- `Button`, `Input`, `PasswordInput`, `Dialog`, `DialogFooterActions`, `DialogIconTrigger`
- `Badge`, `Pagination`, `MainTitle`, `MainIcon`, `GrowableButton`
- Layout: `AppShell`, `Section`, `Sidebar`, navigation components
- Feedback: `Skeleton`, `EmptyState`, `LoadingBlock`, toasts

Match spacing, radius, and density from the nearest sibling screen. Do not introduce a second card/dialog language, random shadows, or one-off typography scales. Fonts live under `frontend/src/assets/styles/fonts.css` — stick to them.

### Data & state

- Server state: TanStack Query via `useCustomQuery` / `useCustomMutation` (`frontend/src/shared/hooks/`).
- Auth tokens: storage helpers with `VITE_STORAGE_PREFIX` — never put JWT in URLs.
- REST: `api` from `@/shared/api/client` (Axios). SSE chat streaming uses `fetch`, not Axios.
- PDF / binary download: Bearer `fetch` + Blob, never token query params.
- Resolve API failures with `resolveApiError` / catalog keys; avoid ad-hoc toast strings for known errors.
- Page orchestration stays in `useXPage` (or focused feature hooks). Pages stay thin; components stay mostly presentational.

### Logic design (copy nearby scopes)

When implementing behavior:

1. Find the closest feature that already does something similar (list + detail dialog, edit form, delete confirm, paginated admin table, SSE consumer, etc.).
2. Copy its layering: `types` → `service` → `hooks` → `components` → `pages`.
3. Reuse the same mutation invalidation keys, dialog open/close state shape, and error handling style.
4. Only diverge when the product requirement truly differs — and keep the divergence local and noted in the commit bullets.

### UI & TypeScript

- Prefer typed props and feature `types/` modules.
- Keep pages thin; put orchestration in hooks.
- Path alias `@/` → `frontend/src/`.
- Do not introduce a new design system, UI kit, or CSS-in-JS layer.

### Adding a frontend field or form control

1. Extend the feature type in `types/`.
2. Validate in the feature hook (sanitize + i18n error messages) the same way sibling fields do.
3. Include the field in the service payload.
4. Add i18n keys under the feature namespace in both `fa` and `en` locale files.
5. Wire the control with existing `Input` / form patterns; labels and errors stay translated and palette-colored (`text-primary-red` for errors, muted for hints, etc.).

---

## 5. Backend coding rules

### Layering

| Layer | Path | Responsibility |
|-------|------|----------------|
| Routes | `chat_api/routes/` | HTTP, JWT, request parsing, Swagger (`swag_from`), call services |
| Services | `chat_api/service/` | Domain logic, LLM/embed clients, billing, drafts, streaming |
| Models | `chat_api/models/` | SQLAlchemy tables, relationships, `to_dict` where useful |
| Utils | `chat_api/utils/` | Response helpers, small pure utilities |
| Errors | `chat_api/errors/` | Central `ERROR_CATALOG` |
| Docs | `chat_api/docs/` | Flasgger YAML per route group |
| Migrations | `backend/migrations/` | Idempotent upgrade scripts (not Alembic) |

### Logic design (copy nearby scopes)

- New endpoint in a domain → mirror the closest handler in that same routes file (auth decorator, validation order, `api_ok` / `api_error_from_key`, ownership filter).
- New service function → follow the surrounding service module’s error handling, DB session usage, and idempotency patterns.
- New migration → copy the `_has_table` / `_has_column` guards and dialect branching from existing migrations.
- Prefer extending an existing service over adding a parallel “v2” module.

### API responses

- Success: prefer `api_ok(...)` / consistent `{ status, message, data }` shapes already used by the route.
- Errors: **always** `api_error_from_key("domain.key", params={...})` — do not invent free-form error JSON.
- Protect mutating specialized chat flows with `Idempotency-Key` where workflows already require it.

### Models & schema changes

1. Add/adjust columns on the SQLAlchemy model (nullable/defaults, indexes, FKs with explicit `ondelete`).
2. Add a new numbered migration under `backend/migrations/` that is safe to re-run (`IF NOT EXISTS` / column guards).
3. Export the model from `chat_api/models/__init__.py` if needed.
4. Update serializers (`to_dict`) and any route/service that exposes the field.
5. Update Swagger YAML under `chat_api/docs/` when the public contract changes.

### AuthZ checklist

- `@jwt_required()` on protected routes.
- Scope queries to `get_jwt_identity()` for user resources.
- Admin endpoints: verify admin role via existing role validators — do not trust client-sent roles.

### Adding a backend field

See the field cookbook in [`docs/architecture-for-agents.md`](docs/architecture-for-agents.md#field-creation-cookbook). Summary: model → migration → validation → persistence → response → error keys → frontend types/i18n if user-facing.

---

## 6. Do / don’t

| Do | Don’t |
|----|--------|
| Open a sibling feature/route and copy its design | Invent a new folder layout, hook style, or dialog pattern |
| Use palette tokens (`bg-surface`, `text-accent`, …) | Hardcode `#2563eb`, `rgb(...)`, or one-off theme colors |
| Reuse shared `Button` / `Dialog` / form primitives | Build custom buttons/modals with a different look |
| Reuse `useCustomQuery` / `useCustomMutation` | Call Axios directly from components for standard REST |
| Add catalog `errorKey` + locale strings together | Return raw `"something went wrong"` without a key |
| Keep mode draft changes free of LLM/billing side effects | Trigger analysis on chat create or attachment pick |
| Prefer small, reviewable PRs scoped to one branch job | Mix unrelated frontend and backend refactors in one commit storm |
| Read `docs/workflows.md` before changing chat modes | Break SSE event order (`meta` → payloads → `content` → `done` / `error`) |

---

## 7. Quick pointers

| Need | Location |
|------|----------|
| Color palette | `frontend/src/app/styles/palette.css` |
| Shared UI primitives | `frontend/src/shared/components/` |
| Theme (light/dark) | `frontend/src/shared/theme/` |
| App factory / blueprints | `backend/chat_api/__init__.py` |
| Error catalog | `backend/chat_api/errors/catalog.py` |
| Error locale strings | `frontend/src/shared/i18n/locales/{en,fa}/errors.json` |
| API client + refresh | `frontend/src/shared/api/client.ts` |
| Independent modes contract | `docs/workflows.md` |
| Structures & field creation | `docs/architecture-for-agents.md` |
| Human project overview | `README.md` |
