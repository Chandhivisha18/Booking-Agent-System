from functools import lru_cache

from sentence_transformers import SentenceTransformer


# ==========================================
# Load Embedding Model
# ==========================================

@lru_cache(maxsize=1)
def get_model():
    print("Loading embedding model...")
    return SentenceTransformer("all-MiniLM-L6-v2")


# ==========================================
# Generate Embeddings
# ==========================================

def generate_embeddings(texts):
    """
    Convert text chunks into numerical vectors.
    """

    embeddings = get_model().encode(
        texts,
        convert_to_numpy=True
    )

    return embeddings