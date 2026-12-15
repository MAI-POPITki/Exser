"""Fetch verified weights for the optional local encoder."""

from hashlib import sha256
from pathlib import Path

import httpx

from app.core.config import get_settings

FILES = {
    "onnx/model_quantized.onnx": (
        "model.onnx",
        "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193",
    ),
    "tokenizer.json": (
        "tokenizer.json",
        "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
    ),
}
if __name__ == "__main__":
    folder = Path(get_settings().E5_DIR)
    folder.mkdir(exist_ok=True, parents=True)
    for path, (name, digest) in FILES.items():
        dest = folder / name
        if dest.exists() and sha256(dest.read_bytes()).hexdigest() == digest:
            continue
        url = "https://huggingface.co/Xenova/multilingual-e5-small/resolve/main/" + path
        response = httpx.get(url, follow_redirects=True, timeout=120)
        response.raise_for_status()
        if sha256(response.content).hexdigest() != digest:
            raise RuntimeError("Контрольная сумма не совпала")
        dest.write_bytes(response.content)
