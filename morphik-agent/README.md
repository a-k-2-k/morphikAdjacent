# MorphikAgent

Agentic RAG system with multimodal document understanding — inspired by Morphik.

## Stack
- **Backend**: FastAPI, PostgreSQL + pgvector, Redis + ARQ, LiteLLM
- **Agent**: ReAct loop with 7 tools (search, list, get, code exec, graph, memory)
- **Ingestion**: ColPali-style page embeddings (vision LLM describes pages → embed)
- **Graph**: Auto-extracted knowledge graph (LLM → subject/predicate/object triples)
- **Frontend**: Next.js 14, Tailwind CSS, react-force-graph-2d

## Quick Start

```bash
cp .env.example .env
# Set ANTHROPIC_API_KEY (and OPENAI_API_KEY if using OpenAI embeddings)

docker compose up
```

Open http://localhost:3000 · API at http://localhost:8000

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | /auth/register | Create account |
| POST | /auth/token | Login (returns JWT) |
| POST | /ingest | Upload & queue document |
| GET | /documents | List documents |
| DELETE | /documents/{id} | Delete document |
| GET | /search | Semantic search |
| POST | /query | **Agentic query (SSE stream)** |
| GET | /graph/query | Knowledge graph traversal |
| GET | /graph/all | All graph triples |
| POST | /memory/save | Save agent memory |
| GET | /memory/retrieve | Retrieve memory by key |
| GET | /health | Health check |

## Agent Tools

The agent autonomously chooses which tools to use per query:

1. **search_chunks** — vector similarity search
2. **list_documents** — see what's available
3. **get_document** — fetch full document content
4. **execute_code** — sandboxed Python for analysis
5. **query_graph** — explore entity relationships
6. **save_memory** — persist insights across sessions
7. **retrieve_memory** — recall saved insights

## Models

Set `LLM_MODEL` in `.env` to any LiteLLM-supported model:
- `anthropic/claude-opus-4-6` (default)
- `openai/gpt-4o`
- `openai/gpt-4o-mini`

Set `EMBEDDING_MODEL` for vector embeddings:
- `text-embedding-3-small` (default, OpenAI)
- `text-embedding-3-large`
