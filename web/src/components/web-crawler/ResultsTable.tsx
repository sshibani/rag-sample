'use client';

import { ExternalLink } from 'lucide-react';
import type { WebIngestResult } from '@/lib/types';

interface ResultsTableProps {
  results: WebIngestResult[];
  durationMs: number;
  totalChunks: number;
}

export default function ResultsTable({ results, durationMs, totalChunks }: ResultsTableProps) {
  // Helper to construct URL for Wikipedia articles
  const getUrl = (result: WebIngestResult): string => {
    if (result.sourceType === 'wikipedia') {
      // Construct Wikipedia URL from title
      const encodedTitle = encodeURIComponent(result.source.replace(/ /g, '_'));
      return `https://en.wikipedia.org/wiki/${encodedTitle}`;
    }
    // For other types, source is already the URL
    return result.source;
  };

  // Helper to get display name
  const getDisplayName = (result: WebIngestResult): string => {
    return result.source;
  };

  // Check if recursive crawling was used
  const hasDepthInfo = results.some(r => r.crawlDepth !== undefined);

  // Calculate depth distribution
  const depthDistribution = hasDepthInfo
    ? results.reduce((acc, r) => {
        const depth = r.crawlDepth ?? 0;
        acc[depth] = (acc[depth] || 0) + 1;
        return acc;
      }, {} as Record<number, number>)
    : {};

  return (
    <div className="space-y-4">
      {/* Summary Stats */}
      <div className={`grid grid-cols-1 gap-4 ${hasDepthInfo ? 'sm:grid-cols-4' : 'sm:grid-cols-3'}`}>
        <div className="rounded-lg border border-blue-200 dark:border-blue-800 bg-blue-50 dark:bg-blue-900/20 p-4">
          <p className="text-sm font-medium text-blue-600 dark:text-blue-400">Sources Processed</p>
          <p className="mt-1 text-2xl font-semibold text-blue-900 dark:text-blue-100">
            {results.filter(r => !r.error).length} / {results.length}
          </p>
        </div>
        <div className="rounded-lg border border-green-200 dark:border-green-800 bg-green-50 dark:bg-green-900/20 p-4">
          <p className="text-sm font-medium text-green-600 dark:text-green-400">Total Chunks</p>
          <p className="mt-1 text-2xl font-semibold text-green-900 dark:text-green-100">
            {totalChunks}
          </p>
        </div>
        <div className="rounded-lg border border-purple-200 dark:border-purple-800 bg-purple-50 dark:bg-purple-900/20 p-4">
          <p className="text-sm font-medium text-purple-600 dark:text-purple-400">Duration</p>
          <p className="mt-1 text-2xl font-semibold text-purple-900 dark:text-purple-100">
            {(durationMs / 1000).toFixed(1)}s
          </p>
        </div>
        {hasDepthInfo && (
          <div className="rounded-lg border border-indigo-200 dark:border-indigo-800 bg-indigo-50 dark:bg-indigo-900/20 p-4">
            <p className="text-sm font-medium text-indigo-600 dark:text-indigo-400">Depth Distribution</p>
            <p className="mt-1 text-sm font-semibold text-indigo-900 dark:text-indigo-100">
              {Object.entries(depthDistribution)
                .sort(([a], [b]) => Number(a) - Number(b))
                .map(([depth, count]) => `D${depth}: ${count}`)
                .join(' • ')}
            </p>
          </div>
        )}
      </div>

      {/* Results Table */}
      <div className="overflow-x-auto rounded-lg border border-gray-200 dark:border-slate-700">
        <table className="min-w-full divide-y divide-gray-200 dark:divide-slate-700">
          <thead className="bg-gray-50 dark:bg-slate-800">
            <tr>
              <th className="px-6 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500 dark:text-slate-400">
                Source
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500 dark:text-slate-400">
                URL
              </th>
              {hasDepthInfo && (
                <th className="px-6 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500 dark:text-slate-400">
                  Depth
                </th>
              )}
              <th className="px-6 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500 dark:text-slate-400">
                Chunks
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500 dark:text-slate-400">
                Status
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200 bg-white dark:divide-slate-700 dark:bg-slate-900">
            {results.map((result, i) => {
              const hasError = !!result.error;
              const url = getUrl(result);
              const displayName = getDisplayName(result);

              return (
                <tr
                  key={i}
                  className={hasError ? "bg-red-50 dark:bg-red-900/10" : "hover:bg-gray-50 dark:hover:bg-slate-800/50"}
                >
                  <td className="px-6 py-4 text-sm font-medium text-gray-900 dark:text-slate-100">
                    <div>
                      <div className="flex items-center gap-1">
                        {result.isRootPage && <span className="text-yellow-500">⭐</span>}
                        {displayName}
                      </div>
                      {result.sourcePageTitle && (
                        <div className="text-xs text-gray-500 dark:text-slate-500 mt-1">
                          from: {result.sourcePageTitle}
                        </div>
                      )}
                    </div>
                  </td>
                  <td className="px-6 py-4 text-sm">
                    {hasError ? (
                      <span className="text-red-600 dark:text-red-400 text-xs">
                        {result.error}
                      </span>
                    ) : (
                      <a
                        href={url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 text-blue-600 hover:underline dark:text-blue-400"
                      >
                        {url.length > 50 ? `${url.substring(0, 50)}...` : url}
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </td>
                  {hasDepthInfo && (
                    <td className="px-6 py-4 text-sm">
                      {result.crawlDepth !== undefined ? (
                        <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${
                          result.crawlDepth === 0
                            ? 'bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-400'
                            : result.crawlDepth === 1
                            ? 'bg-purple-100 text-purple-800 dark:bg-purple-900/30 dark:text-purple-400'
                            : 'bg-pink-100 text-pink-800 dark:bg-pink-900/30 dark:text-pink-400'
                        }`}>
                          {result.crawlDepth}
                        </span>
                      ) : (
                        <span className="text-gray-400 dark:text-slate-500">—</span>
                      )}
                    </td>
                  )}
                  <td className="px-6 py-4 text-sm text-gray-900 dark:text-slate-100">
                    {result.chunksAdded}
                  </td>
                  <td className="px-6 py-4 text-sm">
                    {hasError ? (
                      <span className="inline-flex items-center rounded-full bg-red-100 px-2.5 py-0.5 text-xs font-medium text-red-800 dark:bg-red-900/30 dark:text-red-400">
                        ✗ Failed
                      </span>
                    ) : (
                      <span className="inline-flex items-center rounded-full bg-green-100 px-2.5 py-0.5 text-xs font-medium text-green-800 dark:bg-green-900/30 dark:text-green-400">
                        ✓ Success
                      </span>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
