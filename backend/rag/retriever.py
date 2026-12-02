from pathlib import Path

import chromadb

from backend.rag.embeddings import generate_embeddings


# ==========================================
# Configuration
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CHROMA_DB_DIR = str(PROJECT_ROOT / "chroma_db")
COLLECTION_NAME = "turf_knowledge"


# ==========================================
# Connect to ChromaDB
# ==========================================

client = chromadb.PersistentClient(
    path=CHROMA_DB_DIR
)

collection = client.get_or_create_collection(
    name=COLLECTION_NAME
)


# ==========================================
# Search Knowledge Base
# ==========================================

def search_knowledge_base(
    question,
    top_k=3
):
    """
    Search the knowledge base for the most
    relevant chunks for a user question.
    """

    # ------------------------------------------
    # Validate question
    # ------------------------------------------

    if not question or not isinstance(question, str):
        raise ValueError(
            "Question must be a non-empty string."
        )

    # ------------------------------------------
    # Convert question into embedding
    # ------------------------------------------

    query_embedding = generate_embeddings(
        [question]
    )

    # ------------------------------------------
    # Search ChromaDB
    # ------------------------------------------

    results = collection.query(
        query_embeddings=query_embedding.tolist(),
        n_results=top_k
    )

    # ------------------------------------------
    # Extract retrieved documents
    # ------------------------------------------

    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]

    retrieved_chunks = []
    seen = set()

    for document, metadata, distance in zip(documents, metadatas, distances):
        if document is None:
            continue

        text = str(document).strip()
        metadata = metadata or {}
        section = metadata.get("section", "General")
        document_name = metadata.get("document_name", "unknown")

        if isinstance(distance, (int, float)) and distance > 1.5:
            continue

        key = (document_name, section, text)
        if key in seen:
            continue
        seen.add(key)

        retrieved_chunks.append({
            "text": text,
            "metadata": {
                **metadata,
                "section": section,
                "document_name": document_name,
            },
            "distance": distance
        })

    return retrieved_chunks