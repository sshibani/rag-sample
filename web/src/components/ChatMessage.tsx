'use client';

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import SourceBadge from "@/components/SourceBadge";
import Snippet from "@/components/Snippet";
import RerankDebugPanel from "@/components/RerankDebugPanel";
import type { QueryResponse } from "@/lib/types";
import { DEBUG_RERANK } from "@/lib/config";
import clsx from "clsx";

interface ChatMessageProps {
  role: "user" | "assistant";
  content: string;
  response?: QueryResponse;
}

export default function ChatMessage({ role, content, response }: ChatMessageProps) {
  const isUser = role === "user";

  return (
    <div className={clsx("flex w-full", isUser ? "justify-end" : "justify-start")}>
      <div
        className={clsx(
          "max-w-full rounded-2xl border px-4 py-3 text-sm shadow-md sm:max-w-2xl",
          isUser
            ? "border-sky-500/40 bg-sky-500/10 text-sky-100"
            : "border-gray-200 dark:border-slate-800 bg-gray-100 dark:bg-slate-900/70 text-gray-900 dark:text-slate-100",
        )}
      >
        {isUser ? (
          <p className="whitespace-pre-wrap">{content}</p>
        ) : (
          <div className="prose dark:prose-invert max-w-none text-sm">
            <ReactMarkdown remarkPlugins={[remarkGfm as any]}>{content}</ReactMarkdown>
          </div>
        )}

        {!isUser && response && (
          <div className="mt-3 space-y-3">
            {response.citations && response.citations.length > 0 && (
              <div className="flex flex-wrap gap-2">
                {response.citations.map((citation) => (
                  <SourceBadge
                    key={citation.docId + ':' + citation.chunkId}
                    label={`${citation.docId}:${citation.chunkId}`}
                  />
                ))}
              </div>
            )}

            {response.snippets && response.snippets.length > 0 && (
              <div className="space-y-2">
                {response.snippets.map((chunk, idx) => (
                  <Snippet key={chunk.id} chunk={chunk} index={idx} />
                ))}
              </div>
            )}

            {DEBUG_RERANK && <RerankDebugPanel response={response} />}
          </div>
        )}
      </div>
    </div>
  );
}
