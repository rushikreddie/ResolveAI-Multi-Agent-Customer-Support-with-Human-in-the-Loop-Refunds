"""Pinecone policy retrieval and thread-isolated semantic memory. No offline fallback."""
import hashlib, json, time, logging
from functools import lru_cache
from botocore.exceptions import ClientError
from app.config import settings

log = logging.getLogger(__name__)
DIM = 1024


@lru_cache(maxsize=1)
def client():
    from pinecone import Pinecone
    if not settings.pinecone_api_key:
        raise RuntimeError('PINECONE_API_KEY is required')
    return Pinecone(api_key=settings.pinecone_api_key)


def ensure_index():
    from pinecone import ServerlessSpec
    pc = client()
    if settings.pinecone_index not in pc.list_indexes().names():
        pc.create_index(name=settings.pinecone_index, dimension=DIM, metric='cosine',
                        spec=ServerlessSpec(cloud=settings.pinecone_cloud, region=settings.pinecone_region))
    for _ in range(60):
        info = pc.describe_index(settings.pinecone_index)
        if info.dimension != DIM:
            raise RuntimeError(f'Pinecone index has dimension {info.dimension}; expected {DIM}')
        if info.status.get('ready'):
            return pc.Index(settings.pinecone_index)
        time.sleep(2)
    raise RuntimeError('Pinecone index not ready within 120 seconds')


@lru_cache(maxsize=1)
def index():
    return ensure_index()


def embedding(text, max_retries=6):
    from app.services.aws_client import bedrock_runtime_client
    body = json.dumps({'inputText': text, 'dimensions': DIM, 'normalize': True})
    for attempt in range(max_retries):
        try:
            r = bedrock_runtime_client().invoke_model(
                modelId=settings.bedrock_embed_model, body=body,
                contentType='application/json', accept='application/json')
            vector = json.loads(r['body'].read())['embedding']
            if len(vector) != DIM:
                raise RuntimeError('Embedding dimension mismatch')
            return vector
        except ClientError as e:
            code = e.response['Error']['Code']
            if code == 'ThrottlingException' and attempt < max_retries - 1:
                wait = 2 ** attempt
                log.warning('Bedrock throttled, retrying in %ss', wait)
                time.sleep(wait)
                continue
            raise


def seed_policies(docs):
    idx = index()
    ns = 'company-policy'
    ids = [str(d['id']) for d in docs]

    existing = set()
    for i in range(0, len(ids), 100):
        existing |= set(idx.fetch(ids=ids[i:i + 100], namespace=ns).vectors.keys())

    todo = [d for d in docs if str(d['id']) not in existing]
    batch = []
    for doc in todo:
        content = f"{doc['title']}\n{doc['body']}"
        batch.append({'id': str(doc['id']), 'values': embedding(content),
                      'metadata': {'text': content, 'title': doc['title']}})
        time.sleep(0.5)
        if len(batch) >= 50:
            idx.upsert(vectors=batch, namespace=ns)
            batch = []
    if batch:
        idx.upsert(vectors=batch, namespace=ns)

    return {'indexed': len(todo), 'skipped': len(existing), 'namespace': ns}


def search_policies(question, top_k=4):
    result = index().query(vector=embedding(question), top_k=top_k, include_metadata=True,
                           namespace='company-policy')
    return [m.metadata['text'] for m in result.matches if m.metadata and m.metadata.get('text')]


def upsert_fact(thread_id, key, value):
    """Stable vector ID overwrites old preference when updated; scoped by thread."""
    text = f'{key}: {value}'
    vector_id = hashlib.sha256(f'{thread_id}:{key}'.encode()).hexdigest()
    index().upsert(vectors=[{'id': vector_id, 'values': embedding(text),
                             'metadata': {'text': text, 'thread_id': thread_id, 'key': key}}],
                   namespace='customer-memory')


def search_memories(thread_id, question, top_k=5):
    result = index().query(vector=embedding(question), top_k=top_k, include_metadata=True,
                           namespace='customer-memory', filter={'thread_id': {'$eq': thread_id}})
    return [m.metadata['text'] for m in result.matches if m.metadata and m.metadata.get('text')]