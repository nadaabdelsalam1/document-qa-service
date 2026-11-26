import time
import uuid
import logging
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, FieldCondition, Filter, MatchValue, PointStruct, VectorParams
from app.core.config import QDRANT_HOST, QDRANT_PORT, COLLECTION_NAME

logger = logging.getLogger(__name__)
client = None

def connect_and_prepare(dim, retries=15):
    global client
    client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)

    for attempt in range(1, retries + 1):
        try:
            client.get_collections()
            break
        except Exception as e:
            logger.warning("Qdrant not ready (attempt %s/%s): %s", attempt, retries, e)
            time.sleep(2)
    else:
        raise RuntimeError("Could not connect to Qdrant")

    if not client.collection_exists(COLLECTION_NAME):
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
        )
        logger.info("Created collection '%s' (dim=%s)", COLLECTION_NAME, dim)

# Qdrant ids must be ints or UUIDs. Same file + same chunk index gives the same id, so re-uploads overwrite
def point_id(document_id, index):
    # Qdrant ids must be ints or UUIDs. Same document + same chunk index gives the same id
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{document_id}:{index}"))


def upsert_chunks(document_id, doc_name, chunks, vectors, batch_size=64):
    points = [
        PointStruct(
            id=point_id(document_id, c["index"]),
            vector=v,
            payload={
                "document_id": document_id,
                "document": doc_name,
                "page": c["page"],
                "chunk_index": c["index"],
                "content": c["text"],
            },
        )
        for c, v in zip(chunks, vectors)
    ]
    for i in range(0, len(points), batch_size):
        client.upsert(collection_name=COLLECTION_NAME, points=points[i:i + batch_size], wait=True)


def search(vector, top_k, document_id=None):
    query_filter = None
    if document_id:
        # only chunks that belong to this document
        query_filter = Filter(
            must=[FieldCondition(key="document_id", match=MatchValue(value=document_id))]
        )
    response = client.query_points(
        collection_name=COLLECTION_NAME,
        query=vector,
        limit=top_k,
        query_filter=query_filter,
        with_payload=True,
    )
    return [
        {
            "document_id": p.payload.get("document_id"),
            "document": p.payload["document"],
            "page": p.payload.get("page"),
            "chunk_index": p.payload.get("chunk_index"),
            "score": round(p.score, 4),
            "content": p.payload["content"],
        }
        for p in response.points
    ]

def is_ready():
    # used by /ready: never raises and never retries, just reports
    if client is None:
        return False
    try:
        client.get_collections()
        return True
    except Exception as e:
        logger.warning("Qdrant readiness check failed: %s", e)
        return False