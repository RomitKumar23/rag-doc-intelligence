# RAG Document Intelligence

A multi-user document Q&A app. Upload PDFs, Word documents, or text files, ask natural-language questions, and get answers streamed in real time with inline citations pointing back to the exact source passage and page.

<p align="center">

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![pgvector](https://img.shields.io/badge/pgvector-336791?style=for-the-badge&logo=postgresql&logoColor=white)
![React](https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)
![WebSockets](https://img.shields.io/badge/WebSockets-010101?style=for-the-badge&logo=socketdotio&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-412991?style=for-the-badge&logo=openai&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)

</p>

## Screenshots

<table>
<tr><td width="50%"><img src="docs/screenshots/01-sign-in.png" alt="Sign in (JWT auth)"/><br/><sub><b>Sign in (JWT auth)</b></sub></td><td width="50%"><img src="docs/screenshots/02-document-library.png" alt="Document library"/><br/><sub><b>Document library</b></sub></td></tr>
<tr><td width="50%"><img src="docs/screenshots/03-chat-with-citations.png" alt="Streamed answers with citations"/><br/><sub><b>Streamed answers with citations</b></sub></td></tr>
</table>

<sub>Screenshots are rendered from the real UI using sample demo data.</sub>


## Architecture

```
User uploads PDF/DOCX/TXT
     │
     ▼
Parse → Chunk (overlapping windows) → Embed (OpenAI) → Store in pgvector
     │
     ▼
User asks a question over WebSocket
     │
     ▼
Embed question → pgvector similarity search (scoped to that user only)
     │
     ▼
GPT-4o streams an answer, citing excerpts by number
     │
     ▼
Citations resolved to filename + page number, sent back with the response
```

## Tech stack

- **Backend**: FastAPI (async), WebSockets for streaming
- **Auth**: JWT (access + refresh tokens), bcrypt password hashing
- **Database**: PostgreSQL + pgvector extension (relational + vector data in one system)
- **Embeddings/LLM**: OpenAI (`text-embedding-3-small`, `gpt-4o`)
- **Frontend**: React + Vite
- **Deployment**: Docker Compose

## Quick start

```bash
cp .env.example .env
# Edit .env — add your OpenAI API key and a random JWT secret
make gen-secret   # generates a random JWT_SECRET_KEY value to paste in

docker compose up --build
docker compose exec api alembic upgrade head
```

Open http://localhost:5173, register an account, upload a document, and start asking questions.

## Why pgvector instead of a dedicated vector database

Pinecone, Weaviate, and similar tools shine at massive scale (hundreds of millions of vectors). For this project's scale, pgvector inside the same Postgres instance that holds users and documents means relational data and vector data can never drift out of sync across two systems, with one less piece of infrastructure to operate. The HNSW index keeps similarity search fast even as the dataset grows.

## Multi-tenancy

Every chunk row carries a denormalized `user_id` column (in addition to being reachable via `document_id`). Every retrieval query filters directly on this indexed column. This is a deliberate security boundary — isolation is enforced as a flat `WHERE` clause on every single query, not buried inside a join condition where a future code change could silently break it.

## Citation mechanism

The LLM is given numbered excerpts (`[1]`, `[2]`, ...) and instructed to cite by number in its answer. Since the application already knows exactly which chunk, document, and page each number maps to, citations are resolved deterministically after the response streams in — no parsing of natural language required.

## Project structure

```
├── api/
│   ├── core/          # config, JWT/password security, db session, auth dependency
│   ├── models/         # SQLAlchemy models + Pydantic schemas
│   ├── routers/         # auth, documents, conversations, chat (WebSocket)
│   └── services/        # parser, chunker, embeddings/LLM, retrieval
├── dashboard/           # React frontend
├── alembic/              # database migrations
├── tests/                # chunker + auth unit tests
└── docker-compose.yml
```

## Development

```bash
make up          # start everything
make migrate     # run database migrations
make test        # run unit tests
make logs        # tail logs
```

## Roadmap (not yet built)

- Re-ranking retrieved chunks before sending to the LLM
- Hybrid search (keyword + vector) for exact-term queries
- Per-user rate limiting and usage tracking
- Background task queue (Celery) instead of FastAPI BackgroundTasks for ingestion, for durability across restarts
