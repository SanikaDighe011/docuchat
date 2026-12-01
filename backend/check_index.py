import sys

import vector_store

user_id = int(sys.argv[1]) if len(sys.argv) > 1 else 1
question = " ".join(sys.argv[2:]) or "What is this document about?"

collection = vector_store.user_collection(user_id)
print(f"Chunks stored for user {user_id}: {collection.count()}")
if collection.count() == 0:
    sys.exit()

embedding = vector_store.get_embedder().encode([question]).tolist()
results = collection.query(
    query_embeddings=embedding, n_results=min(3, collection.count())
)
print("Question:", question)
for doc, meta in zip(results["documents"][0], results["metadatas"][0]):
    print(f"--- {meta['filename']}, page {meta['page']}")
    print(doc[:200])