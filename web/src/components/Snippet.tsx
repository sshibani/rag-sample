'use client';

import type { RetrievedChunk } from "@/lib/types";
import { getRerankScore } from "@/lib/types";
import { DEBUG_RERANK } from "@/lib/config";

interface SnippetProps {
  chunk: RetrievedChunk;
  index: number;
}

export default function Snippet({ chunk, index }: SnippetProps) {
  const metadataEntries = Object.entries(chunk.metadata ?? {}).filter(
    ([key]) => key !== "text",
  );

  const rerankScore = getRerankScore(chunk);
  const showRerankBadge = DEBUG_RERANK && rerankScore !== null;

  return (
    <details className="rounded-lg border border-gray-200 dark:border-slate-800 bg-gray-100 dark:bg-slate-900/70 p-3">
      <summary className="cursor-pointer select-none text-sm font-semibold text-gray-800 dark:text-slate-200">
        <span>Snippet {index + 1} · Score {chunk.score.toFixed(3)}</span>
        {showRerankBadge && (
          <span
            className="ml-2 inline-block rounded bg-purple-500/20 px-2 py-0.5 text-xs font-medium text-purple-300 border border-purple-500/40"
            title={`Rerank score from provider`}
          >
            Rerank: {rerankScore.toFixed(2)}
          </span>
        )}
      </summary>
      <div className="mt-3 space-y-3 text-sm text-gray-800 dark:text-slate-200">
        <p className="whitespace-pre-wrap text-gray-900 dark:text-slate-100">{chunk.text}</p>
        {metadataEntries.length > 0 && (
          <div className="grid gap-1 text-xs text-gray-600 dark:text-slate-400">
            {metadataEntries.map(([key, value]) => (
              <div key={key} className="flex gap-2">
                <span className="w-24 uppercase tracking-wide text-gray-500 dark:text-slate-500">{key}</span>
                <span className="flex-1 text-gray-700 dark:text-slate-300">{String(value)}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </details>
  );
}
