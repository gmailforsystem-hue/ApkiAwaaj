"""Model loading, kept separate from booking logic. Loaded once, reused."""
import logging, os, zlib
import numpy as np

log = logging.getLogger("apkiawaaj.embedder")
MODEL_ID = "intfloat/multilingual-e5-small"


class E5Embedder:
    name = "e5"
    def __init__(self, model_id=MODEL_ID):
        from sentence_transformers import SentenceTransformer  # heavy import, only here
        self.model_id = model_id
        self.model = SentenceTransformer(model_id)

    def encode(self, texts, kind):
        assert kind in ("query", "passage")
        # E5 convention: "query: " for user input, "passage: " for indexed reference text
        return self.model.encode([f"{kind}: {t}" for t in texts], normalize_embeddings=True,
                                 batch_size=64, show_progress_bar=False).astype("float32")


class CharNgramEmbedder:
    """Degraded-mode stand-in (hashed char n-grams). NOT semantic: it only survives spelling
    variants. Used when the E5 model cannot be loaded (no internet, download failure)."""
    name, model_id, dim = "fallback", "char-ngram-hash", 4096

    def encode(self, texts, kind):
        out = np.zeros((len(texts), self.dim), "float32")
        for i, t in enumerate(texts):
            s = f" {t} "
            for n in (2, 3):
                for j in range(len(s) - n + 1):
                    out[i, zlib.crc32(s[j:j + n].encode()) % self.dim] += 1
        norm = np.linalg.norm(out, axis=1, keepdims=True)
        norm[norm == 0] = 1
        return out / norm


def load_embedder():
    """Returns (embedder, load_error|None). Never raises."""
    if os.environ.get("APKI_FORCE_FALLBACK") == "1":
        return CharNgramEmbedder(), "forced fallback"
    try:
        return E5Embedder(os.environ.get("APKI_MODEL", MODEL_ID)), None
    except Exception as e:  # import error, offline, corrupt cache ...
        log.warning("E5 unavailable, using degraded matcher: %s", e)
        return CharNgramEmbedder(), f"{type(e).__name__}: {e}"
