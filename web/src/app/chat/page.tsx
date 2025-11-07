import Chat from "@/components/Chat";
import { APP_NAME } from "@/lib/config";

export default function ChatPage() {
  return (
    <div className="flex flex-col gap-6">
      <section className="rounded-xl border border-gray-200 dark:border-slate-800 bg-gray-50/50 dark:bg-slate-900/40 p-6">
        <h2 className="text-xl font-semibold text-gray-900 dark:text-white">Ask a question</h2>
        <p className="mt-1 text-sm text-gray-600 dark:text-slate-400">
          Chat with your uploaded documents using retrieval-augmented generation.
        </p>
        <div className="mt-4">
          <Chat appName={APP_NAME} />
        </div>
      </section>
    </div>
  );
}
