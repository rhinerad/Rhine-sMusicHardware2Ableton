from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Guess:
    label: str
    confidence: float  # 0..1
    stage: str         # which stage produced it: name, memory, ai, signal
    reason: str
