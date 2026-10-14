import pytest

from hw2live.labeler import name_rules


@pytest.mark.parametrize("name, label", [
    ("BD_808_03", "Kick"),
    ("Kick01", "Kick"),
    ("Bass Drum 2", "Kick"),
    ("OpenHat", "Hat"),
    ("HH closed", "Hat"),
    ("SD_Tight", "Snare"),
    ("crash_long", "Cymbal"),
    ("bass_loop_A", "Bass"),
    ("SAX riff", "Sax"),
    ("Saxaphone take 2", "Sax"),
    ("Vox_chop", "Vocal"),
    ("Rhodes chords", "Keys"),
    ("Amen_break", "Drum Loop"),
    ("kick_snare_loop", "Drum Loop"),
    ("gtr_DI_01", "Guitar"),
    ("vinyl_flip", "Song Sample"),
    ("riser_fx", "Other"),
])
def test_names(name, label):
    guesses = name_rules.guess(name)
    assert guesses and guesses[0].label == label


@pytest.mark.parametrize("name", ["001_1", "TRACK3", "untitled", "JAMSESH"])
def test_uninformative_names(name):
    assert name_rules.guess(name) == []


def test_two_instruments_lower_confidence():
    guesses = name_rules.guess("sax_and_guitar")
    assert {g.label for g in guesses} == {"Sax", "Guitar"}
    assert all(g.confidence < 0.85 for g in guesses)


def test_tokens_split_camel_case_and_digits():
    assert {"open", "hat", "808", "openhat"} <= set(name_rules.tokens("OpenHat808"))


@pytest.mark.parametrize("name, label", [
    ("SAX_riff_01", "Sax"),
    ("vocal lead", "Vocal"),
    ("lead guitar", "Guitar"),
    ("synth_lead", "Synth"),
])
def test_generic_words_yield_to_specific_ones(name, label):
    guesses = name_rules.guess(name)
    assert [g.label for g in guesses] == [label]
    assert guesses[0].confidence >= 0.85
