import os
import sys
import json
import socket
import threading
from pathlib import Path
from functools import partial
from http.server import HTTPServer, SimpleHTTPRequestHandler

from src.discovery import DiscoveryAgent
from src.replay import ReplayEngine, ExecutionStatus
from src.schema import CapabilityArtifact
from src.utils import get_logger, EvidenceCollector
from src.escalation import EscalationManager

logger = get_logger("RunnerCLI")


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('', 0))
        return s.getsockname()[1]


def start_local_server(app_dir: str) -> tuple[HTTPServer, str]:
    port = find_free_port()
    handler = partial(SimpleHTTPRequestHandler, directory=app_dir)
    handler.log_message = lambda *args: None  # Silence request noise
    server = HTTPServer(('127.0.0.1', port), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{port}"


def main():
    evidence = EvidenceCollector()
    escalation_mgr = EscalationManager()

    # Start local HTTP server for the stand-in legacy app
    app_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app")
    if not os.path.exists(app_dir):
        os.makedirs(app_dir, exist_ok=True)

    server, base_url = start_local_server(app_dir)
    target_url = f"{base_url}/index.html"
    logger.info(f"Target mock banking app active at: {target_url}")

    print("\n================================================================")
    print(" INTERFACE.AI :: COMPUTER-USE AUTOMATION SYSTEM DEMO")
    print("================================================================\n")

    # 1. DISCOVERY PHASE
    print("[1/4] Running Discovery Agent (Goal -> LLM Explore -> Capability Artifact)...")
    agent = DiscoveryAgent()
    artifact = agent.discover(
        goal="Lookup member 10042 and read checking and savings balance",
        target_url=target_url,
        sample_inputs={"member_id": "10042", "target_url": target_url}
    )
    artifact_json_path = "evidence/capability_member_lookup.json"
    evidence.save_artifact("capability_member_lookup.json", artifact.model_dump())
    print(f"  -> SUCCESS: Artifact synthesized and written to {artifact_json_path}")

    # 2. DETERMINISTIC REPLAY: HAPPY PATH
    print("\n[2/4] Executing Deterministic Replay (Happy Path: Member 10042)...")
    engine = ReplayEngine(artifact)
    res_happy = engine.execute(
        inputs={"member_id": "10042", "target_url": target_url},
        session_id="session_happy_01"
    )
    print(f"  -> Status: {res_happy.status.value}")
    print(f"  -> Extracted Outputs: {json.dumps(res_happy.extracted_outputs, indent=4)}")
    print(f"  -> Execution Time: {res_happy.execution_duration_ms:.2f} ms")

    # 3. DETERMINISTIC REPLAY: BUSINESS OUTCOME PATH
    print("\n[3/4] Executing Deterministic Replay (Business Outcome: Member 99999 Not Found)...")
    res_business = engine.execute(
        inputs={"member_id": "99999", "target_url": target_url},
        session_id="session_not_found_02"
    )
    print(f"  -> Status: {res_business.status.value}")
    print(f"  -> Outcome Message: {res_business.message}")
    print(f"  -> Business Detail: {res_business.business_outcome_detail}")

    # 4. HUMAN-IN-THE-LOOP ESCALATION DEMO
    print("\n[4/4] Executing Human-In-The-Loop Escalation Demonstration...")
    # Inject a risky step into artifact clone to verify guardrail and handoff model
    risky_artifact = CapabilityArtifact(**artifact.model_dump())
    risky_artifact.steps[1].is_risky = True
    risky_artifact.steps[1].description = "Freeze member account balance"

    risky_engine = ReplayEngine(risky_artifact)
    res_escalate = risky_engine.execute(
        inputs={"member_id": "10042", "target_url": target_url},
        session_id="session_hitl_03"
    )
    print(f"  -> Escalation Status: {res_escalate.status.value}")
    print(f"  -> Reason: {res_escalate.message}")

    # Simulate operator manual intervention and resuming control
    escalation_mgr.resume_control(
        session_id="session_hitl_03",
        operator_notes="Operator verified KYC and approved."
    )
    print("  -> Human operator completed review and resumed session.")

    print("\n================================================================")
    print(" ALL DEMO RUNS COMPLETE. Evidence files available in /evidence/")
    print("================================================================\n")


if __name__ == "__main__":
    main()
