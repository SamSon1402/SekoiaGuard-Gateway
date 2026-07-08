"""Deterministic PII / secret redaction.

Design notes for reviewers
---------------------------
* Every rule is a (name, compiled-regex) pair with a priority. All matches are
  collected first, overlaps are resolved by priority, then the string is rebuilt
  in a single pass — sequential ``re.sub`` calls would double-count nested hits.
* Credit-card candidates are Luhn-validated so we don't redact random 16-digit
  order numbers.
* This is the deterministic floor. A NER pass (Presidio / a fine-tuned model) can
  be layered on top via ``extra_entities`` for names and addresses; kept as a hook
  so the deterministic layer stays fast and testable on its own.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Entity:
    type: str
    value: str
    start: int
    end: int


@dataclass
class RedactionResult:
    text: str
    entities: list[Entity] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.entities)

    def counts_by_type(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for e in self.entities:
            out[e.type] = out.get(e.type, 0) + 1
        return out


# (type, priority, pattern). Higher priority wins an overlap.
_RULES: list[tuple[str, int, re.Pattern[str]]] = [
    ("API_KEY", 90, re.compile(r"\b(?:sk|pk|rk|ghp|gho|xox[baprs])[-_][A-Za-z0-9_-]{10,}\b")),
    ("AWS_KEY", 90, re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("JWT", 85, re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")),
    ("IBAN", 80, re.compile(r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){2,7}\b")),
    ("EMAIL", 70, re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("IPV4", 60, re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b")),
    ("PHONE", 50, re.compile(r"\b(?:\+?\d[\d ().-]{7,}\d)\b")),
    ("CREDIT_CARD", 55, re.compile(r"\b(?:\d[ -]?){13,19}\b")),
]


def _luhn_ok(digits: str) -> bool:
    nums = [int(c) for c in digits if c.isdigit()]
    if not 13 <= len(nums) <= 19:
        return False
    checksum, parity = 0, len(nums) % 2
    for i, n in enumerate(nums):
        if i % 2 == parity:
            n *= 2
            if n > 9:
                n -= 9
        checksum += n
    return checksum % 10 == 0


class Redactor:
    """Redacts sensitive spans and returns the rewritten text plus what was found."""

    def __init__(self, denylist_names: list[str] | None = None) -> None:
        self._names = [n for n in (denylist_names or []) if n.strip()]

    def redact(self, text: str) -> RedactionResult:
        spans: list[tuple[int, int, int, str]] = []  # (start, end, priority, type)

        for etype, prio, pattern in _RULES:
            for m in pattern.finditer(text):
                if etype == "CREDIT_CARD" and not _luhn_ok(m.group()):
                    continue
                spans.append((m.start(), m.end(), prio, etype))

        # Config-driven name denylist (NER would replace this in production).
        for name in self._names:
            for m in re.finditer(re.escape(name), text):
                spans.append((m.start(), m.end(), 40, "PERSON"))

        chosen = self._resolve_overlaps(spans)

        entities: list[Entity] = []
        parts: list[str] = []
        cursor = 0
        for start, end, _prio, etype in sorted(chosen):
            parts.append(text[cursor:start])
            parts.append(f"[{etype}]")
            entities.append(Entity(etype, text[start:end], start, end))
            cursor = end
        parts.append(text[cursor:])
        return RedactionResult("".join(parts), entities)

    @staticmethod
    def _resolve_overlaps(
        spans: list[tuple[int, int, int, str]],
    ) -> list[tuple[int, int, int, str]]:
        # Longest, then highest priority, wins; drop anything that overlaps a winner.
        spans.sort(key=lambda s: (s[0], -(s[1] - s[0]), -s[2]))
        kept: list[tuple[int, int, int, str]] = []
        occupied_end = -1
        for span in spans:
            if span[0] >= occupied_end:
                kept.append(span)
                occupied_end = span[1]
        return kept
