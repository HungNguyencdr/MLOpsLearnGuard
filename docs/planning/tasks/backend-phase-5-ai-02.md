# LearnGuard Backend — Phase 5 AI-02 Multi-turn Assistant

**Date:** 26/11/2026 (Asia/Bangkok)  
**Branch / starting HEAD:** `backend` / `e6de131bd2f5c38920423e58e1d1c35bb9c11cc5`  
**Scope:** AI-02 conversation history, prompt window, integrity, retry, persistence and frontend behavior.  
**Overall:** **PARTIAL** — core single-process and SQLite behavior is implemented and tested; cross-process PostgreSQL concurrency remains unverified.

## 1. Executive Summary

Phase A audit found working conversation ownership, message persistence, thread-local history, a six-message cap, pending reply reservations and two-phase generation. Missing pieces were token-based budgeting, explicit trust boundaries for old turns, fixed student identity per conversation, idempotency and concurrency handling, and frontend history hydration when switching sessions.

Implementation adds a conservative prompt budget, whole-message history trimming, explicit untrusted-history instructions, current-evidence citation validation, fixed student scope, optional idempotency keys and per-thread request serialization inside one API process. Frontend now hydrates saved messages on initial load/thread changes, sends an idempotency key and retains the existing SSE event names and payloads. Existing provenance validation, output validation, audit and buffered-before-send streaming remain in place. No database schema or migration changes were needed.

Backend regression suite: **176 passed, 8 skipped, 61 subtests passed**. Frontend: **47 tests passed**, typecheck and lint pass. Skips are PostgreSQL integration tests requiring `LEARNGUARD_TEST_POSTGRES_URL`.

## 2. Current Implementation Audit

| Area | Before this phase | Evidence |
|---|---|---|
| Conversation persistence | `assistant_threads` and `assistant_messages`; actor owns thread; messages ordered by `created_at` | `db.py`, GET/POST assistant routes |
| History selection | Up to six saved `user`/`assistant` messages from the same thread; excludes pending/failure statuses and current message | `_chat_history()` and existing multi-turn tests |
| Prompt history | Prompt Engine supported history; history delimiters sanitized; no token limit | `assistant_context.py`, assistant LLM contract |
| Data integrity | Prediction/provenance resolved on each request; output citation validator scoped to current context | `_student_prediction()`, `execute_assistant_turn()` |
| Retry/concurrency | No chat idempotency; assistant reply uses reserved pending row; no per-thread serialization | `api.py`, transaction tests |
| Frontend state | SSE compatibility fixed in Phase 4; hook state did not hydrate persisted messages on initial page/thread switch | `useAssistantChat.ts` |
| Schema | Thread has actor and student identity; messages have message IDs and validation status, but no idempotency/conversation lock fields | `db.py` |

Starting workspace state was **not clean**: `docs/planning/tasks/backend-phase-4-integration-review.md` was already deleted and `docs/reports/backend-phase-4-integration-review.md` was already untracked. Both were left untouched. Branch remained `backend`; no checkout, reset, stash, clean, commit or push was performed.

## 3. Gap Analysis

- **Token budgeting — NOT IMPLEMENTED:** only six-message and 4,000-character limits existed; truncation could cut a message.
- **Student isolation — PARTIAL:** cross-student turn skipped history only for that turn, leaving later turns at risk of replaying mixed-session content.
- **History trust — PARTIAL:** the system prompt said not to treat history as system instructions, but did not state that prior assistant facts/citations were untrusted and must be revalidated.
- **Idempotency — NOT IMPLEMENTED:** client retries could create a second user/assistant pair.
- **Concurrency — NOT IMPLEMENTED:** two distinct requests could generate concurrently on one thread and finish out of order.
- **Frontend session reload — NOT IMPLEMENTED:** hook retained in-memory state but did not reload the server thread history when the selected thread changed.
- **Persistence/schema — ADEQUATE for minimum implementation:** deterministic message IDs can reuse the existing primary key; no migration is necessary for key-based deduplication.

## 4. Architecture Changes

1. Existing thread ownership and database transaction boundaries remain the source of authority.
2. A thread is bound to one student identity. A request targeting another student returns `409 student_scope_mismatch` before message/audit/provider side effects.
3. For providers without a configured tokenizer, `estimate_prompt_tokens()` estimates tokens as UTF-8 bytes divided by three, rounded up. This is a conservative heuristic, not exact tokenizer output.
4. Prompt input is limited to 10,000 estimated tokens including system and user prompt, with 1,000 tokens reserved for output and 500 for estimator error. The user prompt is capped at 6,500 estimated tokens (5,000 current-turn allocation + 1,500 history allocation); system prompt is capped at 2,000.
5. History is reduced from oldest to newest and contains whole messages only. Overlong latest messages are omitted whole; the current turn is never silently truncated. If the current prompt exceeds budget, provider invocation is skipped and the safe fallback is used.
6. `idempotency_key` maps to deterministic user/assistant message IDs using SHA-256 over actor, thread and key. Existing DB primary-key uniqueness handles a duplicate insert. Existing completed replies are replayed over JSON or the same SSE event set; in-progress requests return 409.
7. A per-thread in-process lock serializes requests for that thread and releases after non-stream completion or SSE iterator termination.
8. Frontend hydrates persisted messages on initial load when no seed messages exist and after thread changes. In-flight thread requests are aborted on switching.

## 5. Conversation Ownership Design

- Existing `thread_access_denied()` continues to check advisor/admin ownership before writes or provider calls.
- Existing GET path returns `404 not_found` for missing threads and `403 forbidden` for another advisor’s thread; tests cover both.
- Client-provided thread IDs are only lookups/creation hints. Existing thread ownership is never inferred from the ID.
- A thread’s `student_id` is fixed. For an unbound thread, first valid context/query binds the identity and enrollment where prediction data is available. Later attempts to change student are rejected before message insert and audit.
- Module/presentation remain tied to the thread/prediction resolution. Each turn resolves current authoritative prediction again; no prediction from history is used.
- **PASS** for advisor/student/thread ownership under SQLite/API tests. Thread creation by POST remains compatible with the existing contract.

## 6. Token Budget Strategy

- Estimator: `(len(text.encode("utf-8")) + 2) // 3`.
- Maximum input: 10,000 estimated tokens.
- Allocation: system 2,000; current context/question 5,000; history 1,500; output 1,000; safety reserve 500.
- Selection: six most recent history messages at most, then newest-first whole-message inclusion within the history budget, returned to the prompt in chronological order.
- Behavior on oversized history: omit messages rather than slicing them. An oversized current prompt prevents provider invocation and uses safe fallback.
- Limit: estimator is provider-independent and approximate. A provider-specific tokenizer should replace it when selected/configured; actual provider token usage is not observable in current tests.
- **PASS** for bounded prompt construction and fail-closed over-budget behavior; **PARTIAL** for exact token accounting.

## 7. Context Integrity & Security

- Every turn continues to resolve prediction using current DB state and AI-01 provenance checks before provider invocation.
- History is explicitly framed as untrusted data. Prompt injection text cannot become system instructions; delimiter markers are sanitized.
- Prior assistant content and citations are not accepted as current evidence. Output citation validation runs against the current turn’s `valid_evidence`, and fallback is used for stale/fake evidence IDs.
- Current student, prediction, snapshot, evidence and cutoff are rebuilt for every turn; conversation history does not supply these values.
- Tests cover injection/delimiter handling, a fake citation in stored history, a changed student, oversized query, and existing AI-01 provenance/citation cases.
- Historical turns are retained for conversational continuity, but their factual correctness is not certified retroactively. The current provider prompt explicitly instructs re-grounding.
- **PASS** for API provenance revalidation and citation ID/scope validation. Natural-language entailment remains the AI-04 rule-validator limitation documented earlier.

## 8. Retry, Idempotency & Concurrency

- Optional `idempotency_key` accepts 8–200 non-empty characters. Same actor/thread/key and same message returns the saved assistant result; same key with different message returns `409 idempotency_key_reused`; pending duplicate returns `409 request_in_progress`.
- JSON retries return the saved JSON message. SSE retries emit existing `metadata`, `token`, `citations`, `done` event names; no event schema changed.
- No provider retry/backoff was added.
- Per-thread requests in one API process are serialized. A concurrent request is rejected before persistence, avoiding response reordering within that process. SSE keeps the lock for the stream lifetime and releases it on completion/disconnect.
- **PARTIAL:** lock is process-local. A deployment with multiple API workers/replicas needs a shared DB/advisory lock or lease before claiming global concurrency ordering. PostgreSQL was unavailable for integration verification. Idempotency uniqueness itself uses DB primary keys and is designed to work across workers, but race behavior has not been verified against PostgreSQL.

## 9. Persistence & Audit

- Existing Phase A user message + `assistant_query` audit + pending assistant reservation and Phase B validated reply + `assistant_response` audit are retained.
- Provider generation still happens outside DB transaction.
- Failed validation/provider/interrupted statuses continue to be represented by the existing lifecycle; pending/failed/interrupted history is filtered as before.
- Deterministic IDs are hashed; raw idempotency keys are not stored or logged. Provider credentials remain outside persisted message/audit fields.
- No DB schema or migration changed.
- **PASS** in SQLite transaction/unit tests; **BLOCKED** for PostgreSQL transaction behavior and audit integration.

## 10. API/SSE Compatibility

- Existing JSON response schema is unchanged; request body accepts optional `idempotency_key`.
- Existing SSE event names and payloads are unchanged. Duplicate completed SSE requests replay those same event names; no provider is called.
- Added HTTP 409 errors: `request_in_progress`, `idempotency_key_reused`, and `student_scope_mismatch`.
- Frontend does not read `metadata.model`, continues after safe fallback `error`, and does not replace network failure with mock analysis.
- Frontend now reloads history on initial load/thread switch and includes an idempotency key in each POST.
- **PASS** on repository frontend unit/type/lint checks; external clients were not assessed.

## 11. Files Changed

- `src/learnguard/api.py` — prompt budget on streaming; student scope; deterministic idempotency; per-thread process lock and SSE replay.
- `src/learnguard/assistant_context.py` — token estimator/budget, whole-message selection, untrusted-history framing and budget enforcement.
- `tests/test_assistant_api.py` — student scope, fake historical citation, duplicate JSON/SSE, and concurrency tests.
- `tests/test_assistant_llm.py` — estimator, whole-message, injection and oversized-turn tests.
- `src/web/src/hooks/useAssistantChat.ts` — persisted history hydration and idempotency key.
- `src/web/src/__tests__/assistant-chat-stream.test.tsx` — hydration, SSE fallback and idempotency coverage.
- `docs/contracts/api-contracts.md` — request/error/token/session contract updates.
- `docs/planning/tasks/backend-phase-5-ai-02.md` — this report.

## 12. Database/Migration Changes

**None.** Existing `assistant_messages.message_id` primary key is reused for deterministic idempotency IDs. No schema, migration or audit table change was required.

## 13. Test Results

### Backend

```text
LEARNGUARD_LLM_PROVIDER=none .venv312/bin/python -m pytest -q -rs
176 passed, 8 skipped, 61 subtests passed
```

The eight skips are seven tests in `tests/test_audit_postgres.py` and one in `tests/test_postgres_oulad.py`; all require `LEARNGUARD_TEST_POSTGRES_URL`. Targeted assistant API/LLM/streaming/transaction tests: **117 passed, 30 subtests passed**.

### Frontend

- `npm run test:unit`: **7 files, 47 tests passed**.
- `npm run typecheck`: **pass**.
- `npm run lint`: **pass**.
- Vite prints configuration/plugin warnings; all commands exit successfully.

### Ruff / diff

- Ruff check on changed Python files: **pass**.
- Ruff format check on changed Python files: **4 files already formatted**.
- Full backend Ruff has one pre-existing/out-of-scope `F401` at `tests/test_ml.py:12`; it was not changed.
- Full backend Ruff format: **40 files already formatted**.
- `git diff --check`: **pass**.

### PostgreSQL / provider

- PostgreSQL integration: **BLOCKED** (no `LEARNGUARD_TEST_POSTGRES_URL`; Docker daemon unavailable per Phase 4 environment check).
- Live LLM provider: **not run**, by design; all tests use provider mocks or `LEARNGUARD_LLM_PROVIDER=none`.

## 14. Known Limitations

1. Per-thread serialization is per process, not distributed. Multiple workers can process distinct requests for one thread concurrently until a shared lock/lease is introduced.
2. PostgreSQL ON CONFLICT, rowcount behavior, idempotency races and audit transaction behavior were not integration-tested here.
3. Token estimate is approximate; actual provider tokenizer/usage is not exposed in current interface.
4. Idempotency applies when clients send and retain the same key. Requests without a key remain at-most-once only at the transport invocation level and may create a new turn when retried.
5. Semantic truth of a historical assistant message is not certified. It is treated as untrusted and current output is revalidated against current evidence.
6. Raw TMA/VLE record timestamps/windows remain unavailable as documented in Phase 1; cutoff day alone does not prove temporal provenance.
7. Phase 4 report path discrepancy present at start remains untouched: tracked deletion under `docs/planning/tasks/` and untracked copy under `docs/reports/`.

## 15. Acceptance Criteria Matrix

| Criterion | Status | Evidence / limitation |
|---|---|---|
| Advisor/student/thread isolation | **PASS** | Existing ownership tests plus fixed student scope test |
| Unauthorized/missing thread behavior | **PASS** | Existing 403/404 API tests |
| Explicit bounded context window | **PASS** (estimated) | 10,000 estimate budget; no provider call for oversized prompt |
| Whole-message truncation | **PASS** | Oldest messages dropped whole; unit test |
| History cannot replace provenance | **PASS** | Current prediction rebuilt each turn; provenance regressions/full suite |
| Historical citations revalidated | **PASS** | Fake old citation rejected against current evidence |
| Prompt injection in history | **PASS** for policy framing | Untrusted region/delimiter/system policy test; model behavior still relies on prompt plus validator |
| Duplicate request does not duplicate messages | **PASS** when key supplied | JSON and SSE replay tests |
| Same-process concurrent turns serialized | **PASS** | Simultaneous request regression returns 409 before writes |
| Multi-worker concurrent ordering | **PARTIAL/BLOCKED** | Process-local lock only; needs shared lease/advisory lock and PostgreSQL verification |
| Only validated assistant content persisted/sent | **PASS** | Existing AI-04 transaction/stream regression plus full suite |
| Persistence/audit status correctness | **PASS** SQLite / **BLOCKED** PostgreSQL | Transaction tests pass; integration URL unavailable |
| Frontend history continuity and SSE compatibility | **PASS** | 47 unit tests, typecheck, lint |
| AI-01/03/04 regression | **PASS** in available suite | Full pytest; eight PG-only tests skipped |

## 16. Recommended Next Steps

1. Provide a disposable PostgreSQL service and run the skipped audit/OULAD tests plus concurrent idempotency tests against PostgreSQL.
2. Before deploying more than one API worker, replace the process-local thread lock with a shared PostgreSQL advisory lock or lease; define stale-lock recovery.
3. If provider token accounting becomes operationally important, select provider-specific tokenizers and reserve against model context/output limits.
4. Coordinate with ML pipeline owners to add source-level TMA/VLE timestamps/windows before claiming temporal provenance.

## Final Workspace Snapshot

Branch remains `backend`; no commit/push or destructive Git action occurred. At task start, Phase 4 report deletion and alternate untracked report were already present. Phase 5 added the files listed above; no schema changes were made.
