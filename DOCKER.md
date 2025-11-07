# Docker Deployment Guide

This guide explains how to deploy the RAG Sample application using Docker and Docker Compose.

## Overview

The application consists of three services:
- **Qdrant**: Vector database for storing document embeddings
- **Backend**: FastAPI application (Python) running on port 8000
- **Frontend**: Next.js web application running on port 3000

All services are orchestrated using Docker Compose with proper health checks and dependency management.

## Prerequisites

- Docker (version 20.10 or higher)
- Docker Compose (version 2.0 or higher)
- OpenAI API key (or other LLM/embedding provider keys)

## Quick Start

### 1. Clone the Repository

```bash
git clone <repository-url>
cd rag-sample
```

### 2. Configure Environment Variables

Copy the example environment file and edit it with your API keys:

```bash
cp .env.example .env
```

**Required:** Set your OpenAI API key in `.env`:
```env
OPENAI_API_KEY=sk-...
```

See [Configuration](#configuration) section for all available options.

### 3. Start All Services

```bash
docker-compose up -d
```

This command will:
1. Pull/build all required images
2. Start Qdrant vector database
3. Start the FastAPI backend (waits for Qdrant to be healthy)
4. Start the Next.js frontend (waits for backend to be healthy)

### 4. Access the Application

- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000
- **Backend API Docs**: http://localhost:8000/docs
- **Qdrant Dashboard**: http://localhost:6333/dashboard

### 5. Initialize Qdrant Collection

The backend will automatically create the collection on first use, but you can manually ensure it exists:

```bash
docker-compose exec backend python -m scripts.bootstrap_qdrant ensure-collection
```

## Configuration

### Environment Variables

All configuration is managed through the `.env` file in the root directory. Key variables:

#### API Keys (Required)
```env
OPENAI_API_KEY=sk-...              # Required for embeddings and LLM
COHERE_API_KEY=                     # Optional, for Cohere reranking
JINA_API_KEY=                       # Optional, for Jina reranking
VOYAGE_API_KEY=                     # Optional, for Voyage reranking
```

#### Qdrant Configuration
```env
QDRANT_MODE=rest                    # rest or grpc
QDRANT_COLLECTION=docs              # Collection name
```

#### Embedding Provider
```env
EMBEDDING_PROVIDER=openai           # openai or hf
EMBEDDING_MODEL=text-embedding-3-small
```

#### LLM Provider
```env
LLM_PROVIDER=openai                 # openai or mistral
LLM_MODEL=gpt-4o-mini
LLM_TEMPERATURE=0.1
```

#### Document Processing
```env
CHUNK_SIZE=800
CHUNK_OVERLAP=120
DEFAULT_TOP_K=5
```

#### Reranking
```env
RERANK_PROVIDER=none                # none, cohere, jina, or voyage
```

#### Frontend
```env
NEXT_PUBLIC_APP_NAME=RAG Sample
MAX_UPLOAD_MB=20
```

## Docker Commands

### Start Services
```bash
# Start all services in detached mode
docker-compose up -d

# Start specific service
docker-compose up -d backend

# Start with build (rebuild images)
docker-compose up -d --build
```

### Stop Services
```bash
# Stop all services
docker-compose down

# Stop and remove volumes (WARNING: deletes all data)
docker-compose down -v
```

### View Logs
```bash
# View all logs
docker-compose logs

# Follow logs in real-time
docker-compose logs -f

# View logs for specific service
docker-compose logs -f backend
docker-compose logs -f frontend
docker-compose logs -f qdrant
```

### Check Service Status
```bash
# View running containers
docker-compose ps

# View service health
docker-compose ps --format json | jq '.[] | {name: .Name, status: .Status, health: .Health}'
```

### Execute Commands in Containers
```bash
# Access backend shell
docker-compose exec backend /bin/bash

# Run backend tests
docker-compose exec backend pytest

# Check backend code quality
docker-compose exec backend ruff check src/

# Access frontend shell
docker-compose exec frontend /bin/sh

# Run frontend linting
docker-compose exec frontend npm run lint
```

### Restart Services
```bash
# Restart all services
docker-compose restart

# Restart specific service
docker-compose restart backend
```

## Data Persistence

The Qdrant vector database uses a named Docker volume for persistence:

```yaml
volumes:
  qdrant_storage:
    driver: local
```

**Data Location**: Docker manages the volume location. To inspect:
```bash
docker volume inspect rag-sample_qdrant_storage
```

**Backup Data**:
```bash
# Create backup directory
mkdir -p backups

# Copy data from volume
docker run --rm -v rag-sample_qdrant_storage:/data -v $(pwd)/backups:/backup alpine tar czf /backup/qdrant-backup-$(date +%Y%m%d).tar.gz -C /data .
```

**Restore Data**:
```bash
# Stop services
docker-compose down

# Restore from backup
docker run --rm -v rag-sample_qdrant_storage:/data -v $(pwd)/backups:/backup alpine tar xzf /backup/qdrant-backup-YYYYMMDD.tar.gz -C /data

# Start services
docker-compose up -d
```

## Development vs Production

### Development Mode

For development with hot-reload, use the native development setup instead of Docker:

**Backend**:
```bash
cd rag-app
pip install -e ".[dev]"
uvicorn api.server:app --reload
```

**Frontend**:
```bash
cd web
npm install
npm run dev
```

**Qdrant** (can still use Docker):
```bash
cd rag-app/docker
docker-compose up -d
```

### Production Mode

The Dockerfiles are optimized for production with:
- Multi-stage builds for smaller image sizes
- Non-root users for security
- Health checks for reliability
- Standalone Next.js build for optimal performance

For production deployment, consider:

1. **Use a reverse proxy** (nginx, Traefik, Caddy) for HTTPS and routing
2. **Set resource limits** in docker-compose.yml:
   ```yaml
   deploy:
     resources:
       limits:
         cpus: '2'
         memory: 4G
   ```
3. **Enable authentication** if deploying publicly
4. **Use secrets management** instead of .env file for API keys
5. **Set up monitoring** and logging (Prometheus, Grafana, ELK stack)
6. **Configure backup automation** for Qdrant data

## Networking

All services communicate through a dedicated Docker network (`rag-network`):

- **Frontend → Backend**: `http://backend:8000`
- **Backend → Qdrant**: `http://qdrant:6333` (REST) or `qdrant:6334` (gRPC)

External access:
- Frontend: `http://localhost:3000`
- Backend: `http://localhost:8000`
- Qdrant: `http://localhost:6333`

## Troubleshooting

### Services Won't Start

**Check logs**:
```bash
docker-compose logs backend
```

**Common issues**:
- Missing API keys in `.env`
- Port conflicts (3000, 8000, 6333, 6334 already in use)
- Insufficient memory/disk space

**Solution**: Check `.env` file, free up ports, or allocate more resources to Docker.

### Backend Can't Connect to Qdrant

**Symptom**: `VectorStoreConnectionError` in backend logs

**Check Qdrant health**:
```bash
docker-compose ps qdrant
curl http://localhost:6333/healthz
```

**Solution**: Wait for Qdrant to be healthy, or restart:
```bash
docker-compose restart qdrant
```

### Frontend Can't Connect to Backend

**Symptom**: API errors in frontend, health check failing

**Check backend health**:
```bash
docker-compose ps backend
curl http://localhost:8000/health
```

**Verify environment variable**:
```bash
docker-compose exec frontend env | grep FASTAPI_BASE_URL
# Should show: FASTAPI_BASE_URL=http://backend:8000
```

**Solution**: Ensure backend is healthy and FASTAPI_BASE_URL is correctly set.

### Out of Memory

**Symptom**: Containers being killed (OOMKilled)

**Check Docker resources**:
```bash
docker stats
```

**Solution**: Increase Docker memory allocation (Docker Desktop settings) or add resource limits to docker-compose.yml.

### Rebuilding After Code Changes

If you've modified the source code:

```bash
# Rebuild specific service
docker-compose up -d --build backend

# Rebuild all services
docker-compose up -d --build

# Force recreate containers
docker-compose up -d --force-recreate --build
```

### Reset Everything

To completely reset the application (WARNING: deletes all data):

```bash
# Stop and remove containers, networks, and volumes
docker-compose down -v

# Remove images
docker-compose down --rmi all

# Start fresh
docker-compose up -d --build
```

## Image Sizes

The Dockerfiles use multi-stage builds for optimization:

- **Backend**: ~800MB (Python + dependencies)
- **Frontend**: ~200MB (Node + Next.js standalone build)
- **Qdrant**: ~200MB (official Qdrant image)

**Total**: ~1.2GB

## Security Considerations

1. **API Keys**: Never commit `.env` file to version control
2. **Non-root Users**: All services run as non-root users
3. **Network Isolation**: Services communicate through internal network
4. **HTTPS**: Use a reverse proxy (nginx/Traefik) for production HTTPS
5. **Updates**: Regularly update base images for security patches

## CI/CD Integration

Example GitHub Actions workflow for building and testing:

```yaml
name: Docker Build

on: [push, pull_request]

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3

      - name: Build images
        run: docker-compose build

      - name: Start services
        run: docker-compose up -d

      - name: Wait for health checks
        run: sleep 30

      - name: Test backend
        run: docker-compose exec -T backend pytest

      - name: Check logs
        run: docker-compose logs

      - name: Cleanup
        run: docker-compose down -v
```

## Additional Resources

- [Docker Documentation](https://docs.docker.com/)
- [Docker Compose Documentation](https://docs.docker.com/compose/)
- [Next.js Docker Deployment](https://nextjs.org/docs/deployment#docker-image)
- [FastAPI Deployment](https://fastapi.tiangolo.com/deployment/docker/)
- [Qdrant Docker Setup](https://qdrant.tech/documentation/guides/installation/#docker)

## Support

For issues related to:
- **Docker setup**: Check this guide and Docker logs
- **Application bugs**: Open an issue on GitHub
- **Configuration**: See CLAUDE.md for detailed configuration options
