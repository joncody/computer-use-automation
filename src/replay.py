import os
import re
import time
from enum import Enum
from typing import Dict, Any, Optional, List
from pydantic import BaseModel, Field
from playwright.sync_api import sync_playwright, Page, ElementHandle
from src.schema import (
    CapabilityArtifact,
    CapabilityStep,
    LocatorStrategy,
    LocatorStrategyType,
    CheckpointAssertion,
    CheckpointCondition,
    ActionType
)
from src.config import GLOBAL_POLICY
from src.utils import get_logger, EvidenceCollector
from src.escalation import EscalationManager

logger = get_logger("ReplayEngine")


class ExecutionStatus(str, Enum):
    SUCCESS = "SUCCESS"
    BUSINESS_OUTCOME = "BUSINESS_OUTCOME"
    RECOVERABLE_RETRY = "RECOVERABLE_RETRY"
    HARD_FAILURE = "HARD_FAILURE"
    ESCALATED_TO_HUMAN = "ESCALATED_TO_HUMAN"


class ReplayResult(BaseModel):
    status: ExecutionStatus
    message: str
    extracted_outputs: Dict[str, Any] = Field(default_factory=dict)
    business_outcome_detail: Optional[str] = None
    failed_step_id: Optional[int] = None
    evidence_screenshot: Optional[str] = None
    execution_duration_ms: float = 0.0


class ReplayEngine:
    """
    Deterministic LLM-free Replay Engine.
    Executes saved capability artifacts using multi-locator fallback cascades,
    strict checkpoints, and explicit error taxonomy classification.
    """

    def __init__(self, artifact: CapabilityArtifact):
        self.artifact = artifact
        self.collector = EvidenceCollector()
        self.escalator = EscalationManager()

    def _render_template(self, template_str: Optional[str], inputs: Dict[str, Any]) -> str:
        if not template_str:
            return ""
        rendered = template_str
        merged_inputs = {}
        for k, v in self.artifact.inputs.items():
            if v.default is not None:
                merged_inputs[k] = v.default
        merged_inputs.update(inputs)

        for key, val in merged_inputs.items():
            pattern = re.compile(r"\{\{\s*" + re.escape(key) + r"\s*\}\}")
            rendered = pattern.sub(str(val), rendered)
        return rendered

    def _resolve_element(self, page: Page, locators: List[LocatorStrategy], timeout_ms: int = 3000) -> ElementHandle:
        """Evaluates locators in priority order (CSS -> Text -> XPath -> ARIA)."""
        sorted_locs = sorted(locators, key=lambda x: x.priority)
        last_error = None

        for loc in sorted_locs:
            try:
                if loc.strategy == LocatorStrategyType.CSS:
                    handle = page.wait_for_selector(loc.value, state="visible", timeout=timeout_ms)
                    if handle:
                        return handle
                elif loc.strategy == LocatorStrategyType.TEXT:
                    handle = page.wait_for_selector(f"text={loc.value}", state="visible", timeout=timeout_ms)
                    if handle:
                        return handle
                elif loc.strategy == LocatorStrategyType.XPATH:
                    handle = page.wait_for_selector(f"xpath={loc.value}", state="visible", timeout=timeout_ms)
                    if handle:
                        return handle
            except Exception as e:
                last_error = e
                logger.debug(f"Fallback locator '{loc.strategy.value}:{loc.value}' failed. Attempting next priority.")
                continue

        raise RuntimeError(f"All locator fallbacks exhausted. Target control unlocatable. Last error: {last_error}")

    def _verify_checkpoint(self, page: Page, checkpoint: CheckpointAssertion) -> bool:
        try:
            elem = self._resolve_element(page, checkpoint.locators, timeout_ms=checkpoint.timeout_ms)
            if checkpoint.condition == CheckpointCondition.VISIBLE:
                return elem.is_visible()
            elif checkpoint.condition == CheckpointCondition.TEXT_CONTAINS:
                content = elem.inner_text()
                return (checkpoint.expected_value or "").lower() in content.lower()
            return True
        except Exception:
            return False

    def execute(self, inputs: Dict[str, Any], session_id: str = "run_prod_001") -> ReplayResult:
        start_time = time.time()
        logger.info(f"Starting Deterministic Replay for capability '{self.artifact.capability_id}'. Inputs: {inputs}")

        # Parameter validation
        for name, param in self.artifact.inputs.items():
            if param.required and name not in inputs and param.default is None:
                return ReplayResult(
                    status=ExecutionStatus.HARD_FAILURE,
                    message=f"Missing required input parameter: '{name}'"
                )

        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"]
            )
            context = browser.new_context()
            page = context.new_page()

            for step in self.artifact.steps:
                logger.info(f"Executing Step {step.step_id}: {step.description}")

                # Guardrail: Check for risky / irreversible operations
                if step.is_risky or GLOBAL_POLICY.is_step_risky(step.description, str(step.locators)):
                    screenshot_path = self.collector.get_screenshot_path(session_id, step.step_id)
                    page.screenshot(path=screenshot_path)
                    self.escalator.raise_intervention(
                        session_id=session_id,
                        capability_id=self.artifact.capability_id,
                        step_id=step.step_id,
                        reason=f"Action is flagged as RISKY/IRREVERSIBLE: {step.description}",
                        live_url=page.url,
                        screenshot_path=screenshot_path
                    )
                    browser.close()
                    return ReplayResult(
                        status=ExecutionStatus.ESCALATED_TO_HUMAN,
                        message=f"Step {step.step_id} flagged as risky. Session paused for operator review.",
                        failed_step_id=step.step_id,
                        evidence_screenshot=screenshot_path,
                        execution_duration_ms=(time.time() - start_time) * 1000
                    )

                # Execute action
                try:
                    if step.action_type == ActionType.NAVIGATE:
                        target_url = self._render_template(step.value_template, inputs)
                        if not target_url and step.locators:
                            target_url = step.locators[0].value
                        if not GLOBAL_POLICY.is_url_permitted(target_url):
                            raise PermissionError(f"URL '{target_url}' violates SafetyPolicy allowlist.")
                        page.goto(target_url, wait_until="domcontentloaded")

                        # Recoverable condition check: Auto-dismiss transient interstitial
                        try:
                            if page.is_visible("#interstitial-notice", timeout=1000):
                                logger.info("Dismissing transient interstitial notice...")
                                page.click("#interstitial-notice button")
                        except Exception:
                            pass

                    elif step.action_type == ActionType.TYPE:
                        element = self._resolve_element(page, step.locators, timeout_ms=step.timeout_ms)
                        val_to_type = self._render_template(step.value_template, inputs)
                        element.fill(val_to_type)

                    elif step.action_type == ActionType.CLICK:
                        element = self._resolve_element(page, step.locators, timeout_ms=step.timeout_ms)
                        element.click()

                    # Check for Business Outcome Condition (e.g. Record Not Found alert banner)
                    try:
                        if page.is_visible("#business-error-container", timeout=1500):
                            err_text = page.inner_text("#business-error-container")
                            logger.info(f"Expected Business Outcome Detected: {err_text}")
                            browser.close()
                            return ReplayResult(
                                status=ExecutionStatus.BUSINESS_OUTCOME,
                                message="Target record not found in ledger (Valid Business Outcome).",
                                business_outcome_detail=GLOBAL_POLICY.redact(err_text),
                                execution_duration_ms=(time.time() - start_time) * 1000
                            )
                    except Exception:
                        pass

                    # Step Checkpoint Assertion
                    if step.checkpoint:
                        assert self._verify_checkpoint(page, step.checkpoint), f"Step {step.step_id} checkpoint failed."

                except Exception as e:
                    screenshot_path = self.collector.get_screenshot_path(session_id, step.step_id)
                    page.screenshot(path=screenshot_path)
                    logger.error(f"Step {step.step_id} failed with error: {e}")
                    browser.close()
                    return ReplayResult(
                        status=ExecutionStatus.HARD_FAILURE,
                        message=f"Hard failure at step {step.step_id}: {str(e)}",
                        failed_step_id=step.step_id,
                        evidence_screenshot=screenshot_path,
                        execution_duration_ms=(time.time() - start_time) * 1000
                    )

            # Global success condition checkpoint
            if not self._verify_checkpoint(page, self.artifact.success_checkpoint):
                screenshot_path = self.collector.get_screenshot_path(session_id, 999)
                page.screenshot(path=screenshot_path)
                browser.close()
                return ReplayResult(
                    status=ExecutionStatus.HARD_FAILURE,
                    message="Final success checkpoint verification failed.",
                    evidence_screenshot=screenshot_path,
                    execution_duration_ms=(time.time() - start_time) * 1000
                )

            # Extract output contract fields
            extracted_data = {}
            for out_name, out_spec in self.artifact.outputs.items():
                try:
                    elem = self._resolve_element(page, out_spec.locators)
                    raw_val = elem.inner_text()
                    extracted_data[out_name] = GLOBAL_POLICY.redact(raw_val.strip())
                except Exception as ex:
                    logger.warning(f"Could not extract declared output '{out_name}': {ex}")
                    extracted_data[out_name] = None

            browser.close()
            duration = (time.time() - start_time) * 1000
            logger.info(f"Replay completed in {duration:.2f}ms with status SUCCESS.")
            return ReplayResult(
                status=ExecutionStatus.SUCCESS,
                message="Capability replayed deterministically with verified outputs.",
                extracted_outputs=extracted_data,
                execution_duration_ms=duration
            )
