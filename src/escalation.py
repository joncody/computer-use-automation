import os
import json
import logging
from typing import Optional, Dict, Any
from pydantic import BaseModel
from src.utils import get_logger

logger = get_logger("EscalationHandoff")

class SessionHandoffState(BaseModel):
    session_id: str
    capability_id: str
    failed_step_id: int
    reason: str
    live_url: str
    evidence_screenshot: Optional[str] = None
    control_owner: str = "AUTOMATION"  # "AUTOMATION" | "HUMAN_OPERATOR"
    operator_notes: Optional[str] = None


class EscalationManager:
    """Manages the lifecycle seam between automated execution and human intervention."""

    def __init__(self, state_dir: str = "evidence"):
        self.state_dir = state_dir
        os.makedirs(self.state_dir, exist_ok=True)

    def raise_intervention(
        self,
        session_id: str,
        capability_id: str,
        step_id: int,
        reason: str,
        live_url: str,
        screenshot_path: Optional[str] = None
    ) -> SessionHandoffState:
        handoff = SessionHandoffState(
            session_id=session_id,
            capability_id=capability_id,
            failed_step_id=step_id,
            reason=reason,
            live_url=live_url,
            evidence_screenshot=screenshot_path,
            control_owner="HUMAN_OPERATOR"
        )
        filepath = os.path.join(self.state_dir, f"escalation_{session_id}.json")
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(handoff.model_dump_json(indent=2))

        logger.warning(
            f"🚨 [HITL ESCALATION] Handoff generated for session '{session_id}' at Step {step_id}."
            f"\nReason: {reason}\nControl transferred to HUMAN_OPERATOR."
        )
        return handoff

    def resume_control(self, session_id: str, operator_notes: str = "Resolved by human operator.") -> SessionHandoffState:
        filepath = os.path.join(self.state_dir, f"escalation_{session_id}.json")
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"No active escalation state found for session {session_id}")

        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        handoff = SessionHandoffState(**data)
        handoff.control_owner = "AUTOMATION"
        handoff.operator_notes = operator_notes

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(handoff.model_dump_json(indent=2))

        logger.info(f"🔄 [HITL RESUME] Control ceded back to AUTOMATION for session '{session_id}'.")
        return handoff
