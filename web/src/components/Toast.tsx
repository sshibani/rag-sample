'use client';

import { useEffect } from "react";
import clsx from "clsx";
import type { ToastState } from "@/lib/types";

interface ToastProps {
  toast: ToastState | null;
  onDismiss: () => void;
}

export default function Toast({ toast, onDismiss }: ToastProps) {
  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(onDismiss, 4000);
    return () => clearTimeout(timer);
  }, [toast, onDismiss]);

  if (!toast) {
    return null;
  }

  return (
    <div className="fixed bottom-6 right-6 z-50">
      <div
        className={clsx(
          "rounded-lg px-4 py-3 text-sm shadow-lg backdrop-blur",
          toast.variant === "success"
            ? "bg-emerald-50 text-emerald-700 border border-emerald-300 dark:bg-emerald-500/10 dark:text-emerald-200 dark:border-emerald-500/50"
            : "bg-rose-50 text-rose-700 border border-rose-300 dark:bg-rose-500/10 dark:text-rose-200 dark:border-rose-500/50",
        )}
      >
        {toast.message}
      </div>
    </div>
  );
}
