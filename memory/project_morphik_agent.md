---
name: morphik_agent_project
description: MorphikAgent — full-stack agentic RAG system inspired by Morphik, location and architecture
type: project
---

Building a Morphik-adjacent agentic RAG system called MorphikAgent.

Location: `/Users/akshaj/morphikAdjacentAgent/morphikAdjacent/morphik-agent/`

**Why:** Replicate Morphik's end-to-end functionality (multimodal document understanding, RAG, knowledge graph) as a self-hosted open system.

**Stack:**
- Backend: FastAPI + PostgreSQL (pgvector) + Redis (ARQ jobs) + LiteLLM
- Agent: ReAct loop with 7 tools (search_chunks, list_documents, get_document, execute_code, query_graph, save_memory, retrieve_memory)
- Ingestion: ColPali-style — rasterize PDF pages → vision LLM describes → embed description
- Knowledge graph: LLM extracts (subject, predicate, object) triples from documents
- Frontend: Next.js 14 + Tailwind + react-force-graph-2d
- Auth: JWT (python-jose) with RBAC (admin/writer/reader)
- Default LLM: `anthropic/claude-opus-4-6` via LiteLLM
- Embedding model: `text-embedding-3-small` (OpenAI)

**How to apply:** When continuing this project, read the files in morphik-agent/ to understand current state before modifying.
