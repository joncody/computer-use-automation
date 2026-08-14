# Computer-Use Automation System for Enterprise Banking
**interface.ai Engineering Take-Home Submission**

## Overview
This system provides backend AI agents with the ability to operate legacy, API-less banking and credit union back-office software. It implements a two-phase paradigm:
1. **LLM Discovery:** An LLM-driven agent explores unfamiliar legacy interfaces, learns the multi-step navigation path, identifies robust targeting strategies, and records the flow.
2. **Deterministic Replay:** The flow is emitted as a typed, versioned, parameterized `CapabilityArtifact` that is replayed deterministically without the LLM in the loop, providing fast, cost-free, and predictable execution.

---

## Setup & Installation

### Prerequisites
- Python 3.11+
- Google Chrome / Chromium

### 1. Install Dependencies
```bash
pip install -r requirements.txt
playwright install chromium
```

### 2. Configure Environment (Optional)
If running a live OpenAI-driven discovery cycle:
```bash
export OPENAI_API_KEY="sk-..."
```
*(Note: The system includes a built-in heuristic/template discovery fallback if no OpenAI key is set, allowing 100% offline verification).*

---

## Running the Demo Suite

Execute the complete end-to-end flow with a single command:
```bash
python main.py
```

### What `main.py` demonstrates:
1. **Discovery Run:** Explores `app/index.html`, bypasses interstitials, synthesizes multi-tier locator fallbacks, and writes `evidence/capability_member_lookup.json`.
2. **Deterministic Replay (Happy Path):** Executes member lookup for `member_id=10042` with zero LLM calls, returning typed account balances.
3. **Deterministic Replay (Business Outcome):** Executes member lookup for `member_id=99999`, cleanly classifying "Member Not Found" as a valid `BUSINESS_OUTCOME` rather than a crash.
4. **Human-in-the-Loop Escalation:** Detects a risky account freeze action, serializes session state, halts for operator approval, and resumes control cleanly.

---

## Repository Structure
- `src/schema.py`: Pydantic v2 schemas defining `CapabilityArtifact`, step locators, inputs, outputs, and checkpoints.
- `src/discovery.py`: The `observe -> decide -> act` LLM discovery engine.
- `src/replay.py`: The deterministic, LLM-free replay engine with error taxonomy.
- `src/escalation.py`: The Human-In-The-Loop (HITL) handoff and control transfer manager.
- `src/config.py`: Safety policy, domain allowlists, and PII redactor.
- `app/index.html`: Stand-in legacy banking UI with table layouts, missing test-IDs, and runtime error conditions.
- `evidence/`: Artifacts, traces, and execution logs from real test runs.
- `REPORT.md`: Comprehensive 7-section design report.
