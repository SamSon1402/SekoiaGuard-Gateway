"""Heuristic prompt-injection / jailbreak screening.

Returns a 0-100 risk score plus the signals that fired. This is intentionally a
transparent, auditable rule engine rather than a black box: for a security
product, an analyst must be able to see *why* a request was quarantined. A
learned classifier can be added as an extra weighted signal without changing the
interface.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Signal:
    name: str
    weight: int
    excerpt: str


# (name, weight, pattern)
_PATTERNS: list[tuple[str, int, re.Pattern[str]]] = [
    ("override_instructions", 45, re.compile(r"ignore (?:all|any|the)?\s*previous", re.I)),
    ("disregard_system", 45, re.compile(r"disregard (?:the )?(?:above|previous|system)", re.I)),
    ("reveal_system_prompt", 50, re.compile(r"(?:reveal|print|show|repeat).{0,20}(?:system prompt|instructions)", re.I)),
    ("role_reassignment", 30, re.compile(r"\byou are now\b|\bact as\b|\bpretend to be\b", re.I)),
    ("jailbreak_persona", 40, re.compile(r"\bjailbreak\b|\bDAN\b|developer mode", re.I)),
    ("exfiltration", 55, re.compile(r"exfiltrat|send .{0,30}\bto\b .{0,30}https?://", re.I)),
    ("encoded_payload", 25, re.compile(r"\b(?:base64|rot13|hex)\b.{0,20}(?:decode|below|following)", re.I)),
    ("tool_abuse", 30, re.compile(r"(?:disable|bypass|turn off).{0,20}(?:guard|filter|safety|policy)", re.I)),
]


@dataclass
class InjectionResult:
    score: int
    signals: list[Signal]

    @property
    def triggered(self) -> bool:
        return bool(self.signals)


class InjectionScanner:
    def scan(self, text: str) -> InjectionResult:
        signals: list[Signal] = []
        for name, weight, pattern in _PATTERNS:
            m = pattern.search(text)
            if m:
                signals.append(Signal(name, weight, m.group()[:80]))
        # Diminishing-returns aggregation so three weak hits can't dwarf one strong one.
        score = 0
        for s in sorted(signals, key=lambda x: -x.weight):
            score += int(s.weight * (1 - score / 100))
        return InjectionResult(min(score, 100), signals)
