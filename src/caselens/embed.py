"""all-MiniLM-L6-v2 on ONNX Runtime: small enough to run on a CPU inside the container."""

import hashlib
import io
import tarfile
from functools import cache
from pathlib import Path

import httpx
import numpy as np

from . import config

URL = "https://chroma-onnx-models.s3.amazonaws.com/all-MiniLM-L6-v2/onnx.tar.gz"
SHA256 = "913d7300ceae3b2dbc2c50d1de4baacab4be7b9380491c27fab7418616a16ec3"
DIM = 384


def download(target: Path = config.MODEL_DIR) -> None:
    if (target / "model.onnx").exists():
        return
    blob = httpx.get(URL, timeout=300, follow_redirects=True).raise_for_status().content
    if hashlib.sha256(blob).hexdigest() != SHA256:
        raise RuntimeError("embedding model checksum does not match; refusing to load it")
    target.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(blob)) as tar:
        for name in ("model.onnx", "tokenizer.json"):
            (target / name).write_bytes(tar.extractfile(f"onnx/{name}").read())


@cache
def _load():
    import onnxruntime as ort
    from tokenizers import Tokenizer

    ort.disable_telemetry_events()
    download()
    tok = Tokenizer.from_file(str(config.MODEL_DIR / "tokenizer.json"))
    tok.enable_truncation(256)
    tok.enable_padding()
    return tok, ort.InferenceSession(
        str(config.MODEL_DIR / "model.onnx"), providers=["CPUExecutionProvider"]
    )


def embed(texts: list[str], batch: int = 32) -> np.ndarray:
    """Unit-length vectors, so a dot product is a cosine similarity."""
    if not texts:
        return np.zeros((0, DIM), dtype=np.float32)
    tok, session = _load()
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))  # similar lengths pad less
    out = np.zeros((len(texts), DIM), dtype=np.float32)
    for i in range(0, len(order), batch):
        idx = order[i : i + batch]
        enc = tok.encode_batch([texts[j] for j in idx])
        ids = np.array([e.ids for e in enc], dtype=np.int64)
        mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
        hidden = session.run(
            None, {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
        )[0]
        m = mask[..., None]
        vec = (hidden * m).sum(1) / m.sum(1)
        out[idx] = vec / np.linalg.norm(vec, axis=1, keepdims=True)
    return out
