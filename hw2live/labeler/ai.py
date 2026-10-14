"""Stage 3, "expert taste": a CLAP model that matches audio against text.

CLAP was trained on audio paired with descriptions, so it can score a sample
against any wording in labels.py ("a saxophone", "a drum loop") without retraining.

Optional: needs `pip install hw2live[ai]`. The model (~700 MB) downloads from
Hugging Face on first use and is cached afterwards.
"""

from __future__ import annotations

import numpy as np

from .audio import Audio
from .guess import Guess
from .labels import LABELS

DEFAULT_MODEL = "laion/larger_clap_music_and_speech"
CLAP_SR = 48000
WINDOW_SECONDS = 10.0
MAX_WINDOWS = 3


def available() -> bool:
    try:
        import torch  # noqa: F401
        import transformers  # noqa: F401
    except ImportError:
        return False
    return True


def _pooled(output):
    # transformers 4.x returns a tensor; 5.x returns an output object.
    return output if hasattr(output, "shape") else output.pooler_output


def _resample(x: np.ndarray, sr: int, target: int) -> np.ndarray:
    if sr == target:
        return x
    n = int(round(len(x) * target / sr))
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


class ClapScorer:
    def __init__(self, model_id: str = DEFAULT_MODEL, model=None, processor=None, tokenizer=None):
        import torch
        from transformers import ClapModel, ClapProcessor

        self._torch = torch
        self.model_id = model_id
        if model is None:
            model = ClapModel.from_pretrained(model_id)
            processor = ClapProcessor.from_pretrained(model_id)
        self.model = model.eval()
        self.feature_extractor = processor.feature_extractor if processor is not None else None
        self.tokenizer = tokenizer or (processor.tokenizer if processor is not None else None)
        self.label_names = [label.name for label in LABELS]
        self.label_vectors = self._embed_labels()
        # The model's own "temperature" for turning similarities into probabilities.
        scale = getattr(self.model, "logit_scale_a", None)
        self.logit_scale = float(scale.detach().exp()) if scale is not None else 30.0

    @property
    def kind(self) -> str:
        """Memory key: embeddings from different models can't be compared."""
        return f"clap:{self.model_id}"

    def _embed_text(self, texts: list[str]) -> np.ndarray:
        inputs = self.tokenizer(texts, padding=True, return_tensors="pt")
        with self._torch.no_grad():
            out = _pooled(self.model.get_text_features(**inputs))
        v = out.numpy()
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    def _embed_labels(self) -> np.ndarray:
        vectors = []
        for label in LABELS:
            v = self._embed_text(list(label.prompts)).mean(axis=0)
            vectors.append(v / np.linalg.norm(v))
        return np.stack(vectors)

    def embed(self, audio: Audio) -> np.ndarray:
        """One unit vector per sample, averaged over up to 3 ten-second windows."""
        x = _resample(audio.samples, audio.sr, CLAP_SR)
        win = int(WINDOW_SECONDS * CLAP_SR)
        if len(x) <= win:
            windows = [x]
        else:
            starts = np.linspace(0, len(x) - win, min(MAX_WINDOWS, int(np.ceil(len(x) / win))))
            windows = [x[int(s):int(s) + win] for s in starts]
        inputs = self.feature_extractor(windows, sampling_rate=CLAP_SR, return_tensors="pt")
        with self._torch.no_grad():
            out = _pooled(self.model.get_audio_features(**inputs))
        v = out.numpy().mean(axis=0)
        return v / np.linalg.norm(v)

    def score(self, embedding: np.ndarray) -> list[Guess]:
        """Probability for every label, highest first."""
        logits = self.logit_scale * (self.label_vectors @ embedding)
        p = np.exp(logits - logits.max())
        p /= p.sum()
        order = np.argsort(p)[::-1]
        return [
            Guess(self.label_names[i], float(p[i]), "ai", f"sounds {p[i]:.0%} like '{LABELS[i].prompts[0]}'")
            for i in order
        ]
