# CLAUDE.md

**Changelog:**
- **2025-11-25**: Add Neo4j knowledge graph integration for entity extraction and graph-based retrieval (Phase 1)
- **2025-11-11**: Implement MMR diversity control with document, semantic, temporal, and hybrid modes
- **2025-11-10**: Implement query classification and routing with rule-based classifier and entity extraction
- **2025-11-07**: Implement delta-aware ingestion with content hashing and differential updates
- **2025-11-07**: Adopt GitHub-first workflow (issues → plan → PR). Specs now live in GitHub issues rather than local markdown files.

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a Retrieval-Augmented Generation (RAG) system with two main components:
- **Backend** (`rag-app/`): Python/FastAPI application using Qdrant vector database
- **Frontend** (`web/`): Next.js 14 web interface with TypeScript and Tailwind CSS

The system allows users to upload documents, embed them into a vector store, and query the knowledge base using LLMs with retrieved context.

## Architecture

### Backend Flow
1. **Ingestion**: Document → Load → Preprocess → Chunk → Embed → Upsert to Qdrant
2. **Query**: Question → (Optional Classify) → Embed → Retrieve → (Optional Rerank) → Build Prompt → LLM Generate → Return Answer with Citations

### Key Backend Modules
- `src/data/`: Document loaders, chunkers, preprocessors
- `src/embeddings/`: Embedding providers (OpenAI, HuggingFace)
- `src/vectorstore/`: Qdrant client wrapper
- `src/retrieval/`: Retrieval and reranking logic
- `src/llm/`: LLM providers (OpenAI, Mistral)
- `src/pipeline/`: End-to-end ingest and query pipelines
- `src/api/`: FastAPI server and schemas
- `src/prompting/`: Prompt templates and builders for grounded QA
- `src/query_classification/`: Query classification and routing logic
- `src/graph/`: Neo4j knowledge graph integration

### Frontend Architecture
- Next.js App Router with TypeScript
- Proxy routes in `src/app/api/*` forward to FastAPI backend (avoids CORS)
- Components: `Uploader`, `Chat`, `ChatMessage`, `Snippet`, `SourceBadge`, `Toast`
- Browser never communicates directly with FastAPI or Qdrant

### Recursive Wikipedia Crawling (Frontend)

The Wikipedia ingestion UI (`/web-crawler` tab) supports recursive link following to build knowledge graphs.

**UI Controls:**
- **Recursive Crawl Toggle**: Checkbox to enable/disable link following
- **Crawl Depth**: Controls recursion depth (1-3)
  - Depth 1: Starting articles + direct links
  - Depth 2: + links from those articles
  - Depth 3: Maximum depth
- **Max Links Per Page**: Limit links followed per article (1-20)

**Progressive Disclosure:**
- When recursive crawl is disabled (default), behaves like single-page ingestion
- When enabled, additional controls appear (depth, max links)

**Results Display:**
- **Depth Column**: Shows crawl level (0 = root, 1-3 = linked pages)
- **Root Page Indicator**: ⭐ icon marks starting articles
- **Color-Coded Badges**: Blue (depth 0) → Purple (depth 1) → Pink (depth 2+)
- **Parent Article**: Displays source page for linked articles
- **Depth Distribution Card**: Summarizes crawl structure (e.g., "D0: 1 • D1: 5 • D2: 10")

**API Integration:**
- Optional `recursiveDepth` parameter (default: 0)
- Optional `maxLinksPerPage` parameter (default: 10)
- Backward compatible: depth=0 behaves like single-page ingestion

**Type Definitions:**
```typescript
// web/src/lib/types.ts
interface WikipediaIngestRequest {
  titles: string[];
  language?: string;
  recursiveDepth?: number;        // 0-3
  maxLinksPerPage?: number;       // 1-20
  linkSelectionStrategy?: string; // 'first' | 'random' | 'relevance'
  totalPageLimit?: number;        // max pages per crawl
}

interface WebIngestResult {
  source: string;
  sourceType: string;
  chunksAdded: number;
  crawlDepth?: number;            // NEW
  sourcePageTitle?: string;       // NEW
  isRootPage?: boolean;           // NEW
}
```

**Example Request (Depth 1):**
```json
{
  "titles": ["Machine learning"],
  "recursiveDepth": 1,
  "maxLinksPerPage": 10
}
```

**Components:**
- `web/src/components/web-crawler/WikipediaTab.tsx` - Form with recursive crawl controls
- `web/src/components/web-crawler/ResultsTable.tsx` - Enhanced results display with depth info
- `web/src/lib/types.ts` - TypeScript type definitions

## Development Commands

### Backend (Python)

**Setup:**
```bash
cd rag-app
cp .env.example .env  # Edit with your API keys
pip install -e ".[dev]"  # Install with dev dependencies
```

**Start Qdrant (Docker):**
```bash
cd rag-app/docker
docker-compose up -d
```
- REST API: http://localhost:6333
- gRPC API: http://localhost:6334

**Bootstrap Qdrant Collection:**
```bash
cd rag-app
python -m scripts.bootstrap_qdrant ensure-collection
```

**Run FastAPI Server:**
```bash
cd rag-app
uvicorn api.server:app --reload --host 0.0.0.0 --port 8000
```

**Run Tests:**
```bash
cd rag-app
.venv/bin/python -m pytest                    # Run all tests
.venv/bin/python -m pytest tests/test_ingest.py  # Run specific test file
.venv/bin/python -m pytest -v                 # Verbose output
.venv/bin/python -m pytest -k "test_name"     # Run tests matching pattern
```

**Code Quality:**
```bash
cd rag-app
ruff check src/ tests/    # Lint code
ruff format src/ tests/   # Format code
mypy src/                 # Type checking
```

**CLI Scripts:**
```bash
cd rag-app
# Ingest local documents
python -m scripts.ingest_local_docs --paths "data/*.md"

# Query from CLI
python -m scripts.query_cli --q "What is RAG?" --k 5
```

### Frontend (Next.js)

**Setup:**
```bash
cd web
cp .env.local.example .env.local  # Edit FASTAPI_BASE_URL
npm install
```

**Development:**
```bash
cd web
npm run dev    # Start dev server at http://localhost:3000
npm run build  # Production build
npm run start  # Run production server
npm run lint   # ESLint
```

## Environment Variables

### Backend (.env in rag-app/)
Key variables:
- `OPENAI_API_KEY`: Required for embeddings and LLM
- `QDRANT_MODE`: `rest` or `grpc` (default: `rest`)
- `QDRANT_HOST`: Default `localhost`
- `QDRANT_HTTP_PORT`: Default `6333`
- `QDRANT_COLLECTION`: Collection name (default: `docs`)
- `EMBEDDING_PROVIDER`: `openai` or `hf` (HuggingFace)
- `EMBEDDING_MODEL`: e.g., `text-embedding-3-small`
- `LLM_PROVIDER`: `openai` or `mistral`
- `LLM_MODEL`: e.g., `gpt-4o-mini`
- `CHUNK_SIZE`: Default `800`
- `CHUNK_OVERLAP`: Default `120`
- `RERANK_PROVIDER`: `none`, `cohere`, `jina`, or `voyage`

### Frontend (.env.local in web/)
- `FASTAPI_BASE_URL`: Backend URL (default: `http://localhost:8000`)
- `NEXT_PUBLIC_APP_NAME`: App title (default: `RAG Sample`)
- `MAX_UPLOAD_MB`: Upload size limit (default: `20`)

## API Endpoints

### FastAPI Backend (port 8000)
- `POST /ingest`: Upload files for ingestion (multipart/form-data)
  - Accepts: `files[]`, optional `embedding_provider`, `chunk_size`, `chunk_overlap`
  - Returns: `IngestResponse` with count, vector dimension, collection name, duration

- `POST /ingest/paths`: Ingest from file paths (JSON)
  - Body: `IngestRequest` with `paths` array and optional params

- `POST /ingest/wikipedia`: Ingest Wikipedia articles with optional recursive crawling (JSON)
  - Body: `WikipediaIngestRequest` with `titles` array, `language`, optional `recursiveDepth`, `maxLinksPerPage`, `linkSelectionStrategy`, `totalPageLimit`, `excludePatterns`, `rateLimitDelayMs`
  - Returns: `WebIngestResponse` with ingestion results, total chunks, duration
  - Examples:
    - Single page: `{"titles": ["Machine learning"]}`
    - Recursive (depth=1): `{"titles": ["Machine learning"], "recursiveDepth": 1, "maxLinksPerPage": 5}`
    - Recursive (depth=2): `{"titles": ["Python (programming language)"], "recursiveDepth": 2, "totalPageLimit": 20}`

- `POST /query`: Query the RAG system (JSON)
  - Body: `QueryRequest` with `question`, optional `topK`, `filters`, `sessionId`, `embedding_provider`, `llm_provider`
  - Returns: `QueryResponse` with `answer`, `citations`, `snippets`, `usage`

- `GET /health`: Health check
  - Returns collection count and names

### Next.js Proxy Routes (port 3000)
- `POST /api/ingest` → proxies to FastAPI `/ingest`
- `POST /api/query` → proxies to FastAPI `/query`
- `GET /api/health` → proxies to FastAPI `/health`

## Key Implementation Details

### Document Processing
- Documents have fields: `id`, `content`, `metadata`
- Chunking uses recursive character splitting with configurable size/overlap
- Each chunk gets a deterministic UUID (v5) generated from `{doc_id}:{chunk_idx}` for Qdrant compatibility
- Chunk metadata includes: `text`, `doc_id`, `chunk_id` (numeric index), `source`, custom fields

### Delta-Aware Ingestion

The system supports **delta-aware ingestion** to avoid duplicates, handle updates efficiently, and delete stale chunks.

**Key Features:**
- **Stable Identifiers**: Document IDs are deterministic (SHA-256 of normalized file path)
- **Content Hashing**: Both file-level and chunk-level SHA-256 hashes detect changes
- **Short-Circuit Optimization**: Unchanged files skip re-embedding entirely
- **Differential Updates**: Only modified chunks are re-embedded and upserted
- **Automatic Cleanup**: Removed chunks are deleted from the vector store

**How It Works:**
1. **Load Document**: Generate deterministic `doc_id` from file path
2. **Compute File Hash**: SHA-256 of normalized content
3. **Check Existing**: Fetch existing chunks for `doc_id` from Qdrant
4. **Short-Circuit**: If file hash matches, skip entirely (no changes)
5. **Chunk Document**: Split into chunks with sequential `chunk_id` (0, 1, 2, ...)
6. **Compute Chunk Hashes**: SHA-256 of each chunk's text
7. **Delta Computation**: Compare new vs existing chunk hashes
   - **To Add**: Chunks with new `chunk_id` values
   - **To Update**: Chunks with same `chunk_id` but different hash
   - **To Delete**: Existing `chunk_id` values not in new chunks
   - **Unchanged**: Chunks with matching `chunk_id` and hash
8. **Execute Operations**:
   - Delete obsolete chunks
   - Embed and upsert new/updated chunks
9. **Return Summary**: Per-file delta summary (added, updated, deleted, unchanged)

**Usage:**

API endpoint:
```bash
# Enable delta mode with ?delta=true query parameter
POST /ingest?delta=true

# Force re-embed all chunks (bypasses hash check)
POST /ingest?delta=true&force=true
```

CLI:
```bash
# Delta-aware ingestion
python -m scripts.ingest_local_docs ingest --delta "docs/*.md"

# Force re-embed
python -m scripts.ingest_local_docs ingest --delta --force "docs/*.md"
```

**Metadata Fields:**
- `doc_id`: Deterministic document ID (e.g., `doc:a7f3e9...`)
- `file_hash`: SHA-256 of file content
- `chunk_id`: Sequential chunk index (0, 1, 2, ...)
- `chunk_hash`: SHA-256 of chunk text
- `chunk_size`: Chunk size used during chunking
- `chunk_overlap`: Chunk overlap used
- `ingest_time`: ISO 8601 timestamp of ingestion
- `file_mtime`: File modification time
- `file_path`: Original file path
- `file_name`: File name

**Payload Indexes:**
- `doc_id` field is indexed for fast filtering and retrieval

**Testing:**
- `tests/test_delta.py`: Delta computation unit tests
- `tests/test_data_loaders.py`: Document loading and chunking tests
- All tests validate deterministic IDs, hash computation, and delta operations

### Vector Store (Qdrant)
- Distance metric: COSINE
- Index type: HNSW (default m=16, ef_construct=100)
- Payload fields stored: `text`, `doc_id`, `chunk_id`, plus all document metadata
- Collection is auto-created if missing via `ensure_collection()`

### Query Classification & Routing

The system supports **query classification** to route queries to optimized retrieval parameters based on query type. This improves precision without significant latency overhead.

**Architecture:**
- **Classification**: Rule-based pattern matching classifier (target: <5ms latency)
- **Entity Extraction**: Optional spaCy-based entity extraction with expansion
- **Routing**: Maps query types to specialized retrieval strategies
- **Fallback**: Uses default strategy if confidence is below threshold

**Query Types:**
- **FACTUAL**: Who/what/when/where questions (top_k=3, diversity=2)
- **ANALYTICAL**: Why/how questions, explanations (top_k=5, diversity=3)
- **PROCEDURAL**: How-to, step-by-step instructions (top_k=4, diversity=1)
- **COMPARATIVE**: Compare/contrast, difference queries (top_k=6, diversity=3)
- **EXPLORATORY**: Broad questions, overviews (top_k=7, diversity=2)

**Configuration:**
```bash
# Enable/disable classification
QUERY_CLASSIFICATION_ENABLED=true

# Classifier type (currently only 'rule' is implemented)
CLASSIFIER_TYPE=rule

# Minimum confidence to use classified strategy (0.0-1.0)
CLASSIFIER_CONFIDENCE_THRESHOLD=0.6

# Entity extraction settings
ENTITY_EXTRACTION_ENABLED=true
ENTITY_BOOST_FACTOR=1.5
ENTITY_EXPANSION_DICT_PATH=.cache/entity_expansions.json
```

**API Usage:**
```bash
# Query with classification (default)
POST /query
{
  "question": "What is machine learning?",
  "enableClassification": true
}

# Disable classification for a specific query
POST /query
{
  "question": "What is machine learning?",
  "enableClassification": false
}

# Manual query type override
POST /query
{
  "question": "What is machine learning?",
  "overrideQueryType": "analytical"
}
```

**Response Metadata:**
```json
{
  "answer": "...",
  "citations": [...],
  "snippets": [...],
  "meta": {
    "queryType": "factual",
    "classificationConfidence": 0.85,
    "entitiesDetected": ["machine learning", "Python"],
    "routingStrategy": {...}  // Only in DEBUG mode
  }
}
```

**Implementation Details:**
- Classification adds <10ms latency (p95 target)
- Rule-based classifier uses pattern matching with heuristics
- Entity extraction uses spaCy's `en_core_web_sm` model (optional)
- Entity expansion supports aliases and acronyms via JSON dictionary
- Routing strategies are defined in `src/query_classification/routing.py`
- All parameters are backward-compatible (classification can be disabled)

**Performance:**
- Classification latency: <10ms (p95)
- Accuracy: >75% (rule-based)
- Entity recall: >80% (when spaCy model available)

**Modules:**
- `src/query_classification/types.py`: Type definitions (QueryType, ClassificationResult, RoutingStrategy)
- `src/query_classification/rule_based.py`: Rule-based classifier
- `src/query_classification/entity_extraction.py`: spaCy-based entity extraction
- `src/query_classification/routing.py`: Routing strategy definitions
- `src/query_classification/router.py`: Main QueryRouter class

### MMR Diversity Control

The system uses **Maximal Marginal Relevance (MMR)** to balance relevance and diversity in retrieved results, preventing redundant chunks from dominating the context window.

**Algorithm:**
```
MMR(d) = λ · sim(q, d) - (1-λ) · max(sim(d, d_i)) for d_i in selected
```
Where:
- `λ` (lambda): Relevance vs diversity trade-off (0.0-1.0)
- `sim(q, d)`: Query-document similarity (from retrieval)
- `max(sim(d, d_i))`: Maximum similarity to already-selected documents

**Diversity Modes:**
- **Document-level** (fast): Cap chunks per document using metadata (~0.1ms)
- **Semantic** (accurate): Full MMR with embedding similarity (~5-10ms)
- **Temporal** (time-aware): Mix recent and historical content (~1ms)
- **Hybrid** (recommended): Document-level filter + semantic MMR (~5-10ms)

**Configuration:**
```bash
# .env settings
MMR_ENABLED=true
MMR_LAMBDA=0.7                    # 0.0=pure diversity, 1.0=pure relevance
DIVERSITY_MODE=hybrid              # document | semantic | temporal | hybrid
DIVERSITY_PER_DOC=2                # Max chunks per document
DIVERSITY_TEMPORAL_ENABLED=false
DIVERSITY_TEMPORAL_RECENT_DAYS=30
```

**API Usage:**
```bash
# Query with MMR enabled (default)
POST /query
{
  "question": "What is machine learning?",
  "mmrEnabled": true,
  "mmrLambda": 0.7,
  "diversityMode": "hybrid"
}

# Disable MMR for a specific query
POST /query
{
  "question": "What is machine learning?",
  "mmrEnabled": false
}
```

**Response Metadata (DEBUG=true):**
```json
{
  "answer": "...",
  "citations": [...],
  "snippets": [...],
  "diversityMetadata": {
    "mode": "hybrid",
    "lambda": 0.7,
    "original_count": 32,
    "after_diversity": 10,
    "latency_ms": 8.5
  }
}
```

**Performance:**
- Latency: <15ms (p95) for 100 candidates
- Redundancy reduction: 30-50% (avg pairwise similarity)
- Relevance drop: <5% (acceptable trade-off)
- Coverage increase: 20-40% more unique documents

**Integration:**
- Applied after initial retrieval (ANN/hybrid)
- Applied before reranking
- Reuses query embeddings from retrieval (no extra cost)
- Gracefully falls back if embeddings unavailable

**Modules:**
- `src/retrieval/diversity.py`: MMR algorithm and diversity strategies
- `src/config/settings.py`: MMR configuration parameters
- `src/pipeline/query_pipeline.py`: Pipeline integration

**Testing:**
- `tests/test_diversity.py`: Unit tests for MMR and diversity modes (32 tests)
- Lambda parameter behavior (0.0, 0.5, 1.0)
- Document diversity capping
- Temporal diversity mixing
- Hybrid mode composition
- Edge cases (empty, single chunk, identical embeddings)

### Knowledge Graph (Neo4j)

The system supports an optional **Neo4j knowledge graph** for entity-based retrieval alongside vector search. This is Phase 1 of a 3-phase integration.

**Architecture:**
- **Entity Extraction**: spaCy-based extraction during ingestion (PERSON, ORG, GPE, PRODUCT, etc.)
- **Graph Schema**: Document → Chunk → Entity with HAS_CHUNK and MENTIONS relationships
- **Bidirectional IDs**: `chunk_uuid` in Neo4j matches Qdrant point ID for cross-database lookups
- **Graceful Degradation**: If Neo4j unavailable, ingestion continues with Qdrant-only mode

**Graph Schema:**
```cypher
(:Document {doc_id, file_name, file_hash, source, ingest_time})
  -[:HAS_CHUNK {position}]->
(:Chunk {chunk_uuid, doc_id, chunk_id, text_preview, chunk_hash})
  -[:MENTIONS {count}]->
(:Entity {name, type, normalized_name})
```

**Configuration:**
```bash
# Enable Neo4j integration
NEO4J_ENABLED=true
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=password
NEO4J_DATABASE=neo4j
NEO4J_MAX_CONNECTION_POOL_SIZE=50
NEO4J_CONNECTION_TIMEOUT=30

# Entity extraction settings
GRAPH_ENTITY_EXTRACTION_ENABLED=true
GRAPH_ENTITY_TYPES=PERSON,ORG,GPE,PRODUCT,EVENT,WORK_OF_ART,LAW,LANGUAGE
GRAPH_CONCEPT_EXTRACTION_ENABLED=false
GRAPH_BATCH_SIZE=500
GRAPH_TEXT_PREVIEW_LENGTH=200
```

**Modules:**
- `src/graph/neo4j_client.py`: Connection management with retry logic
- `src/graph/entity_extractor.py`: spaCy-based entity extraction for ingestion
- `src/graph/graph_builder.py`: Build graph from chunks during ingestion
- `src/graph/schema.py`: Cypher constraints and indexes
- `src/graph/types.py`: Type definitions (ExtractedEntity, ChunkEntities, etc.)

**Docker Setup:**
```bash
cd rag-app/docker
docker-compose up -d neo4j
# Neo4j Browser: http://localhost:7474
# Default credentials: neo4j / password123
```

**Useful Cypher Queries:**
```cypher
-- Find chunks mentioning an entity
MATCH (c:Chunk)-[:MENTIONS]->(e:Entity {name: "Steve Jobs"})
RETURN c.chunk_uuid, c.text_preview

-- Find all entities in a document
MATCH (d:Document {doc_id: $doc_id})-[:HAS_CHUNK]->(c)-[:MENTIONS]->(e)
RETURN DISTINCT e.name, e.type

-- Count nodes by type
MATCH (n) RETURN labels(n) as type, count(*) as count
```

**Testing:**
- `tests/test_graph_entity_extractor.py`: Entity extraction unit tests
- `tests/test_graph_builder.py`: Graph builder unit tests (mocked Neo4j)

### Retrieval
- Default `top_k=5` (or overridden by classification routing)
- Optional filters using Qdrant filter syntax
- Optional reranking with Cohere/Jina/Voyage
- Returns `RetrievedChunk` objects with `id`, `text`, `score`, `metadata`

### Prompting
- System prompt enforces grounding: "Use only the provided context"
- Requests citations in format: `[doc_id:chunk_id]`
- Context block built from retrieved chunks
- Returns answer with structured citations

### Error Handling
- Custom exceptions: `IngestPipelineError`, `QueryPipelineError`, `VectorStoreError`, `VectorStoreConnectionError`
- FastAPI endpoints return appropriate HTTP status codes (400, 500, 503)
- Frontend shows toast notifications for errors

## Testing Strategy

- `tests/test_ingest.py`: Unit tests for ingestion pipeline
- `tests/test_query.py`: Query pipeline tests
- `tests/test_retrieval_quality.py`: Retrieval quality assertions
- `tests/test_vectorstore.py`: Qdrant operations
- `tests/test_api.py`: FastAPI endpoint tests
- Use pytest fixtures to mock embeddings and vector stores
- Integration tests assume Qdrant is running locally

## Type System

### Python Type Hints
- Extensive use of `from __future__ import annotations`
- Protocol classes define interfaces (e.g., `Embeddings`, `LLM`)
- Pydantic models for API schemas with camelCase aliases
- TypedDict for internal data structures

### TypeScript Types
- Defined in `web/src/lib/types.ts`
- Mirror backend Pydantic schemas exactly
- Use camelCase consistently in frontend

## Module Instantiation Pattern

Embeddings and LLM providers are instantiated via factory functions:
- `ingest_pipeline._instantiate_embeddings(provider)` → returns `Embeddings` instance
- Similar pattern in `query_pipeline` for LLM providers

This allows runtime selection of providers based on config without tight coupling.

## Web Connectors

### Wikipedia Connector with Recursive Crawling

The system supports ingesting Wikipedia articles with optional recursive link crawling to build knowledge graphs.

**Architecture:**
- **WikipediaConnector** (`src/connectors/wikipedia/connector.py`): Fetches articles via Wikipedia API, supports both wikitext and HTML extraction
- **WikipediaLinkExtractor** (`src/connectors/wikipedia/link_extractor.py`): Extracts internal Wikipedia links from article HTML
- **RecursiveWikipediaCrawler** (`src/connectors/wikipedia/recursive_crawler.py`): Orchestrates recursive crawling with depth control

**Features:**
- **Depth Control**: Configure recursion depth (0-3 levels)
- **Link Selection Strategies**: "first" (article order), "random", or "relevance"
- **Page Limits**: Set maximum total pages to crawl (prevents runaway crawls)
- **Exclude Patterns**: Filter out unwanted page types (List of, Category:, Template:, etc.)
- **Rate Limiting**: Configurable delay between requests (50-1000ms)
- **Crawl Metadata**: Track crawl session, depth, link path, timestamps

**Parameters:**
- `recursiveDepth` (default: 0): Max recursion depth (0 = single page, 1-3 = recursive)
- `maxLinksPerPage` (default: 10): Max links to extract per page (1-20)
- `linkSelectionStrategy` (default: "first"): Link selection strategy
- `totalPageLimit` (default: 50): Max total pages to crawl (1-100)
- `excludePatterns` (default: `["List of", "Category:", "Template:"]`): Page patterns to exclude
- `rateLimitDelayMs` (default: 100): Delay between requests in milliseconds (50-1000)

**Usage Examples:**

```bash
# Single page (backward compatible)
curl -X POST http://localhost:8000/ingest/wikipedia \
  -H "Content-Type: application/json" \
  -d '{"titles": ["Machine learning"]}'

# Recursive crawl (depth=1, fetch up to 5 linked pages per page)
curl -X POST http://localhost:8000/ingest/wikipedia \
  -H "Content-Type: application/json" \
  -d '{
    "titles": ["Machine learning"],
    "recursiveDepth": 1,
    "maxLinksPerPage": 5,
    "totalPageLimit": 20
  }'

# Recursive crawl (depth=2, random link selection)
curl -X POST http://localhost:8000/ingest/wikipedia \
  -H "Content-Type: application/json" \
  -d '{
    "titles": ["Python (programming language)"],
    "recursiveDepth": 2,
    "maxLinksPerPage": 3,
    "linkSelectionStrategy": "random",
    "totalPageLimit": 15,
    "excludePatterns": ["List of", "Category:", "Index"]
  }'
```

**Crawl Metadata:**

Each crawled document includes:
- `crawl_session_id`: UUID for the crawl session
- `crawl_depth`: Depth level (0 = root, 1 = first level, etc.)
- `is_root_page`: Boolean indicating if this is the starting page
- `source_page_title`: Title of the page that linked to this page
- `link_path`: Comma-separated path from root to current page
- `crawl_timestamp`: ISO 8601 timestamp of when the page was crawled

**Implementation Notes:**
- Link extraction uses BeautifulSoup to parse HTML and extract `/wiki/` links
- Excludes navigation elements (infoboxes, navboxes, TOC, sidebars)
- Circular reference detection via visited set
- Rate limiter respects Wikipedia's API guidelines
- HTML fetching is optional and only enabled for recursive crawls

## Adding New Features

### New Embedding Provider
1. Create `src/embeddings/new_provider.py` implementing `Embeddings` protocol
2. Add to factory in `ingest_pipeline._instantiate_embeddings()`
3. Add API key to `.env.example`

### New LLM Provider
1. Create `src/llm/new_llm.py` implementing `LLM` protocol
2. Add to factory in `query_pipeline`
3. Add config to settings

### New Reranking Provider
1. Add to `src/retrieval/hybrid.py` reranker factory
2. Update config and `.env.example`

## Workflow Overview

This project follows a **GitHub-first development workflow**. All new work begins as a GitHub issue, which serves as the source of truth for requirements and specifications.

### Process Steps

1. **Create GitHub Issue**
   - Create a new issue with a clear, concise title
   - Use the issue template (see below) to provide context, requirements, and acceptance criteria
   - Add appropriate labels: `area/frontend`, `area/backend`, `area/infra`, `type/feature`, `type/bug`, `type/chore`
   - Add label `status/ready` when the issue is ready for implementation

2. **Claude Code Reads Issue & Plans**
   - Claude Code fetches the issue using GitHub search (by title, label, or issue number)
   - Parses requirements and acceptance criteria
   - Creates a step-by-step implementation plan
   - Posts plan as a comment on the issue: "Plan created with tasks: [list]"

3. **Implement in Feature Branch**
   - Create feature branch referencing the issue: `feature/<short-issue-slug>-<issue-number>`
   - Make commits with conventional commit format
   - Include issue number in commits: `feat(web): add rerank badges (#123)`

4. **Open Pull Request**
   - Push feature branch to remote
   - Create PR with title: `feat(scope): summary`
   - Use PR template (see below) with implementation summary and checklist
   - Auto-link to issue using `Fixes #<issue-number>` or `Closes #<issue-number>` in PR description

5. **Review & Merge**
   - Request review from team
   - Iterate on feedback
   - Ensure all CI checks pass (build, tests, linting)
   - Squash merge when approved
   - Issue is automatically closed when PR merges

6. **Post-Merge**
   - Verify issue is closed
   - Update documentation if needed (CLAUDE.md, README)
   - Tag release if applicable

### Local State Files (Optional)

While GitHub issues are the primary source of truth, you may optionally maintain local markdown files in `state/` for:
- Detailed design documents that are too large for GitHub issues
- End-of-day summary documents
- Architecture decision records (ADRs)
- Migration guides

**Note:** When Claude Code is asked to implement a feature, it should always check for an existing GitHub issue first. If no issue exists, Claude Code should ask the user whether to create one or use a local state file.

## GitHub Issue Template

When creating issues, use this structure:

### Title Format
```
[Area] Short requirement summary
```
Examples:
- `[Frontend] Add rerank score badges to chat messages`
- `[Backend] Implement document versioning in Qdrant`
- `[Infra] Add Docker Compose service for Redis`

### Labels
- **Area**: `area/frontend`, `area/backend`, `area/infra`, `area/docs`
- **Type**: `type/feature`, `type/bug`, `type/chore`, `type/enhancement`
- **Status**: `status/ready`, `status/in-progress`, `status/blocked`
- **Priority**: `priority/high`, `priority/medium`, `priority/low`

### Issue Body Template

```markdown
## Context
[Why is this needed? What problem does it solve?]

## Requirements
[What needs to be built or changed?]
- Requirement 1
- Requirement 2
- Requirement 3

## Out of Scope
[What is explicitly NOT included in this issue?]
- Out of scope item 1
- Out of scope item 2

## Acceptance Criteria
[How will we know this is complete? Measurable criteria.]
- [ ] Criterion 1: Specific, testable condition
- [ ] Criterion 2: Specific, testable condition
- [ ] Criterion 3: Specific, testable condition

## Test Plan
[How should this be tested?]
- [ ] Unit tests added for X
- [ ] Integration tests cover Y
- [ ] Manual testing: steps to verify

## Impact & Risk
**Impact**: [High/Medium/Low - who/what is affected?]
**Risk**: [High/Medium/Low - what could go wrong?]
**Rollback Plan**: [How to revert if needed]

## Links & References
- Related issue: #123
- Design doc: [link to state/ file if applicable]
- External reference: [link]
```

### Example Issue

```markdown
Title: [Frontend] Display rerank scores in chat messages

Labels: area/frontend, type/feature, priority/medium

## Context
Users need visibility into which results were reranked and their scores to understand result quality.

## Requirements
- Display rerank badge on messages that were reranked
- Show rerank score on hover or click
- Add visual indicator (icon/color) for reranked results

## Out of Scope
- Backend changes to rerank logic
- Rerank provider configuration UI

## Acceptance Criteria
- [ ] Reranked messages display a badge/icon
- [ ] Hovering badge shows numeric rerank score
- [ ] Visual design matches existing UI patterns
- [ ] Works with all rerank providers (Cohere, Jina, Voyage)

## Test Plan
- [ ] Unit tests for badge component
- [ ] Manual testing with all rerank providers enabled

## Impact & Risk
**Impact**: Medium - improves UX, no breaking changes
**Risk**: Low - purely additive frontend change
**Rollback Plan**: Revert PR

## Links & References
- Related: #45 (Rerank provider support)
```

## How Claude Code Pulls Specs

When Claude Code is asked to implement a feature:

1. **Locate Repository Info**
   - Determine repo owner/name from git remote (e.g., `sshibani/rag-sample`)
   - Use `gh` CLI to interact with GitHub API

2. **Find the Issue**
   - Search by issue number: `gh issue view <number>`
   - Search by title: `gh issue list --search "title keywords"`
   - Search by label: `gh issue list --label "status/ready"`
   - Parse issue body, extract requirements and acceptance criteria

3. **Create Implementation Plan**
   - Analyze requirements and break into tasks
   - Consider dependencies, technical approach
   - Post plan as comment on issue:
     ```bash
     gh issue comment <number> --body "## Implementation Plan

     1. Task 1
     2. Task 2
     3. Task 3

     Estimated effort: X hours"
     ```

4. **Track Progress**
   - Update issue with progress comments
   - Reference issue in all commits: `feat: implement X (#123)`
   - Link PR to issue: `Fixes #123` in PR description

5. **Close on Completion**
   - PR merge automatically closes linked issue
   - Final comment summarizes implementation

## Tooling Instructions for Claude Code

**When asked to implement a feature or fix:**

1. **Check for Existing Issue**
   ```bash
   # Search for related issues
   gh issue list --search "keyword" --label "status/ready"

   # View specific issue
   gh issue view 123
   ```

2. **If No Issue Exists**
   - Ask user: "Should I create a GitHub issue for this, or use a local state file?"
   - If GitHub: Create issue with template
     ```bash
     gh issue create --title "[Area] Title" --body "$(cat issue-template.md)" --label "area/X,type/feature"
     ```
   - If local: Create `state/YYYY-MM-DD-short-desc.md`

3. **Read Issue Spec**
   - Use `gh issue view <number>` to fetch full issue body
   - Parse markdown to extract:
     - Requirements
     - Acceptance criteria
     - Test plan
     - Out of scope items

4. **Create Implementation Plan**
   - Post plan as issue comment before coding
   - Get user approval if plan is complex

5. **Implement with Branch**
   - Create feature branch: `feature/<slug>-<issue-number>`
   - Make commits referencing issue
   - Push and create PR linking to issue

6. **Never Start Without Spec**
   - If user says "implement X" but no issue exists, ask to create one first
   - GitHub issues provide: traceability, discussion, project management integration

## Fallback: Local State Files

If GitHub is unavailable or the user prefers local files:

1. **Create Local Spec**
   - File: `state/req-YYYY-MM-DD-short-description.md`
   - Use similar template structure as GitHub issues
   - Include: Context, Requirements, Acceptance Criteria, Test Plan

2. **Track Locally**
   - Move to `state/completed/` when done
   - Reference in commit messages: `feat: implement X (state/req-2025-11-07-X.md)`

3. **Prompt for GitHub Migration**
   - After completion, ask: "Should I create a GitHub issue to track this work retroactively?"
   - Helps maintain centralized project history

4. **When to Use Local Files**
   - GitHub API unavailable
   - Private/sensitive work not ready for team visibility
   - Rapid prototyping before formalizing requirements
   - Detailed design docs that supplement GitHub issues

## Git Workflow

This project follows a feature-branch workflow with PR-based reviews and squash merging.

### Branch Strategy

For each GitHub issue implementation:

1. **Create Feature Branch**
   ```bash
   # Branch naming: feature/<short-issue-slug>-<issue-number>
   git checkout -b feature/admin-controls-42
   ```

2. **Commit Changes to Branch**
   - Make regular commits as you implement
   - Use conventional commit format
   - **Always include issue number in commits**
   ```bash
   git add .
   git commit -m "feat(web): add admin stats component (#42)"
   git commit -m "feat(web): add admin actions with confirmations (#42)"
   git commit -m "feat(web): integrate admin components into Settings page (#42)"
   ```

3. **Push Branch to Remote**
   ```bash
   git push -u origin feature/admin-controls-42
   ```

4. **Create Pull Request**
   - Use GitHub CLI or web interface
   - **Auto-link to issue** using `Fixes #<issue-number>` or `Closes #<issue-number>`
   ```bash
   gh pr create --title "feat(web): Admin controls for datastore management" \
     --body "Fixes #42"
   ```

   **PR Description Template**:
   ```markdown
   Fixes #<issue-number>

   ## Summary
   [1-2 sentence description of what this PR does]

   ## Scope of Change
   - [ ] Backend changes
   - [ ] Frontend changes
   - [ ] Database/infrastructure changes
   - [ ] API changes (breaking/non-breaking)

   ## Implementation Details
   ### What Was Implemented
   - Feature/fix 1 with rationale
   - Feature/fix 2 with rationale
   - Feature/fix 3 with rationale

   ### Files Changed
   **Created (N files)**
   - `path/to/new/file.ts` - Purpose and description

   **Modified (N files)**
   - `path/to/file.ts` - What changed and why

   ### Design Decisions
   1. **Decision**: Why this approach was chosen
   2. **Alternative Considered**: Why it was rejected

   ## Testing
   - [ ] Unit tests added/updated
   - [ ] Integration tests added/updated
   - [ ] Manual testing performed
   - [ ] All tests pass locally
   - [ ] Build succeeds without errors

   ## Screenshots / Logs
   [If applicable, add screenshots or relevant logs]

   ## Breaking Changes
   [List any breaking changes, or write "None"]

   ## Rollback Plan
   [How to revert this change if needed]

   ## Acceptance Criteria
   (From issue #<issue-number>)
   - [ ] Criterion 1 met
   - [ ] Criterion 2 met
   - [ ] Criterion 3 met
   ```

5. **Review and Validation**

   Before merging, verify all conditions are met:

   **Functional Criteria** (from GitHub issue):
   - All acceptance criteria completed
   - Manual testing confirms expected behavior
   - Edge cases handled
   - Error states tested

   **Technical Criteria**:
   - [ ] Build passes (`npm run build` for frontend, no import errors for backend)
   - [ ] Tests pass (`.venv/bin/python -m pytest` for backend, `npm test` for frontend if applicable)
   - [ ] Linting passes (`ruff check` for backend, `npm run lint` for frontend)
   - [ ] Type checking passes (`mypy src/` for backend, TypeScript compilation for frontend)
   - [ ] No console errors or warnings
   - [ ] Code follows project conventions
   - [ ] Environment variables documented in `.env.example`
   - [ ] API changes documented in CLAUDE.md
   - [ ] PR description includes implementation summary
   - [ ] All acceptance criteria from issue are checked off

6. **Squash Merge**

   Once all criteria are met:
   ```bash
   # Using GitHub CLI
   gh pr merge --squash --delete-branch

   # Or via GitHub web interface:
   # - Select "Squash and merge"
   # - Edit squash commit message to summarize the feature
   # - Confirm merge
   # - Delete branch after merge
   ```

   **Squash Commit Message Format**:
   ```
   feat(scope): Add admin controls for datastore management (#PR_NUMBER)

   Fixes #42

   - Add AdminStats component with collection overview
   - Add AdminActions with flush/recreate/delete operations
   - Add AdminDebugSearch for vector query testing
   - Add AdminDocsBrowser with pagination
   - Create 9 admin API proxy routes
   - Update Settings page with admin integration

   All acceptance criteria met.
   Build and tests passing.
   ```

7. **Post-Merge Actions**

   After PR is merged:
   - [ ] Verify issue is automatically closed
   - [ ] Update CLAUDE.md if API or architecture changed
   - [ ] Update README if user-facing features added
   - [ ] Tag release if applicable (`git tag v1.2.3`)
   - [ ] Clean up local branch: `git branch -d feature/admin-controls-42`
   - [ ] Pull latest main: `git checkout main && git pull`

### Branch Naming Conventions

- **Features**: `feature/<short-slug>-<issue-number>` (e.g., `feature/admin-controls-42`)
- **Bugfixes**: `fix/<short-slug>-<issue-number>` (e.g., `fix/uuid-format-43`)
- **Hotfixes**: `hotfix/<critical-issue>-<issue-number>` (e.g., `hotfix/auth-bypass-44`)
- **Refactoring**: `refactor/<component>-<issue-number>` (e.g., `refactor/query-pipeline-45`)
- **Documentation**: `docs/<topic>-<issue-number>` (e.g., `docs/api-reference-46`)
- **Chores**: `chore/<task>-<issue-number>` (e.g., `chore/upgrade-deps-47`)

**Always include the issue number** to maintain traceability.

### Commit Message Guidelines

Follow conventional commits format with **scope and issue number**:

- `feat(scope):` New feature
- `fix(scope):` Bug fix
- `refactor(scope):` Code refactoring
- `docs(scope):` Documentation changes
- `test(scope):` Test additions or modifications
- `chore(scope):` Build process or auxiliary tool changes
- `style(scope):` Code style changes (formatting, etc.)

**Format**: `type(scope): description (#issue-number)`

**Common scopes**:
- `web` - Frontend changes
- `api` - Backend API changes
- `core` - Core library/logic changes
- `infra` - Infrastructure/deployment changes
- `deps` - Dependency updates

Examples:
```bash
git commit -m "feat(web): add admin debug search component (#42)"
git commit -m "fix(core): resolve UUID format error in Qdrant upsert (#43)"
git commit -m "refactor(web): extract confirmation dialog to reusable component (#44)"
git commit -m "docs(api): update API endpoints in CLAUDE.md (#45)"
git commit -m "test(api): add integration tests for admin endpoints (#42)"
git commit -m "chore(deps): upgrade Qdrant client to v1.8 (#46)"
```

**Important**: Always include the issue number `(#N)` at the end of the commit message.

### Merge Strategy Rationale

**Why Squash Merge?**

1. **Clean History**: Keeps main branch history focused on features, not implementation details
2. **Atomic Changes**: Each merged PR represents one complete feature/fix
3. **Easy Revert**: Can revert entire features with single commit
4. **Readable Log**: `git log` shows feature-level changes, not work-in-progress commits
5. **Issue Traceability**: Squash commit message links directly to GitHub issue via `Fixes #N`
6. **Automatic Closure**: Using `Fixes #N` in squash commit automatically closes the issue

**When NOT to Squash**:
- Large features that benefit from preserving intermediate milestones
- Multiple collaborators where attribution is important
- When commit history provides valuable context (discuss in PR)
- Security patches where audit trail is critical

### Example Full Workflow

```bash
# 1. Check for GitHub issue (or create one)
gh issue list --label "status/ready"
gh issue view 42  # Read the issue spec

# 2. Post implementation plan as comment
gh issue comment 42 --body "## Implementation Plan
1. Add admin components
2. Add API proxy routes
3. Integrate into Settings page
Estimated: 3 hours"

# 3. Create feature branch
git checkout main
git pull origin main
git checkout -b feature/admin-controls-42

# 4. Implement feature with commits (include issue number)
git add web/src/components/admin/
git commit -m "feat(web): add admin components (#42)"

git add web/src/app/api/admin/
git commit -m "feat(web): add admin API proxy routes (#42)"

git add web/src/app/settings/page.tsx
git commit -m "feat(web): integrate admin controls into Settings page (#42)"

# 5. Run validation
cd web && npm run build && npm run lint
cd ../rag-app && .venv/bin/python -m pytest && ruff check src/

# 6. Update documentation if needed
git add CLAUDE.md
git commit -m "docs(api): add admin endpoints to CLAUDE.md (#42)"

# 7. Push and create PR (auto-link to issue)
git push -u origin feature/admin-controls-42
gh pr create \
  --title "feat(web): Admin controls for datastore management" \
  --body "Fixes #42

## Summary
Adds admin controls to Settings page for managing Qdrant datastore.

## Implementation Details
- AdminStats component shows collection overview
- AdminActions provides flush/recreate/delete operations
- AdminDebugSearch enables vector query testing
- 9 new API proxy routes

## Testing
- [x] Build passes
- [x] Linting passes
- [x] Manual testing performed

## Acceptance Criteria
- [x] All criteria from issue #42 met"

# 8. After review approval, squash merge
gh pr merge --squash --delete-branch

# 9. Verify issue closed and clean up
gh issue view 42  # Should show "Closed"
git checkout main
git pull origin main
git branch -d feature/admin-controls-42
```

### PR Review Checklist

Use this checklist when reviewing PRs:

**Issue Linkage**
- [ ] PR is linked to issue via `Fixes #N` or `Closes #N`
- [ ] PR title follows convention: `type(scope): description`
- [ ] All commits reference issue number `(#N)`
- [ ] All acceptance criteria from issue are addressed

**Code Quality**
- [ ] Code is readable and well-structured
- [ ] Functions/components have single responsibility
- [ ] No unnecessary complexity
- [ ] Error handling is appropriate
- [ ] Security considerations addressed (no exposed secrets, proper validation)

**Testing**
- [ ] Tests added for new functionality
- [ ] Edge cases covered
- [ ] All tests pass locally and in CI
- [ ] Manual testing performed and documented in PR

**Documentation**
- [ ] CLAUDE.md updated if needed (API changes, architecture, workflow)
- [ ] API changes documented
- [ ] Environment variables in `.env.example`
- [ ] PR description includes implementation summary
- [ ] README updated if user-facing features added

**Integration**
- [ ] No merge conflicts
- [ ] Builds successfully
- [ ] No breaking changes (or clearly documented)
- [ ] Backend and frontend in sync
- [ ] Dependencies updated if needed

## Important Notes

- All FastAPI imports use absolute imports (e.g., `from api.schemas import ...`)
- Run FastAPI from `rag-app/` directory so module paths resolve correctly
- Frontend proxy routes keep credentials server-side (never expose API keys to browser)
- Qdrant REST port is 6333, gRPC is 6334 (configurable via QDRANT_MODE)
- Chunk IDs are deterministic UUIDs (v5) for Qdrant compatibility; same doc+chunk always produces same UUID
- **Package Manager**: Use `uv` for Python dependencies (not pip)
- memorize correct test paths