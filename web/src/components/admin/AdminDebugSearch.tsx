'use client';

import { useState } from 'react';
import { Search } from 'lucide-react';
import type { DebugQueryResponse, DebugQueryResultItem } from '@/lib/types';

interface AdminDebugSearchProps {
  onError: (message: string) => void;
}

export default function AdminDebugSearch({ onError }: AdminDebugSearchProps) {
  const [query, setQuery] = useState('');
  const [topK, setTopK] = useState(5);
  const [filters, setFilters] = useState('');
  const [includePayload, setIncludePayload] = useState(true);
  const [includeVector, setIncludeVector] = useState(false);
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState<DebugQueryResponse | null>(null);
  const [filterError, setFilterError] = useState<string>('');

  const validateFilters = (value: string): boolean => {
    if (!value.trim()) {
      setFilterError('');
      return true;
    }
    try {
      JSON.parse(value);
      setFilterError('');
      return true;
    } catch {
      setFilterError('Invalid JSON');
      return false;
    }
  };

  const handleFiltersChange = (value: string) => {
    setFilters(value);
    validateFilters(value);
  };

  const handleSearch = async () => {
    if (!query.trim()) {
      onError('Query is required');
      return;
    }

    if (!validateFilters(filters)) {
      onError('Fix filter errors before searching');
      return;
    }

    setLoading(true);
    try {
      const payload: any = {
        query,
        topK,
        includePayload,
        includeVector,
      };

      if (filters.trim()) {
        payload.filters = JSON.parse(filters);
      }

      const response = await fetch('/api/admin/query', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Search failed');
      }

      const data: DebugQueryResponse = await response.json();
      setResults(data);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Search failed';
      onError(message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="rounded-xl border border-gray-200 dark:border-slate-800 bg-gray-50/50 dark:bg-slate-900/40 p-6">
      <h3 className="text-lg font-medium text-gray-800 dark:text-slate-200">Debug Search</h3>
      <p className="mt-1 text-xs text-gray-500 dark:text-slate-500">
        Search the vector database without LLM generation
      </p>

      <div className="mt-6 space-y-4">
        {/* Query Input */}
        <div>
          <label htmlFor="search-query" className="block text-sm font-medium text-gray-700 dark:text-slate-300">
            Query
          </label>
          <input
            id="search-query"
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
            placeholder="Enter your search query..."
            className="mt-2 w-full rounded border border-gray-300 dark:border-slate-700 bg-white dark:bg-slate-950/60 px-3 py-2 text-sm text-gray-900 dark:text-slate-100 focus:border-sky-500 focus:outline-none"
          />
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          {/* Top-K Input */}
          <div>
            <label htmlFor="search-topk" className="block text-sm font-medium text-gray-700 dark:text-slate-300">
              Top-K Results
            </label>
            <input
              id="search-topk"
              type="number"
              min={1}
              max={100}
              value={topK}
              onChange={(e) => setTopK(Number(e.target.value))}
              className="mt-2 w-full rounded border border-gray-300 dark:border-slate-700 bg-white dark:bg-slate-950/60 px-3 py-2 text-sm text-gray-900 dark:text-slate-100 focus:border-sky-500 focus:outline-none"
            />
          </div>

          {/* Toggles */}
          <div className="flex flex-col gap-3">
            <label className="flex items-center gap-2 text-sm text-gray-700 dark:text-slate-300">
              <input
                type="checkbox"
                checked={includePayload}
                onChange={(e) => setIncludePayload(e.target.checked)}
                className="h-4 w-4 rounded border-gray-300 dark:border-slate-700 bg-white dark:bg-slate-950/60 text-sky-500 focus:ring-2 focus:ring-sky-500 focus:ring-offset-2 focus:ring-offset-white dark:focus:ring-offset-slate-900"
              />
              Include Payload
            </label>
            <label className="flex items-center gap-2 text-sm text-gray-700 dark:text-slate-300">
              <input
                type="checkbox"
                checked={includeVector}
                onChange={(e) => setIncludeVector(e.target.checked)}
                className="h-4 w-4 rounded border-gray-300 dark:border-slate-700 bg-white dark:bg-slate-950/60 text-sky-500 focus:ring-2 focus:ring-sky-500 focus:ring-offset-2 focus:ring-offset-white dark:focus:ring-offset-slate-900"
              />
              Include Vector
            </label>
          </div>
        </div>

        {/* Filters Input */}
        <div>
          <label htmlFor="search-filters" className="block text-sm font-medium text-gray-700 dark:text-slate-300">
            Filters (JSON, optional)
          </label>
          <textarea
            id="search-filters"
            value={filters}
            onChange={(e) => handleFiltersChange(e.target.value)}
            placeholder='{"must": [{"key": "source", "match": {"value": "doc.md"}}]}'
            rows={3}
            className={`mt-2 w-full rounded border ${
              filterError ? 'border-red-500' : 'border-gray-300 dark:border-slate-700'
            } bg-white dark:bg-slate-950/60 px-3 py-2 font-mono text-xs text-gray-900 dark:text-slate-100 focus:border-sky-500 focus:outline-none`}
          />
          {filterError && <p className="mt-1 text-xs text-red-400">{filterError}</p>}
        </div>

        {/* Search Button */}
        <button
          onClick={handleSearch}
          disabled={loading || !!filterError}
          className="flex items-center gap-2 rounded-md border border-sky-500/70 bg-sky-500/20 px-4 py-2 text-sm font-medium text-sky-100 hover:bg-sky-500/30 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <Search className="h-4 w-4" />
          {loading ? 'Searching...' : 'Search'}
        </button>
      </div>

      {/* Results */}
      {results && results.items && (
        <div className="mt-6 border-t border-gray-200 dark:border-slate-800 pt-6">
          <div className="flex items-baseline justify-between">
            <h4 className="text-sm font-medium text-gray-800 dark:text-slate-200">
              Results ({results.items.length})
            </h4>
            <p className="text-xs text-gray-500 dark:text-slate-500">Took {results.tookMs ?? 0}ms</p>
          </div>

          {results.items.length === 0 ? (
            <p className="mt-4 text-sm text-gray-600 dark:text-slate-400">No results found</p>
          ) : (
            <div className="mt-4 space-y-3">
              {results.items.map((item) => (
                <ResultCard
                  key={item.id}
                  item={item}
                  showPayload={includePayload}
                  showVector={includeVector}
                />
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

interface ResultCardProps {
  item: DebugQueryResultItem;
  showPayload: boolean;
  showVector: boolean;
}

function ResultCard({ item, showPayload, showVector }: ResultCardProps) {
  const [expanded, setExpanded] = useState(false);

  const docId = item.payload?.doc_id as string | undefined;
  const source = item.payload?.source as string | undefined;
  const text = item.payload?.text as string | undefined;

  return (
    <div className="rounded-lg border border-gray-200 dark:border-slate-800 bg-white dark:bg-slate-950/40 p-4">
      <div className="flex items-start justify-between">
        <div className="flex-1">
          <div className="flex items-baseline gap-2">
            <span className="font-mono text-xs text-gray-600 dark:text-slate-400">{item.id}</span>
            <span className="text-xs text-sky-400">Score: {item.score.toFixed(4)}</span>
          </div>
          {(docId || source) && (
            <p className="mt-1 text-xs text-gray-500 dark:text-slate-500">
              {docId && (
                <>
                  <span className="font-medium">doc_id:</span> {docId}
                </>
              )}
              {docId && source && ' • '}
              {source && (
                <>
                  <span className="font-medium">source:</span> {source}
                </>
              )}
            </p>
          )}
          {text && (
            <p className="mt-2 text-sm text-gray-700 dark:text-slate-300 line-clamp-2">{text}</p>
          )}
        </div>
        {(showPayload || showVector) && (
          <button
            onClick={() => setExpanded(!expanded)}
            className="ml-3 text-xs text-sky-400 hover:text-sky-300"
          >
            {expanded ? 'Hide' : 'Show'}
          </button>
        )}
      </div>

      {expanded && (
        <div className="mt-4 space-y-3 border-t border-gray-200 dark:border-slate-800 pt-3">
          {showPayload && item.payload && (
            <div>
              <p className="text-xs font-medium text-gray-600 dark:text-slate-400">Payload:</p>
              <pre className="mt-1 overflow-x-auto rounded bg-gray-50 dark:bg-slate-950/80 p-2 text-xs text-gray-700 dark:text-slate-300">
                {JSON.stringify(item.payload, null, 2)}
              </pre>
            </div>
          )}
          {showVector && item.vector && (
            <div>
              <p className="text-xs font-medium text-gray-600 dark:text-slate-400">
                Vector (length: {item.vector.length}):
              </p>
              <pre className="mt-1 overflow-x-auto rounded bg-gray-50 dark:bg-slate-950/80 p-2 text-xs text-gray-700 dark:text-slate-300">
                {JSON.stringify(item.vector.slice(0, 10), null, 2)}...
              </pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
