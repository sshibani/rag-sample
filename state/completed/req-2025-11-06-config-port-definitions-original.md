# Requirement: Configuration overhaul and explicit port definitions (gRPC and HTTP)

## Goals
* Eliminate ambiguity between Qdrant HTTP and gRPC connectivity.
* Provide a single source of truth for connection mode and ports.
* Preserve backward compatibility with sensible defaults.

## Scope
* Backend (Python/FastAPI) configuration and vector store client initialization.
* Documentation and .env examples.
* Non-breaking changes for existing local setups.

## Requirements

1) Configuration variables
* QDRANT_MODE: rest | grpc
    * Default: rest
* QDRANT_HOST: string
    * Default: localhost
* QDRANT_HTTP_PORT: integer
    * Default: 6333
* QDRANT_GRPC_PORT: integer
    * Default: 6334
* QDRANT_API_KEY: string (optional)
* QDRANT_TLS: boolean (optional)
    * Default: false
    * If true and mode=rest, URL must be https; if mode=grpc, use secure channel settings.
* QDRANT_COLLECTION: string
    * Default: docs

2) Settings loader (src/config/settings.py)
* Add fields above with validation:
    * QDRANT_MODE must be one of rest, grpc
    * Port range 1–65535
    * If QDRANT_MODE=rest and QDRANT_HTTP_PORT missing ⇒ use default 6333
    * If QDRANT_MODE=grpc and QDRANT_GRPC_PORT missing ⇒ use default 6334
    * If QDRANT_TLS=true, enforce https schema for REST URL, otherwise http
* Provide computed properties:
    * qdrant_rest_url: http(s)://{host}:{QDRANT_HTTP_PORT}
    * qdrant_is_grpc: bool
* Add a startup validation function:
    * validate_qdrant_config(): raises ValueError with actionable message if misconfigured

3) Vector store client (src/vectorstore/qdrant_store.py)
* Initialize QdrantClient based on mode:
    * REST:
        * QdrantClient(url=qdrant_rest_url, api_key=QDRANT_API_KEY or None, prefer_grpc=False, timeout=…)
    * gRPC:
        * QdrantClient(host=QDRANT_HOST, grpc_port=QDRANT_GRPC_PORT, prefer_grpc=True, api_key=QDRANT_API_KEY or None, timeout=…)
* Add health_check():
    * Attempts get_collections(); wraps and logs endpoint, mode, and ports on failure
* Ensure ensure_collection, upsert, search behavior unchanged

4) .env and docs
* Update .env.example:
    * Include QDRANT_MODE, QDRANT_HTTP_PORT, QDRANT_GRPC_PORT, QDRANT_TLS
* Update README.md:
    * Clarify default ports: HTTP 6333, gRPC 6334
    * Show examples for REST and gRPC configs
    * Add curl check for REST and note grpcurl example for gRPC
* Update docker/docker-compose.yml comments to reflect port meanings

5) Logging and observability
* On application start (FastAPI lifespan or first client init):
    * Log: Qdrant mode, host, http_port, grpc_port, tls, collection
* On connection errors:
    * Log structured error including mode, target URL/host:port, and suggestion (e.g., “Did you map Docker -p 6333:6333?”)

6) Backward compatibility
* If legacy env QDRANT_USE_GRPC=true is present:
    * Map to QDRANT_MODE=grpc (emit deprecation warning)
* If only QDRANT_GRPC_PORT set but mode unspecified:
    * Keep QDRANT_MODE=rest default; do NOT silently use the GRPC port for REST URLs
    * Emit warning advising to set QDRANT_MODE correctly

7) Testing
* Unit tests:
    * settings: valid/invalid combos, TLS URL formation
    * vectorstore: client init switches correctly by mode
* Optional integration test (env-gated RUN_QDRANT_IT=1):
    * With REST: create temp collection, upsert 1 point, search
    * With gRPC: same, if grpcurl/grpc port exposed locally

## Acceptance criteria
* App starts with defaults (REST 6333) and passes health_check.
* Switching to gRPC with QDRANT_MODE=grpc and QDRANT_GRPC_PORT=6334 works without code changes elsewhere.
* Misconfigurations produce clear, actionable errors.
* README and .env.example reflect accurate instructions.
* Unit tests passing for new config logic.

## Rollout plan
* Implement settings and vectorstore changes behind feature branch.
* Update .env.example and README.
* Run local smoke tests against Docker Qdrant:
    * REST: -p 6333:6333
    * gRPC: -p 6334:6334
* Merge and tag minor version bump.
