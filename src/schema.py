from enum import Enum
from typing import Dict, List, Any, Optional
from pydantic import BaseModel, Field


class ActionType(str, Enum):
    NAVIGATE = "navigate"
    CLICK = "click"
    TYPE = "type"
    SELECT = "select"
    WAIT = "wait"
    EXTRACT = "extract"
    ASSERT = "assert"
    DISMISS_MODAL = "dismiss_modal"


class LocatorStrategyType(str, Enum):
    CSS = "css"
    XPATH = "xpath"
    TEXT = "text"
    ROLE = "role"
    ACCESSIBILITY_ID = "accessibility_id"


class LocatorStrategy(BaseModel):
    strategy: LocatorStrategyType = Field(description="Locator selection mechanism")
    value: str = Field(description="Selector expression or label value")
    priority: int = Field(default=1, description="Evaluation order (1 is primary, 2+ are fallbacks)")
    reasoning: Optional[str] = Field(None, description="Explanation for locator robustness and stability")


class CheckpointCondition(str, Enum):
    VISIBLE = "visible"
    HIDDEN = "hidden"
    TEXT_CONTAINS = "text_contains"
    VALUE_EQUALS = "value_equals"
    URL_MATCHES = "url_matches"


class CheckpointAssertion(BaseModel):
    locators: List[LocatorStrategy] = Field(description="Locators used to evaluate the checkpoint")
    condition: CheckpointCondition = Field(default=CheckpointCondition.VISIBLE)
    expected_value: Optional[str] = Field(None, description="Expected text, substring, or attribute state")
    timeout_ms: int = Field(default=5000, description="Max assertion wait time in milliseconds")


class CapabilityStep(BaseModel):
    step_id: int
    description: str
    action_type: ActionType
    locators: List[LocatorStrategy] = Field(default_factory=list, description="Ordered fallback locators")
    value_template: Optional[str] = Field(None, description="Static text or dynamic parameter template, e.g., '{{ member_id }}'")
    is_risky: bool = Field(default=False, description="Flag for sensitive/irreversible operations")
    checkpoint: Optional[CheckpointAssertion] = Field(None, description="Post-action state verification assertion")
    timeout_ms: int = Field(default=8000, description="Step execution timeout in milliseconds")


class InputParameter(BaseModel):
    name: str
    type: str = Field(default="string", description="Type definition: 'string', 'number', 'boolean'")
    description: str
    required: bool = True
    default: Optional[Any] = None


class OutputExtractionMethod(str, Enum):
    INNER_TEXT = "innerText"
    VALUE = "value"
    TEXT_CONTENT = "textContent"
    ATTRIBUTE = "attribute"


class OutputField(BaseModel):
    field_name: str
    type: str = Field(default="string")
    description: str
    locators: List[LocatorStrategy]
    extraction_method: OutputExtractionMethod = Field(default=OutputExtractionMethod.INNER_TEXT)
    attribute_name: Optional[str] = None


class CapabilityArtifact(BaseModel):
    version: str = Field(default="1.0.0", description="Semantic capability contract schema version")
    capability_id: str
    name: str
    description: str
    target_app_id: str
    allowed_domains: List[str]
    inputs: Dict[str, InputParameter]
    outputs: Dict[str, OutputField]
    steps: List[CapabilityStep]
    success_checkpoint: CheckpointAssertion
    metadata: Dict[str, Any] = Field(default_factory=dict)
