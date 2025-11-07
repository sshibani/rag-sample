'use client';

import { useState, useEffect } from 'react';
import { Trash2, ChevronLeft, ChevronRight } from 'lucide-react';
import type { ListPointsResponse, PointListItem } from '@/lib/types';

interface AdminDocsBrowserProps {
  onSuccess: (message: string) => void;
  onError: (message: string) => void;
  refreshTrigger?: number;
}

export default function AdminDocsBrowser({
  onSuccess,
  onError,
  refreshTrigger,
}: AdminDocsBrowserProps) {
  const [docIdFilter, setDocIdFilter] = useState('');
  const [limit, setLimit] = useState(20);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<ListPointsResponse | null>(null);
  const [deleteConfirm, setDeleteConfirm] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  const fetchDocs = async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({
        limit: String(limit),
        offset: String(offset),
      });
      if (docIdFilter.trim()) {
        params.append('docId', docIdFilter.trim());
      }

      const response = await fetch(`/api/admin/docs?${params.toString()}`);
      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Failed to fetch documents');
      }
      const result: ListPointsResponse = await response.json();
      setData(result);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch documents';
      onError(message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDocs();
  }, [offset, limit, refreshTrigger]);

  const handleFilter = () => {
    setOffset(0);
    fetchDocs();
  };

  const handleDelete = async (docId: string) => {
    setDeleting(true);
    try {
      const response = await fetch(`/api/admin/docs/${encodeURIComponent(docId)}`, {
        method: 'DELETE',
      });
      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Failed to delete document');
      }
      const result = await response.json();
      onSuccess(`Deleted ${result.deleted} points for document: ${docId}`);
      setDeleteConfirm(null);
      fetchDocs();
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to delete document';
      onError(message);
    } finally {
      setDeleting(false);
    }
  };

  const totalPages = data && data.total ? Math.ceil(data.total / limit) : 0;
  const currentPage = Math.floor(offset / limit) + 1;

  const goToPage = (page: number) => {
    setOffset((page - 1) * limit);
  };

  // Get unique doc_ids from the current page
  const uniqueDocIds = data
    ? Array.from(new Set(data.points.map((p) => p.payload?.doc_id as string).filter(Boolean)))
    : [];

  return (
    <div className="rounded-xl border border-gray-200 dark:border-slate-800 bg-gray-50/50 dark:bg-slate-900/40 p-6">
      <h3 className="text-lg font-medium text-gray-800 dark:text-slate-200">Documents Browser</h3>
      <p className="mt-1 text-xs text-gray-500 dark:text-slate-500">
        Browse and manage documents in the vector store
      </p>

      {/* Filter Controls */}
      <div className="mt-6 flex flex-wrap items-end gap-3">
        <div className="flex-1 min-w-[200px]">
          <label htmlFor="doc-id-filter" className="block text-sm font-medium text-gray-700 dark:text-slate-300">
            Filter by doc_id
          </label>
          <input
            id="doc-id-filter"
            type="text"
            value={docIdFilter}
            onChange={(e) => setDocIdFilter(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleFilter()}
            placeholder="Optional: enter doc_id..."
            className="mt-2 w-full rounded border border-gray-300 dark:border-slate-700 bg-white dark:bg-slate-950/60 px-3 py-2 text-sm text-gray-900 dark:text-slate-100 focus:border-sky-500 focus:outline-none"
          />
        </div>
        <div className="w-32">
          <label htmlFor="limit" className="block text-sm font-medium text-gray-700 dark:text-slate-300">
            Limit
          </label>
          <select
            id="limit"
            value={limit}
            onChange={(e) => {
              setLimit(Number(e.target.value));
              setOffset(0);
            }}
            className="mt-2 w-full rounded border border-gray-300 dark:border-slate-700 bg-white dark:bg-slate-950/60 px-3 py-2 text-sm text-gray-900 dark:text-slate-100 focus:border-sky-500 focus:outline-none"
          >
            <option value={10}>10</option>
            <option value={20}>20</option>
            <option value={50}>50</option>
            <option value={100}>100</option>
          </select>
        </div>
        <button
          onClick={handleFilter}
          disabled={loading}
          className="rounded-md border border-sky-500/70 bg-sky-500/20 px-4 py-2 text-sm font-medium text-sky-100 hover:bg-sky-500/30 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {loading ? 'Loading...' : 'Apply Filter'}
        </button>
      </div>

      {/* Results */}
      {data && (
        <div className="mt-6">
          <div className="flex items-baseline justify-between">
            <p className="text-sm text-gray-600 dark:text-slate-400">
              Showing {data.points.length} of {data.total} points
            </p>
            {uniqueDocIds.length > 0 && (
              <p className="text-xs text-gray-500 dark:text-slate-500">
                {uniqueDocIds.length} unique document{uniqueDocIds.length !== 1 ? 's' : ''}
              </p>
            )}
          </div>

          {/* Documents by doc_id */}
          {uniqueDocIds.length > 0 && (
            <div className="mt-4 space-y-4">
              {uniqueDocIds.map((docId) => {
                const docPoints = data.points.filter((p) => p.payload?.doc_id === docId);
                const firstPoint = docPoints[0];
                const source = firstPoint.payload?.source as string | undefined;

                return (
                  <div
                    key={docId}
                    className="rounded-lg border border-gray-200 dark:border-slate-800 bg-white dark:bg-slate-950/40 p-4"
                  >
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <div className="flex items-baseline gap-2">
                          <span className="text-sm font-medium text-gray-800 dark:text-slate-200">{docId}</span>
                          <span className="text-xs text-gray-500 dark:text-slate-500">
                            {docPoints.length} point{docPoints.length !== 1 ? 's' : ''}
                          </span>
                        </div>
                        {source && (
                          <p className="mt-1 text-xs text-gray-600 dark:text-slate-400">
                            <span className="font-medium">source:</span> {source}
                          </p>
                        )}
                        {firstPoint.vector && (
                          <p className="mt-1 text-xs text-gray-500 dark:text-slate-500">
                            Vector dimension: {firstPoint.vector.length}
                          </p>
                        )}
                      </div>
                      <button
                        onClick={() => setDeleteConfirm(docId)}
                        disabled={deleting}
                        className="ml-3 flex items-center gap-1 rounded border border-red-500/70 bg-red-500/20 px-3 py-1.5 text-xs font-medium text-red-100 hover:bg-red-500/30 disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        <Trash2 className="h-3 w-3" />
                        Delete
                      </button>
                    </div>

                    {/* Show sample points */}
                    <div className="mt-3 space-y-1">
                      {docPoints.slice(0, 3).map((point) => {
                        const text = point.payload?.text;
                        const textStr = typeof text === 'string' ? text : null;
                        return (
                          <div
                            key={point.id}
                            className="flex items-baseline gap-2 text-xs text-gray-500 dark:text-slate-500"
                          >
                            <span className="font-mono">{point.id}</span>
                            {textStr && (
                              <span className="truncate text-gray-600 dark:text-slate-400">
                                {textStr.slice(0, 100)}...
                              </span>
                            )}
                          </div>
                        );
                      })}
                      {docPoints.length > 3 && (
                        <p className="text-xs text-gray-400 dark:text-slate-600">
                          ...and {docPoints.length - 3} more
                        </p>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {/* No results */}
          {data.points.length === 0 && (
            <p className="mt-4 text-sm text-gray-600 dark:text-slate-400">No documents found</p>
          )}

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="mt-6 flex items-center justify-between border-t border-gray-200 dark:border-slate-800 pt-4">
              <p className="text-xs text-gray-500 dark:text-slate-500">
                Page {currentPage} of {totalPages}
              </p>
              <div className="flex gap-2">
                <button
                  onClick={() => goToPage(currentPage - 1)}
                  disabled={currentPage === 1 || loading}
                  className="rounded border border-gray-300 dark:border-slate-700 bg-gray-100 dark:bg-slate-800/50 p-1.5 text-gray-700 dark:text-slate-300 hover:bg-gray-200 dark:hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  <ChevronLeft className="h-4 w-4" />
                </button>
                <button
                  onClick={() => goToPage(currentPage + 1)}
                  disabled={currentPage === totalPages || loading}
                  className="rounded border border-gray-300 dark:border-slate-700 bg-gray-100 dark:bg-slate-800/50 p-1.5 text-gray-700 dark:text-slate-300 hover:bg-gray-200 dark:hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  <ChevronRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Delete Confirmation Modal */}
      {deleteConfirm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <div className="w-full max-w-md rounded-xl border border-gray-300 dark:border-slate-700 bg-white dark:bg-slate-900 p-6 shadow-xl">
            <h4 className="text-xl font-semibold text-gray-900 dark:text-white">Delete Document</h4>
            <p className="mt-3 text-sm text-gray-700 dark:text-slate-300">
              This will delete all points for document:{' '}
              <span className="font-mono text-gray-900 dark:text-slate-100">{deleteConfirm}</span>
            </p>
            <p className="mt-2 text-sm text-gray-600 dark:text-slate-400">This action cannot be undone.</p>

            <div className="mt-6 flex justify-end gap-3">
              <button
                onClick={() => setDeleteConfirm(null)}
                disabled={deleting}
                className="rounded-md border border-gray-300 dark:border-slate-700 bg-gray-100 dark:bg-slate-800/50 px-4 py-2 text-sm font-medium text-gray-700 dark:text-slate-300 hover:bg-gray-200 dark:hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                onClick={() => handleDelete(deleteConfirm)}
                disabled={deleting}
                className="rounded-md border border-red-500/70 bg-red-500/20 px-4 py-2 text-sm font-medium text-red-100 hover:bg-red-500/30 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {deleting ? 'Deleting...' : 'Delete'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
