from __future__ import annotations

import typer

from config.settings import get_settings
from embeddings.openai_embedder import OpenAIEmbedder
from vectorstore.qdrant_store import QdrantVectorStore

app = typer.Typer(help="Bootstrap Qdrant collection with proper configuration.")


@app.command()
def ensure_collection() -> None:
    settings = get_settings()
    embedder = OpenAIEmbedder()
    store = QdrantVectorStore(collection_name=settings.qdrant_collection)
    store.ensure_collection(embedder)
    typer.echo(f"Ensured collection '{settings.qdrant_collection}' exists.")


if __name__ == "__main__":
    app()
