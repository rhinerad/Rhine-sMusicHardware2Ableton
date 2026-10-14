"""The labeler: runs the stages in order and decides.

    exact file you labeled before ─► done
    file / track / memory name    ─► done if clear
    sounds like one you labeled   ─► done if very close
    AI model (if installed)       ─► done if confident and clearly ahead
    signal rules                  ─► done if confident
    otherwise: combine every stage's vote, mark "needs review"
"""

from __future__ import annotations

import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

import numpy as np

from . import ai as ai_stage
from . import features as feat
from . import name_rules, signal_rules
from .audio import file_hash, load
from .guess import Guess
from .labels import family_of
from .memory import DEFAULT_PATH, LabelMemory


@dataclass
class Thresholds:
    name: float = 0.85
    memory: float = 0.8
    ai: float = 0.55
    ai_margin: float = 0.2  # AI's top pick must beat its runner-up by this much
    signal: float = 0.7


# How much each stage counts when votes are combined.
STAGE_WEIGHT = {"name": 1.0, "memory": 1.0, "ai": 1.0, "signal": 0.6}


@dataclass
class LabelResult:
    path: Path
    label: str
    confidence: float
    stage: str          # which stage decided, or "combined"
    reason: str
    needs_review: bool
    alternatives: list[Guess] = field(default_factory=list)
    file_hash: str = ""
    vectors: dict = field(default_factory=dict, repr=False)
    error: str | None = None

    @property
    def family(self) -> str:
        return family_of(self.label)

    @property
    def track_label(self) -> str:
        """What goes in the Ableton track name. A '?' flags an unconfirmed guess."""
        return self.label + ("?" if self.needs_review else "")


def _best_per_label(guesses: Sequence[Guess]) -> dict[str, Guess]:
    best: dict[str, Guess] = {}
    for g in guesses:
        if g.label not in best or g.confidence > best[g.label].confidence:
            best[g.label] = g
    return best


def _combine(guesses: Sequence[Guess]) -> list[Guess]:
    """Weighted vote across stages → one ranked list.

    A label's score is its weighted confidence divided by the weight of all stages
    that voted, so one lukewarm vote stays lukewarm instead of becoming "100%".
    """
    by_stage: dict[str, list[Guess]] = defaultdict(list)
    for g in guesses:
        by_stage[g.stage].append(g)
    scores: dict[str, float] = defaultdict(float)
    reasons: dict[str, list[str]] = defaultdict(list)
    for stage, gs in by_stage.items():
        for label, g in _best_per_label(gs).items():
            scores[label] += STAGE_WEIGHT.get(stage, 0.5) * g.confidence
            if g.confidence >= 0.1:
                reasons[label].append(f"{stage}: {g.reason}")
    total = sum(STAGE_WEIGHT.get(stage, 0.5) for stage in by_stage) or 1.0
    return [
        Guess(label, s / total, "combined", "; ".join(reasons[label]) or "weak votes")
        for label, s in sorted(scores.items(), key=lambda kv: -kv[1])
    ]


class Labeler:
    def __init__(self, memory: LabelMemory | None = None, ai=None, thresholds: Thresholds | None = None):
        self.memory = memory if memory is not None else LabelMemory(DEFAULT_PATH)
        self.ai = ai
        self.t = thresholds or Thresholds()

    @classmethod
    def create(cls, use_ai: bool | None = None, memory_path: str | Path = DEFAULT_PATH) -> "Labeler":
        """use_ai: True = require it, False = skip it, None = use it if installed."""
        scorer = None
        if use_ai or (use_ai is None and ai_stage.available()):
            try:
                scorer = ai_stage.ClapScorer()
            except Exception as e:  # missing package, no network on first download, ...
                if use_ai:
                    raise
                print(f"[hw2live] AI stage unavailable ({e}); continuing without it.", file=sys.stderr)
        return cls(memory=LabelMemory(memory_path), ai=scorer)

    def fingerprint(self, path: str | Path) -> dict[str, np.ndarray]:
        audio = load(path)
        vectors = {"features": feat.extract(audio).vector()}
        if self.ai:
            vectors[self.ai.kind] = self.ai.embed(audio)
        return vectors

    def remember(self, path: str | Path, label: str, result: LabelResult | None = None) -> None:
        """Save a confirmed label so the same or similar samples get it next time."""
        family_of(label)  # validates the name
        vectors = result.vectors if result and result.vectors else self.fingerprint(path)
        h = result.file_hash if result and result.file_hash else file_hash(path)
        self.memory.add(h, label, vectors, source=str(path))

    def label(self, path: str | Path, context: Sequence[str] = ()) -> LabelResult:
        """Label one file. `context` is extra text such as a Digitakt track name or RC memory name."""
        path = Path(path)
        h = file_hash(path)

        def done(g: Guess, alternatives, vectors=None, review=False, error=None) -> LabelResult:
            return LabelResult(path, g.label, g.confidence, g.stage, g.reason, review,
                               list(alternatives)[:4], h, vectors or {}, error)

        exact = self.memory.exact(h)
        if exact:
            return done(exact, [exact])

        name_guesses = (
            name_rules.guess(path.stem)
            + name_rules.guess(path.parent.name, confidence_scale=0.85)
            + name_rules.guess(*context, confidence_scale=0.8)
        )
        named = sorted(_best_per_label(name_guesses).values(), key=lambda g: -g.confidence)
        if named and named[0].confidence >= self.t.name:
            return done(named[0], named)

        try:
            audio = load(path)
        except Exception as e:
            fallback = named[0] if named else Guess("Other", 0.0, "error", "could not read audio")
            return done(fallback, named, review=True, error=str(e))

        f = feat.extract(audio)
        vectors = {"features": f.vector()}
        ai_guesses: list[Guess] = []
        if self.ai:
            vectors[self.ai.kind] = self.ai.embed(audio)
            ai_guesses = self.ai.score(vectors[self.ai.kind])

        memory_guesses: list[Guess] = []
        for kind, vec in vectors.items():
            memory_guesses += self.memory.nearest(kind, vec)
        memory_guesses.sort(key=lambda g: -g.confidence)
        signal_guesses = signal_rules.guess(f)

        everything = named + memory_guesses + ai_guesses + signal_guesses
        combined = _combine(everything)

        if memory_guesses and memory_guesses[0].confidence >= self.t.memory:
            return done(memory_guesses[0], combined, vectors)
        if ai_guesses:
            top = ai_guesses[0].confidence
            second = ai_guesses[1].confidence if len(ai_guesses) > 1 else 0.0
            if top >= self.t.ai and top - second >= self.t.ai_margin:
                return done(ai_guesses[0], combined, vectors)
        if signal_guesses and signal_guesses[0].confidence >= self.t.signal:
            return done(signal_guesses[0], combined, vectors)
        return done(combined[0], combined, vectors, review=True)
