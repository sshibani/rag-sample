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
