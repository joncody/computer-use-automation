import os
import json
import logging
from typing import Any, Dict
from src.config import GLOBAL_POLICY

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)

class EvidenceCollector:
    """Collects and stores execution evidence, logs, DOM states, and failure screenshots."""

    def __init__(self, evidence_dir: str = "evidence"):
        self.evidence_dir = evidence_dir
        os.makedirs(self.evidence_dir, exist_ok=True)

    def write_log(self, filename: str, content: str):
        filepath = os.path.join(self.evidence_dir, filename)
        redacted_content = GLOBAL_POLICY.redact(content)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(redacted_content)

    def save_artifact(self, filename: str, data: Dict[str, Any]):
        filepath = os.path.join(self.evidence_dir, filename)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def get_screenshot_path(self, run_id: str, step_id: int) -> str:
        return os.path.join(self.evidence_dir, f"failure_{run_id}_step_{step_id}.png")
