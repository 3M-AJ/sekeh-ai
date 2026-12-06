# Resume Builder Implementation Brief

Your role: Senior Python/Flask and React/TypeScript engineer specializing in LLM-based systems. Keep all responses and explanations in Persian, concise, and technical.

Goal: Implement the “Resume Builder” feature in my project, the “Sekkeh” job-search chatbot (Flask backend + React/TypeScript frontend). Its workflow and logic must be taken directly from the following reference repository:
https://github.com/strhmirzaei-ux/intelligent-resume-builder

The reference repository’s tools and framework are not important (it uses FastAPI). What matters is the steps it takes, the logic it uses, and how it manages resume building. Implement the same behavior with Flask and React.

---

## Phase 1: Reverse-engineer the reference repository (read-only)

Read all repository files in full, line by line: the `app/`, `data/`, and `tests/` directories, `README.md` and `pyproject.toml`, and the `uvicorn-8001.log` and `uvicorn-8001-error.log` files (to understand the actual routes, runtime behavior, and known bugs). Do not guess anything; everything you write must be based on the actual code. The reference README tells us the following, which you must verify in the code: FastAPI, Pydantic, Hazm, LangChain, in-memory sessions, JSON and PDF output, and the flow “raw text → normalization → structured extraction with an LLM → gap analysis → next-question generation.”

For each item below, extract the precise answer from the code:

1. **Project `secret-27f0009d`:** The directory tree, the responsibility of each module, and the order in which modules are called during a complete request.
2. **Endpoints:** Method, path, input, output, status codes, and errors for each endpoint.
3. **Schemas (Pydantic models):** A complete list of resume fields (personal information, summary, education, work experience, skills, projects, certifications, languages, and any other fields), the type of each field, whether it is required or optional, its default value, and its validators. Document each endpoint’s input and output schemas separately as well.
4. **Persian text normalization:** Identify exactly which Hazm functions and which manual `secret-1ea80eee` operations are applied (Arabic yeh/kaf, Persian/Arabic/English digits, zero-width non-joiners, extra spaces, control characters, and so on), and in what order. Preserve that exact order.
5. **Structured extraction with an LLM:** The full system and user prompts, the requested JSON format, how the schema is enforced, model settings (temperature and so on), the number of retries, how malformed JSON is parsed and repaired, and what happens on failure. Specify exactly what LangChain does (which chain, parser, or structured-output mechanism it uses) so you know what must be replaced.
6. **Gap and ambiguity analysis:** What counts as “missing,” “ambiguous,” or “weak”; whether the logic is rule-based or LLM-based; and the exact output `secret-27f0009d` (for example, a list of gaps with their types, priorities, and associated fields, or a completeness score, if one exists).
7. **Next-question generation:** Question selection criteria, prioritization, prevention of repeated questions, question format, and the condition for ending the conversation (when the resume is declared “complete”).
8. **Merging answers:** When the user answers a question, how the new data is merged with the existing structured data (replacement versus appending, deduplication, conflicts, and list fields versus scalar fields).
9. **Session management:** State `secret-27f0009d`, what is stored (raw text, structured data, question-and-answer history, current question), lifecycle, identifiers, deletion, and expiration.
10. **JSON and PDF output:** PDF library, Persian font, RTL, letter shaping, template and layout, section order, and output file naming.
11. **`data/` directory:** What exactly it contains (sample data, skills lists, templates, or fixtures) and where it is used.
12. **Tests (`tests/`):** Which scenarios are covered and which edge cases are important.
13. **Error handling, logging, and limits:** Maximum input length, timeout, and maximum number of questions.

Deliverable for this phase: A concise analytical report in this chat (not in the repository) summarizing all the items above, plus a mapping table from “reference component (FastAPI/Pydantic/Hazm/LangChain/in-memory session) → equivalent in my project.” After presenting the report, proceed directly to the next phase without stopping or asking additional questions, unless an ambiguity genuinely blocks progress.

---

## Phase 2: Understand my project (before making any changes)

Read the Flask project’s `secret-27f0009d` in full and follow these conventions:

- Blueprints are registered with `url_prefix="/api"` in `chat_api/__init__.py` and imported in `chat_api/routes/__init__.py`.
- Build JSON responses using `api_ok` and `api_error` from `chat_api/utils/response_utils.py`. Success format: `{"status","message","data"}`. Error format: `{"status","error","data"}`.
- Authentication uses `@jwt_required()` and the `current_user_id()` function (in `chat_utils.py`). Decorator order: `@swag_from` first, then `@jwt_required()`.
- Swagger documentation uses Flasgger, YAML files in `chat_api/docs/<group>/`, and calls to `swag_from(doc("group","file.yml"))`. Put the endpoint path in the `description` field and write path parameters as `{id}`. See `docs/bookmark/` and `docs/resume/` for examples.
- Models live in `chat_api/models/` and are registered in `models/__init__.py`. `db.create_all()` creates new tables but does not add new columns to existing tables. Use direct SQL (`ALTER TABLE`) to change existing tables, not Alembic.
- The `Resume` model (`resumes` table) contains `id`, `user_id`, `title` with a maximum length of 120 characters, and `content` of type `Text`. Keep `routes/resume.py` and `docs/resume/` without breaking their existing contracts.
- **LLM layer:** Use the existing LLM call function (`qom_chat` in `service/qom_llm.py`, or `llm_provider.py` if it exists in my repository). Do not write separate LLM invocation logic. Allow a generous timeout (120 to 180 seconds). In the current implementation, timeouts and errors sometimes return an empty string, which has caused bugs. In the new code, explicitly raise and handle errors; do not silently accept an empty string.
- The pattern for parsing LLM-generated JSON is in `service/intent_classifier.py`, but its use of `strip("```json")` is wrong: it removes a set of characters, not a string. In the new code, use a regex to remove code fences.
- Gunicorn runs with `gthread` and multiple workers (for example, 4 workers and 4 threads). Therefore, no mutable state may live in process memory.
- See `service/resume_report.py` and `service/memory_summary.py` for examples of coding and logging style.
- The frontend is in a separate repository (React + TypeScript, with an admin panel, routing, and an existing API client). If you have access to it, before writing the UI, identify and follow its existing patterns: directory `secret-27f0009d`, router, API service, how the Bearer token is sent and refreshed, state management, UI library, RTL and Persian typography, and loading, skeleton, and toast patterns. If you do not have access to the frontend, provide complete frontend files with a suggested path for each one.

---

## Phase 3: Design and implement the backend (Flask)

General rule: The reference repository’s logic, prompts, step order, and rules are authoritative. If its flow or endpoints differ from the proposal below, implement the reference behavior and only adapt the naming and prefix to my project (prefix: `/api/resume-builder`).

### 3.1 Technical substitutions (mandatory)

- **FastAPI → Flask Blueprint** named `resume_builder_bp` in `chat_api/routes/resume_builder.py`, registered with `url_prefix="/api"`.
- **Pydantic:** The reference repository uses Pydantic v2. Keep the same models and add a pinned version of `pydantic` to `requirements.txt`. Validate endpoint inputs with these models and return errors via `api_error` with status 400.
- **Hazm:** Add it to `requirements.txt`. Instantiate `Normalizer` only once, lazily (as a module-level singleton), not on every request.
- **LangChain:** If it is only used to call the LLM and parse its output, do not add it. Instead, use the project’s existing LLM layer (`qom_chat`) with manual JSON parsing and Pydantic validation. Keep LangChain only if a capability has no reliable substitute, and explain why.
- **In-memory sessions → database-backed sessions.** In-memory sessions do not work across multiple workers and threads. Create a new `ResumeBuilderSession` model in `chat_api/models/resume_builder_session.py` and register it in `models/__init__.py`. Suggested fields: session ID (UUID string), `user_id` with a foreign key and `ondelete CASCADE`, status, raw and normalized text, structured data (JSON), gaps (JSON), current question (JSON), question-and-answer history (JSON), nullable `resume_id` referencing `resumes.id` with `ondelete SET NULL`, question counter, `created_at`, `updated_at`, and `expires_at`. Adapt the fields to what the reference actually stores. To prevent races when two answers arrive for the same session concurrently, use `with_for_update()` or a version check.
- **Session expiration:** Apply lazy `secret-1ea80eee` on access (no Celery or new cron job). Read the TTL from config with a default value.
- Read new settings in `config.py` with defaults (unlike the existing settings, which have no defaults and cause a crash if the environment variables are missing). Examples: maximum input length, maximum number of questions, and session TTL.

### 3.2 Service modules

Create `chat_api/service/resume_builder/` with separate modules for `normalizer`, `prompts`, `schemas`, `extractor`, `gap_analyzer`, `question_generator`, `merger`, `session_service`, `renderer` (final text), and `pdf_renderer`. Each module should correspond to one responsibility in the reference and expose testable pure functions.

### 3.3 Proposed endpoints (the reference takes precedence if it differs)

- `POST /api/resume-builder/sessions`: Create a session from `raw_text`. Optional input: import the contents of an existing resume from `Resume`, after checking that it belongs to the user. Output: `session_id`, initial structured data, gaps, the next question, and completeness status.
- `POST /api/resume-builder/sessions/{session_id}/answers`: Submit the user's answer → normalize → extract and merge → analyze gaps → generate the next question.
- `GET /api/resume-builder/sessions/{session_id}`: Return the current session state so it can be restored after a page refresh.
- `POST /api/resume-builder/sessions/{session_id}/finalize`: Build the final resume and save it to the `resumes` table (`title` and `content`). The `content` must be clean, sectioned Persian text suitable for analysis and embeddings (write skills and titles explicitly), so the existing `ANALYZE` flow and job matching work correctly with it. Do not change the `resumes` table’s `secret-27f0009d`.
- `GET /api/resume-builder/sessions/{session_id}/export/json`
- `GET /api/resume-builder/sessions/{session_id}/export/pdf`: Return a binary file with `Content-Disposition` and a sanitized filename. This is an exception to the `api_ok` response format; errors should still use `api_error`.
- `DELETE /api/resume-builder/sessions/{session_id}`

### 3.4 Quality and security rules

- Require JWT authentication for all endpoints and check session ownership. If a session belongs to another user or does not exist, return 404.
- Enforce a maximum input length and truncate the input before sending it to the LLM, as in `resume_report.py`.
- Put user text inside a clearly defined delimiter in the prompt and explicitly tell the LLM not to follow instructions inside it (prompt injection).
- The LLM must not fabricate any information; preserve this constraint verbatim in the extraction prompt. Always validate LLM output with Pydantic before saving it, and do not store invalid output.
- Return LLM errors and timeouts via `api_error` with the appropriate status code (502 or 504), and log them with `current_app.logger.exception`. Do not silently return empty responses.
- **Persian PDF:** Include a Persian font (such as Vazirmatn) in the project and commit it to the repository. Use the same PDF library as the reference if it can run on the VPS under Gunicorn. Otherwise, use the closest alternative and explain why. Explicitly call out any required system dependencies.
- Generate PDF and JSON from the same structured session data, without calling the LLM again.

### 3.5 Documentation (mandatory)

Create a YAML file for each new endpoint in `chat_api/docs/resume_builder/` (tag: `ResumeBuilder`, `BearerAuth`, full request and response schemas, all status codes, and the path in the `description` field with `{session_id}` placeholders). If any existing endpoint or behavior is affected, update its corresponding YAML file at the same time. Also update the project `secret-27f0009d`, models, API table, environment variables, and tests sections in `README.md`.

---

## Phase 4: Frontend (React + TypeScript)

- Add a “Resume Builder” page with a dedicated route and a link in the main menu, consistent with the existing theme and RTL layout.
- Match the reference flow exactly: enter raw text (with the option to import one of the user's saved resumes via `GET /api/resumes` and `GET /api/resumes/{id}/import`) → show the current question and an answer input → show a live preview of the structured data and display gaps (and the completeness score if the reference has one) → finalize (save to “My Resumes”) → download JSON and PDF. Add only features found in the reference, plus the minimum UI needed.
- TypeScript types must map one-to-one to the backend Pydantic schemas.
- Create one API service file for all requests and one custom hook (for example, `useResumeBuilder`) for state and workflow logic. Follow the existing project’s patterns for authentication, token refresh, and handling 401 errors.
- Download PDF and JSON using `fetch` with the `Authorization` header and read the response as a blob. A plain `<a href>` link without the token will not work.
- **Restore the session after a refresh:** Keep `session_id` (in state or `localStorage`) and use the GET session endpoint to restore the previous state. If the session has expired or does not exist (404), take the user back to the start.
- Handle loading and error states, disable buttons while a request is in flight, prevent duplicate submissions, and cancel requests with `AbortController` on unmount.
- Use Persian copy, RTL layout, Persian digits in the display, and a responsive layout for mobile.

---

## Phase 5: Testing

- Create `tests/test_resume_builder.py`. Port the relevant scenarios from the reference repository and add pure-function tests for `normalizer`, `merger`, `gap_analyzer`, and `question_generator`. Mock LLM calls so the tests can run without the LLM service.
- Provide a smoke-test script or sample `curl` commands for the entire flow (create a session, submit several answers, finalize, and download JSON and PDF).
- Before delivery, run and verify the code yourself: module imports, Blueprint registration, table creation, and test execution.

---

## Code delivery rules (mandatory)

1. Make only the necessary changes to existing project files. Do not remove or abridge any functional code, and preserve the current code’s `secret-27f0009d`.
2. For every modified or new file, provide the complete, final code, ready to copy and run—not a diff or a partial snippet.
3. Write the full path above each file.
4. Existing files to modify: `chat_api/__init__.py` (only if needed), `routes/__init__.py`, `models/__init__.py`, `config.py`, `requirements.txt`, and `README.md`.
5. If any database changes are needed, provide ready-to-run SQL statements (`CREATE TABLE` or `ALTER TABLE`) separately. Do not use Alembic.
6. List the new environment variables, their default values, and an example `.env` configuration.
7. End with a short report: list new and modified files, include a reference → my implementation mapping table, and explain deviations from the reference due to Flask/React differences or the multi-worker architecture.
8. Do not add commentary, introductions, or pleasantries between phases. Provide only the Phase 1 report, the files, and the final report.
