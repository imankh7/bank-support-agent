from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from bank_agent.rag import embed, get_collection, split_into_chunks

GUIDES = Path("data/guides")


def main() -> None:
    ids, documents, metadatas = [], [], []
    for path in sorted(GUIDES.glob("*.md")):
        title, url, body = path.read_text(encoding="utf-8").split("\n", 2)
        for number, chunk in enumerate(split_into_chunks(title, body.strip())):
            ids.append(f"{path.stem}-{number}")
            documents.append(chunk)
            metadatas.append({"title": title, "url": url})

    print(f"Embedding {len(documents)} chunks...")
    with ThreadPoolExecutor(max_workers=2) as pool:
        embeddings = list(pool.map(embed, documents))

    collection = get_collection()
    collection.upsert(
        ids=ids, documents=documents, metadatas=metadatas, embeddings=embeddings
    )
    print(f"Stored {collection.count()} chunks")


if __name__ == "__main__":
    main()