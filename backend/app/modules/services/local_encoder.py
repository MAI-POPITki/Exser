"""Multilingual E5-small, quantized ONNX. Never downloads weights on a request."""

from functools import lru_cache
from pathlib import Path

from app.core.config import get_settings


@lru_cache(maxsize=1)
def model():
    import onnxruntime as rt
    from tokenizers import Tokenizer

    folder = Path(get_settings().E5_DIR)
    tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=256)
    opts = rt.SessionOptions()
    opts.intra_op_num_threads = 2
    return tokenizer, rt.InferenceSession(
        str(folder / "model.onnx"), opts, providers=["CPUExecutionProvider"]
    )


def encode(value, query):
    try:
        import numpy as np

        tokenizer, session = model()
        tokens = tokenizer.encode(("query: " if query else "passage: ") + value)
        features = {
            "input_ids": tokens.ids,
            "attention_mask": tokens.attention_mask,
            "token_type_ids": tokens.type_ids,
        }
        output = session.run(
            None, {key: np.array([v], dtype=np.int64) for key, v in features.items()}
        )
        # Single unpadded sentence, all tokens participate in mean pooling.
        return output[0][0].mean(axis=0).tolist()
    except Exception as exc:
        raise ValueError("Локальная модель недоступна") from exc
