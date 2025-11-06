# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a Retrieval-Augmented Generation (RAG) system with two main components:
- **Backend** (`rag-app/`): Python/FastAPI application using Qdrant vector database
- **Frontend** (`web/`): Next.js 14 web interface with TypeScript and Tailwind CSS

The system allows users to upload documents, embed them into a vector store, and query the knowledge base using LLMs with retrieved context.

## Architecture

### Backend Flow
1. **Ingestion**: Document → Load → Preprocess → Chunk → Embed → Upsert to Qdrant
2. **Query**: Question → Embed → Retrieve → (Optional Rerank) → Build Prompt → LLM Generate → Return Answer with Citations

### Key Backend Modules
- `src/data/`: Document loaders, chunkers, preprocessors
- `src/embeddings/`: Embedding providers (OpenAI, HuggingFace)
- `src/vectorstore/`: Qdrant client wrapper
- `src/retrieval/`: Retrieval and reranking logic
- `src/llm/`: LLM providers (OpenAI, Mistral)
- `src/pipeline/`: End-to-end ingest and query pipelines
- `src/api/`: FastAPI server and schemas
- `src/prompting/`: Prompt templates and builders for grounded QA

### Frontend Architecture
- Next.js App Router with TypeScript
- Proxy routes in `src/app/api/*` forward to FastAPI backend (avoids CORS)
- Components: `Uploader`, `Chat`, `ChatMessage`, `Snippet`, `SourceBadge`, `Toast`
- Browser never communicates directly with FastAPI or Qdrant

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
pytest                    # Run all tests
pytest tests/test_ingest.py  # Run specific test file
pytest -v                 # Verbose output
pytest -k "test_name"     # Run tests matching pattern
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

### Vector Store (Qdrant)
- Distance metric: COSINE
- Index type: HNSW (default m=16, ef_construct=100)
- Payload fields stored: `text`, `doc_id`, `chunk_id`, plus all document metadata
- Collection is auto-created if missing via `ensure_collection()`

### Retrieval
- Default `top_k=5`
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

## State Directory Workflow

This project uses a structured workflow for managing requirements and implementation tracking.

### Directory Structure

```
state/
├── completed/                    # Completed requirements with timestamps
│   ├── req-YYYY-MM-DD-*.md
│   └── ...
├── pending/                      # Active requirements (if any)
│   └── req-YYYY-MM-DD-*.md
├── YYYY-MM-DD-final-state.md    # End-of-day summary documents
└── requirements-template.md      # Template for new requirements
```

### Requirement Lifecycle

#### 1. Creating a New Requirement

Create a new requirement file in `state/` with naming convention:
```
req-YYYY-MM-DD-short-description.md
```

Example: `req-2025-11-06-ui-left-nav.md`

Use the template structure:
- **Date Created**: Creation timestamp
- **Status**: 🚧 IN PROGRESS | ✅ COMPLETED
- **Priority**: High | Medium | Low
- **Estimated Effort**: Time estimate
- **Goal**: Clear objective statement
- **Scope**: What's included/excluded
- **Dependencies**: Upstream/downstream requirements
- **Acceptance Criteria**: Measurable completion criteria

#### 2. Working on a Requirement

While implementing:
- Keep status as `🚧 IN PROGRESS`
- Update the file with implementation notes as you work
- Track files created/modified
- Document design decisions and technical choices

#### 3. Completing a Requirement

When implementation is complete:

1. **Update Status Fields**:
   ```markdown
   **Status:** ✅ COMPLETED
   **Actual Effort:** ~X hours
   **Implemented:** YYYY-MM-DD
   **Implementation Time:** HH:MM - HH:MM UTC
   ```

2. **Add Implementation Summary Section**:
   ```markdown
   ## Implementation Summary

   **Completed on:** Month Day, Year

   ### What Was Implemented
   ✅ Feature 1 description
   ✅ Feature 2 description

   ### Files Created (N new)
   1. path/to/file.ext — Line count, description

   ### Files Modified (N)
   1. path/to/file.ext — Changes made (X lines added)

   ### Build Status
   ✅ All tests passing / Build successful

   ### Testing Performed
   ✅ Test type performed

   ### Design Decisions
   **1. Decision Name**
   - Details
   - Rationale
   ```

3. **Move to Completed Directory**:
   ```bash
   mv state/req-YYYY-MM-DD-*.md state/completed/
   ```

4. **Update End-of-Day State Document**:
   - If doesn't exist, create `state/YYYY-MM-DD-final-state.md`
   - Add completed requirement to the summary
   - Update overall project status

#### 4. Timestamp Format

All timestamps should use:
- **Date**: `YYYY-MM-DD` format (e.g., `2025-11-06`)
- **Time**: `HH:MM - HH:MM UTC` format when specific times needed
- **Completed on**: Human-readable format (e.g., "November 6, 2025")

### Example Completed Requirement Header

```markdown
# Requirement: Display Rerank Metadata in Chat UI

**Date Created:** 2025-11-06
**Status:** ✅ COMPLETED
**Priority:** Medium
**Estimated Effort:** 2-3 hours
**Actual Effort:** ~2 hours
**Implemented:** 2025-11-06
**Implementation Time:** 19:30 - 21:30 UTC

---

## Implementation Summary

**Completed on:** November 6, 2025

### What Was Implemented
...
```

### Daily State Documents

At the end of each significant work session, create or update `state/YYYY-MM-DD-final-state.md` with:

- **Executive Summary**: Overview of what was accomplished
- **Implementation Summary**: Detailed breakdown of each completed requirement
- **Complete File Inventory**: All files created/modified
- **Architecture Overview**: System architecture and stack
- **Testing Status**: Build and test results
- **Completed Requirements**: List with checkmarks
- **Known Limitations**: Current constraints
- **Future Enhancements**: Planned improvements
- **Summary Statistics**: Total files changed, lines of code, effort

This provides a comprehensive snapshot for context restoration and project status tracking.

### Benefits of This Workflow

1. **Context Preservation**: Detailed implementation history for AI assistants
2. **Progress Tracking**: Clear view of what's done vs. pending
3. **Knowledge Base**: Design decisions and rationale documented
4. **Onboarding**: New developers can understand the evolution
5. **Debugging**: Trace when and why changes were made

## Git Workflow

This project follows a feature-branch workflow with PR-based reviews and squash merging.

### Branch Strategy

For each requirement implementation:

1. **Create Feature Branch**
   ```bash
   # Branch naming: feature/req-YYYY-MM-DD-short-description
   git checkout -b feature/req-2025-11-06-admin-controls
   ```

2. **Commit Changes to Branch**
   - Make regular commits as you implement
   - Use descriptive commit messages
   - Reference requirement file in commits
   ```bash
   git add .
   git commit -m "Add admin stats component for req-2025-11-06-admin-controls"
   git commit -m "Add admin actions with confirmations"
   git commit -m "Integrate admin components into Settings page"
   ```

3. **Push Branch to Remote**
   ```bash
   git push -u origin feature/req-2025-11-06-admin-controls
   ```

4. **Create Pull Request**
   - Use GitHub CLI or web interface
   ```bash
   gh pr create --title "Feature: Admin Controls for Datastore" \
     --body "$(cat state/req-2025-11-06-admin-controls.md)"
   ```

   **PR Description Template**:
   ```markdown
   ## Requirement
   Implements: `state/req-2025-11-06-admin-controls.md`

   ## Summary
   [Brief description of changes]

   ## Changes
   - [ ] Backend changes
   - [ ] Frontend changes
   - [ ] Tests added/updated
   - [ ] Documentation updated

   ## Testing
   - [ ] All tests pass
   - [ ] Build succeeds
   - [ ] Manual testing performed

   ## Acceptance Criteria
   - [ ] Criterion 1 met
   - [ ] Criterion 2 met

   ## Screenshots/Demo
   [If applicable]
   ```

5. **Review and Validation**

   Before merging, verify all conditions are met:

   **Functional Criteria** (from requirement file):
   - All acceptance criteria completed
   - Manual testing confirms expected behavior
   - Edge cases handled
   - Error states tested

   **Technical Criteria**:
   - [ ] Build passes (`npm run build` for frontend, no import errors for backend)
   - [ ] Tests pass (`pytest` for backend, `npm test` for frontend if applicable)
   - [ ] Linting passes (`ruff check` for backend, `npm run lint` for frontend)
   - [ ] Type checking passes (`mypy src/` for backend, TypeScript compilation for frontend)
   - [ ] No console errors or warnings
   - [ ] Code follows project conventions
   - [ ] Environment variables documented in `.env.example`
   - [ ] API changes documented in CLAUDE.md
   - [ ] Requirement file updated with implementation summary
   - [ ] Requirement file moved to `state/completed/`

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
   feat: Add admin controls for datastore management (#PR_NUMBER)

   Implements state/req-2025-11-06-admin-controls.md

   - Add AdminStats component with collection overview
   - Add AdminActions with flush/recreate/delete operations
   - Add AdminDebugSearch for vector query testing
   - Add AdminDocsBrowser with pagination
   - Create 9 admin API proxy routes
   - Update Settings page with admin integration

   All acceptance criteria met.
   Build and tests passing.
   ```

### Branch Naming Conventions

- **Features**: `feature/req-YYYY-MM-DD-description` or `feature/description`
- **Bugfixes**: `fix/issue-description` or `fix/bug-description`
- **Hotfixes**: `hotfix/critical-issue`
- **Refactoring**: `refactor/component-name`
- **Documentation**: `docs/topic`

### Commit Message Guidelines

Follow conventional commits format:

- `feat:` New feature
- `fix:` Bug fix
- `refactor:` Code refactoring
- `docs:` Documentation changes
- `test:` Test additions or modifications
- `chore:` Build process or auxiliary tool changes
- `style:` Code style changes (formatting, etc.)

Examples:
```bash
git commit -m "feat: add admin debug search component"
git commit -m "fix: resolve UUID format error in Qdrant upsert"
git commit -m "refactor: extract confirmation dialog to reusable component"
git commit -m "docs: update API endpoints in CLAUDE.md"
git commit -m "test: add integration tests for admin endpoints"
```

### Merge Strategy Rationale

**Why Squash Merge?**

1. **Clean History**: Keeps main branch history focused on features, not implementation details
2. **Atomic Changes**: Each merged PR represents one complete feature/fix
3. **Easy Revert**: Can revert entire features with single commit
4. **Readable Log**: `git log` shows feature-level changes, not work-in-progress commits
5. **Requirement Traceability**: Squash commit message links directly to requirement file

**When NOT to Squash**:
- Large features that benefit from preserving intermediate milestones
- Multiple collaborators where attribution is important
- When commit history provides valuable context (discuss in PR)

### Example Full Workflow

```bash
# 1. Start new requirement
git checkout main
git pull origin main
git checkout -b feature/req-2025-11-06-admin-controls

# 2. Implement feature with commits
git add web/src/components/admin/
git commit -m "feat: add admin components"

git add web/src/app/api/admin/
git commit -m "feat: add admin API proxy routes"

git add web/src/app/settings/page.tsx
git commit -m "feat: integrate admin controls into Settings page"

# 3. Run validation
cd web && npm run build && npm run lint
cd ../rag-app && pytest && ruff check src/

# 4. Update requirement file
git add state/req-2025-11-06-admin-controls.md
git commit -m "docs: complete requirement implementation summary"

git add state/completed/
git commit -m "docs: move requirement to completed"

# 5. Push and create PR
git push -u origin feature/req-2025-11-06-admin-controls
gh pr create --title "Feature: Admin Controls for Datastore" --fill

# 6. After review approval, squash merge
gh pr merge --squash --delete-branch

# 7. Clean up local branch
git checkout main
git pull origin main
git branch -d feature/req-2025-11-06-admin-controls
```

### PR Review Checklist

Use this checklist when reviewing PRs:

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

**Documentation**
- [ ] CLAUDE.md updated if needed
- [ ] API changes documented
- [ ] Environment variables in `.env.example`
- [ ] Requirement file has implementation summary

**Integration**
- [ ] No merge conflicts
- [ ] Builds successfully
- [ ] No breaking changes to existing features
- [ ] Backend and frontend in sync

## Important Notes

- All FastAPI imports use absolute imports (e.g., `from api.schemas import ...`)
- Run FastAPI from `rag-app/` directory so module paths resolve correctly
- Frontend proxy routes keep credentials server-side (never expose API keys to browser)
- Qdrant REST port is 6333, gRPC is 6334 (configurable via QDRANT_MODE)
- Chunk IDs are deterministic UUIDs (v5) for Qdrant compatibility; same doc+chunk always produces same UUID
- **Package Manager**: Use `uv` for Python dependencies (not pip)
