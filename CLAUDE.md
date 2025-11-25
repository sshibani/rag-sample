# CLAUDE.md

## Project Overview

RAG system with **Backend** (`rag-app/`: Python/FastAPI + Qdrant) and **Frontend** (`web/`: Next.js 14 + TypeScript).

### Architecture
- **Ingestion**: Document → Load → Chunk → Embed → Qdrant
- **Query**: Question → (Classify) → Embed → Retrieve → (Rerank) → LLM → Answer with Citations

### Key Modules
- `src/data/`: Loaders, chunkers | `src/embeddings/`: OpenAI, HuggingFace
- `src/vectorstore/`: Qdrant wrapper | `src/retrieval/`: Retrieval, reranking, diversity
- `src/llm/`: OpenAI, Mistral | `src/pipeline/`: Ingest/query pipelines
- `src/query_classification/`: Query routing | `src/connectors/wikipedia/`: Wikipedia crawler

## Quick Start

```bash
# Backend
cd rag-app && cp .env.example .env
cd docker && docker-compose up -d  # Qdrant on :6333
uvicorn api.server:app --reload --port 8000

# Frontend
cd web && cp .env.local.example .env.local && npm install && npm run dev
```

## Commands

| Task | Command |
|------|---------|
| Tests | `.venv/bin/python -m pytest` |
| Lint | `ruff check src/ tests/` |
| Types | `mypy src/` |
| Ingest | `python -m scripts.ingest_local_docs --paths "data/*.md"` |
| Query | `python -m scripts.query_cli --q "What is RAG?" --k 5` |

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/ingest` | POST | Upload files (multipart) |
| `/ingest/paths` | POST | Ingest from paths |
| `/ingest/wikipedia` | POST | Wikipedia articles (supports recursive crawl) |
| `/query` | POST | Query RAG system |
| `/health` | GET | Health check |

Frontend proxies at `/api/*` → FastAPI (keeps credentials server-side).

## Environment Variables

### Backend (`rag-app/.env`)
```
OPENAI_API_KEY, QDRANT_HOST=localhost, QDRANT_HTTP_PORT=6333, QDRANT_COLLECTION=docs
EMBEDDING_PROVIDER=openai, EMBEDDING_MODEL=text-embedding-3-small
LLM_PROVIDER=openai, LLM_MODEL=gpt-4o-mini
CHUNK_SIZE=800, CHUNK_OVERLAP=120, RERANK_PROVIDER=none|cohere|jina|voyage
```

### Frontend (`web/.env.local`)
```
FASTAPI_BASE_URL=http://localhost:8000
```

## Key Features

### Delta-Aware Ingestion
Avoids duplicates via SHA-256 hashing at file and chunk level.
- Enable: `POST /ingest?delta=true` | CLI: `--delta`
- Force re-embed: `?delta=true&force=true` | CLI: `--delta --force`

### Query Classification
Routes queries to optimized retrieval params. Types: FACTUAL, ANALYTICAL, PROCEDURAL, COMPARATIVE, EXPLORATORY.
```
QUERY_CLASSIFICATION_ENABLED=true, CLASSIFIER_CONFIDENCE_THRESHOLD=0.6
```

### MMR Diversity Control
Balances relevance/diversity. Modes: document, semantic, temporal, hybrid.
```
MMR_ENABLED=true, MMR_LAMBDA=0.7, DIVERSITY_MODE=hybrid, DIVERSITY_PER_DOC=2
```

### Wikipedia Recursive Crawling
```json
{"titles": ["Machine learning"], "recursiveDepth": 1, "maxLinksPerPage": 5, "totalPageLimit": 20}
```
Params: `recursiveDepth` (0-3), `maxLinksPerPage` (1-20), `linkSelectionStrategy` (first|random|relevance), `totalPageLimit` (1-100).

## Implementation Details

- **Chunk IDs**: Deterministic UUIDs (v5) from `{doc_id}:{chunk_idx}`
- **Qdrant**: COSINE distance, HNSW index, auto-creates collection
- **Prompting**: System prompt enforces grounding, citations as `[doc_id:chunk_id]`
- **Errors**: `IngestPipelineError`, `QueryPipelineError`, `VectorStoreError`

## Adding Providers

1. **Embedding**: Create `src/embeddings/new.py` implementing `Embeddings` protocol → add to factory
2. **LLM**: Create `src/llm/new.py` implementing `LLM` protocol → add to factory
3. **Reranker**: Add to `src/retrieval/hybrid.py` reranker factory

## Workflow

**GitHub-first**: Issue → Plan → Branch → PR → Squash Merge

### Conventions
- **Branches**: `feature/<slug>-<issue#>`, `fix/<slug>-<issue#>`
- **Commits**: `type(scope): description (#issue)` — types: feat, fix, refactor, docs, test, chore
- **Scopes**: web, api, core, infra, deps
- **PRs**: Link issue with `Fixes #N`, squash merge

### Validation Before Merge
```bash
# Backend
cd rag-app && .venv/bin/python -m pytest && ruff check src/ tests/ && mypy src/

# Frontend
cd web && npm run build && npm run lint
```

## Important Notes

- Run FastAPI from `rag-app/` directory
- Use `uv` for Python deps (not pip)
- Qdrant ports: REST 6333, gRPC 6334
- FastAPI uses absolute imports: `from api.schemas import ...`
