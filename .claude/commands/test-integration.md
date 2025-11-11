Run Integration Tests

This command runs integration tests with proper setup and teardown.

Follow these steps:

1. Verify Qdrant is running:
   ```bash
   curl -s http://localhost:6333/health || {
     echo "❌ Qdrant is not running!"
     echo "Start Qdrant with: cd rag-app/docker && docker-compose up -d"
     exit 1
   }
   ```

2. Check for test collection:
   ```bash
   cd rag-app
   ```

3. Display test plan:
   ```
   Running integration tests:
   - Setting up test environment
   - Running pytest with integration markers
   - Cleaning up test data
   ```

4. Run integration tests with pytest:
   ```bash
   .venv/bin/python -m pytest \
     -v \
     --tb=short \
     -m integration \
     tests/
   ```

   Or run all tests including integration:
   ```bash
   .venv/bin/python -m pytest -v tests/
   ```

5. If specific integration test file needed:
   ```bash
   .venv/bin/python -m pytest -v tests/test_vectorstore.py
   .venv/bin/python -m pytest -v tests/test_api.py
   .venv/bin/python -m pytest -v tests/test_ingest.py
   .venv/bin/python -m pytest -v tests/test_query.py
   ```

6. Display test results summary:
   ```
   Integration Test Results:
   ✓ Vectorstore tests: X passed
   ✓ API tests: Y passed
   ✓ Ingest pipeline tests: Z passed
   ✓ Query pipeline tests: W passed

   Total: N tests passed in X.Xs
   ```

7. If tests fail:
   - Display which tests failed
   - Show relevant error messages
   - Suggest fixes:
     - Check Qdrant connection
     - Verify API keys in .env
     - Check test data setup
     - Review test logs

8. Optional: Clean up test collections:
   ```bash
   python -m scripts.bootstrap_qdrant cleanup-test-collections
   ```

## Test Categories

**Vectorstore Integration**:
- Collection management
- Document upsert/retrieval
- Filter operations
- Connection handling

**API Integration**:
- Ingest endpoints
- Query endpoints
- Health checks
- Error handling

**Pipeline Integration**:
- End-to-end ingestion
- End-to-end query
- Embedding generation
- LLM integration

## Prerequisites

Before running integration tests:
- [ ] Qdrant running on localhost:6333
- [ ] .env file configured with API keys
- [ ] Python virtual environment activated
- [ ] Test dependencies installed

## Troubleshooting

**Connection errors**:
- Ensure Qdrant is running: `docker ps | grep qdrant`
- Check Qdrant logs: `cd rag-app/docker && docker-compose logs qdrant`

**API key errors**:
- Verify .env file has required keys
- Check key validity

**Test data conflicts**:
- Clean test collections between runs
- Use unique collection names per test

Remember: Integration tests require external services to be running!
