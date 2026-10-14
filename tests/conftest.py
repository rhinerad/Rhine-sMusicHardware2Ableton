import sys
from pathlib import Path

import pytest
import soundfile as sf

sys.path.insert(0, str(Path(__file__).parent))

from synth import SOUNDS, SR  # noqa: E402


@pytest.fixture
def write_wav(tmp_path):
    """write_wav('kick', 'BD_01.wav') → path to a synthetic sample on disk."""
    def _write(sound: str, filename: str, gain: float = 1.0, folder: str = "") -> Path:
        path = tmp_path / folder / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        sf.write(path, SOUNDS[sound]() * gain, SR, subtype="FLOAT")
        return path
    return _write
