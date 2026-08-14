# Design Report: Computer-Use Automation System
**interface.ai — Engineering Team**

---

## 1. Architecture

### Core Design Philosophy
The system enforces a strict architectural boundary between **Discovery (probabilistic)** and **Replay (deterministic)**:
- **Discovery Loop (LLM in the loop):** Executes an `observe -> decide -> act` state machine over a live surface. It explores unfamiliar DOM/accessibility trees, overcomes layout quirks, parameterizes variables (`{{ member_id }}`), creates multi-tier selector cascades, and outputs an immutable `CapabilityArtifact`.
- **Replay Engine (LLM-free):** Production invocations trigger the replay engine directly. Replay takes the saved artifact and input parameters, runs deterministic automation against the target surface, asserts intermediate checkpoints, and extracts typed return values.

### Boundaries & Trade-Offs
- **Single Process vs. Distributed Workers:** We chose an in-process execution model for simplicity and low latency. For high-scale multi-tenant deployments, the replay engine is stateless and can be wrapped inside a lightweight Celery/Temporal activity or FastAPI worker without schema changes.
- **Synchronous Execution:** Financial servicing operations require strict transactional atomicity and immediate feedback. Replay executes synchronously with sub-second response times.

---

## 2. Artifact Schema

The artifact schema (`src/schema.py`) treats the recorded flow as an **invocable API capability** rather than a fragile macro script.

### Key Schema Elements:
1. **Contract Versioning (`version: "1.0.0"`):** Ensures schema forward-compatibility and migration paths across engine versions.
2. **Typed Input/Output Contracts:** Inputs define parameter names, data types, and required flags. Outputs define target fields and extraction methods (`innerText`, `value`, `attribute`).
3. **Multi-Strategy Locator Cascade:** Rather than relying on a single brittle selector, each step records an ordered list of `LocatorStrategy` objects (CSS -> Text Match -> XPath Fallback -> ARIA Role).
4. **Step-Level Checkpoints:** Every step contains a post-action condition assertion to verify state transitions before advancing.

---

## 3. Determinism & Error Handling

### Locator Robustness Strategy
Legacy enterprise applications lack modern `data-testid` attributes and feature dynamic, server-generated IDs. To guarantee deterministic execution over time:
- **Primary:** High-specificity CSS selector targeting stable element IDs or name attributes.
- **Secondary (Text Anchor):** Visual label matching (`text=Identifier Value:`) referencing human-visible UI strings.
- **Tertiary (Relative XPath):** Structural XPath anchoring against parent table rows or container cards.

### Error Taxonomy
The replay engine distinguishes four distinct execution states:
1. **`SUCCESS`:** All steps executed, checkpoints verified, and typed outputs extracted.
2. **`BUSINESS_OUTCOME`:** Legitimate non-error domain outcomes (e.g. searching for non-existent member `99999` yields "Member Not Found"). This is reported as a valid business state to calling agents rather than throwing a system exception.
3. **`RECOVERABLE_RETRY`:** Transient conditions (e.g., dismissing unexpected interstitial notices or polling on slow AJAX loads) are handled via automatic retries with exponential backoff.
4. **`HARD_FAILURE`:** Exhaustion of all locator fallbacks, safety policy violations, or assertion timeouts. The engine captures a DOM snapshot and full-page screenshot into `/evidence/` for debugging.

---

## 4. Heterogeneity & Multi-Tenant

### Surface Abstraction
The system decouples the **action specification** from the **surface driver**:
- The `CapabilityStep` schema uses abstract primitives (`CLICK`, `TYPE`, `SELECT`, `EXTRACT`).
- While the reference implementation uses Playwright (`BrowserSurfaceDriver`), the same schema extends cleanly to Windows Desktop Applications (`DesktopSurfaceDriver` via `pywinauto` or UI Automation APIs) and Terminal/Mainframe screens by implementing a uniform `SurfaceDriver` interface.

### Multi-Tenant Reuse & Drift Management
In banking environments where hundreds of institutions use the same underlying core vendor (e.g., FIS, Fiserv, Jack Henry) with custom branding and field ordering:
1. **Base Capability Template:** A canonical artifact is recorded once against the vendor product base.
2. **Tenant Specialization (Delta Overlays):** Institutions define a lightweight JSON overlay specifying tenant-specific base URLs and selector overrides without re-recording the entire workflow.
3. **Drift Detection:** If an artifact's primary selectors fail for a tenant while secondary fallbacks succeed, the engine logs a telemetry warning indicating potential UI drift, scheduling automated background re-discovery.

---

## 5. Escalation & Handoff

### Stuck Detection & Control Transfer
Escalation is triggered automatically when:
- All locator fallbacks for a step fail after maximum retries.
- A step is flagged with `is_risky=True` (e.g., irreversible account restrictions or fund movements).

### Live Session Handoff Seam
1. **Pause & State Serialization:** The engine pauses execution, serializes the browser session context, writes `SessionHandoffState` to disk/database, and marks ownership as `HUMAN_OPERATOR`.
2. **Operator Intervention:** A human operator inspects the live browser session, reviews the contextual reason and screenshot, and completes the manual action (e.g., passing multi-factor authentication or approving a freeze).
3. **Control Ceded Back:** The operator issues a resume signal via `resume_control(session_id)`. The replay engine verifies the post-condition checkpoint and seamlessly resumes automated execution on the **same live session**.

---

## 6. Safety

### Policy & Allowlists
- **Domain Whitelisting:** Enforced by `SafetyPolicy.is_url_permitted()`. Execution terminates immediately if an action attempts to navigate outside approved banking domains or matching forbidden URL patterns.
- **Action Whitelisting:** Restricted to non-destructive operational primitives.

### PII & Financial Data Redaction
To ensure compliance with GLBA and financial privacy regulations:
- The system includes a central redactor in `src/config.py` that intercepts all logging and persisted evidence.
- Full Social Security Numbers (`\b\d{3}-\d{2}-\d{4}\b`), 16-digit payment card numbers, and authorization tokens are sanitized to `[REDACTED_*]` prior to writing to disk or logs.

---

## 7. Cuts

### What Was Deliberately Left Out:
1. **Real-time WebRTC Co-Browsing Console:** A production-grade visual co-browsing UI was replaced with a clean file/CLI-based state machine handoff seam (`src/escalation.py`), focusing on the architectural boundary rather than frontend UI scaffolding.
2. **Dynamic Auto-Healing Selector Mutations:** Production automated selector rewriting was omitted in favor of explicit fallback cascades and drift alerting to prevent unintended mutations.

### Roadmap with More Time:
- **Vision-Guided Semantic Recovery:** Incorporating multimodal visual bounding boxes as a 4th-tier fallback when DOM trees undergo significant structural refactoring.
- **Capability Marketplace & Version Registry:** A central gRPC capability catalog exposing saved artifacts as callable tool functions directly to upstream AI agent orchestrators.
