import os
import re
import chromadb
from backend.rag.embeddings import generate_embeddings

# ==========================================
# Configuration
# ==========================================

KNOWLEDGE_BASE_DIR = "data/knowledge_base"
CHROMA_DB_DIR = "chroma_db"
COLLECTION_NAME = "turf_knowledge"


# ==========================================
# Initialize ChromaDB
# ==========================================

client = chromadb.PersistentClient(
    path=CHROMA_DB_DIR
)

collection = client.get_or_create_collection(
    name=COLLECTION_NAME
)


# ==========================================
# Clean Text
# ==========================================

def clean_text(text):
    """Normalize user-facing whitespace while preserving section boundaries."""

    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


# ==========================================
# Split Text into Chunks
# ==========================================

def split_into_chunks(
    text,
    chunk_size=180,
    overlap=30
):
    words = text.split()

    if not words:
        return []

    chunks = []
    start = 0

    while start < len(words):
        end = start + chunk_size
        chunk_words = words[start:end]
        chunk = " ".join(chunk_words)

        if chunk:
            chunks.append(chunk)

        if end >= len(words):
            break

        start += max(1, chunk_size - overlap)

    return chunks


def extract_sections(text):
    sections = []
    current_section = "General"
    current_lines = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        if line.upper().startswith("SECTION:"):
            if current_lines:
                sections.append((current_section, " ".join(current_lines).strip()))
            current_section = line.replace("SECTION:", "", 1).strip() or "General"
            current_lines = []
            continue

        current_lines.append(line)

    if current_lines:
        sections.append((current_section, " ".join(current_lines).strip()))

    if not sections:
        sections.append(("General", text.strip()))

    return sections

# ==========================================
# Ingest Documents
# ==========================================

def ingest_documents():

    documents = []
    metadatas = []
    ids = []

    document_files = [
        "cancellation_policy.txt",
        "pricing_and_payment.txt",
        "opening_hours.txt",
        "equipment_rental.txt",
           "membership.txt",
           "waitlist_priority.txt"
    ]

    for document_name in document_files:

        file_path = os.path.join(
            KNOWLEDGE_BASE_DIR,
            document_name
        )

        print(f"Reading: {document_name}")

        if not os.path.exists(file_path):
            print(f"Skipping missing knowledge-base file: {document_name}")
            continue

        with open(
            file_path,
            "r",
            encoding="utf-8"
        ) as file:

            text = file.read()

        cleaned_text = clean_text(text)
        if not cleaned_text:
            print(f"Skipping empty knowledge-base file: {document_name}")
            continue

        collection.delete(
            where={"document_name": document_name}
        )
        sections = extract_sections(cleaned_text)

        for section_name, section_text in sections:
            section_content = (
                f"SECTION: {section_name}\n{section_text}"
            )
            section_chunks = split_into_chunks(section_content)

            for chunk_number, chunk in enumerate(section_chunks, start=1):
                documents.append(chunk)

                metadatas.append({
                    "document_name": document_name,
                    "source": file_path,
                    "section": section_name,
                    "chunk_number": chunk_number
                })

                ids.append(
                    f"{document_name}_{section_name}_{chunk_number}"
                )

    # ==========================================
    # Store in ChromaDB
    # ==========================================

    if documents:
        embeddings = generate_embeddings(documents)

        collection.upsert(
        documents=documents,
        embeddings=embeddings.tolist(),
        metadatas=metadatas,
        ids=ids
        )

    print()
    print("==========================================")
    print("Document ingestion completed successfully.")
    print("==========================================")
    print(f"Total chunks stored: {len(documents)}")


# ==========================================
# Main
# ==========================================

if __name__ == "__main__":

    ingest_documents()  