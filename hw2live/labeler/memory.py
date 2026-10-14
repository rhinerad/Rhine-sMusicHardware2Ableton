"""Stage 4 support: remember your corrections so the labeler learns your sounds.

Every answer you give in review is saved with the sample's fingerprint. Next time,
a sample that's the exact same file gets your label straight away, and one that
sounds very close gets it as a strong guess.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from .guess import Guess

DEFAULT_PATH = Path.home() / ".hw2live" / "label_memory.jsonl"

# How similar a fingerprint must be (cosine) before it counts at all, per kind.
# Hand-made feature fingerprints are all fairly similar, so their floor is higher.
SIMILARITY_FLOOR = {"features": 0.97, "clap": 0.80}


def _floor(kind: str) -> float:
    return SIMILARITY_FLOOR.get(kind.split(":")[0], 0.9)


class LabelMemory:
    def __init__(self, path: str | Path = DEFAULT_PATH):
        self.path = Path(path)
        self.by_hash: dict[str, str] = {}
        self.vectors: dict[str, list[tuple[np.ndarray, str]]] = defaultdict(list)
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    self._index(json.loads(line))

    def __len__(self) -> int:
        return len(self.by_hash)

    def _index(self, entry: dict) -> None:
        self.by_hash[entry["hash"]] = entry["label"]
        for kind, vec in entry.get("vectors", {}).items():
            v = np.asarray(vec, dtype=np.float32)
            self.vectors[kind].append((v / (np.linalg.norm(v) + 1e-12), entry["label"]))

    def add(self, file_hash: str, label: str, vectors: dict[str, np.ndarray], source: str = "") -> None:
        entry = {
            "hash": file_hash,
            "label": label,
            "source": source,
            "vectors": {k: [round(float(x), 5) for x in v] for k, v in vectors.items()},
        }
        self._index(entry)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

    def exact(self, file_hash: str) -> Guess | None:
        label = self.by_hash.get(file_hash)
        return Guess(label, 1.0, "memory", "you labeled this exact file before") if label else None

    def nearest(self, kind: str, vector: np.ndarray, k: int = 5) -> list[Guess]:
        """Vote among the k most similar remembered samples above the floor."""
        stored = self.vectors.get(kind)
        if not stored:
            return []
        v = vector / (np.linalg.norm(vector) + 1e-12)
        sims = np.array([s @ v for s, _ in stored])
        floor = _floor(kind)
        top = [i for i in np.argsort(sims)[::-1][:k] if sims[i] >= floor]
        if not top:
            return []
        votes: dict[str, float] = defaultdict(float)
        best: dict[str, float] = {}
        for i in top:
            label = stored[i][1]
            weight = (sims[i] - floor) / (1 - floor)
            votes[label] += weight
            best[label] = max(best.get(label, 0), sims[i])
        total = sum(votes.values()) + 1e-12
        return sorted(
            (Guess(label, (w / total) * min(1.0, 0.5 + w), "memory",
                   f"sounds like a sample you labeled {label} ({best[label]:.0%} similar)")
             for label, w in votes.items()),
            key=lambda g: -g.confidence,
        )
