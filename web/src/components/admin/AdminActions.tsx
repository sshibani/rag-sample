'use client';

import { useState } from 'react';
import { Trash2, RefreshCcw, Droplet } from 'lucide-react';

interface AdminActionsProps {
  collectionName: string;
  onSuccess: (message: string) => void;
  onError: (message: string) => void;
  onCollectionChange?: () => void;
}

export default function AdminActions({
  collectionName,
  onSuccess,
  onError,
  onCollectionChange,
}: AdminActionsProps) {
  const [loading, setLoading] = useState(false);
  const [showFlushConfirm, setShowFlushConfirm] = useState(false);
  const [showRecreateConfirm, setShowRecreateConfirm] = useState(false);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [deleteConfirmText, setDeleteConfirmText] = useState('');

  const handleFlush = async () => {
    setLoading(true);
    try {
      const response = await fetch('/api/admin/collections/flush', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ collection: collectionName }),
      });
      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Failed to flush collection');
      }
      const data = await response.json();
      onSuccess(`Flushed collection: ${data.deleted} points deleted`);
      onCollectionChange?.();
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to flush collection';
      onError(message);
    } finally {
      setLoading(false);
      setShowFlushConfirm(false);
    }
  };

  const handleRecreate = async () => {
    setLoading(true);
    try {
      const response = await fetch(`/api/admin/collections/${encodeURIComponent(collectionName)}/recreate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
      });
      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Failed to recreate collection');
      }
      const data = await response.json();
      onSuccess(`Recreated collection with vector dimension: ${data.vectorDim}`);
      onCollectionChange?.();
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to recreate collection';
      onError(message);
    } finally {
      setLoading(false);
      setShowRecreateConfirm(false);
    }
  };

  const handleDelete = async () => {
    if (deleteConfirmText !== collectionName) {
      onError('Collection name does not match');
      return;
    }

    setLoading(true);
    try {
      const response = await fetch(`/api/admin/collections/${encodeURIComponent(collectionName)}`, {
        method: 'DELETE',
      });
      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Failed to delete collection');
      }
      onSuccess(`Deleted collection: ${collectionName}`);
      onCollectionChange?.();
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to delete collection';
      onError(message);
    } finally {
      setLoading(false);
      setShowDeleteConfirm(false);
      setDeleteConfirmText('');
    }
  };

  return (
    <div className="rounded-xl border border-gray-200 dark:border-slate-800 bg-gray-50/50 dark:bg-slate-900/40 p-6">
      <h3 className="text-lg font-medium text-gray-800 dark:text-slate-200">Maintenance Actions</h3>
      <p className="mt-1 text-xs text-gray-500 dark:text-slate-500">
        Dangerous operations that modify or delete data
      </p>

      <div className="mt-6 flex flex-wrap gap-3">
        <button
          onClick={() => setShowFlushConfirm(true)}
          disabled={loading}
          className="flex items-center gap-2 rounded-md border border-amber-500/70 bg-amber-500/20 px-4 py-2 text-sm font-medium text-amber-100 hover:bg-amber-500/30 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <Droplet className="h-4 w-4" />
          Flush Collection
        </button>

        <button
          onClick={() => setShowRecreateConfirm(true)}
          disabled={loading}
          className="flex items-center gap-2 rounded-md border border-orange-500/70 bg-orange-500/20 px-4 py-2 text-sm font-medium text-orange-100 hover:bg-orange-500/30 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <RefreshCcw className="h-4 w-4" />
          Recreate Collection
        </button>

        <button
          onClick={() => setShowDeleteConfirm(true)}
          disabled={loading}
          className="flex items-center gap-2 rounded-md border border-red-500/70 bg-red-500/20 px-4 py-2 text-sm font-medium text-red-100 hover:bg-red-500/30 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <Trash2 className="h-4 w-4" />
          Delete Collection
        </button>
      </div>

      {/* Flush Confirmation Modal */}
      {showFlushConfirm && (
        <ConfirmDialog
          title="Flush Collection"
          message={`This will delete all ${collectionName} points in the collection while keeping the schema. This action cannot be undone.`}
          confirmLabel="Flush"
          confirmVariant="warning"
          onConfirm={handleFlush}
          onCancel={() => setShowFlushConfirm(false)}
          loading={loading}
        />
      )}

      {/* Recreate Confirmation Modal */}
      {showRecreateConfirm && (
        <ConfirmDialog
          title="Recreate Collection"
          message={`This will delete the collection "${collectionName}" and recreate it with a fresh schema. All data will be lost. This action cannot be undone.`}
          confirmLabel="Recreate"
          confirmVariant="danger"
          onConfirm={handleRecreate}
          onCancel={() => setShowRecreateConfirm(false)}
          loading={loading}
        />
      )}

      {/* Delete Confirmation Modal */}
      {showDeleteConfirm && (
        <ConfirmDialog
          title="Delete Collection"
          message={`This will permanently delete the collection "${collectionName}" and all its data. This action cannot be undone.`}
          confirmLabel="Delete"
          confirmVariant="danger"
          onConfirm={handleDelete}
          onCancel={() => {
            setShowDeleteConfirm(false);
            setDeleteConfirmText('');
          }}
          loading={loading}
          requireConfirmation
          confirmationText={collectionName}
          confirmationValue={deleteConfirmText}
          onConfirmationChange={setDeleteConfirmText}
        />
      )}
    </div>
  );
}

interface ConfirmDialogProps {
  title: string;
  message: string;
  confirmLabel: string;
  confirmVariant: 'warning' | 'danger';
  onConfirm: () => void;
  onCancel: () => void;
  loading: boolean;
  requireConfirmation?: boolean;
  confirmationText?: string;
  confirmationValue?: string;
  onConfirmationChange?: (value: string) => void;
}

function ConfirmDialog({
  title,
  message,
  confirmLabel,
  confirmVariant,
  onConfirm,
  onCancel,
  loading,
  requireConfirmation,
  confirmationText,
  confirmationValue,
  onConfirmationChange,
}: ConfirmDialogProps) {
  const confirmDisabled =
    loading || (requireConfirmation && confirmationValue !== confirmationText);

  const confirmButtonClass =
    confirmVariant === 'danger'
      ? 'border-red-500/70 bg-red-500/20 text-red-100 hover:bg-red-500/30'
      : 'border-amber-500/70 bg-amber-500/20 text-amber-100 hover:bg-amber-500/30';

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
      <div className="w-full max-w-md rounded-xl border border-gray-300 dark:border-slate-700 bg-white dark:bg-slate-900 p-6 shadow-xl">
        <h4 className="text-xl font-semibold text-gray-900 dark:text-white">{title}</h4>
        <p className="mt-3 text-sm text-gray-700 dark:text-slate-300">{message}</p>

        {requireConfirmation && (
          <div className="mt-4">
            <label htmlFor="confirm-input" className="block text-sm font-medium text-gray-700 dark:text-slate-300">
              Type <span className="font-mono text-gray-900 dark:text-slate-100">{confirmationText}</span> to confirm:
            </label>
            <input
              id="confirm-input"
              type="text"
              value={confirmationValue}
              onChange={(e) => onConfirmationChange?.(e.target.value)}
              className="mt-2 w-full rounded border border-gray-300 dark:border-slate-700 bg-white dark:bg-slate-950/60 px-3 py-2 text-sm text-gray-900 dark:text-slate-100 focus:border-sky-500 focus:outline-none"
              placeholder={confirmationText}
              autoComplete="off"
            />
          </div>
        )}

        <div className="mt-6 flex justify-end gap-3">
          <button
            onClick={onCancel}
            disabled={loading}
            className="rounded-md border border-gray-300 dark:border-slate-700 bg-gray-100 dark:bg-slate-800/50 px-4 py-2 text-sm font-medium text-gray-700 dark:text-slate-300 hover:bg-gray-200 dark:hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
          >
            Cancel
          </button>
          <button
            onClick={onConfirm}
            disabled={confirmDisabled}
            className={`rounded-md border px-4 py-2 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-50 ${confirmButtonClass}`}
          >
            {loading ? 'Processing...' : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
