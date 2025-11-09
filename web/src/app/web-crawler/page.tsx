'use client';

import { useState } from 'react';
import WikipediaTab from '@/components/web-crawler/WikipediaTab';
import GoogleSearchTab from '@/components/web-crawler/GoogleSearchTab';
import URLTab from '@/components/web-crawler/URLTab';
import Toast from '@/components/Toast';
import type { ToastState } from '@/lib/types';

type TabType = 'wikipedia' | 'google' | 'urls';

export default function WebCrawlerPage() {
  const [activeTab, setActiveTab] = useState<TabType>('wikipedia');
  const [toast, setToast] = useState<ToastState | null>(null);

  const showToast = (toastState: ToastState) => {
    setToast(toastState);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight text-gray-900 dark:text-white">
          Web Crawler
        </h1>
        <p className="mt-2 text-sm text-gray-600 dark:text-slate-400">
          Ingest content from Wikipedia, Google Search, or web URLs
        </p>
      </div>

      {/* Tab Navigation */}
      <div className="border-b border-gray-200 dark:border-slate-700">
        <nav className="-mb-px flex space-x-8" aria-label="Tabs">
          <button
            onClick={() => setActiveTab('wikipedia')}
            className={`whitespace-nowrap border-b-2 py-4 px-1 text-sm font-medium transition-colors ${
              activeTab === 'wikipedia'
                ? 'border-sky-500 text-sky-600 dark:text-sky-400'
                : 'border-transparent text-gray-500 hover:border-gray-300 hover:text-gray-700 dark:text-slate-400 dark:hover:text-slate-300'
            }`}
            aria-current={activeTab === 'wikipedia' ? 'page' : undefined}
          >
            Wikipedia
          </button>
          <button
            onClick={() => setActiveTab('google')}
            className={`whitespace-nowrap border-b-2 py-4 px-1 text-sm font-medium transition-colors ${
              activeTab === 'google'
                ? 'border-sky-500 text-sky-600 dark:text-sky-400'
                : 'border-transparent text-gray-500 hover:border-gray-300 hover:text-gray-700 dark:text-slate-400 dark:hover:text-slate-300'
            }`}
            aria-current={activeTab === 'google' ? 'page' : undefined}
          >
            Google Search
          </button>
          <button
            onClick={() => setActiveTab('urls')}
            className={`whitespace-nowrap border-b-2 py-4 px-1 text-sm font-medium transition-colors ${
              activeTab === 'urls'
                ? 'border-sky-500 text-sky-600 dark:text-sky-400'
                : 'border-transparent text-gray-500 hover:border-gray-300 hover:text-gray-700 dark:text-slate-400 dark:hover:text-slate-300'
            }`}
            aria-current={activeTab === 'urls' ? 'page' : undefined}
          >
            URLs
          </button>
        </nav>
      </div>

      {/* Tab Content */}
      <div className="mt-6">
        {activeTab === 'wikipedia' && <WikipediaTab onToast={showToast} />}
        {activeTab === 'google' && <GoogleSearchTab onToast={showToast} />}
        {activeTab === 'urls' && <URLTab onToast={showToast} />}
      </div>

      {/* Toast Notifications */}
      <Toast toast={toast} onDismiss={() => setToast(null)} />
    </div>
  );
}
