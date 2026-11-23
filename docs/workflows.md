# Independent Workflow Modes: Resume Builder, Job Search, and Mock Interview

## Overview

Sekeh AI supports four independent chat modes selectable directly from **New Chat**:

1. `general` — General career assistant chat (legacy-compatible).
2. `resume_builder` — Conversational Persian Resume Builder with structured preview, explicit confirmation, and RTL-safe PDF download.
3. `job_search` — Independent Job Search supporting pasted resume text, `resume_text` attachment, selected saved resume, or resume-free search criteria, with real DB `job_id` cards and optional coin billing.
4. `interview` — Independent Mock Interview supporting either a real catalog `job_id` or a `manual_job` posting, with optional resume context (`No resume` by default), server-controlled question turns, and an evidence-based final report.

**Core invariant:** Creating a chat, clicking a shortcut, selecting/removing an attachment, navigating back, or refreshing **never** sends a message, calls an LLM, computes embeddings, starts an interview, or deducts coins. Execution begins only when the user explicitly clicks **Send**.

---

## API Contracts

### 1. Create Chat — `POST /api/chats`

- **Auth:** `Authorization: Bearer <JWT>`
- **Idempotency:** Required `Idempotency-Key` header for `resume_builder`, `job_search`, and `interview`. Not required for legacy `general` requests.
- **Independent examples:**
  ```jsonl
  {"mode":"general"}
  {"mode":"resume_builder"}
  {"mode":"job_search"}
  {"mode":"interview"}
  {"mode":"job_search","resume_id":42}
  {"mode":"interview","job_id":815}
  {"mode":"interview","job_id":815,"source_search_chat_id":201}
  ```
- **Response (`201 Created`):**
  ```json
  {
    "status": 201,
    "message": "chat created",
    "data": {
      "chat": {
        "chat_id": 201,
        "title": "جستجو با رزومه آبدارچی اداری",
        "mode": "job_search",
        "workflow_status": "draft",
        "draft_version": 1
      },
      "draft": {
        "version": 1,
        "suggested_content": "با استفاده از این رزومه فرصت‌های شغلی مناسب را پیدا کن.",
        "guidance": "...",
        "attachments": [
          {
            "type": "resume",
            "id": 42,
            "title": "رزومه آبدارچی اداری",
            "preview_endpoint": "/api/resumes/42"
          }
        ],
        "billing": {
          "enabled": false,
          "cost_coins": 0,
          "mode": "disabled"
        }
      }
    }
  }
  ```

### 2. Update Draft Attachments — `PATCH /api/chats/<chat_id>/draft`

- Updates `resume_id` (`job_search`, `interview`) and/or `job_id` (`interview`) while `workflow_status == "draft"`.
- Requires `draft_version` (integer); returns `409 DRAFT_VERSION_CONFLICT` if stale.
- `null` removes an attachment; omitted fields remain unchanged. Changing `job_id` clears old `source_search_chat_id` provenance.

### 3. Attachment Preview & Catalog Endpoints

- Saved resume preview: `GET /api/resumes/<resume_id>` (ownership-checked).
- Resume PDF download: `GET /api/resumes/<resume_id>/download` (JWT-authenticated, ownership-checked, returns `application/pdf` with `Content-Disposition: attachment`; frontend downloads via Bearer `fetch` + Blob, never JWT in URL).
- Internal jobs list (paginated): `GET /api/jobs?q=&page=1&per_page=15` (JWT-authenticated).
- Catalog job preview: `GET /api/jobs/<job_id>` (JWT-authenticated).

### 4. Send Message / Workflow Action — `POST /api/chats/<chat_id>/messages`

- **Auth:** `Authorization: Bearer <JWT>`
- **Idempotency:** Required `Idempotency-Key` header for specialized modes. Same key + same payload replays committed result without double-charging; same key + different payload returns `409 IDEMPOTENCY_CONFLICT`; active in-flight key returns `409 IN_PROGRESS` with `recovery_url`.
- **SSE Events (non-streaming provider, committed before terminal events):**
  1. `meta`: `{ "chat": {...}, "user_message_id": 101, "type": "analyze" | "resume_builder" | "interview" | "chat", ... }`
  2. `jobs` (Job Search): `{ "items": [ { "job_id": 815, "title": "...", "job_title": "...", "rank_basis": "resume_match" | "search_relevance", "actions": [{"type": "start_interview", "job_id": 815}] } ] }`
  3. `interview_state` (Mock Interview): `{ "status": "in_progress" | "completed", "main_question_number": 1, "total_main_questions": 5, "current_question_id": "...", "report": ... }`
  4. `content`: `{ "delta": "..." }`
  5. `resume_ready` (Resume Builder after confirmation): `{ "resume_id": 42, "title": "...", "download_url": "/api/resumes/42/download", "actions": [...] }`
  6. `done`: `{ "bot_message_id": 102 }`
  7. `error` (on post-header failure; never emits `done` in the same failed stream): `{ "code": "...", "message": "...", "retryable": true }`

### 5. History & Recovery — `GET /api/chats/<chat_id>/messages`

- Authoritative source of truth after browser refresh or SSE disconnect.
- Messages sorted deterministically by `(created_at ASC, message_id ASC)`.
- Returns `chat`, `messages` (including persisted `job_cards`, `resume_card`, `resume_preview`, `interview_state`), `draft` (while in `draft`/`collecting`), `interview_state`, `resume_builder_state`, and `latest_operation`.

---

## Billing, Reservations & Reconciliation

- Configured explicitly via environment variables:
  - `BILLING_MODE=disabled` — free dev/test mode (responses explicitly report `enabled: false, cost_coins: 0`).
  - `BILLING_MODE=enabled` + `JOB_SEARCH_COST_COINS=<positive int>` + `BILLING_PRICE_VERSION=v1` — paid job search with signed `price_token`.
  - Unset or invalid configuration returns `503 BILLING_NOT_CONFIGURED`.
- Only **Job Search** with **at least one durably saved real job card** captures coins.
- Reservations use atomic conditional SQL updates (`WHERE user_id = :uid AND balance >= :amt`) so no row lock is held across embedding/LLM calls and concurrent requests cannot drive balance negative.
- Empty results, infrastructure/embedding failures, or abandoned operations release the reservation cleanly.
- Crash-stranded reservations past `RESERVATION_TTL_SECONDS` are released via `reconcile_expired_reservations()` (invoked automatically before new reservations and runnable as a periodic maintenance job).

---

## Database Migrations & Rollback

Run versioned, repeatable migrations against empty or pre-existing databases:

```bash
cd backend
python migrate.py upgrade
python migrate.py status
```

- `001_independent_modes_and_wallet` adds `chats.mode`, `chats.workflow_status`, `chats.draft_version` (backfilling older chats to `general`, `active`, `1`), `messages.meta_json`, and creates `chat_workflow_contexts`, `workflow_operations`, `idempotency_records`, `user_wallets`, `wallet_reservations`, and `wallet_ledger`.
- **Rollback impact:** Dropping the new tables (`wallet_ledger`, `wallet_reservations`, `user_wallets`, `idempotency_records`, `workflow_operations`, `chat_workflow_contexts`) and removing the added columns on `chats` and `messages` reverts to the legacy schema, but permanently discards workflow state, coin ledger history, and structured message metadata. Always take a database snapshot before rolling back.
