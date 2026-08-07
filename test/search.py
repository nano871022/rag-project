import argparse
from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient

QDRANT_HOST = "localhost"
QDRANT_PORT = 6333
COLLECTION_NAME = "code_java_kotlin"
EMBEDDING_MODEL_NAME = "flax-sentence-embeddings/st-codesearch-distilroberta-base"


def search(query: str, top_k: int = 5):
    model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)

    query_vector = model.encode(query).tolist()

    response = client.query_points(
        collection_name=COLLECTION_NAME,
        query=query_vector,
        limit=top_k,
    )
    results = response.points

    if not results:
        print("No results found. Is the collection populated?")
        return

    print(f"\nTop {len(results)} results for: \"{query}\"\n" + "-" * 60)
    for rank, hit in enumerate(results, start=1):
        payload = hit.payload
        code_preview = payload["code"].strip().splitlines()[0][:80]
        print(f"[{rank}] score={hit.score:.4f}")
        print(f"    repo: {payload['repo']}  |  file: {payload['filepath']}")
        print(f"    {payload['chunk_type']}: {payload['name']}  (lines {payload['start_line']}-{payload['end_line']})")
        print(f"    preview: {code_preview}")
        print()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Search the code vector database.")
    parser.add_argument("query", help="Free-text question, e.g. 'where is user validation handled?'")
    parser.add_argument("--top", type=int, default=5, help="Number of results to return")
    args = parser.parse_args()

    search(args.query, args.top)