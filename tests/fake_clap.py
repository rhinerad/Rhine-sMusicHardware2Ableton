"""A tiny randomly initialised CLAP model, to exercise the AI stage's plumbing
without downloading the real weights. Its scores are meaningless."""

from __future__ import annotations

import zlib


def make():
    import torch
    from transformers import ClapConfig, ClapFeatureExtractor, ClapModel

    torch.manual_seed(0)
    config = ClapConfig(
        text_config=dict(hidden_size=32, num_hidden_layers=1, num_attention_heads=2,
                         intermediate_size=37, vocab_size=128, max_position_embeddings=64),
        audio_config=dict(depths=[1, 1, 1, 1], num_attention_heads=[1, 1, 1, 1],
                          patch_embeds_hidden_size=16, hidden_size=128, enable_fusion=True),
        projection_dim=16,
    )
    model = ClapModel(config)

    class Processor:
        feature_extractor = ClapFeatureExtractor()

        @staticmethod
        def tokenizer(texts, padding=True, return_tensors="pt"):
            ids = [[2 + zlib.crc32(w.encode()) % 120 for w in t.split()][:30] for t in texts]
            n = max(map(len, ids))
            input_ids = torch.tensor([i + [1] * (n - len(i)) for i in ids])
            mask = torch.tensor([[1] * len(i) + [0] * (n - len(i)) for i in ids])
            return {"input_ids": input_ids, "attention_mask": mask}

    return model, Processor()
