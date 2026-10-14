import pytest

from hw2live.labeler import Labeler
from hw2live.labeler.memory import LabelMemory


@pytest.fixture
def labeler(tmp_path):
    return Labeler(memory=LabelMemory(tmp_path / "memory.jsonl"), ai=None)


def test_name_wins_without_listening(labeler, write_wav):
    r = labeler.label(write_wav("melody", "SAX_riff_01.wav"))
    assert (r.label, r.stage, r.needs_review) == ("Sax", "name", False)


def test_numbered_boss_file_is_labeled_by_sound(labeler, write_wav):
    r = labeler.label(write_wav("kick", "001_1.WAV"))
    assert (r.label, r.stage, r.needs_review) == ("Kick", "signal", False)


def test_context_text_helps(labeler, write_wav):
    r = labeler.label(write_wav("melody", "002_1.WAV"), context=["SAX LOOP"])
    assert r.label == "Sax"


def test_uncertain_sample_is_flagged(labeler, write_wav):
    r = labeler.label(write_wav("melody", "003_2.WAV"))
    assert r.needs_review
    assert r.track_label.endswith("?")
    assert len(r.alternatives) >= 3


def test_learns_from_correction(labeler, write_wav):
    first = labeler.label(write_wav("melody", "004_1.WAV"))
    labeler.remember(first.path, "Sax", first)

    again = labeler.label(first.path)
    assert (again.label, again.stage, again.confidence) == ("Sax", "memory", 1.0)

    # A different take that sounds the same (quieter) is recognised too.
    similar = labeler.label(write_wav("melody", "005_1.WAV", gain=0.5))
    assert (similar.label, similar.stage) == ("Sax", "memory")


def test_memory_persists(tmp_path, write_wav):
    path = write_wav("melody", "006_1.WAV")
    Labeler(memory=LabelMemory(tmp_path / "m.jsonl")).remember(path, "Vocal")
    reloaded = Labeler(memory=LabelMemory(tmp_path / "m.jsonl"))
    assert reloaded.label(path).label == "Vocal"


def test_unreadable_file_is_flagged(labeler, tmp_path):
    bad = tmp_path / "broken.wav"
    bad.write_bytes(b"not audio")
    r = labeler.label(bad)
    assert r.needs_review and r.error


def test_unknown_label_rejected(labeler, write_wav):
    with pytest.raises(KeyError):
        labeler.remember(write_wav("kick", "k.wav"), "Trombone")
