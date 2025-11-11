Bootstrap Development Environment

This command sets up the entire development environment from scratch.

Follow these steps:

## Backend Setup

1. Navigate to backend directory:
   ```bash
   cd rag-app
   ```

2. Check for .env file:
   ```bash
   if [ ! -f .env ]; then
     cp .env.example .env
     echo "⚠️  Created .env file. Please edit with your API keys:"
     echo "   - OPENAI_API_KEY"
     echo "   - QDRANT_HOST (if not localhost)"
   fi
   ```

3. Install Python dependencies:
   ```bash
   pip install -e ".[dev]"
   ```

4. Start Qdrant with Docker:
   ```bash
   cd docker
   docker-compose up -d
   cd ..
   ```

5. Wait for Qdrant to be ready:
   ```bash
   echo "Waiting for Qdrant to start..."
   sleep 5
   ```

6. Bootstrap Qdrant collection:
   ```bash
   python -m scripts.bootstrap_qdrant ensure-collection
   ```

7. Verify Qdrant is running:
   ```bash
   curl -s http://localhost:6333/collections | python -m json.tool
   ```

## Frontend Setup

8. Navigate to frontend directory:
   ```bash
   cd ../web
   ```

9. Check for .env.local file:
   ```bash
   if [ ! -f .env.local ]; then
     cp .env.local.example .env.local
     echo "✓ Created .env.local with default settings"
   fi
   ```

10. Install Node dependencies:
    ```bash
    npm install
    ```

## Verification

11. Display environment status:
    ```
    ✓ Backend dependencies installed
    ✓ Qdrant running on http://localhost:6333
    ✓ Qdrant collection created
    ✓ Frontend dependencies installed
    ```

12. Display next steps:
    ```
    Environment ready! Next steps:

    Start backend server:
      cd rag-app
      uvicorn api.server:app --reload --host 0.0.0.0 --port 8000

    Start frontend dev server:
      cd web
      npm run dev

    Run tests:
      cd rag-app
      .venv/bin/python -m pytest

    View Qdrant dashboard:
      http://localhost:6333/dashboard
    ```

## Troubleshooting

If Qdrant fails to start:
- Check Docker is running: `docker ps`
- Check logs: `cd rag-app/docker && docker-compose logs`
- Restart: `docker-compose restart`

If Python dependencies fail:
- Check Python version: `python --version` (requires 3.9+)
- Try using uv: `uv pip install -e ".[dev]"`

If Node dependencies fail:
- Check Node version: `node --version` (requires 18+)
- Clear cache: `npm cache clean --force`
- Retry: `npm install`

Remember: This command sets up everything needed for development!
