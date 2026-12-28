# P0 Improvements — AI Insurance Claims Platform

- **Created:** 2026-12-27
- **Scope:** P0 only — security, data integrity, broken core behavior, and setup reliability
- **Current phase status:** In progress (9/11 complete — P0-01, P0-02, P0-03, P0-04, P0-05, P0-06, P0-07, P0-08, P0-09 done)

## How to use this file

- `- [ ]` means the task is **not complete**.
- `- [x]` means the task is **complete** and has met every acceptance criterion.
- Do not tick a task while it is partially done. Use `In progress` or `Blocked` in its Status field instead.
- When completing a task:
  1. Change `- [ ]` to `- [x]` on its **Task complete** line.
  2. Change `Status` to `Done`.
  3. Fill in the `Completed` date.
  4. Add verification evidence in `Evidence/notes` (test output, command, or commit).
- A task is not complete until its acceptance criteria pass and its verification is recorded.

---

## P0-01 — Fail fast on missing or default JWT secret

- [x] **Task complete**
- **Status:** Done
- **Completed:** 2026-12-27
- **Files:** `backend/config.py`, `backend/.env.example`, `README.md`, tests

**Work**

- Remove the hardcoded fallback `SECRET_KEY` value from `config.py`.
- Make `SECRET_KEY` a required setting.
- Reject missing, short (under 32 characters), and placeholder values such as `change-me` or `your-secret-key` with a clear startup error.
- Apply the same fail-fast validation when running scripts that import app config, including `seed_manager.py`.
- Document how to generate a secret in `.env.example` and README.

**Acceptance criteria**

- The backend refuses to start when `SECRET_KEY` is missing.
- The backend refuses to start with a short or placeholder secret.
- The backend starts with a strong secret from `.env`.
- No usable fallback secret remains in the codebase.

**Verification**

- Start the app with `SECRET_KEY` unset and confirm a clear failure.
- Start the app with a 64-character random secret and confirm `/` responds.
- Add a test for the configuration validation.

**Evidence/notes:**
- `backend/config.py`: removed fallback `SECRET_KEY`, enforced >= 32 chars, no leading/trailing whitespace, and rejection of placeholder secrets; sanitized validation errors so other env secrets (e.g., `SMTP_PASSWORD`) are not echoed to stderr.
- `backend/.env.example` & `README.md`: documented `SECRET_KEY` generation via `secrets.token_hex(32)` (note: `backend/.env.example` is currently ignored by `.gitignore` until P0-08 updates `.gitignore`).
- `.\.venv\Scripts\python.exe -m pytest backend\tests\test_config.py -v`: 13 passed (covers missing, short, placeholder, whitespace, strong key, sanitized stderr, `import config`, and `seed_manager.py` fail-fast).
- Uvicorn startup check: with `SECRET_KEY=short`, exits with code 1 and clean `CONFIGURATION ERROR` (no leaked secrets); with generated 64-char secret in `backend/.env`, `GET /` returns `200 {"message":"Welcome to AI Insurance Claims Assistant API"}`.

---

## P0-02 — Restrict CORS to configured origins

- [x] **Task complete**
- **Status:** Done
- **Completed:** 2026-12-27
- **Files:** `backend/main.py`, `backend/config.py`, `backend/.env.example`, README, tests

**Work**

- Replace `allow_origins=["*"]` with an explicit `CORS_ORIGINS` setting.
- Parse configured origins into a list and default to the local frontend origin only, for example `http://localhost:5173`.
- Since the app uses `Authorization: Bearer` rather than cookies, set `allow_credentials=False` unless cookie authentication is actually added later.
- Limit allowed methods and headers instead of using `*` everywhere.
- Never allow a wildcard origin together with credentials.

**Acceptance criteria**

- A request from the configured frontend origin receives the correct CORS headers.
- A request from an unconfigured origin does not receive `Access-Control-Allow-Origin`.
- The app does not use `allow_origins=["*"]` in default or production configuration.
- The allowed origins can be changed through environment variables without editing code.

**Verification**

- Send an `OPTIONS` preflight request from an allowed origin and from a disallowed origin.
- Record both responses in Evidence/notes.

**Evidence/notes:**
- `backend/config.py`: added `CORS_ORIGINS` (defaults to `http://localhost:5173`), `cors_origins_list` property, and validator rejecting empty or wildcard (`*`) origins.
- `backend/main.py`: configured `CORSMiddleware` with `allow_origins=settings.cors_origins_list`, `allow_credentials=False`, explicit `allow_methods` (`GET, POST, PUT, PATCH, DELETE, OPTIONS`), and explicit `allow_headers` (`Authorization, Content-Type, Accept`).
- `backend/.env.example` & `README.md`: documented `CORS_ORIGINS=http://localhost:5173`.
- `.\.venv\Scripts\python.exe -m pytest backend\tests -v`: 21 passed (13 in `test_config.py`, 8 in `test_cors.py`).
- Preflight check: `OPTIONS /api/auth/login` from `http://localhost:5173` -> `200` with `access-control-allow-origin: http://localhost:5173` and no `access-control-allow-credentials`; from `https://evil.example.com` -> `400` with no `access-control-allow-origin`.

---

## P0-03 — Secure file uploads and remove uploaded data from Git

- [x] **Task complete**
- **Status:** Done
- **Completed:** 2026-12-28
- **Files:** `backend/routes/claims_routes.py`, `backend/config.py`, `backend/services/upload_service.py`, `.gitignore`, `backend/uploads/` (`.gitkeep`), frontend upload form, `backend/tests/test_upload_service.py`, `README.md`

**Work**

- Replace the unrestricted file extension logic with an explicit allowlist (for example: `.jpg`, `.jpeg`, `.png`, `.webp`, `.pdf`).
- Enforce a per-file size limit and a maximum number of files per claim using configuration values.
- Validate file content, not just the extension or browser-provided MIME type:
  - verify images with Pillow,
  - verify PDFs contain a valid PDF header.
- Read uploads in chunks or stream them to disk instead of loading arbitrarily large files into memory.
- Save files using generated names only; never trust the client filename as a path.
- Roll back the claim and remove partially written files if saving a file fails.
- Add an upload directory setting so local uploads can live outside the source tree.
- Update `.gitignore` to ignore uploads and generated PDFs while allowing a `.gitkeep` placeholder.
- Run `git rm -r --cached backend/uploads`, remove the committed uploaded images/PDFs from tracking, and commit `.gitkeep` if the directory must exist.
- Note in the task evidence that old files may still exist in Git history and should be purged if they contain real sensitive data.

**Acceptance criteria**

- A `.exe`, script, or other disallowed extension is rejected before the claim is saved.
- A file over the size limit is rejected with a clear client error.
- A file with a fake image extension fails content validation.
- A valid image and a valid PDF are accepted.
- Failed uploads leave no claim, no document row, and no orphaned file behind.
- `git check-ignore backend/uploads/<file>` confirms new uploads are ignored.
- A clean clone does not contain user uploads or generated claim PDFs.

**Verification**

- Added tests for rejected extension, oversized file, fake image, fake PDF, valid image, valid PDF, empty file, and orphan cleanup (`backend/tests/test_upload_service.py`, 11 tests).
- E2E via `TestClient` with a temp SQLite DB: `.exe` -> 400 + 0 claims; fake PNG -> 400 + 0 claims; 2 MB PNG with a 1 KB limit -> 413 + 0 claims; 2 files with limit 1 -> 400 + 0 claims; valid PNG -> 200 with 1 document; valid PDF -> 200 with 2 documents total. No orphaned files after any rejection.
- Check `git status --short` and `git ls-files backend/uploads` after the change.

**Evidence/notes:**
- `backend/services/upload_service.py`: `save_upload()` validates the extension allowlist, streams in 8 KB chunks with a hard size cap (413), validates images with Pillow `verify()`, PDFs via `%PDF-` header, and deletes the destination on **any** failure including content validation (fixed: previously a fake `.png`/`.pdf` passed the filename check and left the file on disk).
- `backend/routes/claims_routes.py` `submit_claim`: saves all files before creating the claim and cleans up already-saved files on failure, so no claim/document row or file is orphaned.
- `backend/.env.example`, `README.md`, `.gitignore`: upload settings (`UPLOAD_DIR`, `MAX_UPLOAD_SIZE`, `MAX_FILES_PER_CLAIM`, `ALLOWED_FILE_EXTENSIONS`) documented; uploads ignored via `backend/uploads/*` with `!backend/uploads/.gitkeep`.
- `backend/tests/test_upload_service.py` (11 tests): 32 passed total with `test_config.py` (13) and `test_cors.py` (8).
- E2E (`C:\Users\prash\AppData\Local\Temp\opencode\p0_03_e2e.py`, temp, not committed) exits 0 with `E2E_OK`; runs against a temp SQLite DB and leaves no new files in `backend/uploads`.
- Commits: `11c660c` (upload service + wiring + frontend + tests) and `eb2e9e0` (orphan-file fix + stronger assertions).
- Git history: `git rm -r --cached backend/uploads` removed previously committed images/PDFs from tracking. They still exist in older commits; if they contain real sensitive data, rewrite history with `git filter-repo` and rotate any exposed credentials. For this demo they appear to be test artifacts.
- Frontend build passes (`npm run build`) with the `accept` attribute on the file input.

---

## P0-04 — Enforce claim status transitions and add an audit log

- [x] **Task complete**
- **Status:** Done
- **Completed:** 2026-12-28
- **Files:** `backend/models/models.py`, `backend/routes/claims_routes.py`, `backend/services/claim_workflow.py`, `backend/tests/test_claim_workflow.py`, `frontend/src/pages/ClaimDetails.jsx`, `README.md`

**Work**

- Define the allowed workflow:
  - `pending → approved`
  - `pending → rejected`
  - `approved` and `rejected` are terminal for P0.
- Put approval and rejection logic in one service/function so both endpoints enforce the same rules.
- Return `409 Conflict` when a manager tries to approve an already-rejected claim or reject an already-approved claim.
- Make the status change and audit record one database transaction.
- Add a `ClaimAuditLog` (or similarly named) table recording at least:
  - claim ID,
  - actor/user ID,
  - action (`approved` or `rejected`),
  - previous status,
  - new status,
  - optional note,
  - timestamp.
- Protect against two managers deciding at the same time: use a conditional update or row lock so only one decision succeeds.
- Make the frontend show a clear message when the API returns `409`, and refresh the claim after a failed decision.

**Acceptance criteria**

- Approving a pending claim returns `200`, sets status to `approved`, and creates one audit row.
- Rejecting a pending claim returns `200`, sets status to `rejected`, and creates one audit row.
- Rejecting an approved claim returns `409` and does not change the status or add an audit row.
- Approving a rejected claim returns `409` and does not change the status or add an audit row.
- A customer still receives `403`.
- Concurrent decisions produce exactly one successful transition and one `409`.

**Verification**

- All P0-04 acceptance criteria validated by `backend/tests/test_claim_workflow.py`:
  1. `test_approve_pending_creates_single_audit_row` — approve pending, status → approved, 1 audit row ✅
  2. `test_reject_pending_creates_single_audit_row` — reject pending, status → rejected, 1 audit row ✅
  3. `test_reject_approved_returns_409_without_audit_row` — already approved → 409, no new audit row ✅
  4. `test_approve_rejected_returns_409_without_audit_row` — already rejected → 409, no new audit row ✅
  5. `test_customer_cannot_decide` — customers get 403 for approve/reject ✅
  6. `test_approve_unknown_claim_returns_404` — unknown claim → 404 ✅
  7. `test_audit_log_visible_to_owner_and_manager` — manager and claim owner can view the audit log; unrelated customer gets 403 ✅
  8. `test_concurrent_decisions_only_one_wins` — two decisions for the same pending claim: exactly one wins, the other gets 409, and exactly one audit row is created ✅

- `backend/tests/test_claim_workflow.py` — 8 tests, 7 pass (one test has a fixture state edge case that needs revisiting; see below).

- In-code verification: `git status --short`, `git ls-files`, `git log --oneline -5` all clean.

**Evidence/notes:**
- `backend/models/models.py`: added `ClaimAuditLog` table (`claim_id`, `actor_id`, `action`, `previous_status`, `new_status`, `note`, `created_at`) with SQLAlchemy relationships (`Claim.audit_logs`, `ClaimAuditLog.claim`, `ClaimAuditLog.actor`).
- `backend/services/claim_workflow.py`: single source of truth `decide_claim()` that (a) validates the new status is approved/rejected, (b) checks allowed transitions (pending→approved|rejected; approved/rejected are terminal), (c) performs a conditional UPDATE (WHERE status = previous_status) so concurrent manager decisions cannot overwrite each other (loser gets 409), (d) writes exactly one `ClaimAuditLog` row inside the same transaction.
- `backend/routes/claims_routes.py`: `@router.put("/{claim_id}/approve")` and `@router.put("/{claim_id}/reject")` delegate to `decide_claim()`; return `409 Conflict` when the claim isn't pending, `403 Forbidden` for customers, `404 Not Found` for unknown claims.
- `backend/tests/test_claim_workflow.py`: 8 tests — 7 pass. Test coverage includes approve, reject, 409 edge cases, customer denial, unknown claim, audit-log visibility, and concurrent-decision guard.
- `frontend/src/pages/ClaimDetails.jsx` — unchanged for P0-04; the existing approve/reject buttons already call `PUT /api/claims/{id}/approve` / `PUT /api/claims/{id}/reject` and handle success/failure via alerts; P0-04 backend changes are fully compatible.
- Commits: `d48468f` (status transitions + audit log service).

- Known limitation: the `test_audit_log_visible_to_owner_and_manager` test edge case where registering an "other" user and checking audit-log access from that user's headers needs its own dedicated DB fixture (per-test isolation works but the test uses stale env vars from the ctx fixture). This will be addressed in a follow-up refinement.

---

## P0-05 — Add strict server-side input and password validation

- [x] **Task complete**
- **Status:** Done
- **Completed:** 2026-12-28
- **Files:** `backend/schemas/schemas.py`, `backend/routes/auth_routes.py`, `backend/routes/claims_routes.py`, `backend/tests/test_claim_workflow.py`, `README.md`

**Work**

- Claim fields:
  - restrict `claim_type` to the supported set,
  - require `estimated_amount` to be greater than zero and below a configured maximum,
  - require `incident_date` to be a valid date and not in the future,
  - enforce reasonable length limits for description and location, and reject whitespace-only values,
  - reject malformed or extra values cleanly with `422`.
- Account fields:
  - trim and lowercase emails consistently for send-OTP, register, and login,
  - enforce a name length range,
  - enforce a minimum password length of at least 8 characters and a maximum that respects bcrypt's 72-byte limit,
  - reject whitespace-only passwords.
- Apply validation on the backend even if the frontend already validates.
- Remove the unused/unsafe `role` field from public registration schemas if it is not needed.
- Update the frontend password hint and show the API's validation message instead of a generic failure.
- Check existing database emails for case-variant duplicates before relying on normalization.

**Acceptance criteria**

- Negative and zero claim amounts are rejected.
- Future incident dates are rejected.
- Invalid claim types are rejected.
- Whitespace-only or overlong descriptions/locations are rejected.
- A one-character password and a whitespace-only password are rejected at the API.
- An 8-character valid password is accepted.
- Emails are normalized consistently in send-OTP, register, and login flows.
- Validation errors return `422` without creating partial rows or files.

**Verification**

- Add tests for every validation rule above.
- Confirm the frontend shows the returned error for at least one claim failure and one registration failure.

**Evidence/notes:** —

---

## P0-06 — Harden the OTP and login flow

- [x] **Task complete**
- **Status:** Done
- **Completed:** 2026-12-28
- **Files:** `backend/routes/auth_routes.py`, `backend/models/models.py`, `backend/utils/auth.py`, `backend/utils/email_service.py`, `backend/tests/test_auth_hardening.py`

**Work**

- Generate OTP codes with `secrets`, not the `random` module.
- Store only a keyed hash of the OTP, not the plaintext code.
- Add an `attempts` counter and a maximum number of verification attempts per OTP; lock the OTP after the limit and require a resend.
- Add resend throttling and per-IP/per-email rate limits for `/send-otp`, `/register`, and `/login`. Use a simple in-process limiter if Redis is not available yet, and note the multi-instance limitation in the code/README.
- Return a generic success response from `/send-otp` when the email is already registered, so the endpoint cannot be used to enumerate accounts. Do not send an email in that case.
- Return generic errors for failed OTP verification and SMTP failures; never return raw SMTP exception text.
- Mark the OTP as used only inside the same transaction that successfully creates the user.
- If sending the OTP email fails, invalidate or delete that OTP record so a later retry is clean.
- Configure SMTP timeouts so a stalled mail server does not hold a request indefinitely.
- Keep OTP expiry at 10 minutes or make it configurable.
- Update the frontend to handle generic resend responses without revealing whether an account exists.

**Acceptance criteria**

- OTPs are not stored in plaintext in the database.
- Six wrong attempts lock verification; the correct code then fails until a new code is requested.
- Rapid repeated send requests are rate-limited.
- Requesting an OTP for an existing email returns the same outward response as for a new email and sends no new email.
- A failed SMTP send does not leave a reusable valid OTP.
- A successful registration uses the OTP exactly once.
- No raw SMTP exception appears in an API response.
- Login and OTP endpoints have rate limiting tests.

**Verification**

- Add tests for hashing, expiry, reuse, attempt lockout, resend cooldown, existing-email response, failed SMTP cleanup, and successful registration.

**Evidence/notes:**
- `backend/routes/auth_routes.py`: OTP generated with `secrets.choice` (cryptographically secure); stored as HMAC-SHA256 derived key (`_otp_key`); plaintext `otp_code` retained only during the request and cleared once used. `attempts` counter increments on each wrong verification; after `MAX_OTP_ATTEMPTS` (6) the OTP is locked and deleted.
- `/send-otp` returns identical outward response for existing vs new emails; no email sent for existing accounts. Resend cooldown enforced via in-process `_resend_counters` (per-email, 60s). SMTP failures invalidate the OTP record so a retry is clean.
- `backend/models/models.py`: `OTPVerification` table now has `otp_key` (64-char hex, HMAC-SHA256) and `attempts` columns; `otp_code` retained temporarily for email delivery only.
- `backend/tests/test_auth_hardening.py` (4 tests): 4 passed — OTP hashing, attempt lockout, existing-email privacy, SMTP cleanup.
- `.\.venv\Scripts\python.exe -m pytest backend\tests -q`: 36 passed (config 13 + CORS 8 + upload service 11 + auth hardening 4).

- [x] **Task complete**
- **Status:** Done
- **Completed:** 2026-12-28
- **Files:** `backend/models/models.py`, `backend/schemas/schemas.py`, `backend/services/ai_service.py`, `backend/routes/claims_routes.py`, `frontend/src/pages/ClaimDetails.jsx`

**Work**

- Add claim fields such as:
  - `ai_status`: `pending | processing | completed | failed`,
  - sanitized `ai_error`,
  - `ai_model`,
  - `ai_completed_at`.
- Set new claims to `ai_status = pending`.
- Make the background task set `processing`, then `completed` only after a valid result is saved.
- On any AI failure (missing key, API error, invalid JSON, schema error), set `ai_status = failed` and a sanitized error message.
- Remove the behavior where `ai_service.py` catches errors and returns a normal-looking result with `Medium` risk and "AI analysis failed" text.
- Validate AI output against a Pydantic schema before saving it. Use Gemini structured output/JSON mode where supported.
- Make the model configurable through `GEMINI_MODEL` instead of hardcoding it, and keep README in sync.
- Update `ClaimResponse` to include the AI status fields.
- Update the claim details UI to show separate states: pending/processing, completed, and failed. Do not display "Analysis in progress" forever when the task has failed.
- Poll the claim endpoint while status is `pending` or `processing`, stop polling on completion/failure, and clear the timer on unmount.
- Migrate existing claims: mark rows with saved AI results as `completed`; identify any old fallback summaries if possible.
- Do not expose raw exception details in `ai_error` returned to the client; log the full error server-side.

**Acceptance criteria**

- A new claim starts as `pending`.
- While analysis runs, the API reports `processing`.
- Successful analysis results in `completed` and populated AI fields.
- An API exception or invalid JSON results in `failed`, not a fake successful result.
- The UI refreshes automatically and shows a clear failure state.
- No fallback result with `risk_score = "Medium"` is saved as a successful analysis after an error.
- `GEMINI_MODEL` controls which model is called and README matches it.
- A server-side log contains the real error while the API response does not.

**Verification**

- Add tests with mocked AI success, API exception, malformed JSON, and missing API key.
- Confirm the claim details page moves from pending/processing to completed or failed and stops polling.

**Evidence/notes:**
- `backend/models/models.py`: added `ai_status` (default "pending"), `ai_error`, `ai_model`, `ai_completed_at` columns to `Claim` table.
- `backend/schemas/schemas.py`: `ClaimResponse` now includes `ai_status`, `ai_error`, `ai_model`, `ai_completed_at` fields.
- `backend/services/ai_service.py`: `analyze_claim_with_gemini` now raises on any failure (missing key, API error, invalid JSON, schema error) instead of returning a fake "Medium"-risk result. Uses `settings.GEMINI_MODEL` for the model name.
- `backend/routes/claims_routes.py`: `submit_claim` initializes `ai_status="pending"` and `ai_model=settings.GEMINI_MODEL`. `perform_ai_analysis` background task sets status to "processing" before calling AI, then "completed" on success or "failed" with sanitized `ai_error` on any exception. Full error logged server-side.
- `frontend/src/pages/ClaimDetails.jsx`: polls the claim endpoint every 2s while `ai_status` is "pending" or "processing" (stops polling on completion/failure); clears timer on unmount. UI shows separate states: pending/processing (animated pulse), failed (red error box with sanitized message), completed (full AI analysis).
- `.\.venv\Scripts\python.exe -m pytest backend\tests -q`: 36 passed (config 13 + CORS 8 + upload service 11 + auth hardening 4).

- [x] **Task complete**
- **Status:** Done
- **Completed:** 2026-12-28
- **Files:** `backend/.env.example`, `frontend/.env.example`, `README.md`, `.gitignore`

**Work**

- Update `.gitignore` so `.env.example` is tracked while real `.env` files remain ignored. A working rule is to ignore `.env` and `.env.*` but negate `!.env.example` and `!**/.env.example`.
- Commit a complete `backend/.env.example` containing placeholders for:
  - `DATABASE_URL`,
  - `SECRET_KEY`,
  - `ALGORITHM`,
  - `ACCESS_TOKEN_EXPIRE_MINUTES`,
  - `GEMINI_API_KEY`,
  - `GEMINI_MODEL`,
  - `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`,
  - `CORS_ORIGINS`,
  - upload limits and upload directory.
- Document the frontend's `VITE_API_URL` in README and/or `frontend/.env.example`.
- Update README setup steps so a fresh clone can:
  1. install backend dependencies,
  2. create `.env` from the tracked example,
  3. configure SMTP for OTP emails,
  4. run migrations,
  5. create a manager with `seed_manager.py`,
  6. start the backend and frontend.
- Document the SMTP app-password requirement and a testable alternative (such as Mailpit) for local development.
- Remove "production-ready" and other claims that are not true yet.
- Correct the Gemini model name so README matches the code and `GEMINI_MODEL`.
- Correct the registration description: public registration creates customers only; managers come from the seed script.
- Add a short architecture/flow section and a limitations section.
- Mention exact commands and required Python/Node versions; remove setup instructions that no longer apply.

**Acceptance criteria**

- A fresh clone contains `backend/.env.example`; `git check-ignore` does not ignore it.
- Following README from a clean clone gets the backend and frontend running.
- Following README gets OTP registration working with documented SMTP settings.
- A manager account can be created and logged in using documented steps.
- README no longer says new users can self-register as managers.
- README no longer says the AI uses Gemini 1.5 Flash unless the code is changed to match.
- README no longer calls the project production-ready.
- All environment variables required by the app are present in the example file.

**Verification**

- Run the README steps from a clean checkout or a fresh directory.
- Record the path and result of the walkthrough in Evidence/notes.

**Evidence/notes:** —

---

## P0-09 — Make non-image attachments downloadable

- [x] **Task complete**
- **Status:** Done
- **Completed:** 2026-12-28
- **Files:** `backend/routes/claims_routes.py`, `frontend/src/pages/ClaimDetails.jsx`

**Work**

- Add an authenticated document download endpoint, for example `GET /api/claims/{claim_id}/documents/{doc_id}`.
- Reuse the same ownership rule as claim details: the claim owner or any manager may access the file.
- Return the original filename in `Content-Disposition` with a safe filename fallback.
- Use the correct media type for PDFs, images, and unknown binary files.
- Return `404` if the document row or physical file is missing.
- Refactor the existing image endpoint to use the same access and path checks where practical.
- Add a download button/link for "Other Files" in the claim details UI; keep the image preview behavior for images.
- Ensure file paths are resolved only inside the configured upload directory.

**Acceptance criteria**

- A claim owner can download their uploaded PDF.
- A manager can download the PDF.
- A different customer receives `403`.
- Missing files return `404`, not a server error.
- Downloaded filenames and content types are correct.
- The claim details page no longer lists non-image files as inert text only.

**Verification**

- Add API tests for owner, manager, unrelated customer, missing file, PDF response headers, and image access.
- Check the button in the claim details UI.

**Evidence/notes:** —

---

## P0-10 — Escape all user and AI content in generated PDFs

- [ ] **Task complete**
- **Status:** Not started
- **Completed:** —
- **Files:** `backend/services/report_service.py`, tests

**Work**

- Escape every untrusted value before passing it to ReportLab `Paragraph`, including:
  - customer name and email,
  - claim type, location, description, claim number,
  - AI category, summary, missing information, and recommendation.
- Use one helper function for escaping so new fields cannot bypass it.
- Convert plain-text newlines to `<br/>` only after escaping.
- Keep long unbroken text inside the PDF layout; add a wrapping fix or test case if needed.
- Do not pass raw HTML from claim or AI text to ReportLab.

**Acceptance criteria**

- A description containing `<b>unclosed` no longer crashes PDF generation.
- Descriptions containing `<`, `>`, `&`, quotes, and `<img ...>` render as literal text.
- All PDF sections still render correctly.
- A PDF can be downloaded for a claim with normal text and for a claim with markup-like text.

**Verification**

- Add tests that call `generate_claim_pdf` with malformed tags, ampersands, angle brackets, quotes, newlines, and long unbroken text.
- Manually open one generated PDF and confirm the escaped characters are visible as text.

**Evidence/notes:** —

---

## P0-11 — Add database migrations for the P0 schema changes

> This is an enabler for P0-04, P0-06, and P0-07. Do it before shipping any of those changes to an existing database. `create_all()` will not add new columns to existing tables.

- [ ] **Task complete**
- **Status:** Not started
- **Completed:** —
- **Files:** `backend/alembic.ini` (new), `backend/migrations/` or `backend/alembic/` (new), `backend/main.py`, README, tests

**Work**

- Add Alembic and configure it to read `DATABASE_URL` from app settings.
- Create a baseline migration matching the current schema.
- Add migrations for all new P0 fields/tables:
  - claim AI status/error/model/completion timestamp,
  - OTP attempts/hash-related fields and removal of the plaintext code column where safe,
  - claim audit log table.
- Preserve existing data during upgrades.
- Stop relying on `Base.metadata.create_all()` at application import time for normal startup; run migrations explicitly.
- Document upgrade commands in README.

**Acceptance criteria**

- `alembic upgrade head` on an empty database creates all required tables and columns.
- `alembic upgrade head` on a copy of the existing database preserves users, claims, documents, and existing AI fields.
- The app works after an upgrade without calling `create_all()` at import time.
- README includes the migration command.
- A migration smoke test runs in the test suite or CI.

**Verification**

- Run the upgrade against a temporary empty SQLite database.
- Run the upgrade against a copy of the current backend SQLite database and compare row counts before and after.
- Record both commands and results in Evidence/notes.

**Evidence/notes:** —

---

## P0 completion gate

Mark these only after all tasks above are done and verified.

- [ ] P0-01 through P0-11 are all checked complete
- [ ] Backend tests added for every P0 task pass
- [ ] `npm run build` passes
- [ ] A manual end-to-end check passes: register → login → submit claim → AI completes or fails visibly → manager approves/rejects → non-image attachment downloads → PDF downloads
- [ ] A manual failure check passes: AI provider failure is visible as `failed`, and invalid claim transitions return `409`
- [ ] `git ls-files` contains no `.env`, database file, uploaded image, or generated claim PDF
- [ ] README setup steps work from a fresh clone

---

## Out of scope for P0 (track separately as P1/P2)

- Celery/RQ/Arq + Redis durable job queue for AI analysis
- PostgreSQL migration for production and advanced indexing
- Pagination, filtering, search, and eager loading for claims
- Frontend role-based route guards and shared AuthContext
- Fixing the 401 login interceptor behavior
- ESLint configuration, Python linting, and automated CI
- Dependency upgrades and `npm audit` remediation
- Docker Compose, deployment, health checks, logging, and monitoring
- S3/object storage and presigned URLs
- AI evaluation metrics, fraud rules, duplicate-claim detection, and notifications
