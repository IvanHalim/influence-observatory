"""Opt-in local sentence embeddings. No imports/downloads on the lightweight path."""

from pathlib import Path
import hashlib
import importlib.metadata
import json
import math
import sqlite3


class SemanticUnavailable(RuntimeError):
    pass


def unit_vector(values):
    row = [float(v) for v in values]
    if not row or not all(math.isfinite(v) for v in row):
        raise ValueError("Embeddings must be nonempty finite vectors")
    norm = math.sqrt(sum(v*v for v in row))
    if norm == 0:
        raise ValueError("Embedding has zero norm")
    return [v / norm for v in row]


def cached_vectors(texts, encode, cache_path, namespace):
    """Cache by exact input and model fingerprint; write one transactional batch."""
    path = Path(cache_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS embeddings (namespace TEXT, text_hash TEXT, vector TEXT, PRIMARY KEY(namespace,text_hash))")
        unique = list(dict.fromkeys(texts))
        vectors, missing = {}, []
        for text in unique:
            key = hashlib.sha256(text.encode()).hexdigest()
            row = db.execute("SELECT vector FROM embeddings WHERE namespace=? AND text_hash=?", (namespace, key)).fetchone()
            if row is None:
                missing.append(text)
            else:
                vectors[text] = unit_vector(json.loads(row[0]))
        if missing:
            new = list(encode(missing))
            if len(new) != len(missing):
                raise ValueError("Encoder returned the wrong number of vectors")
            for text, vector in zip(missing, new):
                vectors[text] = unit_vector(vector)
                db.execute("INSERT OR REPLACE INTO embeddings VALUES (?,?,?)",
                           (namespace, hashlib.sha256(text.encode()).hexdigest(), json.dumps(vectors[text])))
        if len({len(v) for v in vectors.values()}) > 1:
            raise ValueError("Embedding dimensions differ; clear this model's cache")
        return [vectors[text] for text in texts]


class SentenceEncoder:
    """Use an existing local model directory, or an explicitly pinned Hub revision.

    Network access requires allow_download=True. Local model file contents are
    hashed to invalidate stale cached vectors after model/tokenizer changes.
    """
    def __init__(self, model, cache_path=".cache/observatory/embeddings.sqlite3",
                 revision=None, allow_download=False):
        local = Path(model).is_dir()
        if not local and not revision:
            raise ValueError("Provide a local model directory or an immutable model revision")
        if not local and (len(revision) != 40 or any(c not in "0123456789abcdef" for c in revision.lower())):
            raise ValueError("Model revision must be a 40-character commit SHA")
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise SemanticUnavailable("Install influence-observatory[semantic] and provide a local model; lexical methods remain available") from exc
        self.model, self.revision, self.cache_path = str(model), revision, cache_path
        digest = hashlib.sha256()
        if local:
            for file in sorted(Path(model).rglob("*")):
                if file.is_file() and ".cache" not in file.parts and ".git" not in file.parts:
                    digest.update(str(file.relative_to(model)).encode())
                    with file.open("rb") as stream:
                        for block in iter(lambda: stream.read(1024*1024), b""):
                            digest.update(block)
        else:
            digest.update(f"{model}@{revision}".encode())
        version = importlib.metadata.version("sentence-transformers")
        self.namespace = f"sentence-transformers:{version}:normalized-v1:{digest.hexdigest()}"
        try:
            self.encoder = SentenceTransformer(str(model), revision=revision, device="cpu",
                                               local_files_only=not allow_download, trust_remote_code=False)
        except (OSError, ValueError, RuntimeError) as exc:
            raise SemanticUnavailable("Local model could not be loaded. Supply its directory or explicitly allow a pinned model download") from exc

    def encode(self, texts):
        return cached_vectors(texts, lambda batch: self.encoder.encode(
            batch, batch_size=32, normalize_embeddings=True, show_progress_bar=False).tolist(),
            self.cache_path, self.namespace)

    def metadata(self):
        return {"model": self.model, "revision": self.revision, "fingerprint": self.namespace,
                "score": "100 * max(0, cosine); negative cosine clipped to zero",
                "execution": "local CPU inference; no paid API"}
