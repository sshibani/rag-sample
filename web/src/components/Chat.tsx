'use client';

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import ChatMessage from "@/components/ChatMessage";
import Toast from "@/components/Toast";
import { fetchJson, postJson, HttpError } from "@/lib/http";
import type { QueryRequest, QueryResponse, ToastState } from "@/lib/types";

interface ChatProps {
  appName: string;
}

type ChatTurn = {
  id: string;
  role: "user" | "assistant";
  content: string;
  response?: QueryResponse;
};

export default function Chat({ appName }: ChatProps) {
  const [messages, setMessages] = useState<ChatTurn[]>([]);
  const [question, setQuestion] = useState("");
  const [topK, setTopK] = useState<number>(5);
  const [loading, setLoading] = useState(false);
  const [toast, setToast] = useState<ToastState | null>(null);
  const [health, setHealth] = useState<"loading" | "ok" | "error">("loading");

  const resetToast = useCallback(() => setToast(null), []);

  // Load chat history from sessionStorage on mount
  useEffect(() => {
    const saved = sessionStorage.getItem('chatHistory');
    if (saved) {
      try {
        const parsed = JSON.parse(saved);
        if (Array.isArray(parsed) && parsed.length > 0) {
          setMessages(parsed);
        }
      } catch (e) {
        console.error('Failed to parse chat history', e);
      }
    }

    // Load default Top-K from localStorage (set in Settings)
    const savedTopK = localStorage.getItem('defaultTopK');
    if (savedTopK) {
      setTopK(Number(savedTopK));
    }
  }, []);

  // Save chat history to sessionStorage when messages change
  useEffect(() => {
    if (messages.length > 0) {
      // Limit to last 50 messages to avoid storage issues
      const recentMessages = messages.slice(-50);
      sessionStorage.setItem('chatHistory', JSON.stringify(recentMessages));
    }
  }, [messages]);

  const checkHealth = useCallback(async () => {
    setHealth("loading");
    try {
      await fetchJson<Record<string, unknown>>("/api/health", { cache: "no-store" });
      setHealth("ok");
    } catch {
      setHealth("error");
    }
  }, []);

  useEffect(() => {
    checkHealth();
  }, [checkHealth]);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const trimmed = question.trim();
    if (!trimmed || loading) {
      return;
    }

    const userMessage: ChatTurn = {
      id: crypto.randomUUID(),
      role: "user",
      content: trimmed,
    };
    setMessages((prev) => [...prev, userMessage]);
    setQuestion("");
    setLoading(true);

    const request: QueryRequest = {
      question: trimmed,
    };
    if (topK && Number.isFinite(topK)) {
      request.topK = topK;
    }

    try {
      const response = await postJson<QueryResponse>("/api/query", request);
      const assistantMessage: ChatTurn = {
        id: crypto.randomUUID(),
        role: "assistant",
        content: response.answer,
        response,
      };
      setMessages((prev) => [...prev, assistantMessage]);
      setHealth("ok");
    } catch (error) {
      const message = error instanceof HttpError ? error.message : "Failed to fetch answer";
      setToast({ variant: "error", message });
      setHealth("error");
    } finally {
      setLoading(false);
    }
  };

  const disableInput = useMemo(() => loading || health === "error", [loading, health]);

  const clearHistory = () => {
    if (confirm('Clear chat history? This cannot be undone.')) {
      setMessages([]);
      sessionStorage.removeItem('chatHistory');
    }
  };

  return (
    <>
      {health === "error" && (
        <div className="mb-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">
          Backend unavailable. Check FastAPI/Qdrant and try again.
          <button
            type="button"
            className="ml-3 rounded border border-rose-500/60 px-3 py-1 text-xs font-semibold hover:bg-rose-500/20"
            onClick={checkHealth}
            disabled={loading}
          >
            Retry
          </button>
        </div>
      )}

      <div className="flex flex-col gap-4 overflow-hidden">
        <div className="flex-1 space-y-4 overflow-y-auto rounded-lg border border-gray-200 dark:border-slate-800 bg-white dark:bg-slate-950/40 p-4">
          {messages.length === 0 ? (
            <p className="text-sm text-gray-600 dark:text-slate-400">
              Ask {appName} a question about your uploaded documents. Responses include citations and the top retrieved
              snippets.
            </p>
          ) : (
            <>
              <div className="flex justify-end mb-2">
                <button
                  type="button"
                  onClick={clearHistory}
                  className="text-xs text-gray-500 dark:text-slate-500 hover:text-gray-700 dark:hover:text-slate-300 underline"
                >
                  Clear history
                </button>
              </div>
              {messages.map((message) => <ChatMessage key={message.id} {...message} />)}
            </>
          )}
        </div>

        <form onSubmit={handleSubmit} className="space-y-3 rounded-lg border border-gray-200 dark:border-slate-800 bg-gray-50 dark:bg-slate-900/60 p-4">
          <label className="flex flex-col gap-2 text-sm text-gray-700 dark:text-slate-300">
            Question
            <textarea
              className="h-24 rounded border border-gray-300 dark:border-slate-700 bg-white dark:bg-slate-950/60 px-3 py-2 text-sm text-gray-900 dark:text-slate-100 focus:border-sky-500 focus:outline-none"
              placeholder="e.g. Summarize the competitive position of Mistral AI"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  event.currentTarget.form?.requestSubmit();
                }
              }}
              disabled={disableInput}
              required
            />
          </label>
          <div className="flex flex-wrap items-center gap-4 text-xs text-gray-600 dark:text-slate-400">
            <label className="flex items-center gap-2">
              Top K
              <input
                type="number"
                min={1}
                max={20}
                value={topK}
                disabled={disableInput}
                onChange={(event) => setTopK(Number(event.target.value))}
                className="w-20 rounded border border-gray-300 dark:border-slate-700 bg-white dark:bg-slate-950/60 px-2 py-1 text-gray-900 dark:text-slate-100 focus:border-sky-500 focus:outline-none"
              />
            </label>
            <span className="text-gray-500 dark:text-slate-500">Enter to ask · Shift+Enter for newline</span>
            <div className="flex-1" />
            <button
              type="submit"
              disabled={disableInput}
              className="rounded-md border border-sky-500/70 bg-sky-500/20 px-4 py-2 text-sm font-medium text-sky-100 hover:bg-sky-500/30 disabled:border-gray-300 dark:disabled:border-slate-700 disabled:text-gray-500 dark:disabled:text-slate-500"
            >
              {loading ? "Thinking…" : "Send"}
            </button>
          </div>
        </form>
      </div>

      <Toast toast={toast} onDismiss={resetToast} />
    </>
  );
}
