import os
import uuid
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete as sql_delete

from core.database import get_db
from core.deps import get_current_user
from core.config import get_settings
from core.logging import logger
from models.document import User, Document, Chunk
from services.parser import parse_document
from services.chunker import chunk_document
from services.llm import embed_texts

router = APIRouter()
settings = get_settings()


@router.post("", status_code=201)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ext = file.filename.lower().rsplit(".", 1)[-1] if "." in file.filename else ""
    if ext not in ("pdf", "docx", "txt"):
        raise HTTPException(status_code=400, detail="Only PDF, DOCX, and TXT files are supported")

    file_bytes = await file.read()
    size_mb = len(file_bytes) / (1024 * 1024)
    if size_mb > settings.max_upload_size_mb:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_size_mb}MB limit")

    document = Document(user_id=user.id, filename=file.filename, file_type=ext, status="processing")
    db.add(document)
    await db.commit()
    await db.refresh(document)

    # Save to disk so the background task can read it without holding
    # the whole request open during parsing/embedding.
    os.makedirs(settings.upload_dir, exist_ok=True)
    saved_path = os.path.join(settings.upload_dir, f"{document.id}.{ext}")
    with open(saved_path, "wb") as f:
        f.write(file_bytes)

    background_tasks.add_task(process_document, str(document.id), saved_path, file.filename)

    logger.info("documents.upload_received", document_id=str(document.id), filename=file.filename)
    return {"id": str(document.id), "filename": document.filename, "status": "processing"}


async def process_document(document_id: str, file_path: str, filename: str):
    """
    Runs after the upload response has already been sent (BackgroundTasks).
    Parses, chunks, embeds, and stores — then marks the document ready/failed.

    Note: in a system with heavier load, this would move to a proper task
    queue (Celery/Redis, like Project 1) instead of FastAPI's BackgroundTasks,
    which run in-process and don't survive a server restart. For portfolio
    scale this is a reasonable, simpler choice — and worth being able to
    explain the trade-off in an interview.
    """
    from core.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Document).where(Document.id == uuid.UUID(document_id)))
        document = result.scalar_one_or_none()
        if not document:
            return

        try:
            with open(file_path, "rb") as f:
                file_bytes = f.read()

            pages, _ = parse_document(filename, file_bytes)
            if not pages:
                document.status = "failed"
                document.error = "No extractable text found in document"
                await db.commit()
                return

            text_chunks = chunk_document(pages)
            if not text_chunks:
                document.status = "failed"
                document.error = "Document produced no chunks"
                await db.commit()
                return

            embeddings = await embed_texts([c.content for c in text_chunks])

            for chunk, embedding in zip(text_chunks, embeddings):
                db.add(Chunk(
                    document_id=document.id,
                    user_id=document.user_id,
                    content=chunk.content,
                    page_number=chunk.page_number,
                    chunk_index=chunk.chunk_index,
                    embedding=embedding,
                ))

            document.status = "ready"
            document.page_count = len(pages)
            await db.commit()
            logger.info("documents.processing_complete", document_id=document_id, chunks=len(text_chunks))

        except Exception as e:
            document.status = "failed"
            document.error = str(e)[:500]
            await db.commit()
            logger.error("documents.processing_failed", document_id=document_id, error=str(e))


@router.get("")
async def list_documents(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Document).where(Document.user_id == user.id).order_by(Document.created_at.desc())
    )
    documents = result.scalars().all()
    return [
        {
            "id": str(d.id),
            "filename": d.filename,
            "file_type": d.file_type,
            "status": d.status,
            "page_count": d.page_count,
            "error": d.error,
            "created_at": d.created_at.isoformat(),
        }
        for d in documents
    ]


@router.get("/{document_id}/status")
async def get_document_status(
    document_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Document).where(Document.id == document_id, Document.user_id == user.id)
    )
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    return {"id": str(document.id), "status": document.status, "error": document.error}


@router.delete("/{document_id}", status_code=204)
async def delete_document(
    document_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Document).where(Document.id == document_id, Document.user_id == user.id)
    )
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    # Chunks cascade-delete automatically via the ON DELETE CASCADE foreign key
    await db.execute(sql_delete(Document).where(Document.id == document_id))
    await db.commit()

    file_path = os.path.join(settings.upload_dir, f"{document_id}.{document.file_type}")
    if os.path.exists(file_path):
        os.remove(file_path)

    logger.info("documents.deleted", document_id=str(document_id), user_id=str(user.id))
