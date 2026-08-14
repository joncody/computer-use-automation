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
# Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies and browser binaries
pip install -r requirements.txt
playwright install chromium
```

---

## Environment & Model Configuration

The discovery engine uses a standard OpenAI-compatible client interface and can be configured for any provider via environment variables:

### Option A: Offline / Heuristic Mode (Zero Keys Needed)
If no environment variables are set, the system runs with built-in heuristic discovery and pre-recorded artifacts:
```bash
# No environment variables needed — runs 100% locally and offline
python main.py
```

### Option B: Google AI Studio (Gemini)
```bash
export OPENAI_BASE_URL="https://generativelanguage.googleapis.com/v1beta/openai/"
export OPENAI_API_KEY="AIzaSy..."
export LLM_MODEL="gemini-1.5-flash"
```

### Option C: OpenAI
```bash
export OPENAI_API_KEY="sk-..."
export LLM_MODEL="gpt-4o"
```

### Option D: Groq / OpenRouter / Local Ollama
```bash
# Groq (Free tier)
export OPENAI_BASE_URL="https://api.groq.com/openai/v1"
export OPENAI_API_KEY="gsk_..."
export LLM_MODEL="llama-3.3-70b-versatile"

# Local Ollama (100% local, zero keys)
export OPENAI_BASE_URL="http://localhost:11434/v1"
export OPENAI_API_KEY="ollama"
export LLM_MODEL="llama3.2"
```

---

## Running the Demo Suite

Execute the complete end-to-end flow with a single command:
```bash
python main.py
```

### What `main.py` demonstrates:
1. **Discovery Run:** Explores `app/index.html`, bypasses interstitials, synthesizes multi-tier locator fallbacks, and writes `evidence/capability_member_lookup.json`.
2. **Deterministic Replay (Happy Path):** Executes member lookup for `member_id=10042` with zero LLM calls, returning typed account balances in <500ms.
3. **Deterministic Replay (Business Outcome):** Executes member lookup for `member_id=99999`, cleanly classifying "Member Not Found" as a valid `BUSINESS_OUTCOME` rather than a crash.
4. **Human-in-the-Loop Escalation:** Detects a risky account freeze action, serializes session state, halts for operator approval, and resumes control cleanly.

---

## Repository Structure
- `src/schema.py`: Pydantic v2 schemas defining `CapabilityArtifact`, step locators, inputs, outputs, and checkpoints.
- `src/discovery.py`: The `observe -> decide -> act` LLM discovery engine (supports OpenAI, Gemini, Groq, Ollama).
- `src/replay.py`: The deterministic, LLM-free replay engine with multi-strategy locator cascades and 4-tier error taxonomy.
- `src/escalation.py`: The Human-In-The-Loop (HITL) handoff and control transfer manager.
- `src/config.py`: Safety policy, domain allowlists, and PII redactor.
- `app/index.html`: Stand-in legacy banking UI with table layouts, missing test-IDs, and runtime error conditions.
- `evidence/`: Artifacts, traces, and execution logs from real test runs.
- `REPORT.md`: Comprehensive 7-section design report.
