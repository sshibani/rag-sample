'use client';

import { useState, useEffect } from 'react';
import { RefreshCw } from 'lucide-react';
import type { CollectionStatsResponse } from '@/lib/types';

interface AdminStatsProps {
  collectionName: string;
  onError: (message: string) => void;
}

export default function AdminStats({ collectionName, onError }: AdminStatsProps) {
  const [stats, setStats] = useState<CollectionStatsResponse | null>(null);
  const [loading, setLoading] = useState(false);

  const fetchStats = async () => {
    setLoading(true);
    try {
      const response = await fetch(`/api/admin/collections/${encodeURIComponent(collectionName)}/stats`);
      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Failed to fetch stats');
      }
      const data: CollectionStatsResponse = await response.json();
      setStats(data);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch stats';
      onError(message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchStats();
  }, [collectionName]);

  if (!stats && !loading) {
    return null;
  }

  return (
    <div className="rounded-xl border border-gray-200 dark:border-slate-800 bg-gray-50/50 dark:bg-slate-900/40 p-6">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-lg font-medium text-gray-800 dark:text-slate-200">Collection Overview</h3>
          <p className="mt-1 text-xs text-gray-500 dark:text-slate-500">
            Current collection: <span className="font-mono text-gray-600 dark:text-slate-400">{collectionName}</span>
          </p>
        </div>
        <button
          onClick={fetchStats}
          disabled={loading}
          className="rounded-md border border-gray-300 dark:border-slate-700 bg-gray-100 dark:bg-slate-800/50 p-2 text-gray-700 dark:text-slate-300 hover:bg-gray-200 dark:hover:bg-slate-800 hover:text-gray-900 dark:hover:text-slate-100 disabled:cursor-not-allowed disabled:opacity-50"
          aria-label="Refresh stats"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
        </button>
      </div>

      {stats && (
        <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
          <StatCard label="Vectors" value={stats.vectorsCount.toLocaleString()} />
          {stats.pointsCount !== undefined && (
            <StatCard label="Points" value={stats.pointsCount.toLocaleString()} />
          )}
          {stats.segmentsCount !== undefined && (
            <StatCard label="Segments" value={stats.segmentsCount} />
          )}
          {stats.vectorDim && (
            <StatCard label="Dimension" value={stats.vectorDim} />
          )}
          {stats.distance && (
            <StatCard label="Distance" value={stats.distance} />
          )}
          <StatCard label="Status" value={stats.status} valueClassName="capitalize" />
          {stats.optimizerStatus && (
            <StatCard label="Optimizer" value={stats.optimizerStatus} valueClassName="capitalize" />
          )}
          {stats.indexedVectorsCount !== undefined && (
            <StatCard label="Indexed" value={stats.indexedVectorsCount.toLocaleString()} />
          )}
        </div>
      )}
    </div>
  );
}

interface StatCardProps {
  label: string;
  value: string | number;
  valueClassName?: string;
}

function StatCard({ label, value, valueClassName = '' }: StatCardProps) {
  return (
    <div className="rounded-lg border border-gray-200 dark:border-slate-800 bg-white dark:bg-slate-950/40 p-3">
      <p className="text-xs text-gray-500 dark:text-slate-500">{label}</p>
      <p className={`mt-1 text-lg font-semibold text-gray-800 dark:text-slate-200 ${valueClassName}`}>
        {value}
      </p>
    </div>
  );
}
