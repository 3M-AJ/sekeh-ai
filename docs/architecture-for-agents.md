# Architecture for AI Agents

Companion to [`AGENTS.md`](../AGENTS.md). This document explains **how structures are organized** and **how each kind of field / piece is created** in Sekeh AI.

---

## 1. Repository map

```text
sekeh-ai/
├── AGENTS.md                 # Agent entry: git rules + coding ground rules
├── README.md                 # Human-oriented project documentation
├── docs/
│   ├── architecture-for-agents.md   # This file
│   └── workflows.md                 # Chat mode API contracts
├── frontend/src/
│   ├── app/                  # Providers, router shell, global styles
│   ├── apps/user|admin/      # Feature modules per audience
│   └── shared/               # Cross-app API, UI, i18n, hooks
└── backend/
    ├── app.py                # WSGI entry
    ├── config.py             # Env-backed settings
    ├── migrate.py            # Runs numbered migrations
    ├── migrations/           # Idempotent schema upgrades
    └── chat_api/
        ├── models/           # SQLAlchemy entities
        ├── routes/           # HTTP blueprints
        ├── service/          # Domain / AI / billing logic
        ├── errors/           # ERROR_CATALOG
        ├── utils/            # api_ok / api_error_from_key helpers
        └── docs/             # Flasgger YAML
```

---

## 2. Backend domain structures

### 2.1 Core entities

| Model | Table | Purpose | Key fields |
|-------|-------|---------|------------|
| `User` | `users` | Account + RBAC | `user_id`, `username`, `email`, `phone_number`, `password_hash`, `role`, timestamps |
| `Chat` | `chats` | Conversation + mode state | `chat_id`, `user_id`, `title`, `mode`, `workflow_status`, `draft_version`, `summary` |
| `Message` | `messages` | Turn content | `message_id`, `chat_id`, `content`, `role`, `meta_json` |
| `Resume` | `resumes` | Saved text resume + cached embedding | `id`, `user_id`, `title`, `content`, `embedding`, `embedding_content_hash`, timestamps |
| `Job` | `jobs` | Job catalog + embedding | `job_id`, `job_url`, titles/company/location, `requirements`, `raw_text`, `embedding` |
| `Company` | `companies` | Company reviews cache | `company_name`, reviews JSON |
| `JobCard` | `job_cards` | Persisted job cards on assistant messages | FK to message + cards JSON |
| `Bookmark` | `bookmarks` | User-saved jobs | `user_id`, `job_url` |
| `TokenBlocklist` | `token_blocklist` | Revoked JWT `jti` | `jti` |

### 2.2 Workflow / billing entities

| Model | Table | Purpose | Key fields |
|-------|-------|---------|------------|
| `ChatWorkflowContext` | `chat_workflow_contexts` | Draft selections + mode snapshots | `selected_resume_id`, `selected_job_id`, `source_search_chat_id`, `job_source`, state JSON blobs |
| `WorkflowOperation` | `workflow_operations` | Per-turn lifecycle / recovery | `mode`, `action`, `idempotency_key`, `status`, result refs |
| `UserWallet` | `user_wallets` | Coin balance | `balance`, `version` (optimistic concurrency) |
| `WalletReservation` | `wallet_reservations` | Hold → capture/release | `amount`, `status`, `expires_at`, `idempotency_key` |
| `WalletLedger` | `wallet_ledger` | Append-only balance history | delta + reason metadata |
| `IdempotencyRecord` | `idempotency_records` | Replay-safe mutations | key + request hash + response |

### 2.3 Chat mode fields (how they are created)

Defined on `Chat` (`backend/chat_api/models/chat.py`):

| Field | How it is set | Allowed / meaning |
|-------|---------------|-------------------|
| `mode` | On `POST /api/chats` body; default `general` | `general`, `resume_builder`, `job_search`, `interview` |
| `workflow_status` | Server-managed as the draft/run progresses | e.g. `active`, `draft`, `collecting`, `awaiting_confirmation`, `in_progress`, `ready`, `completed` |
| `draft_version` | Starts at `1`; increments on draft PATCH; client must send expected version | Optimistic concurrency for draft edits |
| `title` | Default Persian “گفتگوی جدید”; may be auto-updated by title service | User-visible chat label |
| `summary` / `last_summarized_message_id` | Memory summarization service | Long-chat compression |

**Creation flow:** route validates mode → service creates `Chat` row → for specialized modes also creates `ChatWorkflowContext` and returns a `draft` payload → **no LLM call**.

Attachment fields live on `ChatWorkflowContext`, not on `Chat`:

| Field | Modes | Creation / update |
|-------|-------|-------------------|
| `selected_resume_id` | `job_search`, `interview` | Create body or `PATCH .../draft` |
| `selected_job_id` | `interview` | Create body or draft PATCH; clearing job clears provenance |
| `source_search_chat_id` | `interview` from job search | Provenance only — **not** a cascading FK |
| `job_source` | `interview` | `"catalog"` \| `"manual"` |
| `snapshot_json` | specialized | Immutable execution snapshot once run starts |
| `resume_builder_state_json` / `interview_state_json` | mode-specific | Server-owned state machines |

Message extras:

| Field | How created |
|-------|-------------|
| `content` / `role` | On send; `user` then `assistant` |
| `meta_json` | Server attaches structured payloads (job cards, interview state, resume card, etc.) for history replay |

---

## 3. Frontend feature structures

### 3.1 Standard feature anatomy

Every non-trivial feature follows the same shape (example: resume):

```text
features/resume/
  types/          # ResumeItem, ResumeFormObject, …
  service/        # resumeAPI → shared Axios client
  hooks/          # useResumePage — form state, queries, mutations
  components/     # dialogs, forms, lists
  pages/          # ResumePage routed from the app router
```

| Piece | Created when | Rules |
|-------|--------------|-------|
| `types/` | New DTO or form shape | Mirror API `data` fields; export named types |
| `service/` | New endpoint usage | Thin wrappers; return `ApiResponse<T>`; use `resolveApiError` for non-JSON paths |
| `hooks/` | Page needs state + server sync | Prefer one `useXPage` orchestrator; use `useCustomQuery` / `useCustomMutation` |
| `components/` | UI decomposition | No direct Axios; receive data/handlers via props or the page hook |
| `pages/` | New route | Compose hook + components; keep JSX lean |
| `i18n` keys | Any user-visible string | Add to both `apps/*/i18n` or shared locales (`fa` + `en`) |

### 3.2 Shared structures agents must reuse

| Structure | Path | When to use |
|-----------|------|-------------|
| `api` client | `shared/api/client.ts` | All JSON REST |
| `resolveApiError` | `shared/api/resolveApiError.ts` | Map `errorKey` → toast / form message |
| `useCustomQuery` | `shared/hooks/useCustomQuery.ts` | Reads with shared error toast behavior |
| `useCustomMutation` | `shared/hooks/useCustomMutation.ts` | Writes with shared error toast behavior |
| UI primitives | `shared/components/ui|feedback|layout|jobs` | Buttons, dialogs, skeletons, job cards |
| Storage | `shared/lib/storage.ts` | Prefixed localStorage keys |
| Form helpers | `shared/lib/formValidation.ts` | `sanitizeText`, required errors |

### 3.3 How a frontend form field is created

Example: adding `title` / `content` on resume (pattern to copy):

1. **Type** — extend `ResumeFormObject` in `features/resume/types`.
2. **Validation** — in `useResumePage`, sanitize, enforce required/max length, set `errors` with `i18n.t(...)`.
3. **Service** — include field in `createResume` / `updateResume` payload.
4. **Component** — bind input `value` / `onChange`; show translated label and error.
5. **Locales** — add keys such as `resume.titleFieldName`, `resume.titleMax` in both languages.

Do not validate only on the client; backend must enforce the same constraints with catalog keys.

### 3.4 Visual system & nearby-scope design

Before writing UI or feature logic, **open the closest sibling** (same app, similar CRUD/dialog/list flow) and copy its structure. Do not invent a new interaction or layout language.

Colors come only from `frontend/src/app/styles/palette.css` (see `AGENTS.md` §4). Use Tailwind token classes (`bg-background`, `text-primary-text`, `border-border`, `bg-accent-soft`, …). No hardcoded hex in components. Prefer shared primitives (`Button`, `Dialog`, `Input`, …) over custom chrome.

---

## 4. Field creation cookbook

### 4.1 New database column on an existing model

1. Edit the model in `backend/chat_api/models/<entity>.py`:
   - Choose SQLAlchemy type (`db.String`, `db.Text`, `db.Integer`, `db.JSON`, `BIGINT_ID`, `EmbeddingVector`, …).
   - Set `nullable`, `default` / `server_default`, `index`, and `ForeignKey(..., ondelete=...)`.
   - Use timezone-aware `DateTime` with UTC defaults for timestamps.
2. Add an idempotent migration in `backend/migrations/00N_*.py` using `_has_column` guards (see `001_independent_modes_and_wallet.py`).
3. Update `to_dict` / route JSON if the field is public.
4. Validate inputs in the route or a validator module; reject with `api_error_from_key`.
5. If user-facing: update frontend types, forms, and i18n.

### 4.2 New model / table

1. Create `backend/chat_api/models/<name>.py` with `__tablename__`, PK, FKs, relationships.
2. Export from `models/__init__.py`.
3. Add `CREATE TABLE IF NOT EXISTS` migration (dialect-aware types for PostgreSQL vs SQLite tests).
4. Add routes/services as needed; never expose internal ledger/wallet mutation APIs without an existing product contract.
5. Document public fields in Flasgger YAML under `chat_api/docs/`.

### 4.3 New API error

1. Add `"domain.camelCaseKey": ErrorEntry(code, http_status, "English fallback")` to `ERROR_CATALOG`.
2. Pick the numeric range documented at the top of `catalog.py` (1xxx auth, 2xxx validation, …).
3. Add matching nested keys to `frontend/src/shared/i18n/locales/en/errors.json` and `fa/errors.json`.
4. Run `python scripts/check_error_catalog_sync.py`.
5. Optionally regenerate helpers via `scripts/gen_errors_json.py` if that is the team workflow for the change.

### 4.4 New REST endpoint

1. Implement handler in the appropriate blueprint under `routes/`.
2. Apply `@jwt_required()` / admin checks as required.
3. Call into `service/` for non-trivial logic; keep routes thin.
4. Return `api_ok` / `api_error_from_key`.
5. Add Flasgger YAML and wire `@swag_from(doc(...))`.
6. Add frontend `service` method + hook usage + types.

### 4.5 New chat mode field or draft attachment

1. Confirm contract impact in `docs/workflows.md`.
2. Persist selection on `ChatWorkflowContext` (not by sending a message).
3. Bump / check `draft_version` on PATCH.
4. Ensure create/draft paths remain side-effect free (no LLM, embed, billing).
5. Expose the field in the `draft` payload returned to the client.
6. Update chat hooks/components under `features/chat/`.

### 4.6 New shared UI or hook

1. Prefer `frontend/src/shared/` only if **two or more** features need it.
2. Otherwise keep it feature-local under `components/` or `hooks/`.
3. Match existing Tailwind / dialog / badge patterns; do not add a new component library.

---

## 5. Cross-cutting invariants

1. **Draft ≠ execute** — selections and navigation are free; Send starts work.
2. **Idempotency** — specialized mode creates/sends require `Idempotency-Key`; replays must not double-charge.
3. **History is source of truth** — after refresh/SSE drop, `GET .../messages` restores cards and mode state from persisted rows / `meta_json`.
4. **Embeddings** — `Job.embedding` is `EmbeddingVector(1024)`; treat missing/zero vectors as degraded search, not silent success.
5. **Wallet** — balance changes go through reservation/ledger services; no ad-hoc `balance +=` in routes.
6. **Ownership** — every user-data query filters by authenticated user unless the route is explicitly admin/public.

---

## 6. Reference file index

| Concern | File |
|---------|------|
| User model | `backend/chat_api/models/user.py` |
| Chat + modes | `backend/chat_api/models/chat.py` |
| Workflow context | `backend/chat_api/models/workflow.py` |
| Wallet | `backend/chat_api/models/wallet.py` |
| Resume routes | `backend/chat_api/routes/resume.py` |
| Chat / draft / messages | `backend/chat_api/routes/chat.py`, `message.py` |
| Response helpers | `backend/chat_api/utils/response_utils.py` |
| Error catalog | `backend/chat_api/errors/catalog.py` |
| Example feature hook | `frontend/src/apps/user/features/resume/hooks/useResumePage.ts` |
| Example feature service | `frontend/src/apps/user/features/resume/service/resumeService.ts` |
| Mode contracts | `docs/workflows.md` |
