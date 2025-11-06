# RAG Web App Specification (Next.js frontend + Python/FastAPI backend)

This document specifies a web application that lets users upload additional resources to be embedded and stored in a local Qdrant vector database, and provides a chat interface to query the augmented knowledge. It uses the existing Python FastAPI backend from this repository and a Next.js frontend. The code is clearly separated into backend (Python) and frontend (Next.js).

## Assumptions from current backend (per state file)

* Backend: Python FastAPI app exposing:
    * POST /ingest: ingest documents into Qdrant via ingest_pipeline
    * POST /query: query RAG pipeline, return answer + citations + snippets
    * GET /health: Qdrant/embeddings readiness
* Vector DB: Qdrant local, REST on 6333 by default (gRPC 6334). Ensure backend uses the correct REST port when in REST mode.
* Embeddings/LLM: OpenAI by default (keys in backend .env)
* Collection: QDRANT_COLLECTION configured in backend

## Architecture

* Frontend: Next.js 14+ (App Router), TypeScript, Tailwind CSS (or CSS Modules)
* Backend: Existing FastAPI server (runs separately in Python)
* Next.js acts as a frontend with thin proxy routes forwarding to FastAPI to avoid CORS issues.

## Directory Structure (frontend only)

```
/Users/sshibani/dev/rag-sample/web/
    README.md
    .env.local.example
    next.config.mjs
    package.json
    tsconfig.json
    postcss.config.js
    tailwind.config.js
    public/
    src/
        app/
            layout.tsx
            page.tsx                  # Upload + Chat
            api/
                ingest/route.ts      # POST proxy to FastAPI /ingest
                query/route.ts       # POST proxy to FastAPI /query
                health/route.ts      # GET proxy to FastAPI /health
        components/
            Uploader.tsx
            Chat.tsx
            ChatMessage.tsx
            Snippet.tsx
            SourceBadge.tsx
            Toast.tsx
        lib/
            config.ts                # Reads FASTAPI_BASE_URL
            types.ts                 # Shared DTOs to match backend
            http.ts                  # fetch helpers
        styles/
            globals.css
```

## Environment Variables (frontend)

File: web/.env.local.example
```
# URL where FastAPI is reachable
FASTAPI_BASE_URL=http://localhost:8000

# Frontend UI config
NEXT_PUBLIC_APP_NAME=RAG Sample
MAX_UPLOAD_MB=20
```

Note: Do NOT put any OpenAI or backend secrets in the Next.js env. They stay in the Python backend.

## Contracts (mirror backend DTOs)

src/lib/types.ts
* IngestResponse
    * added: number
    * vectorDim: number
    * collection: string
    * durationMs: number
* QueryRequest
    * question: string
    * topK?: number
    * filters?: any
    * sessionId?: string
* RetrievedChunk
    * id: string
    * text: string
    * score: number
    * metadata: Record<string, any>
* QueryResponse
    * answer: string
    * citations: Array<{ id: string; source?: string }>
    * snippets: RetrievedChunk[]
    * usage?: { promptTokens?: number; completionTokens?: number }

These reflect the backend pipelines and API schemas described in the state file. If backend schemas differ, adjust here to match exactly.

## Next.js Proxy API Routes

Purpose: Avoid CORS complexity and expose stable URLs to the frontend.

* POST /api/ingest → forwards multipart/form-data to FASTAPI_BASE_URL/ingest
* POST /api/query → forwards JSON to FASTAPI_BASE_URL/query
* GET /api/health → forwards to FASTAPI_BASE_URL/health

Behavior:
* Preserve status codes and return parsed JSON
* Enforce MAX_UPLOAD_MB client-side before sending

## Frontend Components

Uploader.tsx
* Drag-and-drop + file picker
* Accepts: .md, .txt (start); optionally .pdf, .html if backend supports now
* Calls POST /api/ingest with form-data
* Shows summary from IngestResponse

Chat.tsx
* Messages view and input
* Calls POST /api/query with question (+ topK)
* Renders answer (markdown), citations, and expandable snippets with scores and metadata

ChatMessage.tsx
* Safe markdown rendering

Snippet.tsx and SourceBadge.tsx
* Display retrieved chunk, score, and source metadata

Toast.tsx
* Success/error hints

## UX Flow

1) Upload files
   * Frontend → /api/ingest (proxy) → FastAPI /ingest
   * Backend runs ingest_pipeline (load → preprocess → chunk → embed → upsert Qdrant)
   * Frontend shows “Added N chunks” with vectorDim and duration

2) Ask a question
   * Frontend → /api/query (proxy) → FastAPI /query
   * Backend runs query_pipeline (retrieve → build prompt → LLM)
   * Frontend displays answer + citations and topK snippets

3) Health check
   * Frontend pings /api/health to show a ready indicator

## Matching Backend Endpoints (FastAPI)

Ensure FastAPI exposes:
* POST /ingest: Accepts multipart form-data files[] and ingests their text
* POST /query: Accepts QueryRequest JSON and returns QueryResponse
* GET /health: Returns connectivity status to Qdrant and embeddings

If /ingest currently expects paths only, add a new FastAPI handler to accept multipart, extract text (md/txt initially), and call ingest_pipeline.

## Implementation Notes for Cortex (backend)

Minimal backend additions consistent with state:
* api/server.py
    * Add POST /ingest (multipart):
        * Parse uploaded files, detect mimetype, decode text
        * Build Document objects with metadata: { filename, mime, uploaded_at }
        * Call ingest_pipeline to embed and upsert
        * Return IngestResponse
    * Ensure POST /query uses query_pipeline and returns answer + citations + snippets
    * Add GET /health to call Qdrant get_collections and verify embeddings readiness

No change to vector store besides ensuring REST port (6333) when in REST mode, per the state analysis.

## Minimal Next.js Proxy Code (outline)

src/app/api/ingest/route.ts
* Receive formData, forward to `${FASTAPI_BASE_URL}/ingest` using fetch with same formData

src/app/api/query/route.ts
* Receive JSON, forward to `${FASTAPI_BASE_URL}/query`

src/app/api/health/route.ts
* GET forward to `${FASTAPI_BASE_URL}/health`

src/lib/config.ts
* `export const FASTAPI_BASE_URL = process.env.FASTAPI_BASE_URL!`

## Local Development

Run backend
* In project root: `uvicorn api.server:app --reload --host 0.0.0.0 --port 8000`
* Ensure Qdrant up: `docker run -d --name qdrant -p 6333:6333 -p 6334:6334 qdrant/qdrant`
* Ensure backend .env configured

Run frontend
* `cd /Users/sshibani/dev/rag-sample/web`
* `cp .env.local.example .env.local` and set `FASTAPI_BASE_URL=http://localhost:8000`
* `npm i`
* `npm run dev`
* Open `http://localhost:3000`

## Error Handling

* If /health fails, show banner “Backend unavailable”
* On ingest error, show toast with backend message
* On query error, show toast; keep user input for retry
* Enforce MAX_UPLOAD_MB in UI

## Security

* All secrets remain in Python backend
* Frontend calls proxy routes only; no direct access to Qdrant from browser
* For production, add auth to FastAPI and Next.js as needed

## Deliverables

| Item | Location |
|---|---|
| Frontend scaffold | /Users/sshibani/dev/rag-sample/web |
| Proxy API routes | web/src/app/api/{ingest,query,health}/route.ts |
| UI components | web/src/components/{Uploader,Chat,ChatMessage,Snippet,SourceBadge,Toast}.tsx |
| Config/types | web/src/lib/{config.ts,types.ts,http.ts} |
| FastAPI upload endpoint | Backend: api/server.py POST /ingest (multipart) if not present |
