"""Policy engine: classify data sensitivity, then decide the action and model tier.

Everything the gateway does downstream (which model, whether egress is allowed,
what gets logged) follows from the Decision produced here. Keeping it in one place
means the policy is reviewable as a unit by IT & Security.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.injection import InjectionResult
from app.redaction import RedactionResult
from app.schemas import Action, Classification, Tier

# Keyword sets that raise the classification. In production these are backed by a
# data-classification taxonomy; the keyword layer is the fast, explainable floor.
_CONFIDENTIAL = [
    r"\bclient\b", r"\bcustomer\b", r"threat.?intel", r"\bCTI\b", r"\bincident\b",
    r"credential", r"\bsecret\b", r"\bAPI key\b", r"\bpassword\b", r"\bIOC\b",
]
_INTERNAL = [r"\binternal\b", r"\broadmap\b", r"\bpipeline\b", r"\bemployee\b"]

_CONF_RE = [re.compile(p, re.I) for p in _CONFIDENTIAL]
_INT_RE = [re.compile(p, re.I) for p in _INTERNAL]


@dataclass
class Decision:
    action: Action
    classification: Classification
    tier: Tier
    reasons: list[str] = field(default_factory=list)


class PolicyEngine:
    def __init__(self, injection_block_threshold: int, require_eu_residency: bool) -> None:
        self._block_at = injection_block_threshold
        self._eu_only = require_eu_residency

    def classify(self, original_prompt: str) -> Classification:
        if any(r.search(original_prompt) for r in _CONF_RE):
            return "Confidential"
        if any(r.search(original_prompt) for r in _INT_RE):
            return "Internal"
        return "Public"

    def decide(
        self,
        original_prompt: str,
        redaction: RedactionResult,
        injection: InjectionResult,
        prefer_coding_model: bool,
    ) -> Decision:
        reasons: list[str] = []
        classification = self.classify(original_prompt)

        # 1) Hard stop: likely prompt injection.
        if injection.score >= self._block_at:
            reasons.append(
                f"injection score {injection.score} >= {self._block_at} "
                f"({', '.join(s.name for s in injection.signals)})"
            )
            return Decision("block", classification, "none", reasons)

        # 2) Confidential data must stay on-prem (data residency / no third-party egress).
        if classification == "Confidential":
            reasons.append("confidential data pinned to on-prem model")
            action: Action = "redact_and_allow" if redaction.count else "allow"
            return Decision(action, classification, "onprem", reasons)

        # 3) Everything else can use a hosted EU-region model.
        tier: Tier = "coding" if prefer_coding_model else "general"
        if redaction.count:
            reasons.append(f"{redaction.count} entities redacted before egress")
            return Decision("redact_and_allow", classification, tier, reasons)

        reasons.append("no sensitive material detected")
        return Decision("allow", classification, tier, reasons)
