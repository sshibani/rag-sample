'use client';

import { useState } from 'react';
import { Loader2, Search, AlertCircle } from 'lucide-react';
import ResultsTable from './ResultsTable';
import type { GoogleSearchIngestRequest, GoogleSearchIngestResponse, ToastState } from '@/lib/types';

interface GoogleSearchTabProps {
  onToast: (toast: ToastState) => void;
}

export default function GoogleSearchTab({ onToast }: GoogleSearchTabProps) {
  const [query, setQuery] = useState('');
  const [maxResults, setMaxResults] = useState(10);
  const [fetchFullContent, setFetchFullContent] = useState(false);
  const [dateRange, setDateRange] = useState('');
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState<GoogleSearchIngestResponse | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setResults(null);

    try {
      if (!query.trim()) {
        onToast({ message: 'Please enter a search query', variant: 'error' });
        setLoading(false);
        return;
      }

      const requestBody: GoogleSearchIngestRequest = {
        query: query.trim(),
        maxResults,
        fetchFullContent,
        ...(dateRange && { dateRange }),
      };

      const response = await fetch('/api/ingest/google-search', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(requestBody),
      });

      if (!response.ok) {
        const err = await response.json();
        throw new Error(err.error || err.detail || 'Failed to ingest search results');
      }

      const data: GoogleSearchIngestResponse = await response.json();
      setResults(data);
      onToast({
        message: `Successfully ingested ${data.resultsFetched} result${data.resultsFetched !== 1 ? 's' : ''} (${data.chunksAdded} chunks)`,
        variant: 'success',
      });
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Unknown error';
      onToast({ message, variant: 'error' });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Info Banner */}
      <div className="rounded-lg border border-yellow-200 dark:border-yellow-800 bg-yellow-50 dark:bg-yellow-900/20 p-4">
        <div className="flex items-start gap-2">
          <AlertCircle className="h-5 w-5 text-yellow-600 dark:text-yellow-400 flex-shrink-0 mt-0.5" />
          <div>
            <p className="text-sm font-medium text-yellow-800 dark:text-yellow-200">
              Google Search API Required
            </p>
            <p className="mt-1 text-xs text-yellow-700 dark:text-yellow-300">
              This feature requires Google Custom Search API credentials to be configured in the backend.
              Contact your administrator if you encounter configuration errors.
            </p>
          </div>
        </div>
      </div>

      {/* Form Card */}
      <div className="rounded-lg border border-gray-200 dark:border-slate-700 bg-white dark:bg-slate-900 p-6">
        <div className="flex items-center gap-2 mb-4">
          <Search className="h-5 w-5 text-blue-600 dark:text-blue-400" />
          <h3 className="text-lg font-semibold text-gray-900 dark:text-white">
            Google Search Ingestion
          </h3>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {/* Search Query */}
          <div>
            <label htmlFor="query" className="block text-sm font-medium text-gray-700 dark:text-slate-300 mb-1">
              Search Query <span className="text-red-500">*</span>
            </label>
            <p className="text-xs text-gray-500 dark:text-slate-500 mb-2">
              Enter a search query (max 500 characters)
            </p>
            <input
              id="query"
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="large language models tutorial"
              maxLength={500}
              required
              disabled={loading}
              className="w-full rounded border border-gray-300 dark:border-slate-700 bg-white dark:bg-slate-950/60 px-3 py-2 text-sm text-gray-900 dark:text-slate-100 focus:border-sky-500 focus:outline-none disabled:opacity-50"
            />
            <p className="mt-1 text-xs text-gray-500 dark:text-slate-500">
              {query.length}/500 characters
            </p>
          </div>

          {/* Max Results */}
          <div>
            <label htmlFor="maxResults" className="block text-sm font-medium text-gray-700 dark:text-slate-300 mb-1">
              Max Results
            </label>
            <p className="text-xs text-gray-500 dark:text-slate-500 mb-2">
              Number of search results to fetch (1-100)
            </p>
            <input
              id="maxResults"
              type="number"
              min={1}
              max={100}
              value={maxResults}
              onChange={(e) => setMaxResults(Number(e.target.value))}
              disabled={loading}
              className="w-full max-w-xs rounded border border-gray-300 dark:border-slate-700 bg-white dark:bg-slate-950/60 px-3 py-2 text-sm text-gray-900 dark:text-slate-100 focus:border-sky-500 focus:outline-none disabled:opacity-50"
            />
          </div>

          {/* Date Range */}
          <div>
            <label htmlFor="dateRange" className="block text-sm font-medium text-gray-700 dark:text-slate-300 mb-1">
              Date Range (Optional)
            </label>
            <select
              id="dateRange"
              value={dateRange}
              onChange={(e) => setDateRange(e.target.value)}
              disabled={loading}
              className="w-full max-w-xs rounded border border-gray-300 dark:border-slate-700 bg-white dark:bg-slate-950/60 px-3 py-2 text-sm text-gray-900 dark:text-slate-100 focus:border-sky-500 focus:outline-none disabled:opacity-50"
            >
              <option value="">Any time</option>
              <option value="past_day">Past 24 hours</option>
              <option value="past_week">Past week</option>
              <option value="past_month">Past month</option>
              <option value="past_year">Past year</option>
            </select>
          </div>

          {/* Fetch Full Content Checkbox */}
          <div className="flex items-center">
            <input
              id="fetchFullContent"
              type="checkbox"
              checked={fetchFullContent}
              onChange={(e) => setFetchFullContent(e.target.checked)}
              disabled={loading}
              className="h-4 w-4 rounded border-gray-300 dark:border-slate-700 text-sky-500 focus:ring-sky-500 disabled:opacity-50"
            />
            <label htmlFor="fetchFullContent" className="ml-2 block text-sm text-gray-700 dark:text-slate-300">
              Fetch full content from URLs (slower but more comprehensive)
            </label>
          </div>

          {/* Submit Button */}
          <div className="flex items-center gap-4 pt-2">
            <button
              type="submit"
              disabled={loading}
              className="flex items-center gap-2 rounded-md bg-sky-500 px-4 py-2 text-sm font-medium text-white hover:bg-sky-600 focus:outline-none focus:ring-2 focus:ring-sky-500 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed dark:focus:ring-offset-slate-900"
            >
              {loading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Searching & Ingesting...
                </>
              ) : (
                'Ingest Search Results'
              )}
            </button>
          </div>
        </form>
      </div>

      {/* Loading State */}
      {loading && (
        <div className="flex items-center justify-center py-12 rounded-lg border border-gray-200 dark:border-slate-700 bg-gray-50 dark:bg-slate-900/40">
          <div className="text-center">
            <Loader2 className="h-8 w-8 animate-spin text-sky-600 dark:text-sky-400 mx-auto" />
            <p className="mt-3 text-sm text-gray-600 dark:text-slate-400">
              Searching Google and creating embeddings...
            </p>
            <p className="mt-1 text-xs text-gray-500 dark:text-slate-500">
              This may take a minute depending on the number of results
            </p>
          </div>
        </div>
      )}

      {/* Results */}
      {results && !loading && (
        <div>
          <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-2">
            Ingestion Results
          </h3>
          <p className="text-sm text-gray-600 dark:text-slate-400 mb-4">
            Query: <span className="font-medium text-gray-900 dark:text-slate-200">{results.query}</span>
          </p>
          <ResultsTable
            sources={results.sources}
            durationMs={results.durationMs}
            totalChunks={results.chunksAdded}
          />
        </div>
      )}
    </div>
  );
}
