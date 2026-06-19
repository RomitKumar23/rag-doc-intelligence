"""
Retrieval: given a user's question, find the most relevant chunks
belonging ONLY to that user — this is the multi-tenancy boundary.
"""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from models.document import Chunk, Document
from services.llm import embed_query
from core.config import get_settings
from core.logging import logger

settings = get_settings()


async def retrieve_relevant_chunks(
    db: AsyncSession,
    user_id: UUID,
    question: str,
    document_id: UUID | None = None,
) -> list[dict]:
    """
    Embeds the question, then finds the top_k most similar chunks using
    pgvector's cosine distance operator (<=>).

    CRITICAL: every query filters by Chunk.user_id == user_id. This is the
    multi-tenancy boundary — no user can ever retrieve another user's
    chunks, regardless of what they ask. This check happens at the
    database query level, not in application logic after the fact.
    """
    query_embedding = await embed_query(question)

    stmt = (
        select(Chunk, Document.filename)
        .join(Document, Chunk.document_id == Document.id)
        .where(Chunk.user_id == user_id)
    )

    if document_id is not None:
        stmt = stmt.where(Chunk.document_id == document_id)

    # cosine_distance: 0 = identical, 2 = opposite. Smaller = more similar.
    stmt = stmt.order_by(Chunk.embedding.cosine_distance(query_embedding)).limit(settings.top_k_chunks)

    result = await db.execute(stmt)
    rows = result.all()

    chunks = []
    for i, (chunk, filename) in enumerate(rows, start=1):
        chunks.append({
            "index": i,
            "chunk_id": str(chunk.id),
            "document_id": str(chunk.document_id),
            "filename": filename,
            "page_number": chunk.page_number,
            "content": chunk.content,
        })

    logger.info("retrieval.chunks_found", user_id=str(user_id), count=len(chunks))
    return chunks
