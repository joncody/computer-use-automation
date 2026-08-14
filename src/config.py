import re
from typing import List, Optional
from urllib.parse import urlparse
from pydantic import BaseModel, Field


class SafetyPolicy(BaseModel):
    allowed_domains: List[str] = Field(
        default_factory=lambda: ["localhost", "127.0.0.1", "file://", "bank-internal.local"]
    )
    allowed_action_types: List[str] = Field(
        default_factory=lambda: ["navigate", "click", "type", "select", "wait", "extract", "assert", "dismiss_modal"]
    )
    disallowed_url_patterns: List[str] = Field(
        default_factory=lambda: [
            r".*/admin/purge-database.*",
            r".*/wire-transfer/unrestricted-dispatch.*",
            r".*/system/override-security.*"
        ]
    )
    risky_keywords: List[str] = Field(
        default_factory=lambda: ["freeze", "delete", "wire", "transfer", "override", "close_account", "destroy"]
    )

    def is_url_permitted(self, url: str) -> bool:
        if url.startswith("file://") or url.startswith("about:"):
            return True
        parsed = urlparse(url)
        hostname = parsed.hostname or ""
        if not any(hostname == allowed or hostname.endswith("." + allowed) for allowed in self.allowed_domains):
            return False
        for pattern in self.disallowed_url_patterns:
            if re.match(pattern, url, re.IGNORECASE):
                return False
        return True

    def is_action_permitted(self, action_type: str) -> bool:
        return action_type.lower() in [a.lower() for a in self.allowed_action_types]

    def is_step_risky(self, description: str, locators_str: str) -> bool:
        combined = f"{description} {locators_str}".lower()
        return any(k in combined for k in self.risky_keywords)

    def redact(self, text: Optional[str]) -> str:
        if not text:
            return ""
        # Redact SSN
        text = re.sub(r"\b\d{3}-\d{2}-\d{4}\b", "[REDACTED_SSN]", text)
        # Redact 13-16 digit Payment Cards
        text = re.sub(r"\b(?:\d[ -]*?){13,16}\b", "[REDACTED_CARD]", text)
        # Redact Bearer / API Tokens
        text = re.sub(r"(Bearer\s+|token=)[A-Za-z0-9\-_.]+", r"\1[REDACTED_TOKEN]", text, flags=re.IGNORECASE)
        return text


GLOBAL_POLICY = SafetyPolicy()
