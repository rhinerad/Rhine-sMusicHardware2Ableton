import pytest

from hw2live.labeler import features, signal_rules
from hw2live.labeler.audio import Audio
from synth import SOUNDS, SR


def top(sound):
    f = features.extract(Audio(SOUNDS[sound](), SR))
    return signal_rules.guess(f)[0]


@pytest.mark.parametrize("sound, label", [
    ("kick", "Kick"),
    ("hat", "Hat"),
    ("cymbal", "Cymbal"),
    ("snare", "Snare"),
    ("bass_loop", "Bass"),
    ("drum_loop", "Drum Loop"),
])
def test_clear_shapes(sound, label):
    assert top(sound).label == label


def test_melody_is_left_open():
    # Signal rules can't tell a sax from a voice; they must not pretend to.
    assert top("melody").confidence < 0.5


def test_pitch_of_bass_line():
    f = features.extract(Audio(SOUNDS["bass_loop"](), SR))
    assert 50 < f.f0 < 80


def test_one_shot_vs_loop():
    assert features.extract(Audio(SOUNDS["kick"](), SR)).is_one_shot
    assert not features.extract(Audio(SOUNDS["drum_loop"](), SR)).is_one_shot
