'use client';

import { ExternalLink } from 'lucide-react';

interface ResultsTableProps {
  sources: Array<{
    title: string;
    url: string;
    chunks: number;
  }>;
  errors?: string[];
  durationMs: number;
  totalChunks: number;
}

export default function ResultsTable({ sources, errors, durationMs, totalChunks }: ResultsTableProps) {
  return (
    <div className="space-y-4">
      {/* Summary Stats */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-lg border border-blue-200 dark:border-blue-800 bg-blue-50 dark:bg-blue-900/20 p-4">
          <p className="text-sm font-medium text-blue-600 dark:text-blue-400">Sources Ingested</p>
          <p className="mt-1 text-2xl font-semibold text-blue-900 dark:text-blue-100">
            {sources.length}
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
              <th className="px-6 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500 dark:text-slate-400">
                Chunks
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500 dark:text-slate-400">
                Status
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200 bg-white dark:divide-slate-700 dark:bg-slate-900">
            {sources.map((source, i) => (
              <tr key={i} className="hover:bg-gray-50 dark:hover:bg-slate-800/50">
                <td className="px-6 py-4 text-sm font-medium text-gray-900 dark:text-slate-100">
                  {source.title}
                </td>
                <td className="px-6 py-4 text-sm">
                  <a
                    href={source.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-blue-600 hover:underline dark:text-blue-400"
                  >
                    {source.url.length > 50 ? `${source.url.substring(0, 50)}...` : source.url}
                    <ExternalLink className="h-3 w-3" />
                  </a>
                </td>
                <td className="px-6 py-4 text-sm text-gray-900 dark:text-slate-100">
                  {source.chunks}
                </td>
                <td className="px-6 py-4 text-sm">
                  <span className="inline-flex items-center rounded-full bg-green-100 px-2.5 py-0.5 text-xs font-medium text-green-800 dark:bg-green-900/30 dark:text-green-400">
                    ✓ Success
                  </span>
                </td>
              </tr>
            ))}
            {errors && errors.map((error, i) => (
              <tr key={`error-${i}`} className="bg-red-50 dark:bg-red-900/10">
                <td className="px-6 py-4 text-sm text-gray-900 dark:text-slate-100" colSpan={3}>
                  {error}
                </td>
                <td className="px-6 py-4 text-sm">
                  <span className="inline-flex items-center rounded-full bg-red-100 px-2.5 py-0.5 text-xs font-medium text-red-800 dark:bg-red-900/30 dark:text-red-400">
                    ✗ Failed
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
