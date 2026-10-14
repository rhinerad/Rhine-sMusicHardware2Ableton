"""Loading audio files into a mono float array."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf

# Analysis never needs more than this; long RC loops are truncated.
MAX_SECONDS = 30.0


@dataclass
class Audio:
    samples: np.ndarray  # mono float32, -1..1
    sr: int
    path: Path | None = None
    channels: int = 1
    total_seconds: float = 0.0  # full file length, even if samples were truncated

    @property
    def seconds(self) -> float:
        return len(self.samples) / self.sr


def load(path: str | Path, max_seconds: float = MAX_SECONDS) -> Audio:
    path = Path(path)
    info = sf.info(str(path))
    frames = min(info.frames, int(max_seconds * info.samplerate))
    data, sr = sf.read(str(path), frames=frames, dtype="float32", always_2d=True)
    return Audio(
        samples=data.mean(axis=1),
        sr=sr,
        path=path,
        channels=info.channels,
        total_seconds=info.frames / info.samplerate,
    )


def file_hash(path: str | Path) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()
