"""
WebSocket endpoint for real-time chat. The client connects once per
conversation, sends a question, and receives the answer as a stream of
small text deltas — instead of waiting for the full response.

Auth note: WebSockets can't send custom headers during the handshake from
a browser, so the JWT access token is passed as a query parameter instead
(?token=...). This is a known, accepted pattern for WebSocket auth — just
make sure the connection is over wss:// in production so the token isn't
sent in plaintext.
"""
import uuid
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from core.database import get_db, AsyncSessionLocal
from core.security import decode_token
from core.logging import logger
from models.document import User, Conversation, Message
from services.retrieval import retrieve_relevant_chunks
from services.llm import stream_chat_response

router = APIRouter()


async def _authenticate_ws(token: str, db: AsyncSession) -> User | None:
    payload = decode_token(token)
    if payload is None or payload.get("type") != "access":
        return None
    result = await db.execute(select(User).where(User.id == uuid.UUID(payload["sub"])))
    return result.scalar_one_or_none()


@router.websocket("/ws/chat/{conversation_id}")
async def chat_websocket(
    websocket: WebSocket,
    conversation_id: uuid.UUID,
    token: str = Query(...),
):
    await websocket.accept()

    async with AsyncSessionLocal() as db:
        user = await _authenticate_ws(token, db)
        if user is None:
            await websocket.send_json({"type": "error", "message": "Authentication failed"})
            await websocket.close(code=4401)
            return

        result = await db.execute(
            select(Conversation).where(Conversation.id == conversation_id, Conversation.user_id == user.id)
        )
        conversation = result.scalar_one_or_none()
        if not conversation:
            await websocket.send_json({"type": "error", "message": "Conversation not found"})
            await websocket.close(code=4404)
            return

        try:
            while True:
                data = await websocket.receive_json()
                question = data.get("question", "").strip()
                document_id = data.get("document_id")  # optional: scope to one doc

                if not question:
                    await websocket.send_json({"type": "error", "message": "Empty question"})
                    continue

                # Persist the user's message immediately
                user_message = Message(conversation_id=conversation.id, role="user", content=question)
                db.add(user_message)
                await db.commit()

                # Retrieve — this is where the multi-tenancy filter is enforced
                doc_uuid = uuid.UUID(document_id) if document_id else None
                chunks = await retrieve_relevant_chunks(db, user.id, question, doc_uuid)

                if not chunks:
                    no_docs_msg = "I don't have any documents to search yet. Upload one to get started."
                    await websocket.send_json({"type": "token", "content": no_docs_msg})
                    await websocket.send_json({"type": "done", "citations": []})
                    db.add(Message(conversation_id=conversation.id, role="assistant", content=no_docs_msg))
                    await db.commit()
                    continue

                await websocket.send_json({"type": "start"})

                full_response = ""
                async for delta in stream_chat_response(question, chunks):
                    full_response += delta
                    await websocket.send_json({"type": "token", "content": delta})

                citations = [
                    {
                        "ref": c["index"],
                        "chunk_id": c["chunk_id"],
                        "document_id": c["document_id"],
                        "filename": c["filename"],
                        "page_number": c["page_number"],
                    }
                    for c in chunks
                ]

                await websocket.send_json({"type": "done", "citations": citations})

                db.add(Message(
                    conversation_id=conversation.id,
                    role="assistant",
                    content=full_response,
                    citations=citations,
                ))
                await db.commit()

        except WebSocketDisconnect:
            logger.info("ws.client_disconnected", conversation_id=str(conversation_id), user_id=str(user.id))
