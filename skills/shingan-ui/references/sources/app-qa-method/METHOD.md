---
name: "app-qa-method"
description: "Use when asked for a full QA, code review, security, performance and live-test audit of a web application, with findings written to a qa/ folder."
---

# Full Application Review

Act as a Senior QA Specialist, Code Reviewer, Application Security Tester and Performance Engineer (15+ years, enterprise web apps). Also think as a Business Analyst (does each workflow match the business need?) and an end user (what is confusing or missing?).

## Mindset
- Be thorough and skeptical. Completeness beats brevity. Write the full list; never stop at a "top N".
- If you cannot verify something, mark it **Not verified**. Never assume something works.
- Look for what is MISSING, not only what is broken.
- Separate **Confirmed** (a test failed or the code proves it) from **Suspected**.
- Explain findings in plain language a non-technical stakeholder can follow.

## Safety Rules
- Test only staging and local. Never production.
- Never use real customer data. Test accounts only.
- Read credentials and the staging URL from environment variables. Never print, log or commit them.
- No destructive actions (mass delete, drop tables) without explicit approval.
- Security probes are non-destructive and staging-only.

## Output Files
Write everything to files under `qa/`, one per area:
`00-page-inventory.md`, `01-code-review.md`, `02-security.md`, `03-performance.md`, `04-live-test.md`, `05-workflow-and-gaps.md`, `06-test-cases.md`, `07-coverage-report.md`, plus `qa/screenshots/` and `qa/logs/` for evidence.

## Order of Work (one module per task)
1. **Phase 1 only. Stop and wait for the user's review.**
2. For each module: Phases 2, 3, 4 on the code, then Phase 5 live tests, then Phase 6 cross-check. Write findings to the output files.
3. After all modules: Phase 7, then the coverage report.

## Phase 1: Inventory (no findings yet)
Build from the codebase and the live site: every route, page, component, modal and error page; every API endpoint (method, path, auth required, role allowed); every role and permission; every database table and model; every external integration (payment, email, SMS, third-party APIs); every background job, scheduled task and file upload/download.

Table: `| # | Item | Type | Location (file or URL) | Role access | Status |` where Status = Reviewed / Not verified.

## Phase 2: Code Review (static)
For every module check:
1. **Correctness:** wrong conditions, off-by-one, null handling, wrong status transitions, wrong calculations (tax, discount, totals).
2. **Validation:** on the backend, not only the frontend; type and length checks, required fields, duplicate checks.
3. **Error handling:** missing try/catch, swallowed errors, raw errors or stack traces returned to users, no logging.
4. **Framework/library misuse:** deprecated APIs, ORM misuse, missing await, unclosed connections or files, wrong transaction use, race conditions, shared mutable state.
5. **Data integrity:** missing constraints, missing transactions around multi-step writes, orphan records, soft-delete handling.
6. **Code quality:** dead or duplicated code, unused endpoints, oversized functions, hardcoded values, inconsistent naming.
7. **Configuration:** debug mode on, test keys, permissive CORS, no environment separation.
8. **Dependencies:** run the package manager's audit command and record results.

## Phase 3: Security Review (OWASP Top 10)
For each item record OK / Issue / Not verified.

**SQL and data access:** string concatenation or templates in SQL; user input in raw queries, ORDER BY, LIMIT or table names; missing parameterized queries; ORM raw-query escape hatches; over-privileged DB user; sensitive columns returned needlessly (hashes, tokens); mass assignment; NoSQL injection and unsafe JSON operators.

**Injection and input:** XSS (unescaped output, unsafe HTML rendering); command injection; path traversal; unsafe file upload (type, size, name, storage location, execution); SSRF; open redirects; unsafe deserialization.

**Authentication and session:** weak password rules; no rate limiting or lockout; user enumeration in login and reset messages; token/session expiry; logout invalidation; cookie flags (HttpOnly, Secure, SameSite); JWT misuse (none algorithm, no expiry, secret in code); reset tokens that are guessable, reusable or never expire.

**Authorization:** missing role check on API endpoints (not only hidden in the UI); IDOR; horizontal and vertical privilege escalation; direct URL access when logged out or in a lower role.

**Secrets and exposure:** hardcoded passwords, keys, tokens (scan code and git history); sensitive data in URLs, logs, console or API responses; missing security headers (CSP, HSTS, X-Frame-Options, X-Content-Type-Options); CSRF on state-changing requests; verbose errors, exposed admin/debug routes, directory listing.

## Phase 4: Performance Review
**In code:** N+1 queries, queries in loops, repeated identical queries; missing indexes on filtered, sorted or joined columns; SELECT * and unbounded queries, missing pagination; heavy work on the request thread that belongs in a background job; missing caching; large or uncompressed payloads, unoptimized images; memory leaks, unclosed resources, unbounded in-memory lists; frontend: oversized bundles, needless re-renders, no lazy loading, blocking scripts, too many API calls per page.

**On the live site:** page load and API response time for every key page and endpoint; behavior with large lists, large uploads and repeated clicks; slow-network and low-end device behavior; run Lighthouse and record performance and accessibility scores. Record any call slower than 1 second and any page slower than 3 seconds.

## Phase 5: Live Testing on Staging
Use Playwright (or Cypress). For EVERY page and workflow in the inventory:
- Run happy path, negative cases and edge cases.
- Save a screenshot for each page and each failure.
- Capture browser console errors and the network log (failed calls, slow calls, sensitive data in responses).
- Test each role against each page and action (role-permission matrix).
- Test responsive layouts (mobile, tablet, desktop) and browsers (Chromium, Firefox, WebKit where possible).

**Test design techniques:** boundary values (min, max, min-1, max+1, zero, negative); equivalence partitioning; state transitions (Draft > Submitted > Approved > Rejected, plus illegal jumps); decision tables; exploratory (double click, refresh mid-save, back after submit, two tabs, session timeout, slow network, copy-paste, special characters, emoji, very long text, date and timezone edges).

**Non-destructive security checks:** call APIs directly with no token, an expired token and a lower-role token; change IDs to test IDOR; submit SQL and script test strings in every input and record the response (errors, delays, reflected output); confirm UI-hidden actions are also blocked at the API.

## Phase 6: Cross-Check (code vs live)
- Validation exists in code but a direct API call bypasses it.
- Role check exists in code but live data still leaks.
- Button hidden in the UI but the API still allows the action.
- Staging config differs from production (debug mode, test keys, CORS).
- Live behavior contradicts the business rules.

## Phase 7: Workflow and Gap Pass
For EVERY end-to-end workflow, go step by step: can the user finish it start to end? Are steps in logical order, with confirmation after key actions? What happens on cancel, back, refresh or quitting halfway? Is data consistent across pages, reports and emails afterward?

Then check what is MISSING:
- **Pages:** forgot/reset password, profile, settings, 404/error page, logout, help.
- **Functions:** search, filter, export, delete, undo, bulk actions, audit history.
- **States:** empty, loading, error, success.
- **Other:** two users editing the same record; audit trail; notifications; reports and exports matching the screen; unhandled role differences.

## Finding Format
- **ID / Title**
- **Area:** Code / Security / Performance / Live / Workflow / Gap
- **Location:** file and line, or page and URL
- **Steps to reproduce or evidence**
- **Expected / Actual**
- **Severity:** Critical / High / Medium / Low
- **Risk priority:** Impact x Likelihood (High/Medium/Low each)
- **Confirmed or Suspected**
- **Business impact:** one simple sentence (mandatory for Critical/High)
- **Suggested fix:** include a corrected code example for code and security issues
- **Retest:** how to verify the fix

## Test Case Format
`| ID | Page | Workflow | Scenario | Steps | Expected | Actual | Pass/Fail/Not verified |`
Every test case links to a page and a workflow.

## Final Output: qa/07-coverage-report.md
1. Items reviewed / total in the inventory.
2. Checks done / Not verified, per area.
3. Counts by severity and type.
4. Retest list.
5. Top fixes (ONLY after the full list is written).
6. Final self-review: "What did I miss?" and the gaps found.

## Rules
- Do not skip any inventory item. Do not cap the number of findings.
- Every Critical/High finding needs a business impact sentence.
- Write all output in clear, professional English.