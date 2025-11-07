# RAG Sample Application

A full-stack Retrieval-Augmented Generation (RAG) system for document question answering, built with FastAPI, Next.js, and Qdrant vector database.

## Features

- **Document Upload & Processing**: Support for PDF, DOCX, TXT, MD, and HTML files
- **Vector Search**: Powered by Qdrant for efficient semantic search
- **Multiple Embedding Providers**: OpenAI, HuggingFace
- **Multiple LLM Providers**: OpenAI, Mistral
- **Optional Reranking**: Cohere, Jina, Voyage for improved retrieval quality
- **Modern Web UI**: Built with Next.js 14, TypeScript, and Tailwind CSS
- **Dark Mode**: Automatic theme switching with light/dark mode support
- **Citation Tracking**: Answers include source citations with snippets

## Architecture

```
┌─────────────┐      ┌─────────────┐      ┌─────────────┐
│   Next.js   │─────▶│   FastAPI   │─────▶│   Qdrant    │
│  Frontend   │◀─────│   Backend   │◀─────│   Vector    │
│  (port 3000)│      │  (port 8000)│      │     DB      │
└─────────────┘      └─────────────┘      │ (port 6333) │
                                           └─────────────┘
```

## Quick Start with Docker (Recommended)

The easiest way to run the entire application is using Docker Compose:

```bash
# 1. Clone the repository
git clone <repository-url>
cd rag-sample

# 2. Configure environment
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY

# 3. Start all services
docker-compose up -d

# 4. Access the application
# Frontend: http://localhost:3000
# Backend API: http://localhost:8000/docs
# Qdrant Dashboard: http://localhost:6333/dashboard
```

**See [DOCKER.md](DOCKER.md) for complete Docker deployment guide.**

## Manual Development Setup

If you prefer to run services individually for development:

### Prerequisites

- Python 3.11+
- Node.js 20+
- Docker (for Qdrant)

### 1. Start Qdrant

```bash
cd rag-app/docker
docker-compose up -d
```

### 2. Start Backend

```bash
cd rag-app
cp .env.example .env
# Edit .env and add your API keys

# Install with uv (recommended)
uv venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
uv pip install -e ".[dev]"

# Or with pip
pip install -e ".[dev]"

# Bootstrap Qdrant collection
python -m scripts.bootstrap_qdrant ensure-collection

# Start server
uvicorn api.server:app --reload --host 0.0.0.0 --port 8000
```

### 3. Start Frontend

```bash
cd web
cp .env.local.example .env.local
# Edit .env.local if needed (default points to localhost:8000)

npm install
npm run dev
```

### 4. Access Application

- Frontend: http://localhost:3000
- Backend API Docs: http://localhost:8000/docs
- Qdrant Dashboard: http://localhost:6333/dashboard

## Usage

1. **Upload Documents**: Use the upload interface to add PDF, DOCX, TXT, MD, or HTML files
2. **Ask Questions**: Enter your question in the chat interface
3. **View Answers**: Get AI-generated answers with source citations
4. **Explore Citations**: Click on citation badges to view source snippets

## Project Structure

```
rag-sample/
├── rag-app/              # Backend (Python/FastAPI)
│   ├── src/
│   │   ├── api/          # FastAPI endpoints
│   │   ├── data/         # Document loaders and chunkers
│   │   ├── embeddings/   # Embedding providers
│   │   ├── llm/          # LLM providers
│   │   ├── retrieval/    # Retrieval and reranking
│   │   ├── vectorstore/  # Qdrant client
│   │   └── pipeline/     # Ingest and query pipelines
│   ├── scripts/          # CLI tools
│   ├── tests/            # Backend tests
│   └── Dockerfile
│
├── web/                  # Frontend (Next.js/TypeScript)
│   ├── src/
│   │   ├── app/          # Next.js App Router
│   │   ├── components/   # React components
│   │   └── lib/          # Utilities and types
│   └── Dockerfile
│
├── docker-compose.yml    # Full stack orchestration
├── DOCKER.md            # Docker deployment guide
├── CLAUDE.md            # Development guide
└── README.md            # This file
```

## Configuration

### Environment Variables

**Backend** (`.env` or root `.env` for Docker):
- `OPENAI_API_KEY`: Required for embeddings and LLM
- `EMBEDDING_PROVIDER`: `openai` or `hf`
- `LLM_PROVIDER`: `openai` or `mistral`
- `CHUNK_SIZE`: Default `800`
- `RERANK_PROVIDER`: `none`, `cohere`, `jina`, or `voyage`

**Frontend** (`.env.local` or root `.env` for Docker):
- `FASTAPI_BASE_URL`: Backend URL (default: `http://localhost:8000`)
- `NEXT_PUBLIC_APP_NAME`: App title (default: `RAG Sample`)
- `MAX_UPLOAD_MB`: Upload size limit (default: `20`)

See [CLAUDE.md](CLAUDE.md) for complete configuration reference.

## API Endpoints

- `POST /ingest`: Upload and process documents
- `POST /query`: Query the knowledge base
- `GET /health`: Health check

See http://localhost:8000/docs for interactive API documentation.

## Testing

### Backend Tests

```bash
cd rag-app
pytest                    # Run all tests
pytest -v                 # Verbose output
pytest tests/test_ingest.py  # Specific test file
```

### Code Quality

```bash
cd rag-app
ruff check src/ tests/    # Lint
ruff format src/ tests/   # Format
mypy src/                 # Type check
```

### Frontend

```bash
cd web
npm run lint              # ESLint
npm run build             # Test production build
```

## Deployment

### Docker (Production)

See [DOCKER.md](DOCKER.md) for production deployment with:
- Multi-stage optimized builds
- Health checks and automatic restarts
- Data persistence with volumes
- Reverse proxy configuration
- Security best practices

### Manual Deployment

1. **Qdrant**: Use managed Qdrant Cloud or self-hosted with Docker
2. **Backend**: Deploy FastAPI with uvicorn/gunicorn on any Python host
3. **Frontend**: Build Next.js and deploy to Vercel, Netlify, or any Node.js host

## Development

For detailed development guidelines, see [CLAUDE.md](CLAUDE.md):
- Architecture overview
- Module structure
- Testing strategy
- Git workflow
- Adding new features

## Troubleshooting

### Common Issues

**Qdrant Connection Failed**:
```bash
# Check Qdrant is running
curl http://localhost:6333/healthz

# Restart Qdrant
cd rag-app/docker && docker-compose restart
```

**Module Import Errors**:
```bash
# Make sure to run from rag-app/ directory
cd rag-app
python -m scripts.ingest_local_docs  # Correct
```

**Build Failures**:
```bash
# Clear build cache and reinstall
cd rag-app && pip install -e ".[dev]" --force-reinstall
cd web && rm -rf node_modules package-lock.json && npm install
```

**Docker Issues**:
See [DOCKER.md](DOCKER.md) troubleshooting section.

## Tech Stack

- **Backend**: Python 3.11+, FastAPI, Pydantic, Uvicorn
- **Frontend**: Next.js 14, React 18, TypeScript, Tailwind CSS
- **Vector Database**: Qdrant
- **Embeddings**: OpenAI, HuggingFace Sentence Transformers
- **LLMs**: OpenAI GPT, Mistral
- **Reranking**: Cohere, Jina, Voyage (optional)

## License

MIT

## Contributing

Contributions are welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

See [CLAUDE.md](CLAUDE.md) for development workflow and git guidelines.

## Support

- **Documentation**: See [CLAUDE.md](CLAUDE.md) for detailed docs
- **Docker Help**: See [DOCKER.md](DOCKER.md)
- **Issues**: Open a GitHub issue
- **Discussions**: GitHub Discussions

## Acknowledgments

Built with:
- [FastAPI](https://fastapi.tiangolo.com/)
- [Next.js](https://nextjs.org/)
- [Qdrant](https://qdrant.tech/)
- [OpenAI](https://openai.com/)
