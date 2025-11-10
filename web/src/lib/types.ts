// Type definitions for API requests and responses

// Toast notification state
export interface ToastState {
  message: string;
  variant: 'success' | 'error';
}

// Query API types
export interface QueryRequest {
  question: string;
  topK?: number;
  filters?: Record<string, unknown>;
  sessionId?: string;
  embeddingProvider?: string;
  llmProvider?: string;
}

export interface Citation {
  docId: string;
  chunkId: string | number;
}

export interface RetrievedChunk {
  id: string;
  text: string;
  score: number;
  metadata?: Record<string, unknown>;
}

export interface QueryResponseMeta {
  rerankProvider?: string;
}

export interface QueryResponse {
  answer: string;
  citations?: Citation[];
  snippets?: RetrievedChunk[];
  meta?: QueryResponseMeta;
  usage?: {
    promptTokens?: number;
    completionTokens?: number;
    totalTokens?: number;
  };
}

// Ingest API types
export interface FileIngestResult {
  filename: string;
  status: 'success' | 'error';
  chunkCount?: number;
  added?: number;
  error?: string;
}

export interface IngestResponse {
  count: number;
  added?: number;
  vectorDim?: number;
  vectorDimension?: number;
  collection?: string;
  collectionName?: string;
  duration?: number;
  durationMs?: number;
  files?: FileIngestResult[];
}

// Admin API types
export interface CollectionStatsResponse {
  vectorsCount: number;
  pointsCount?: number;
  segmentsCount?: number;
  vectorDim?: number;
  distance?: string;
  status: string;
  optimizerStatus?: string;
  indexedVectorsCount?: number;
  collections?: Array<{
    name: string;
    vectorsCount: number;
    pointsCount: number;
    status: string;
    config?: {
      params?: {
        vectors?: {
          size?: number;
          distance?: string;
        };
      };
    };
  }>;
}

export interface PointListItem {
  id: string;
  payload?: Record<string, unknown>;
  vector?: number[];
}

export interface ListPointsResponse {
  points: PointListItem[];
  total?: number;
  nextPageOffset?: string | null;
}

export interface DebugQueryResultItem {
  id: string;
  score: number;
  payload?: Record<string, unknown>;
  vector?: number[];
}

export interface DebugQueryResponse {
  results?: DebugQueryResultItem[];
  items?: DebugQueryResultItem[];
  duration?: number;
  tookMs?: number;
}

// Web Ingestion API types

// Wikipedia Ingestion
export interface WikipediaIngestRequest {
  titles: string[];
  language?: string;
  includeSections?: boolean;
  embeddingProvider?: string;
  chunkSize?: number;
  // Recursive crawl fields
  recursiveDepth?: number;
  maxLinksPerPage?: number;
  linkSelectionStrategy?: 'first' | 'random' | 'relevance';
  totalPageLimit?: number;
  excludePatterns?: string[];
  rateLimitDelayMs?: number;
}

// Web Ingestion Result (individual source result)
export interface WebIngestResult {
  source: string;
  sourceType: string;
  chunksAdded: number;
  error?: string | null;
  // Recursive crawl metadata (optional)
  crawlDepth?: number;
  sourcePageTitle?: string;
  isRootPage?: boolean;
}

// Web Ingestion Response (common for all web ingestion endpoints)
export interface WebIngestResponse {
  results: WebIngestResult[];
  totalChunks: number;
  vectorDim: number;
  collection: string;
  durationMs: number;
}

// Wikipedia uses the common WebIngestResponse
export type WikipediaIngestResponse = WebIngestResponse;

// Google Search Ingestion
export interface GoogleSearchIngestRequest {
  query: string;
  maxResults?: number;
  fetchFullContent?: boolean;
  dateRange?: string;
  embeddingProvider?: string;
}

// Google Search uses the common WebIngestResponse
export type GoogleSearchIngestResponse = WebIngestResponse;

// URL Ingestion
export interface URLIngestRequest {
  urls: string[];
  embeddingProvider?: string;
  chunkSize?: number;
}

// URL ingestion uses the common WebIngestResponse
export type URLIngestResponse = WebIngestResponse;

// Helper functions

/**
 * Extract rerank score from a retrieved chunk's metadata
 */
export function getRerankScore(chunk: RetrievedChunk): number | null {
  if (!chunk.metadata) return null;

  // Check for rerank score in metadata
  if (typeof chunk.metadata.rerankScore === 'number') {
    return chunk.metadata.rerankScore;
  }

  // Check for rerank score in rerank_score field
  if (typeof chunk.metadata.rerank_score === 'number') {
    return chunk.metadata.rerank_score;
  }

  // Check in nested rerank_debug object
  const rerankDebug = chunk.metadata.rerank_debug as Record<string, unknown> | undefined;
  if (rerankDebug && typeof rerankDebug.rerank_score === 'number') {
    return rerankDebug.rerank_score;
  }

  return null;
}

/**
 * Extract rerank provider name from response metadata or first snippet
 */
export function getRerankProvider(response: QueryResponse): string | null {
  // Check top-level metadata first
  if (response.meta?.rerankProvider) {
    return response.meta.rerankProvider;
  }

  // Fallback: check first snippet's metadata
  if (response.snippets && response.snippets.length > 0) {
    const firstSnippet = response.snippets[0];
    if (firstSnippet.metadata) {
      const rerankDebug = firstSnippet.metadata.rerank_debug as Record<string, unknown> | undefined;
      if (rerankDebug && typeof rerankDebug.rerank_provider === 'string') {
        return rerankDebug.rerank_provider;
      }
    }
  }

  return null;
}
