import json

import boto3
import chromadb
from botocore.config import Config

from bank_agent.config import REGION
from bank_agent.cost import add, token_cost
from bank_agent.tracing import observe

EMBED_MODEL_ID = "amazon.titan-embed-text-v2:0"
client = boto3.client(
    "bedrock-runtime",
    region_name=REGION,
    config=Config(retries={"mode": "adaptive", "max_attempts": 10}),
)
MAX_WORDS = 200
MAX_DISTANCE = 0.7


def split_section(text: str) -> list[str]:
    paragraphs = text.split("\n\n")
    pieces = []
    current = []
    for paragraph in paragraphs:
        words = len(" ".join(current + [paragraph]).split())
        if current and words > MAX_WORDS:
            pieces.append("\n\n".join(current))
            current = current[-1:]
        current.append(paragraph)
    pieces.append("\n\n".join(current))
    return pieces


def split_into_chunks(title: str, body: str) -> list[str]:
    intro, *sections = ("\n" + body).split("\n## ")
    chunks = [f"{title}\n\n{piece}" for piece in split_section(intro.strip())]
    for section in sections:
        heading, _, text = section.strip().partition("\n\n")
        for piece in split_section(text):
            chunks.append(f"{title} > {heading}\n\n{piece}")
    return [chunk for chunk in chunks if chunk.partition("\n\n")[2].strip()]


def embed(text: str) -> list[float]:
    body = json.dumps({"inputText": text})
    with observe(
        "embed", as_type="embedding", model=EMBED_MODEL_ID, input=text
    ) as observation:
        response = client.invoke_model(modelId=EMBED_MODEL_ID, body=body)
        result = json.loads(response["body"].read())
        tokens = {"input": result["inputTextTokenCount"]}
        cost = token_cost(EMBED_MODEL_ID, tokens)
        add(cost["total"])
        observation.update(usage_details=tokens, cost_details=cost)
    return result["embedding"]


def get_collection(fresh: bool = False):
    database = chromadb.PersistentClient(path=".chroma")
    if fresh and "guides" in [c.name for c in database.list_collections()]:
        database.delete_collection("guides")
    return database.get_or_create_collection(
        "guides",
        embedding_function=None,
        configuration={"hnsw": {"space": "cosine"}},
    )


def search(question: str, k: int = 3) -> list[dict]:
    results = get_collection().query(query_embeddings=[embed(question)], n_results=k)
    rows = zip(
        results["documents"][0], results["metadatas"][0], results["distances"][0]
    )
    passages = []
    for text, metadata, distance in rows:
        if distance > MAX_DISTANCE:
            continue
        passages.append(
            {
                "text": text,
                "title": metadata["title"],
                "url": metadata["url"],
                "distance": distance,
            }
        )
    return passages
