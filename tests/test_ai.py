"""The AI stage's plumbing, using a tiny random model (scores are meaningless)."""

import numpy as np
import pytest

pytest.importorskip("torch")
pytest.importorskip("transformers")

import fake_clap  # noqa: E402
from hw2live.labeler import Labeler  # noqa: E402
from hw2live.labeler.ai import ClapScorer  # noqa: E402
from hw2live.labeler.audio import Audio  # noqa: E402
from hw2live.labeler.labels import LABEL_NAMES  # noqa: E402
from hw2live.labeler.memory import LabelMemory  # noqa: E402
from synth import SOUNDS, SR  # noqa: E402


@pytest.fixture(scope="module")
def scorer():
    model, processor = fake_clap.make()
    return ClapScorer(model_id="fake", model=model, processor=processor)


def test_scores_every_label(scorer):
    guesses = scorer.score(scorer.embed(Audio(SOUNDS["kick"](), SR)))
    assert sorted(g.label for g in guesses) == sorted(LABEL_NAMES)
    assert abs(sum(g.confidence for g in guesses) - 1) < 1e-5


def test_long_audio_uses_windows(scorer):
    emb = scorer.embed(Audio(np.tile(SOUNDS["drum_loop"](), 7), SR))
    assert emb.shape == scorer.label_vectors.shape[1:]
    assert abs(np.linalg.norm(emb) - 1) < 1e-5


def test_pipeline_stores_ai_fingerprint(scorer, tmp_path, write_wav):
    labeler = Labeler(memory=LabelMemory(tmp_path / "m.jsonl"), ai=scorer)
    r = labeler.label(write_wav("melody", "001_1.WAV"))
    assert set(r.vectors) == {"features", "clap:fake"}
    labeler.remember(r.path, "Keys", r)
    similar = labeler.label(write_wav("melody", "002_1.WAV", gain=0.7))
    assert (similar.label, similar.stage) == ("Keys", "memory")
