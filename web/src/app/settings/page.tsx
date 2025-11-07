'use client';

import { useState, useEffect } from 'react';
import { Save } from 'lucide-react';
import AdminStats from '@/components/admin/AdminStats';
import AdminActions from '@/components/admin/AdminActions';
import AdminDebugSearch from '@/components/admin/AdminDebugSearch';
import AdminDocsBrowser from '@/components/admin/AdminDocsBrowser';
import Toast from '@/components/Toast';
import ThemeToggle from '@/components/ThemeToggle';
import type { ToastState } from '@/lib/types';

const DEFAULT_COLLECTION = process.env.NEXT_PUBLIC_DEFAULT_COLLECTION || 'docs';

export default function SettingsPage() {
  const [topK, setTopK] = useState<number>(5);
  const [debugMode, setDebugMode] = useState<boolean>(false);
  const [filters, setFilters] = useState<string>('');
  const [saved, setSaved] = useState<boolean>(false);
  const [toast, setToast] = useState<ToastState | null>(null);
  const [refreshTrigger, setRefreshTrigger] = useState(0);

  // Load settings from localStorage on mount
  useEffect(() => {
    const savedTopK = localStorage.getItem('defaultTopK');
    const savedDebug = localStorage.getItem('debugMode');
    const savedFilters = localStorage.getItem('defaultFilters');

    if (savedTopK) setTopK(Number(savedTopK));
    if (savedDebug) setDebugMode(savedDebug === 'true');
    if (savedFilters) setFilters(savedFilters);
  }, []);

  const handleSave = () => {
    localStorage.setItem('defaultTopK', String(topK));
    localStorage.setItem('debugMode', String(debugMode));
    localStorage.setItem('defaultFilters', filters);

    setSaved(true);
    setTimeout(() => setSaved(false), 3000);
  };

  const showToast = (message: string, variant: 'success' | 'error') => {
    setToast({ message, variant });
  };

  const handleCollectionChange = () => {
    setRefreshTrigger((prev) => prev + 1);
  };

  return (
    <div className="flex flex-col gap-6">
      {/* User Preferences Section */}
      <div className="max-w-2xl rounded-xl border border-gray-200 dark:border-slate-800 bg-gray-50/50 dark:bg-slate-900/40 p-6">
        <h2 className="text-2xl font-semibold text-gray-900 dark:text-white">User Preferences</h2>
        <p className="mt-1 text-sm text-gray-600 dark:text-slate-400">
          Configure default query parameters and UI preferences.
        </p>

        <div className="mt-6 space-y-6">
          {/* Query Settings Section */}
          <section>
            <h3 className="text-lg font-medium text-gray-800 dark:text-slate-200">Query Settings</h3>
            <div className="mt-4 space-y-4">
              {/* Top-K Input */}
              <div>
                <label htmlFor="topK" className="block text-sm font-medium text-gray-700 dark:text-slate-300">
                  Default Top-K
                </label>
                <p className="mt-1 text-xs text-gray-500 dark:text-slate-500">
                  Number of document chunks to retrieve (1-20)
                </p>
                <input
                  id="topK"
                  type="number"
                  min={1}
                  max={20}
                  value={topK}
                  onChange={(e) => setTopK(Number(e.target.value))}
                  className="mt-2 w-32 rounded border border-gray-300 dark:border-slate-700 bg-white dark:bg-slate-950/60 px-3 py-2 text-sm text-gray-900 dark:text-slate-100 focus:border-sky-500 focus:outline-none"
                />
              </div>

              {/* Filters Textarea */}
              <div>
                <label htmlFor="filters" className="block text-sm font-medium text-gray-700 dark:text-slate-300">
                  Default Filters (JSON, optional)
                </label>
                <p className="mt-1 text-xs text-gray-500 dark:text-slate-500">
                  Qdrant filter syntax. Leave empty for no filters.
                </p>
                <textarea
                  id="filters"
                  value={filters}
                  onChange={(e) => setFilters(e.target.value)}
                  placeholder='{"must": [{"key": "source", "match": {"value": "handbook.md"}}]}'
                  rows={4}
                  className="mt-2 w-full rounded border border-gray-300 dark:border-slate-700 bg-white dark:bg-slate-950/60 px-3 py-2 font-mono text-xs text-gray-900 dark:text-slate-100 focus:border-sky-500 focus:outline-none"
                />
              </div>
            </div>
          </section>

          {/* UI Preferences Section */}
          <section>
            <h3 className="text-lg font-medium text-gray-800 dark:text-slate-200">UI Preferences</h3>
            <div className="mt-4 space-y-4">
              {/* Theme Toggle */}
              <ThemeToggle />

              {/* Debug Mode Toggle */}
              <div className="flex items-center justify-between">
                <div>
                  <label htmlFor="debugMode" className="block text-sm font-medium text-gray-700 dark:text-slate-300">
                    Debug Mode
                  </label>
                  <p className="mt-1 text-xs text-gray-500 dark:text-slate-500">
                    Show rerank scores and performance metrics
                  </p>
                </div>
                <button
                  id="debugMode"
                  type="button"
                  role="switch"
                  aria-checked={debugMode}
                  onClick={() => setDebugMode(!debugMode)}
                  className={`relative inline-flex h-6 w-11 flex-shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none focus:ring-2 focus:ring-sky-500 focus:ring-offset-2 focus:ring-offset-white dark:focus:ring-offset-slate-900 ${
                    debugMode ? 'bg-sky-500' : 'bg-gray-200 dark:bg-slate-700'
                  }`}
                >
                  <span
                    className={`pointer-events-none inline-block h-5 w-5 transform rounded-full bg-white shadow ring-0 transition duration-200 ease-in-out ${
                      debugMode ? 'translate-x-5' : 'translate-x-0'
                    }`}
                  />
                </button>
              </div>
            </div>
          </section>

          {/* Save Button */}
          <div className="flex items-center gap-4 border-t border-gray-200 dark:border-slate-800 pt-6">
            <button
              onClick={handleSave}
              className="flex items-center gap-2 rounded-md border border-sky-500/70 bg-sky-500/20 px-4 py-2 text-sm font-medium text-sky-100 hover:bg-sky-500/30 focus:outline-none focus:ring-2 focus:ring-sky-500 focus:ring-offset-2 focus:ring-offset-white dark:focus:ring-offset-slate-900"
            >
              <Save className="h-4 w-4" />
              Save Settings
            </button>
            {saved && (
              <span className="text-sm text-green-400">Settings saved successfully!</span>
            )}
          </div>
        </div>
      </div>

      {/* Admin Section Divider */}
      <div className="border-t border-gray-300 dark:border-slate-700">
        <h2 className="mt-6 text-2xl font-semibold text-gray-900 dark:text-white">Admin Controls</h2>
        <p className="mt-1 text-sm text-gray-600 dark:text-slate-400">
          Manage and monitor the vector datastore
        </p>
      </div>

      {/* Collection Stats */}
      <AdminStats
        collectionName={DEFAULT_COLLECTION}
        onError={(msg) => showToast(msg, 'error')}
      />

      {/* Maintenance Actions */}
      <AdminActions
        collectionName={DEFAULT_COLLECTION}
        onSuccess={(msg) => showToast(msg, 'success')}
        onError={(msg) => showToast(msg, 'error')}
        onCollectionChange={handleCollectionChange}
      />

      {/* Debug Search */}
      <AdminDebugSearch onError={(msg) => showToast(msg, 'error')} />

      {/* Documents Browser */}
      <AdminDocsBrowser
        onSuccess={(msg) => showToast(msg, 'success')}
        onError={(msg) => showToast(msg, 'error')}
        refreshTrigger={refreshTrigger}
      />

      {/* Toast Notifications */}
      <Toast toast={toast} onDismiss={() => setToast(null)} />
    </div>
  );
}
