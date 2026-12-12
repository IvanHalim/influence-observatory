"""Regenerate embeddings for the UK Parliament case using the model's pinned ONNX export.

Use a local model directory containing the five paths in FILES. Fetch them from
https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41
and install numpy==2.5.5 onnxruntime==1.23.2 tokenizers==0.22.2 in a separate
Python 3.12 environment. This optional regeneration step runs entirely locally.
"""

import argparse
import base64
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from influence_observatory.content import normalize_text
from influence_observatory.ingest import file_hash, import_dataset


MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
FILES = {
    "onnx/model_qint8_arm64.onnx": "4278337fd0ff3c68bfb6291042cad8ab363e1d9fbc43dcb499fe91c871902474",
    "tokenizer.json": "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
    "1_Pooling/config.json": "4be450dde3b0273bb9787637cfbd28fe04a7ba6ab9d36ac48e92b11e350ffc23",
    "modules.json": "84e40c8e006c9b1d6c122e02cba9b02458120b5fb0c87b746c41e0207cf642cf",
    "sentence_bert_config.json": "fc1993fde0a95c24ec6c022539d41cf6e2f7c9721e5415d6fb6897472a9cd4b7",
}


def encode(model_dir, texts):
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    for name, digest in FILES.items():
        if file_hash(model_dir / name) != digest:
            raise ValueError(f"Unexpected file contents for the pinned model: {name}")
    pooling = json.loads((model_dir / "1_Pooling/config.json").read_text())
    dimensions = pooling["word_embedding_dimension"]
    length = json.loads((model_dir / "sentence_bert_config.json").read_text())["max_seq_length"]
    tokenizer = Tokenizer.from_file(str(model_dir / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=length)
    tokenizer.enable_padding(pad_id=tokenizer.token_to_id("[PAD]"), pad_token="[PAD]")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    session = ort.InferenceSession(str(model_dir / "onnx/model_qint8_arm64.onnx"), sess_options=options,
                                   providers=["CPUExecutionProvider"])
    vectors = {}
    # One text per forward pass keeps input-dependent activation quantization
    # independent of the other posts selected for this study.
    for text in texts:
        tokens = [tokenizer.encode(text)]
        inputs = {name: np.array([getattr(t, field) for t in tokens], dtype=np.int64)
                  for name, field in (("input_ids", "ids"), ("attention_mask", "attention_mask"),
                                      ("token_type_ids", "type_ids"))}
        hidden, = session.run(["last_hidden_state"], inputs)
        mask = inputs["attention_mask"][:, :, None].astype(np.float32)
        pooled = (hidden * mask).sum(axis=1) / mask.sum(axis=1)
        unit = pooled / np.linalg.norm(pooled, axis=1, keepdims=True)
        if unit.shape != (1, dimensions) or not np.isfinite(unit).all():
            raise ValueError("The encoder returned invalid vectors")
        key = hashlib.sha256(text.encode("utf-8")).hexdigest()
        vectors[key] = base64.b64encode(unit[0].astype("<f4").tobytes()).decode("ascii")
    return dimensions, length, vectors


def main():
    case = ROOT / "data/parliament_bluesky"
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model-dir", type=Path, required=True, help="Local directory of verified pinned model files")
    parser.add_argument("--input", type=Path, default=case / "posts.jsonl")
    parser.add_argument("--out", type=Path, default=case / "embeddings.json")
    args = parser.parse_args()
    source_hash = file_hash(args.input)
    posts = import_dataset([args.input], account_mode=True).posts
    texts = sorted({normalize_text(p.text) for p in posts})
    dimensions, length, vectors = encode(args.model_dir, texts)
    data = {"schema_version": "parliament-embeddings/1", "model": MODEL, "revision": REVISION,
            "model_card": f"https://huggingface.co/{MODEL}/blob/{REVISION}/README.md", "model_license": "Apache-2.0",
            "dimensions": dimensions, "encoding": "base64-float32-le", "post_count": len(posts),
            "unique_inputs": len(texts), "source_sha256": source_hash, "files": FILES,
            "input": "SHA-256 of UTF-8 source text after Observatory NFKC, casefold and whitespace normalization",
            "max_tokens": length, "pooling": "attention-mask mean of last_hidden_state, then L2 normalization",
            "runtime": {"provider": "CPUExecutionProvider", "machine": platform.machine(),
                        "python": platform.python_version(), "graph": "onnx/model_qint8_arm64.onnx",
                        "inference": "signed int8 model, one text per call, float32 pooling and output", **{name: importlib.metadata.version(name)
                        for name in ("onnxruntime", "tokenizers", "numpy")}},
            "vectors": dict(sorted(vectors.items()))}
    if file_hash(args.input) != source_hash:
        raise ValueError("The source changed during inference")
    with tempfile.TemporaryDirectory(dir=args.out.parent) as temp:
        staged = Path(temp) / "embeddings.json"
        staged.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        staged.replace(args.out)
    print(f"Wrote {len(vectors)} vectors for {len(posts)} posts to {args.out}")


if __name__ == "__main__":
    main()
