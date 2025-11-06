'use client';

import "@/styles/globals.css";
import { APP_NAME } from "@/lib/config";
import { useState, useEffect } from "react";
import Sidebar from "@/components/layout/Sidebar";
import { Menu } from "lucide-react";

export default function RootLayout({ children }: { children: React.ReactNode }) {
  const [isMobileOpen, setIsMobileOpen] = useState(false);

  // Prevent body scroll when mobile drawer is open
  useEffect(() => {
    if (isMobileOpen) {
      document.body.style.overflow = 'hidden';
    } else {
      document.body.style.overflow = '';
    }
    return () => {
      document.body.style.overflow = '';
    };
  }, [isMobileOpen]);

  // Close drawer on Escape key
  useEffect(() => {
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && isMobileOpen) {
        setIsMobileOpen(false);
      }
    };
    document.addEventListener('keydown', handleEscape);
    return () => document.removeEventListener('keydown', handleEscape);
  }, [isMobileOpen]);

  return (
    <html lang="en">
      <head>
        <title>{APP_NAME}</title>
        <meta name="description" content="Interactive RAG interface powered by a FastAPI backend." />
      </head>
      <body className="min-h-screen bg-slate-950 text-slate-100">
        <div className="flex min-h-screen">
          {/* Sidebar */}
          <Sidebar
            isMobileOpen={isMobileOpen}
            onClose={() => setIsMobileOpen(false)}
          />

          {/* Main content area */}
          <div className="flex min-h-screen flex-1 flex-col">
            {/* Header */}
            <header className="sticky top-0 z-30 border-b border-slate-800 bg-slate-950/95 backdrop-blur">
              <div className="flex h-16 items-center justify-between px-4 md:px-6">
                <div className="flex items-center gap-4">
                  <button
                    type="button"
                    className="lg:hidden rounded-lg p-2 hover:bg-slate-800"
                    onClick={() => setIsMobileOpen(true)}
                    aria-label="Open navigation menu"
                    aria-expanded={isMobileOpen}
                  >
                    <Menu className="h-6 w-6 text-slate-300" />
                  </button>
                  <h1 className="text-xl font-semibold tracking-tight text-white md:text-2xl">
                    {APP_NAME}
                  </h1>
                </div>
                <span className="rounded-full bg-slate-800 px-3 py-1 text-xs uppercase tracking-wide text-slate-300">
                  RAG Playground
                </span>
              </div>
            </header>

            {/* Main content */}
            <main className="flex-1 px-4 py-6 md:px-6 lg:px-8">
              <div className="mx-auto max-w-5xl">
                {children}
              </div>
            </main>

            {/* Footer */}
            <footer className="border-t border-slate-800 px-4 py-4 md:px-6">
              <div className="mx-auto max-w-5xl">
                <p className="text-xs text-slate-500">
                  Built with Next.js & FastAPI · Keep secrets on the backend.
                </p>
              </div>
            </footer>
          </div>
        </div>
      </body>
    </html>
  );
}
