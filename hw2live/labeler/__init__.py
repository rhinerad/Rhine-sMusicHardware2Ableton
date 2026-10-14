"""Sample labeler: decides what each sample is (Kick, Vocal, Sax...) for Ableton track names."""

from .labels import LABEL_NAMES, LABELS
from .pipeline import Labeler, LabelResult, Thresholds

__all__ = ["LABELS", "LABEL_NAMES", "Labeler", "LabelResult", "Thresholds"]
