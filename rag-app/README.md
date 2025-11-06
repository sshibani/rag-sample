## RAG Sample Application

This project provides a modular Retrieval Augmented Generation (RAG) stack that runs with a local Qdrant vector database and OpenAI-powered embeddings and generation. The repository is structured to make the ingest and query flows easy to understand, extend, and test.

### Features

- Document ingestion pipeline with normalization and chunking.
- Embedding providers (OpenAI by default, HuggingFace optional).
- Qdrant vector store integration with REST by default (optional gRPC).
- Retrieval pipeline with optional reranking hooks.
- Prompt construction utilities for answer generation with citations.
- CLI scripts for ingesting local documents and issuing queries.
- FastAPI server exposing `/ingest` and `/query` endpoints.

### Getting Started

1. Copy `.env.example` to `.env` and fill in credentials.
2. Start Qdrant locally (`docker-compose -f docker/docker-compose.yml up -d`).
3. Install dependencies `pip install -e .`.
4. Ingest documents `python scripts/ingest_local_docs.py ingest data/*.md`.
5. Query the system `python scripts/query_cli.py query "What is RAG?"`.

See inline module docstrings and comments for further details on extending the system.

### CLI Usage

- Ingest with `python scripts/ingest_local_docs.py ingest <glob or path> [...]`.
- Query with `python scripts/query_cli.py query "Your question?" --top-k 5`.
- When using `uv`, prefix commands with `uv run` (e.g., `uv run python scripts/query_cli.py query "..."`).

### API Endpoints

#### Core Endpoints

- `POST /ingest`: Accepts multipart file uploads (Markdown/Text) and returns an ingestion summary.
- `POST /ingest/paths`: Optional legacy JSON payload with `paths` array for glob-based ingestion.
- `POST /query`: Takes `{ "question": "...", "topK": 5 }` and returns answer text, citation objects, and retrieved snippets.
- `GET /health`: Verifies backend connectivity to Qdrant and surfaces collection metadata.

#### Admin Endpoints

The application provides admin APIs for managing the vector datastore. These are enabled by default via `ADMIN_API_ENABLED=true` (set to `false` to disable).

**⚠️ Security Note**: Admin endpoints are not authenticated in this version. Deploy behind auth/VPN in production.

**Collection Management:**

- `GET /admin/collections` — List all collections with basic info (name, vectors count, status)
  ```bash
  curl http://localhost:8000/admin/collections
  ```

- `POST /admin/collections/flush` — Delete all points while keeping collection schema
  ```bash
  # Flush default collection
  curl -X POST http://localhost:8000/admin/collections/flush -H "Content-Type: application/json" -d '{}'

  # Flush specific collection
  curl -X POST http://localhost:8000/admin/collections/flush \
    -H "Content-Type: application/json" \
    -d '{"collection": "test_docs"}'
  ```

- `DELETE /admin/collections/{name}` — Delete entire collection (schema + data)
  ```bash
  curl -X DELETE http://localhost:8000/admin/collections/old_docs
  ```

- `POST /admin/collections/{name}/recreate` — Recreate collection with current vector params
  ```bash
  curl -X POST http://localhost:8000/admin/collections/docs/recreate
  ```

- `GET /admin/collections/{name}/stats` — Get detailed statistics (vectors count, segments, indexes)
  ```bash
  curl http://localhost:8000/admin/collections/docs/stats
  ```

**Debug Search:**

- `POST /admin/query` — Debug retrieval without LLM (returns raw search results)
  ```bash
  curl -X POST http://localhost:8000/admin/query \
    -H "Content-Type: application/json" \
    -d '{
      "query": "What is RAG?",
      "topK": 5,
      "includePayload": true,
      "includeVector": false
    }'
  ```

**Document Management:**

- `GET /admin/docs` — List points with pagination and optional doc_id filter
  ```bash
  # List all documents (paginated)
  curl "http://localhost:8000/admin/docs?limit=50&offset=0"

  # Filter by doc_id
  curl "http://localhost:8000/admin/docs?docId=abc123"
  ```

- `DELETE /admin/docs/{doc_id}` — Delete all points belonging to a document
  ```bash
  curl -X DELETE http://localhost:8000/admin/docs/abc123
  ```

**Point Inspection:**

- `GET /admin/points/{id}` — Get a single point by ID with optional vectors
  ```bash
  # Get point with payload only
  curl http://localhost:8000/admin/points/doc1:0

  # Include vector data
  curl "http://localhost:8000/admin/points/doc1:0?withVectors=true"
  ```

### Web UI (Next.js)

1. `cd web`
2. `cp .env.local.example .env.local` and adjust `FASTAPI_BASE_URL` if needed.
3. `npm install`
4. `npm run dev` and open [http://localhost:3000](http://localhost:3000).

The React UI provides drag-and-drop uploads, chat responses with markdown + citations, and surfaces backend health status via proxy API routes.

### Qdrant Configuration

- `QDRANT_MODE` selects the transport: `rest` (default) or `grpc`.
- `QDRANT_HOST` paired with `QDRANT_HTTP_PORT` (`6333`) and `QDRANT_GRPC_PORT` (`6334`) describe the endpoints.
- `QDRANT_TLS` enables HTTPS/TLS for both transports; set to `true` when Qdrant terminates TLS.
- `QDRANT_API_KEY` secures requests for both REST and gRPC.
- `QDRANT_COLLECTION` names the collection to create/target (default `docs`).

Example REST configuration:

```env
QDRANT_MODE=rest
QDRANT_HOST=localhost
QDRANT_HTTP_PORT=6333
QDRANT_TLS=false
```

Example gRPC configuration:

```env
QDRANT_MODE=grpc
QDRANT_HOST=localhost
QDRANT_GRPC_PORT=6334
QDRANT_TLS=false
```

Sanity checks:

- REST: `curl http://localhost:6333/collections` should list available collections.
- gRPC: `grpcurl -plaintext localhost:6334 qdrant.Collections/List` (omit `-plaintext` when TLS is enabled).

If you previously set `QDRANT_USE_GRPC`, switch to `QDRANT_MODE=grpc`. Keep REST mode enabled for local development unless you explicitly expose the gRPC port.

### Runtime Reranking

- Enable reranking by setting `RERANK_PROVIDER` to one of `bge` (local cross-encoder) or `cohere` (API); leave as `none` to keep ANN ordering.
- Control recall and final context counts with `RERANK_ANN_K` (initial fetch) and `RERANK_TOP_K` (reranked subset passed to the prompt).
- Tuning knobs: `RERANK_BATCH_SIZE`, `RERANK_TIMEOUT_MS`, `RERANK_MIN_QUERY_TOKENS`, `RERANK_MAX_CHARS_PER_CHUNK`, and `RERANK_DIVERSITY_PER_DOC` (per-document cap).
- Optional keys: `COHERE_API_KEY`, `JINA_API_KEY`, `VOYAGE_API_KEY` (the latter two are placeholders until providers are wired).
- Install the Hugging Face extra (`pip install rag-sample[hf]`) to run the BGE reranker locally; the Cohere provider requires `pip install cohere` and an API key.
- On timeout or provider errors, the pipeline falls back to the ANN ordering and logs the skip reason. Set `DEBUG=true` to surface rerank metrics in the first snippet’s metadata for inspection.

### Optional Extras

- Install Hugging Face embeddings support with `pip install rag-sample[hf]` (adds `sentence-transformers` and its dependencies).
- PDF/HTML loaders rely on PyMuPDF, PyPDF, BeautifulSoup, and lxml, which are included by default.
