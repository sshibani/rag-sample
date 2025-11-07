'use client';

import { useCallback, useRef, useState } from "react";
import Toast from "@/components/Toast";
import type { IngestResponse, ToastState, FileIngestResult } from "@/lib/types";
import Link from "next/link";

interface UploaderProps {
  maxUploadMB: number;
}

const ACCEPTED_EXTENSIONS = ['.md', '.markdown', '.txt', '.pdf', '.docx'];
const ACCEPTED_MIME_TYPES = [
  'text/markdown',
  'text/plain',
  'application/pdf',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  'application/octet-stream', // fallback for files without proper MIME type
];

type FileStatus = 'pending' | 'uploading' | 'processing' | 'success' | 'error';

interface FileState {
  file: File;
  status: FileStatus;
  error?: string;
  added?: number;
}

export default function Uploader({ maxUploadMB }: UploaderProps) {
  const [isDragging, setIsDragging] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [fileStates, setFileStates] = useState<FileState[]>([]);
  const [ingestResult, setIngestResult] = useState<IngestResponse | null>(null);
  const [toast, setToast] = useState<ToastState | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);

  const resetToast = useCallback(() => setToast(null), []);

  const validateFile = (file: File): string | null => {
    // Check file extension
    const hasValidExtension = ACCEPTED_EXTENSIONS.some(ext =>
      file.name.toLowerCase().endsWith(ext)
    );

    if (!hasValidExtension) {
      return `Unsupported file type. Accepted formats: ${ACCEPTED_EXTENSIONS.join(', ')}`;
    }

    // Check individual file size (max 10MB per file)
    const fileMB = file.size / (1024 * 1024);
    if (fileMB > 10) {
      return `File exceeds 10 MB limit (${fileMB.toFixed(1)} MB)`;
    }

    return null;
  };

  const handleFiles = useCallback(
    async (files: FileList | File[]) => {
      const fileArray = Array.from(files ?? []);
      if (fileArray.length === 0) {
        return;
      }

      // Validate total batch size
      const totalBytes = fileArray.reduce((sum, file) => sum + file.size, 0);
      const totalMB = totalBytes / (1024 * 1024);
      if (totalMB > maxUploadMB) {
        setToast({
          variant: "error",
          message: `Upload exceeds ${maxUploadMB} MB limit (selected ${totalMB.toFixed(1)} MB).`,
        });
        return;
      }

      // Validate each file
      const validatedFiles: FileState[] = [];
      for (const file of fileArray) {
        const error = validateFile(file);
        if (error) {
          validatedFiles.push({ file, status: 'error', error });
        } else {
          validatedFiles.push({ file, status: 'pending' });
        }
      }

      // Check if any files are valid
      const hasValidFiles = validatedFiles.some(f => f.status === 'pending');
      if (!hasValidFiles) {
        setToast({
          variant: "error",
          message: "No valid files to upload.",
        });
        setFileStates(validatedFiles);
        return;
      }

      setFileStates(validatedFiles);

      // Start upload
      try {
        setIsSubmitting(true);
        setIngestResult(null);

        // Update status to uploading
        setFileStates(prev => prev.map(f =>
          f.status === 'pending' ? { ...f, status: 'uploading' as FileStatus } : f
        ));

        const formData = new FormData();
        validatedFiles.forEach(({ file, status }) => {
          if (status === 'pending' || status === 'uploading') {
            formData.append("files", file, file.name);
          }
        });

        const response = await fetch("/api/ingest", {
          method: "POST",
          body: formData,
        });

        const payload = await response.json();

        if (!response.ok) {
          throw new Error(payload?.detail ?? "Ingest failed");
        }

        const result = payload as IngestResponse;
        setIngestResult(result);

        // Update file states based on backend response
        if (result.files && result.files.length > 0) {
          setFileStates(prev => prev.map(fileState => {
            // Find matching result from backend
            const backendResult = result.files?.find(
              r => r.filename === fileState.file.name
            );

            if (backendResult) {
              return {
                ...fileState,
                status: backendResult.error ? 'error' : 'success',
                error: backendResult.error,
                added: backendResult.added,
              };
            }

            // If not in backend response, mark as processing completed
            return {
              ...fileState,
              status: fileState.status === 'uploading' ? 'success' : fileState.status,
            };
          }));
        } else {
          // Fallback: mark all uploading files as success
          setFileStates(prev => prev.map(f =>
            f.status === 'uploading' ? { ...f, status: 'success' } : f
          ));
        }

        const successCount = result.files?.filter(f => !f.error).length ?? validatedFiles.filter(f => f.status === 'pending').length;
        setToast({
          variant: "success",
          message: `Successfully processed ${successCount} file(s). Added ${result.added} chunks to ${result.collection}.`
        });

        // Clear input
        if (inputRef.current) {
          inputRef.current.value = "";
        }
      } catch (error) {
        const message = error instanceof Error ? error.message : "Failed to ingest documents";
        setToast({ variant: "error", message });

        // Mark all uploading files as error
        setFileStates(prev => prev.map(f =>
          f.status === 'uploading' ? { ...f, status: 'error', error: message } : f
        ));
      } finally {
        setIsSubmitting(false);
      }
    },
    [maxUploadMB],
  );

  const onInputChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    handleFiles(event.target.files ?? []);
  };

  const onDrop = (event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);
    handleFiles(event.dataTransfer.files);
  };

  const clearFiles = () => {
    setFileStates([]);
    setIngestResult(null);
    if (inputRef.current) {
      inputRef.current.value = "";
    }
  };

  const getStatusColor = (status: FileStatus) => {
    switch (status) {
      case 'success': return 'text-emerald-400';
      case 'error': return 'text-rose-400';
      case 'uploading': return 'text-sky-400';
      case 'processing': return 'text-sky-400';
      default: return 'text-slate-400';
    }
  };

  const getStatusText = (status: FileStatus) => {
    switch (status) {
      case 'success': return '✓ Done';
      case 'error': return '✗ Error';
      case 'uploading': return '⟳ Uploading...';
      case 'processing': return '⟳ Processing...';
      default: return '○ Pending';
    }
  };

  return (
    <>
      <div
        className={`mt-4 flex flex-col items-center justify-center rounded-xl border-2 border-dashed p-8 transition-colors ${
          isDragging ? "border-sky-500 bg-sky-500/10" : "border-gray-300 dark:border-slate-700 hover:border-gray-400 dark:hover:border-slate-600"
        }`}
        onDragEnter={(event) => {
          event.preventDefault();
          setIsDragging(true);
        }}
        onDragOver={(event) => event.preventDefault()}
        onDragLeave={(event) => {
          event.preventDefault();
          setIsDragging(false);
        }}
        onDrop={onDrop}
      >
        <input
          ref={inputRef}
          type="file"
          multiple
          accept={ACCEPTED_EXTENSIONS.join(',')}
          className="hidden"
          onChange={onInputChange}
        />
        <button
          type="button"
          className="rounded-md border border-gray-300 dark:border-slate-700 bg-gray-100 dark:bg-slate-800 px-4 py-2 text-sm font-medium text-gray-800 dark:text-slate-200 shadow hover:border-gray-400 dark:hover:border-slate-600 hover:bg-gray-200 dark:hover:bg-slate-700 disabled:opacity-50 disabled:cursor-not-allowed"
          onClick={() => inputRef.current?.click()}
          disabled={isSubmitting}
        >
          {isSubmitting ? "Uploading…" : "Select files"}
        </button>
        <p className="mt-3 text-xs text-gray-600 dark:text-slate-400">
          or drag &amp; drop files here
        </p>
        <p className="mt-1 text-xs text-gray-500 dark:text-slate-500">
          Accepted: .md, .txt, .pdf, .docx (max {maxUploadMB} MB total, 10 MB per file)
        </p>
      </div>

      {/* Per-file status display */}
      {fileStates.length > 0 && (
        <div className="mt-4 space-y-2">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-gray-700 dark:text-slate-300">Files ({fileStates.length})</h3>
            {!isSubmitting && (
              <button
                type="button"
                onClick={clearFiles}
                className="text-xs text-gray-500 dark:text-slate-500 hover:text-gray-700 dark:hover:text-slate-300 underline"
              >
                Clear
              </button>
            )}
          </div>

          <div className="space-y-1">
            {fileStates.map((fileState, idx) => (
              <div
                key={`${fileState.file.name}-${idx}`}
                className="flex items-start justify-between rounded-lg border border-gray-200 dark:border-slate-800 bg-gray-50/50 dark:bg-slate-900/40 px-3 py-2 text-sm"
              >
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="truncate font-medium text-gray-800 dark:text-slate-200">
                      {fileState.file.name}
                    </span>
                    <span className="text-xs text-gray-500 dark:text-slate-500">
                      ({(fileState.file.size / 1024).toFixed(1)} KB)
                    </span>
                  </div>
                  {fileState.error && (
                    <p className="mt-1 text-xs text-rose-400">{fileState.error}</p>
                  )}
                  {fileState.status === 'success' && fileState.added !== undefined && (
                    <p className="mt-1 text-xs text-emerald-400">
                      {fileState.added} chunks added
                    </p>
                  )}
                </div>

                <div className={`ml-3 flex-shrink-0 text-xs font-medium ${getStatusColor(fileState.status)}`}>
                  {getStatusText(fileState.status)}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Aggregate summary */}
      {ingestResult && (
        <div className="mt-4 rounded-lg border border-gray-200 dark:border-slate-800 bg-gray-50 dark:bg-slate-900/60 p-4">
          <h3 className="text-sm font-semibold text-gray-800 dark:text-slate-200 mb-3">Summary</h3>
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div>
              <span className="text-gray-600 dark:text-slate-400">Total chunks:</span>{' '}
              <span className="font-medium text-gray-800 dark:text-slate-200">{ingestResult.added}</span>
            </div>
            <div>
              <span className="text-gray-600 dark:text-slate-400">Vector dim:</span>{' '}
              <span className="font-medium text-gray-800 dark:text-slate-200">{ingestResult.vectorDim}</span>
            </div>
            <div>
              <span className="text-gray-600 dark:text-slate-400">Collection:</span>{' '}
              <span className="font-medium text-gray-800 dark:text-slate-200">{ingestResult.collection}</span>
            </div>
            <div>
              <span className="text-gray-600 dark:text-slate-400">Duration:</span>{' '}
              <span className="font-medium text-gray-800 dark:text-slate-200">{ingestResult.durationMs} ms</span>
            </div>
          </div>

          <div className="mt-4 pt-4 border-t border-gray-200 dark:border-slate-800">
            <Link
              href="/chat"
              className="inline-flex items-center gap-2 rounded-md border border-sky-500/70 bg-sky-500/20 px-4 py-2 text-sm font-medium text-sky-100 hover:bg-sky-500/30"
            >
              Go to Chat →
            </Link>
          </div>
        </div>
      )}

      <Toast toast={toast} onDismiss={resetToast} />
    </>
  );
}
