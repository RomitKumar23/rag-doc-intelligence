"""
Wraps OpenAI calls for embeddings (ingestion + query time) and the
streaming chat completion used to generate cited answers.
"""
from openai import AsyncOpenAI
from core.config import get_settings
from core.logging import logger

settings = get_settings()
client = AsyncOpenAI(api_key=settings.openai_api_key)


async def embed_texts(texts: list[str]) -> list[list[float]]:
    """
    Batches embedding requests — OpenAI's embeddings endpoint accepts a
    list of inputs in one call, which is far cheaper and faster than
    one request per chunk.
    """
    if not texts:
        return []

    response = await client.embeddings.create(
        model=settings.embedding_model,
        input=texts,
    )
    return [item.embedding for item in response.data]


async def embed_query(text: str) -> list[float]:
    result = await embed_texts([text])
    return result[0]


SYSTEM_PROMPT = """You are a helpful assistant answering questions using ONLY the
provided document excerpts. Follow these rules strictly:

1. Answer using only information found in the excerpts below.
2. If the excerpts don't contain the answer, say so plainly — do not guess.
3. After every claim, cite the source using [N] notation, where N is the
   excerpt number it came from.
4. Be concise and direct.
"""


def build_context_prompt(question: str, chunks: list[dict]) -> str:
    """
    chunks: list of {index, filename, page_number, content}
    Builds a numbered excerpt list the model can cite back with [N].
    """
    excerpt_blocks = []
    for c in chunks:
        excerpt_blocks.append(
            f"[{c['index']}] (from \"{c['filename']}\", page {c['page_number']}):\n{c['content']}"
        )
    excerpts_text = "\n\n".join(excerpt_blocks)

    return f"""Document excerpts:

{excerpts_text}

Question: {question}"""


async def stream_chat_response(question: str, chunks: list[dict]):
    """
    Async generator — yields text deltas as they arrive from OpenAI.
    The caller (WebSocket handler) forwards each delta to the client
    immediately, producing real token-by-token streaming.
    """
    user_prompt = build_context_prompt(question, chunks)

    stream = await client.chat.completions.create(
        model=settings.chat_model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.2,
        stream=True,
    )

    async for event in stream:
        delta = event.choices[0].delta.content
        if delta:
            yield delta
