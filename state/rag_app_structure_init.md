## RAG Application Structure (Local Vector DB: Qdrant)

This document outlines the architecture, modules, interfaces, and scaffolding for generating a Retrieval-Augmented Generation system using a local Qdrant instance (gRPC 6333). It targets code generation and implementation by a coding agent.

## Overview

* Stack
    * Language: Python 3.10+
    * Vector DB: Qdrant (local Docker, gRPC 6333)
    * Embeddings: OpenAI or alternative (pluggable)
    * Orchestration: Minimal, modular services
    * API: FastAPI (optional)
* Core flow
    * Ingest → Chunk → Embed → Upsert
    * Query → Retrieve → Rerank (optional) → Prompt → Generate → Cite

## Directory Structure

```
rag-app/
    README.md
    pyproject.toml
    .env.example
    src/
        config/
            settings.py
        data/
            loaders.py
            chunkers.py
            preprocess.py
        embeddings/
            base.py
            openai_embedder.py
            hf_embedder.py
        vectorstore/
            qdrant_store.py
        retrieval/
            retriever.py
            reranker.py
            hybrid.py
        prompting/
            templates.py
            builders.py
        llm/
            base.py
            openai_llm.py
            mistral_llm.py
        pipeline/
            ingest_pipeline.py
            query_pipeline.py
        api/
            server.py
            schemas.py
        utils/
            logging.py
            ids.py
            timing.py
        eval/
            datasets.py
            metrics.py
            harness.py
    tests/
        test_ingest.py
        test_query.py
        test_retrieval_quality.py
    scripts/
        ingest_local_docs.py
        query_cli.py
        bootstrap_qdrant.py
    docker/
        docker-compose.yml
        qdrant.env
```

## Configuration

File: src/config/settings.py
* Purpose: Centralize environment variables and defaults.

Key settings:
* QDRANT_HOST, QDRANT_GRPC_PORT=6333, QDRANT_COLLECTION
* EMBEDDING_PROVIDER, EMBEDDING_MODEL
* LLM_PROVIDER, LLM_MODEL, LLM_TEMPERATURE
* CHUNK_SIZE, CHUNK_OVERLAP
* DEFAULT_TOP_K, RERANK_PROVIDER (optional)

## Data Ingestion

Files:
* src/data/loaders.py
    * Load raw documents: file system, PDFs, Markdown, HTML, JSONL.
    * Return List[Document] with fields: id, content, metadata.
* src/data/preprocess.py
    * Cleaning, normalization (strip, dedupe whitespace, remove boilerplate).
    * Optional HTML → text.
* src/data/chunkers.py
    * RecursiveCharacter splitter; section-aware splitter.
    * Configurable chunk_size and chunk_overlap.

Document shape:
* id: str
* content: str
* metadata: Dict[str, Any] (e.g., source, path, title, section, created_at)

## Embeddings

Files:
* src/embeddings/base.py
    * Interface Embeddings: embed_texts(List[str]) -> List[List[float]], dim() -> int
* src/embeddings/openai_embedder.py
    * Implementation using OpenAI embeddings.
* src/embeddings/hf_embedder.py
    * Optional: SentenceTransformers or HuggingFace model for offline use.

Notes:
* Ensure consistent vector dimension and distance metric (COSINE).
* Optionally normalize vectors.

## Vector Store (Qdrant)

File: src/vectorstore/qdrant_store.py
* Responsibilities:
    * Ensure/recreate collection with VectorParams(size, distance=cosine)
    * Upsert points with payload (text, doc_id, chunk_id, metadata)
    * Search by vector with top_k and filters
    * Optional: payload indexing for filterable fields

Public API:
* ensure_collection(vector_dim: int) -> None
* upsert(vectors, payloads, ids, batch_size=512) -> None
* search(query_vector, top_k=5, filters=None) -> List[ScoredPoint]
* count() -> int
* delete_by_filter(filter) -> None

## Retrieval

Files:
* src/retrieval/retriever.py
    * High-level wrapper: embed query → vector search → return ranked chunks
    * Inputs: query: str, top_k: int, filter: Optional[dict]
    * Outputs: List[RetrievedChunk] with text, score, source metadata
* src/retrieval/reranker.py (optional)
    * Interface + implementation for reranking candidates (e.g., Cohere Rerank)
* src/retrieval/hybrid.py (optional)
    * Combine dense (Qdrant) + sparse (BM25 via Whoosh/Lucene/Elasticsearch)

RetrievedChunk shape:
* text: str
* score: float
* metadata: Dict[str, Any]
* id: str

## Prompting

Files:
* src/prompting/templates.py
    * System/user templates for grounded QA, citations, refusal when unknown.
* src/prompting/builders.py
    * Build context block from retrieved chunks
    * Compose messages for chat completion

Guidelines:
* Include grounding instruction
* Compact context (merge/trim)
* Request citations e.g., [doc_id:chunk_id]

## LLM Interface

Files:
* src/llm/base.py
    * Interface: generate(messages: List[Message]) -> str
* src/llm/openai_llm.py
    * Chat API implementation (gpt-4o-mini or similar)
* src/llm/mistral_llm.py (optional)
    * Alternative provider for portability

Message shape:
* role: system|user|assistant
* content: str

## Pipelines

Files:
* src/pipeline/ingest_pipeline.py
    * Steps: load → preprocess → chunk → embed → upsert
    * Ids: stable ids doc_id:chunk_idx
    * Returns: ingest summary (count, collection size)
* src/pipeline/query_pipeline.py
    * Steps: embed query → retrieve → (rerank) → prompt → generate
    * Returns: answer text + citations + retrieved items

## API (optional)

Files:
* src/api/server.py (FastAPI)
    * POST /ingest: paths or raw docs
    * POST /query: {query, top_k, filter}
    * GET /health
* src/api/schemas.py
    * Pydantic models for requests/responses

## Utilities

Files:
* src/utils/logging.py
    * Structured logs, levels
* src/utils/ids.py
    * Deterministic IDs (hashing doc_id + chunk_idx)
* src/utils/timing.py
    * Simple timers for profiling

## Evaluation

Files:
* src/eval/datasets.py
    * Local eval questions + gold answers + doc spans
* src/eval/metrics.py
    * Faithfulness, context precision/recall, answer quality (LLM-graded or heuristics)
* src/eval/harness.py
    * Batch evaluation over a set of questions

## Environment and Dependencies

File: .env.example
* OPENAI_API_KEY=
* QDRANT_HOST=localhost
* QDRANT_GRPC_PORT=6333
* QDRANT_COLLECTION=docs
* EMBEDDING_PROVIDER=openai
* EMBEDDING_MODEL=text-embedding-3-small
* LLM_PROVIDER=openai
* LLM_MODEL=gpt-4o-mini
* CHUNK_SIZE=800
* CHUNK_OVERLAP=120
* DEFAULT_TOP_K=5

File: pyproject.toml (key deps)
* qdrant-client
* pydantic
* fastapi, uvicorn
* openai or alternatives
* sentence-transformers (optional)
* python-dotenv
* rich or loguru (optional)
* pymupdf or pypdf (optional loaders)
* beautifulsoup4, lxml (optional loaders)

## Key Interfaces (Type Hints)

Document:
```
class Document(TypedDict):
    id: str
    content: str
    metadata: Dict[str, Any]
```

Embeddings:
```
class Embeddings(Protocol):
    def embed_texts(self, texts: List[str]) -> List[List[float]]: ...
    def dim(self) -> int: ...
```

VectorStore:
```
class VectorStore(Protocol):
    def ensure_collection(self, vector_dim: int) -> None: ...
    def upsert(self, vectors: List[List[float]], payloads: List[Dict[str, Any]], ids: List[str], batch_size: int = 512) -> None: ...
    def search(self, query_vector: List[float], top_k: int, filters: Optional[Dict[str, Any]] = None) -> List[Any]: ...
```

Retriever:
```
class RetrievedChunk(TypedDict):
    id: str
    text: str
    score: float
    metadata: Dict[str, Any]
```

LLM:
```
class LLM(Protocol):
    def generate(self, messages: List[Dict[str, str]]) -> str: ...
```

## Minimal Implementation Notes

* Chunking
    * Default chunk_size=800, chunk_overlap=120
    * Include source metadata (path, title, section)
* Embeddings
    * Provider-agnostic; start with OpenAI, allow HF fallback
* Qdrant
    * Distance: COSINE
    * Index: HNSW defaults (m=16, ef_construct=100)
    * Payload fields:
        * text
        * doc_id
        * chunk_id
        * source/path
        * tags, section, title
* Retrieval
    * top_k=5 default
    * Optional filter example: {"must": [{"key": "source", "match": {"value": "handbook.md"}}]}
* Prompt
    * System: “Use only the provided context; if unknown, say you don’t know.”
    * Ask for citations in square brackets with doc_id:chunk_id
* Output
    * Return: answer, citations, retrieved_snippets

## Example End-to-End Flows

Script: scripts/ingest_local_docs.py
* Args: --paths "data/*.md" --collection docs
* Loads, preprocesses, chunks, embeds, upserts to Qdrant

Script: scripts/query_cli.py
* Args: --q "What is RAG?" --k 5
* Prints answer + citations and shows top snippets

## Testing

* tests/test_ingest.py
    * Mocks embedding to assert upsert counts and payload shape
* tests/test_query.py
    * Smoke test from query to answer with dummy LLM
* tests/test_retrieval_quality.py
    * Ensure retrieved chunks contain relevant text for a sample query set

## Action Plan

| Step | Output |
|---|---|
| Bootstrap settings | src/config/settings.py with dotenv loading |
| Implement data pipeline | loaders.py, preprocess.py, chunkers.py |
| Add embeddings | base.py + openai_embedder.py |
| Implement Qdrant store | qdrant_store.py with ensure/upsert/search |
| Build pipelines | ingest_pipeline.py and query_pipeline.py |
| Provide scripts | ingest_local_docs.py and query_cli.py |
| Optional API | FastAPI server with /ingest and /query |
| Tests | Basic unit tests for ingest and query |
