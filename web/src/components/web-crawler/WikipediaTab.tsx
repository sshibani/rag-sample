'use client';

import { useState } from 'react';
import { Loader2, BookOpen } from 'lucide-react';
import ResultsTable from './ResultsTable';
import type { WikipediaIngestRequest, WikipediaIngestResponse, ToastState } from '@/lib/types';

interface WikipediaTabProps {
  onToast: (toast: ToastState) => void;
}

export default function WikipediaTab({ onToast }: WikipediaTabProps) {
  const [titles, setTitles] = useState('');
  const [language, setLanguage] = useState('en');
  const [includeSections, setIncludeSections] = useState(false);
  const [recursiveDepth, setRecursiveDepth] = useState(0);
  const [maxLinksPerPage, setMaxLinksPerPage] = useState(10);
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState<WikipediaIngestResponse | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setResults(null);

    try {
      const titlesList = titles
        .split(/[\n,]/)
        .map((t) => t.trim())
        .filter((t) => t.length > 0);

      if (titlesList.length === 0) {
        onToast({ message: 'Please enter at least one article title', variant: 'error' });
        setLoading(false);
        return;
      }

      const requestBody: WikipediaIngestRequest = {
        titles: titlesList,
        language,
        includeSections,
        ...(recursiveDepth > 0 && {
          recursiveDepth,
          maxLinksPerPage,
        }),
      };

      const response = await fetch('/api/ingest/wikipedia', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(requestBody),
      });

      if (!response.ok) {
        const err = await response.json();
        throw new Error(err.error || err.detail || 'Failed to ingest articles');
      }

      const data: WikipediaIngestResponse = await response.json();
      setResults(data);

      const successCount = data.results.filter(r => !r.error).length;
      const crawlInfo = recursiveDepth > 0
        ? ` across ${data.results.length} articles (depth ${recursiveDepth})`
        : '';
      onToast({
        message: `Successfully ingested ${successCount} article${successCount !== 1 ? 's' : ''}${crawlInfo} (${data.totalChunks} chunks)`,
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
      {/* Form Card */}
      <div className="rounded-lg border border-gray-200 dark:border-slate-700 bg-white dark:bg-slate-900 p-6">
        <div className="flex items-center gap-2 mb-4">
          <BookOpen className="h-5 w-5 text-blue-600 dark:text-blue-400" />
          <h3 className="text-lg font-semibold text-gray-900 dark:text-white">
            Wikipedia Article Ingestion
          </h3>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {/* Article Titles */}
          <div>
            <label htmlFor="titles" className="block text-sm font-medium text-gray-700 dark:text-slate-300 mb-1">
              Article Titles <span className="text-red-500">*</span>
            </label>
            <p className="text-xs text-gray-500 dark:text-slate-500 mb-2">
              Enter one or more article titles (comma or newline separated)
            </p>
            <textarea
              id="titles"
              value={titles}
              onChange={(e) => setTitles(e.target.value)}
              placeholder="Machine learning, Artificial intelligence, Neural network"
              rows={4}
              required
              disabled={loading}
              className="w-full rounded border border-gray-300 dark:border-slate-700 bg-white dark:bg-slate-950/60 px-3 py-2 text-sm text-gray-900 dark:text-slate-100 focus:border-sky-500 focus:outline-none disabled:opacity-50"
            />
          </div>

          {/* Language Selector */}
          <div>
            <label htmlFor="language" className="block text-sm font-medium text-gray-700 dark:text-slate-300 mb-1">
              Language
            </label>
            <select
              id="language"
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              disabled={loading}
              className="w-full max-w-xs rounded border border-gray-300 dark:border-slate-700 bg-white dark:bg-slate-950/60 px-3 py-2 text-sm text-gray-900 dark:text-slate-100 focus:border-sky-500 focus:outline-none disabled:opacity-50"
            >
              <option value="en">English (en)</option>
              <option value="es">Spanish (es)</option>
              <option value="fr">French (fr)</option>
              <option value="de">German (de)</option>
              <option value="it">Italian (it)</option>
              <option value="pt">Portuguese (pt)</option>
              <option value="ja">Japanese (ja)</option>
              <option value="zh">Chinese (zh)</option>
            </select>
          </div>

          {/* Include Sections Checkbox */}
          <div className="flex items-center">
            <input
              id="includeSections"
              type="checkbox"
              checked={includeSections}
              onChange={(e) => setIncludeSections(e.target.checked)}
              disabled={loading}
              className="h-4 w-4 rounded border-gray-300 dark:border-slate-700 text-sky-500 focus:ring-sky-500 disabled:opacity-50"
            />
            <label htmlFor="includeSections" className="ml-2 block text-sm text-gray-700 dark:text-slate-300">
              Include section information in metadata
            </label>
          </div>

          {/* Recursive Crawl Checkbox */}
          <div className="flex items-start">
            <input
              id="recursiveCrawl"
              type="checkbox"
              checked={recursiveDepth > 0}
              onChange={(e) => setRecursiveDepth(e.target.checked ? 1 : 0)}
              disabled={loading}
              className="h-4 w-4 mt-0.5 rounded border-gray-300 dark:border-slate-700 text-sky-500 focus:ring-sky-500 disabled:opacity-50"
            />
            <label htmlFor="recursiveCrawl" className="ml-2 block">
              <span className="text-sm text-gray-700 dark:text-slate-300">
                Follow internal links to related articles
              </span>
              <p className="text-xs text-gray-500 dark:text-slate-500 mt-1">
                Automatically discover and ingest linked Wikipedia pages for richer context
              </p>
            </label>
          </div>

          {/* Recursive Crawl Options */}
          {recursiveDepth > 0 && (
            <div className="ml-6 space-y-3 pl-4 border-l-2 border-sky-200 dark:border-sky-800">
              <div>
                <label htmlFor="recursiveDepth" className="block text-sm font-medium text-gray-700 dark:text-slate-300 mb-1">
                  Crawl Depth
                </label>
                <input
                  id="recursiveDepth"
                  type="number"
                  min={1}
                  max={3}
                  value={recursiveDepth}
                  onChange={(e) => setRecursiveDepth(Math.max(1, Math.min(3, Number(e.target.value))))}
                  disabled={loading}
                  className="w-full max-w-xs rounded border border-gray-300 dark:border-slate-700 bg-white dark:bg-slate-950/60 px-3 py-2 text-sm text-gray-900 dark:text-slate-100 focus:border-sky-500 focus:outline-none disabled:opacity-50"
                />
                <p className="text-xs text-gray-500 dark:text-slate-500 mt-1">
                  Depth 1: Starting articles + direct links • Depth 2: + links from those • Depth 3: Maximum
                </p>
              </div>

              <div>
                <label htmlFor="maxLinksPerPage" className="block text-sm font-medium text-gray-700 dark:text-slate-300 mb-1">
                  Max links per page
                </label>
                <input
                  id="maxLinksPerPage"
                  type="number"
                  min={1}
                  max={20}
                  value={maxLinksPerPage}
                  onChange={(e) => setMaxLinksPerPage(Math.max(1, Math.min(20, Number(e.target.value))))}
                  disabled={loading}
                  className="w-full max-w-xs rounded border border-gray-300 dark:border-slate-700 bg-white dark:bg-slate-950/60 px-3 py-2 text-sm text-gray-900 dark:text-slate-100 focus:border-sky-500 focus:outline-none disabled:opacity-50"
                />
                <p className="text-xs text-gray-500 dark:text-slate-500 mt-1">
                  Number of links to follow from each article (1-20)
                </p>
              </div>
            </div>
          )}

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
                  Ingesting...
                </>
              ) : (
                'Ingest Articles'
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
              Fetching Wikipedia articles and creating embeddings...
            </p>
            <p className="mt-1 text-xs text-gray-500 dark:text-slate-500">
              This may take a minute for multiple articles
            </p>
          </div>
        </div>
      )}

      {/* Results */}
      {results && !loading && (
        <div>
          <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-4">
            Ingestion Results
          </h3>
          <ResultsTable
            results={results.results}
            durationMs={results.durationMs}
            totalChunks={results.totalChunks}
          />
        </div>
      )}
    </div>
  );
}
