'use client';

import { useState } from 'react';
import type { QueryResponse } from '@/lib/types';
import { getRerankScore, getRerankProvider } from '@/lib/types';

interface RerankDebugPanelProps {
  response: QueryResponse;
}

export default function RerankDebugPanel({ response }: RerankDebugPanelProps) {
  const [isOpen, setIsOpen] = useState(false);

  const provider = getRerankProvider(response);
  const snippetsWithRerank = (response.snippets || [])
    .map((chunk, idx) => ({
      index: idx + 1,
      score: getRerankScore(chunk),
      text: chunk.text.slice(0, 100) + (chunk.text.length > 100 ? '...' : ''),
    }))
    .filter(item => item.score !== null);

  if (snippetsWithRerank.length === 0) {
    return null;
  }

  return (
    <div className="mt-3 border-t border-gray-300 dark:border-slate-700 pt-3">
      <button
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        className="flex items-center gap-2 text-xs font-medium text-purple-400 hover:text-purple-300"
      >
        <span>{isOpen ? '▼' : '▶'}</span>
        <span>Rerank Debug Info</span>
      </button>

      {isOpen && (
        <div className="mt-3 space-y-3">
          {provider && (
            <div className="text-xs text-gray-600 dark:text-slate-400">
              <span className="font-semibold text-gray-700 dark:text-slate-300">Provider:</span> {provider}
            </div>
          )}

          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-gray-300 dark:border-slate-700 text-left">
                  <th className="pb-2 pr-4 font-semibold text-gray-700 dark:text-slate-300">#</th>
                  <th className="pb-2 pr-4 font-semibold text-gray-700 dark:text-slate-300">Rerank Score</th>
                  <th className="pb-2 font-semibold text-gray-700 dark:text-slate-300">Text Preview</th>
                </tr>
              </thead>
              <tbody>
                {snippetsWithRerank.map((item) => (
                  <tr key={item.index} className="border-b border-gray-200 dark:border-slate-800">
                    <td className="py-2 pr-4 text-gray-600 dark:text-slate-400">{item.index}</td>
                    <td className="py-2 pr-4 font-mono text-purple-300">
                      {item.score !== null ? item.score.toFixed(4) : 'N/A'}
                    </td>
                    <td className="py-2 text-gray-700 dark:text-slate-300">{item.text}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
