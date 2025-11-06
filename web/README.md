# RAG Web Frontend

This Next.js application provides a lightweight UI for the RAG backend. Users can upload documents for ingestion and chat with the augmented knowledge base. The app proxies all requests to the Python FastAPI server to avoid CORS and keep credentials on the backend.

## Prerequisites

- Node.js 18+
- FastAPI backend running locally at `http://localhost:8000` (or update `FASTAPI_BASE_URL`).
- Qdrant and backend environment configured as documented in the main repository.

## Setup

```bash
cd web
cp .env.local.example .env.local
npm install
npm run dev
```

Open http://localhost:3000 to access the UI. Adjust environment variables in `.env.local` as needed.

## Available scripts

- `npm run dev` – Start Next.js in development mode.
- `npm run build` – Build the production bundle.
- `npm run start` – Run the production server.
- `npm run lint` – Execute Next.js ESLint config.

## Environment variables

| Variable | Description | Default |
| --- | --- | --- |
| `FASTAPI_BASE_URL` | Backend URL used by proxy routes. | `http://localhost:8000` |
| `NEXT_PUBLIC_APP_NAME` | App title shown in the UI. | `RAG Sample` |
| `MAX_UPLOAD_MB` | Maximum upload size enforced in the UI (MB). | `20` |

## Folder structure

```
src/
  app/
    api/            # Proxy routes to FastAPI
    layout.tsx
    page.tsx
  components/       # UI primitives (chat, uploader, toast, etc.)
  lib/              # Config, shared types, and fetch helpers
  styles/           # Global Tailwind CSS
```

## Notes

- All API calls flow through `src/app/api/*`, so the browser never talks directly to FastAPI.
- File uploads are limited client-side using `MAX_UPLOAD_MB`, but you should still enforce limits in the backend if exposing the UI publicly.
- Extend the components as needed to surface more metadata or conversation history.
