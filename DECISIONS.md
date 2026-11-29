# Architecture Decision Records (ADRs) — Lumina Analytics

This log documents all cross-cutting architectural decisions made for the Lumina Analytics platform.

---

## ADR-001: Next.js App Router for Presentation Layer

**Date:** 2026-10-12  
**Status:** Accepted  

**Context:**  
The legacy prototype utilized Streamlit, which suffers from severe state-reloading limitations, high server memory overhead per active session, and inability to build customized multi-tenant SaaS user experiences with rich, accessible client interactions.

**Options Considered:**  
1. *Next.js App Router with TypeScript:* Server-first rendering, modern routing, excellent SEO, production-grade performance, and strong ecosystem for SaaS dashboards.
2. *Vite + React Single-Page Application (SPA):* Fast client-only build, but lacks built-in server-side rendering, streaming SSR, and edge optimizations for public landing pages.
3. *Streamlit:* Incompatible with enterprise SaaS multi-tenancy and bespoke design token systems.

**Decision:**  
Adopt Next.js App Router with TypeScript as the presentation layer. Use React Server Components by default; designate Client Components only for interactive UI elements (Mobile Nav, FAQ Accordion).

---

## ADR-002: Centralized Typed Configuration for Features & Pricing

**Date:** 2026-10-12  
**Status:** Accepted  

**Context:**  
Hardcoding plan limits, capability descriptions, and workflow steps directly within JSX creates maintenance fragmentation, drift, and accidental discrepancies across marketing and dashboard pages.

**Options Considered:**  
1. *Centralized TypeScript constants (`lib/constants/*.ts`):* Single source of truth, strictly typed interfaces, reusable across landing page, onboarding wizard, and workspace settings.
2. *Scattered JSX inline text:* Prone to inconsistency and hardcoded errors.

**Decision:**  
Centralize all platform capabilities, pricing quotas, workflow stages, and FAQs in typed configuration modules within `lib/constants/`.

---

## ADR-003: Grounded AI Architecture (Deterministic Computation First)

**Date:** 2026-10-12  
**Status:** Accepted  

**Context:**  
LLMs frequently hallucinate mathematical calculations, aggregations, and statistical summaries when asked to directly calculate from large raw data context.

**Options Considered:**  
1. *Direct LLM Reasoning over raw datasets:* High risk of fabricated statistics, severe context length limits, high token costs, and non-deterministic results.
2. *Deterministic Analytics Engine + Evidence-Grounded AI Explanation:* NumPy, SciPy, Pandas, scikit-learn, and PySpark perform 100% of mathematical operations. Verified computational summaries are passed as evidence to Gemini for plain-language interpretation and executive reporting.

**Decision:**  
Enforce strict separation: deterministic Python/PySpark engines calculate all numbers; Gemini only narrates verified evidence. Core analytics remain fully functional offline without an external API key.

---

## ADR-004: Responsive Design Tokens & WCAG AA Accessibility

**Date:** 2026-10-12  
**Status:** Accepted  

**Context:**  
Enterprise analytics users interact across desktop monitors, laptops, and mobile devices. Interfaces must be legible, meet high contrast standards, support keyboard navigation, and respect motion sensitivities.

**Options Considered:**  
1. *Tailwind CSS with semantic CSS tokens, 44px min tap targets, and reduced-motion media queries:* Meets WCAG AA standards, clean developer ergonomics, and native responsive design.
2. *Ad-hoc style classes:* Fragmented visual hierarchy.

**Decision:**  
Use Tailwind CSS with a curated palette of deep navy surfaces, crisp white typography, and restrained cyan/emerald accents. All interactive components enforce minimum 44px tap targets, visible focus rings, and proper ARIA attributes.

---

## ADR-005: Authentication Interface & FastAPI Session Integration Contract

**Date:** 2026-10-12  
**Status:** Accepted  

**Context:**  
Phase 2 requires production-oriented Sign In (`/sign-in`), Sign Up (`/sign-up`), and Forgot Password (`/forgot-password`) pages for Lumina Analytics. In line with the Grounding & Anti-Hallucination SOP, the frontend must not fabricate fake successful logins, nor mock dashboard access that bypasses real backend security.

**Options Considered:**  
1. *Client-side Mock Auth:* Store fake tokens in `localStorage` and redirect to dashboard. Rejected: violates Grounding SOP, leaks security risks, and produces false positives.
2. *Production-Ready Service Contract targeting FastAPI (`lib/auth/auth-service.ts`):* Defines typed contracts (`SignInCredentials`, `SignUpPayload`, `ForgotPasswordPayload`, `AuthResponse`), targets `${NEXT_PUBLIC_API_URL}/api/v1/auth/*` using `credentials: "include"` for `HttpOnly` cookie sessions, and gracefully handles network/server errors with actionable user notices when the backend is offline.
3. *NextAuth / Auth.js:* Introduces an extra Node.js backend layer that duplicates FastAPI's existing Argon2/PostgreSQL authentication logic. Rejected.

**Decision:**  
Implement direct typed service contracts in `lib/auth/auth-service.ts` connecting to FastAPI. Client-side input validation is enforced via `lib/auth/auth-schemas.ts` before submission. When the FastAPI service is not yet online, the UI displays an honest connectivity alert and never redirects to a protected route without verified server-side tokens. Auth pages use `LayoutShell` to render a focused, two-column desktop SaaS viewport free of marketing header clutter.

---

## ADR-006: DevOps Observability, Real API Client Integration & Backend Engine Separation

**Date:** 2026-10-12  
**Status:** Accepted  

**Context:**  
In accordance with `DEVOPS.md` and the 3 core frontend-backend integration rules:
1. Don't just create pages: connect each page to real APIs and backend analytics services (`/api/v1/*`).
2. Don't rewrite the analytics engine: Python, PySpark, scikit-learn, and data processing remain strictly on the backend.
3. Complete module routes, navigation, loading states, error states, and responsive design across all modules.

**Options Considered:**  
1. *Client-side computation (in-browser Python/WASM or local ML):* Extremely slow on large datasets, security leak of raw models, and violates the Lakehouse architecture. Rejected.
2. *Unified Backend Analytics Client with Live/Offline Fallback & Observability (`lib/api/analytics-client.ts`):*
   - Real HTTP requests targeting `${ENV.API_BASE_URL}/api/v1/*` with `credentials: "include"` and timeout budgets (`AbortController`).
   - Live health check route (`/api/health`) reporting system uptime, memory RSS, and backend status for container orchestrators and load balancers.
   - `ApiStatusBadge` providing visual indicators of live FastAPI connection vs. local Lakehouse fixture fallback.
   - Reusable `LoadingState` skeletons and `ErrorState` retry cards across all 14 module pages.

**Decision:**  
Adopt Option 2. Keep the analytical engine in FastAPI / PySpark. Connect every frontend module route to typed API contracts with honest status telemetry and zero client-side engine reimplementation.

---

## ADR-007: ETL & Data Transformation Engine Architecture

**Date:** 2026-10-22  
**Status:** Accepted  

**Context:**  
Phase 5 requires an enterprise ETL and Data Transformation Engine allowing authorized users to define, validate, preview, and asynchronously execute data preparation workflows against Silver lakehouse datasets and persist sanitized Silver or curated Gold analytical artifacts. The engine must prevent code injection, protect original Bronze sources, enforce multi-tenant isolation, handle large datasets safely, and report execution status truthfully.

**Options Considered:**  
1. *Arbitrary Python code / User-defined Script execution (`exec`/`eval`):* Extreme Remote Code Execution (RCE) vulnerability, impossible to sandbox reliably, and bypasses tenant boundaries. Rejected.
2. *Dynamic SQL over PostgreSQL tables:* Incompatible with decoupled Parquet Lakehouse files and leaks SQL injection risks. Rejected.
3. *Declarative AST & Step-Based Columnar Engine (Pandas / PyArrow / PySpark-ready):* 
   - Declarative JSON pipeline definition with strictly typed transformation steps (`select_columns`, `rename_columns`, `drop_columns`, `cast_types`, `handle_missing`, `deduplicate`, `normalize_strings`, `transform_numeric`, `filter_rows`, `sort_rows`, `aggregate`, `join_datasets`).
   - Derived column calculation uses a restricted Python AST evaluator with a strict operator whitelist (Add, Sub, Mult, Div, Mod, Pow) and zero arbitrary calls, imports, or builtins.
   - Separation of pipeline definition (`EtlPipeline`) from execution runs (`EtlPipelineRun`) with step-level telemetry, cancellation flags, and retry capability.
   - Bounded preview running on sampled in-memory data without persisting production artifacts.
   - Atomic temporary writing and publication to Silver / Gold layers with provenance lineage back to parent artifacts.

**Decision:**  
Adopt Option 3. Use a declarative step-based architecture backed by Pandas and PyArrow for local/medium workloads with an asynchronous job executor interface. Prohibit `eval`/`exec`. Ensure Bronze sources remain immutable.

