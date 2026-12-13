"""Async OpenAI embedding generation."""

from openai import AsyncOpenAI
from app.config import Settings


async def embed_texts(texts: list[str], settings: Settings) -> list[list[float]]:
    """Generate embeddings for a batch of text chunks using OpenAI."""
    if not texts:
        return []
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY must be set to generate embeddings")

    client = AsyncOpenAI(api_key=settings.openai_api_key)
    embeddings: list[list[float]] = []
    batch_size = 64

    for idx in range(0, len(texts), batch_size):
        batch = texts[idx : idx + batch_size]
        resp = await client.embeddings.create(
            model=settings.openai_embedding_model,
            input=batch,
        )
        embeddings.extend(item.embedding for item in resp.data)

    return embeddings
