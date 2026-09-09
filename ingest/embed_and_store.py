import json
import argparse
from pathlib import Path
from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

import os

# --- Configuration ---
QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
COLLECTION_NAME = "code_java_kotlin"
EMBEDDING_MODEL_NAME = "flax-sentence-embeddings/st-codesearch-distilroberta-base"
BATCH_SIZE = 64


def load_chunks(jsonl_path: str) -> list[dict]:
    """Load chunks from a .jsonl file produced in Phase 2."""
    chunks = []
    with open(jsonl_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                chunks.append(json.loads(line))
    return chunks


def ensure_collection(client: QdrantClient, vector_size: int):
    """Create the collection if it doesn't exist yet."""
    existing = [c.name for c in client.get_collections().collections]
    if COLLECTION_NAME in existing:
        print(f"Collection '{COLLECTION_NAME}' already exists. Reusing it.")
        return

    print(f"Creating collection '{COLLECTION_NAME}' (vector size={vector_size})...")
    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
    )


def build_text_for_embedding(chunk: dict) -> str:
    """
    Combine code with light context (name, file) so the embedding
    captures more than just raw syntax. This tends to improve retrieval
    quality for short methods with generic bodies.
    """
    header = f"// repo: {chunk['repo']} | file: {chunk['filepath']} | {chunk['chunk_type']}: {chunk['name']}\n"
    return header + chunk["code"]


def embed_and_store(jsonl_path: str):
    print(f"Loading chunks from {jsonl_path}...")
    chunks = load_chunks(jsonl_path)
    print(f"Loaded {len(chunks)} chunks.")

    if not chunks:
        print("No chunks found. Aborting.")
        return

    print(f"Loading embedding model '{EMBEDDING_MODEL_NAME}' (this downloads it the first time)...")
    model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    vector_size = model.get_sentence_embedding_dimension()

    client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)
    ensure_collection(client, vector_size)

    print("Generating embeddings and uploading in batches...")
    point_id = 0
    for i in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[i:i + BATCH_SIZE]
        texts = [build_text_for_embedding(c) for c in batch]

        embeddings = model.encode(texts, show_progress_bar=False)

        points = []
        for chunk, vector in zip(batch, embeddings):
            points.append(
                PointStruct(
                    id=point_id,
                    vector=vector.tolist(),
                    payload=chunk,  # full chunk metadata is stored as payload
                )
            )
            point_id += 1

        client.upsert(collection_name=COLLECTION_NAME, points=points)
        print(f"  Uploaded {min(i + BATCH_SIZE, len(chunks))}/{len(chunks)} chunks")

    print(f"\nDone. Total points in '{COLLECTION_NAME}': {point_id}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Embed code chunks and store them in Qdrant.")
    parser.add_argument(
        "--input",
        default="output/repo-piloto_chunks.jsonl",
        help="Path to the .jsonl file produced in Phase 2",
    )
    args = parser.parse_args()

    embed_and_store(args.input)