'use client';

import { useState, useRef } from 'react';
import { Loader2, Link as LinkIcon, Upload, AlertTriangle } from 'lucide-react';
import ResultsTable from './ResultsTable';
import type { URLIngestRequest, URLIngestResponse, ToastState } from '@/lib/types';

interface URLTabProps {
  onToast: (toast: ToastState) => void;
}

export default function URLTab({ onToast }: URLTabProps) {
  const [urls, setUrls] = useState('');
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState<URLIngestResponse | null>(null);
  const [invalidUrls, setInvalidUrls] = useState<string[]>([]);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const validateUrls = (urlList: string[]): { valid: string[]; invalid: string[] } => {
    const valid: string[] = [];
    const invalid: string[] = [];

    urlList.forEach((url) => {
      try {
        const parsed = new URL(url);
        if (parsed.protocol === 'http:' || parsed.protocol === 'https:') {
          valid.push(url);
        } else {
          invalid.push(url);
        }
      } catch {
        invalid.push(url);
      }
    });

    return { valid, invalid };
  };

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (!file.name.endsWith('.txt')) {
      onToast({ message: 'Please upload a .txt file', variant: 'error' });
      return;
    }

    const reader = new FileReader();
    reader.onload = (event) => {
      const text = event.target?.result as string;
      setUrls(text);
      setInvalidUrls([]);
      onToast({ message: 'File loaded successfully', variant: 'success' });
    };
    reader.onerror = () => {
      onToast({ message: 'Failed to read file', variant: 'error' });
    };
    reader.readAsText(file);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setResults(null);
    setInvalidUrls([]);

    try {
      const urlList = urls
        .split(/[\n,]/)
        .map((u) => u.trim())
        .filter((u) => u.length > 0);

      if (urlList.length === 0) {
        onToast({ message: 'Please enter at least one URL', variant: 'error' });
        setLoading(false);
        return;
      }

      const { valid, invalid } = validateUrls(urlList);

      if (invalid.length > 0) {
        setInvalidUrls(invalid);
        onToast({
          message: `Found ${invalid.length} invalid URL${invalid.length !== 1 ? 's' : ''}. Please fix them before submitting.`,
          variant: 'error',
        });
        setLoading(false);
        return;
      }

      const requestBody: URLIngestRequest = {
        urls: valid,
      };

      const response = await fetch('/api/ingest/url', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(requestBody),
      });

      if (!response.ok) {
        const err = await response.json();
        throw new Error(err.error || err.detail || 'Failed to ingest URLs');
      }

      const data: URLIngestResponse = await response.json();
      setResults(data);

      const successCount = data.results.filter(r => !r.error).length;
      const errorCount = data.results.filter(r => r.error).length;
      const message =
        errorCount > 0
          ? `Ingested ${successCount} URL${successCount !== 1 ? 's' : ''} (${data.totalChunks} chunks). ${errorCount} failed.`
          : `Successfully ingested ${successCount} URL${successCount !== 1 ? 's' : ''} (${data.totalChunks} chunks)`;

      onToast({ message, variant: errorCount > 0 ? 'error' : 'success' });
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
          <LinkIcon className="h-5 w-5 text-blue-600 dark:text-blue-400" />
          <h3 className="text-lg font-semibold text-gray-900 dark:text-white">
            URL Ingestion
          </h3>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {/* URLs Textarea */}
          <div>
            <label htmlFor="urls" className="block text-sm font-medium text-gray-700 dark:text-slate-300 mb-1">
              URLs <span className="text-red-500">*</span>
            </label>
            <p className="text-xs text-gray-500 dark:text-slate-500 mb-2">
              Enter one or more URLs (one per line or comma separated)
            </p>
            <textarea
              id="urls"
              value={urls}
              onChange={(e) => {
                setUrls(e.target.value);
                setInvalidUrls([]);
              }}
              placeholder="https://example.com/article1&#10;https://example.com/article2"
              rows={6}
              required
              disabled={loading}
              className="w-full rounded border border-gray-300 dark:border-slate-700 bg-white dark:bg-slate-950/60 px-3 py-2 font-mono text-sm text-gray-900 dark:text-slate-100 focus:border-sky-500 focus:outline-none disabled:opacity-50"
            />
          </div>

          {/* File Upload */}
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-slate-300 mb-2">
              Or Upload a File
            </label>
            <div className="flex items-center gap-2">
              <input
                ref={fileInputRef}
                type="file"
                accept=".txt"
                onChange={handleFileUpload}
                disabled={loading}
                className="hidden"
              />
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                disabled={loading}
                className="flex items-center gap-2 rounded-md border border-gray-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-4 py-2 text-sm font-medium text-gray-700 dark:text-slate-300 hover:bg-gray-50 dark:hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-sky-500 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed dark:focus:ring-offset-slate-900"
              >
                <Upload className="h-4 w-4" />
                Upload .txt file
              </button>
              <p className="text-xs text-gray-500 dark:text-slate-500">
                One URL per line
              </p>
            </div>
          </div>

          {/* Validation Errors */}
          {invalidUrls.length > 0 && (
            <div className="rounded-lg border border-red-200 dark:border-red-800 bg-red-50 dark:bg-red-900/20 p-4">
              <div className="flex items-start gap-2">
                <AlertTriangle className="h-5 w-5 text-red-600 dark:text-red-400 flex-shrink-0 mt-0.5" />
                <div className="flex-1">
                  <p className="text-sm font-medium text-red-800 dark:text-red-200">
                    Invalid URLs detected:
                  </p>
                  <ul className="mt-2 list-disc list-inside text-sm text-red-700 dark:text-red-300 space-y-1">
                    {invalidUrls.slice(0, 5).map((url, i) => (
                      <li key={i} className="break-all">
                        {url}
                      </li>
                    ))}
                    {invalidUrls.length > 5 && (
                      <li className="text-xs">
                        ...and {invalidUrls.length - 5} more
                      </li>
                    )}
                  </ul>
                </div>
              </div>
            </div>
          )}

          {/* Submit Button */}
          <div className="flex items-center gap-4 pt-2">
            <button
              type="submit"
              disabled={loading || invalidUrls.length > 0}
              className="flex items-center gap-2 rounded-md bg-sky-500 px-4 py-2 text-sm font-medium text-white hover:bg-sky-600 focus:outline-none focus:ring-2 focus:ring-sky-500 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed dark:focus:ring-offset-slate-900"
            >
              {loading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Ingesting...
                </>
              ) : (
                'Ingest URLs'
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
              Fetching URLs and creating embeddings...
            </p>
            <p className="mt-1 text-xs text-gray-500 dark:text-slate-500">
              This may take a minute for multiple URLs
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
