'use client';

import { usePathname } from 'next/navigation';
import Link from 'next/link';
import { Settings, MessageSquare, Database, Globe, X } from 'lucide-react';
import clsx from 'clsx';

interface SidebarProps {
  isMobileOpen?: boolean;
  onClose?: () => void;
}

const navItems = [
  { href: '/chat', label: 'Chat', icon: MessageSquare },
  { href: '/data', label: 'Data', icon: Database },
  { href: '/web-crawler', label: 'Web', icon: Globe },
  { href: '/settings', label: 'Settings', icon: Settings },
];

export default function Sidebar({ isMobileOpen = false, onClose }: SidebarProps) {
  const pathname = usePathname();

  return (
    <>
      {/* Mobile backdrop */}
      {isMobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/50 lg:hidden"
          onClick={onClose}
          aria-hidden="true"
        />
      )}

      {/* Sidebar */}
      <aside
        className={clsx(
          'fixed inset-y-0 left-0 z-50 w-64 border-r border-gray-200 bg-white dark:border-slate-800 dark:bg-slate-900',
          'transform transition-transform duration-300 ease-in-out',
          'lg:relative lg:translate-x-0 lg:z-0',
          isMobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        )}
        aria-label="Main navigation"
      >
        {/* Sidebar header */}
        <div className="flex h-16 items-center justify-between border-b border-gray-200 dark:border-slate-800 px-4">
          <h2 className="text-lg font-semibold text-gray-900 dark:text-white">Navigation</h2>
          <button
            type="button"
            className="lg:hidden rounded p-1 hover:bg-gray-100 dark:hover:bg-slate-800"
            onClick={onClose}
            aria-label="Close navigation"
          >
            <X className="h-5 w-5 text-gray-600 dark:text-slate-400" />
          </button>
        </div>

        {/* Navigation items */}
        <nav className="flex flex-col gap-1 p-3">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = pathname === item.href || pathname?.startsWith(item.href + '/');

            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => onClose?.()}
                className={clsx(
                  'flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors',
                  'focus:outline-none focus:ring-2 focus:ring-sky-500 focus:ring-offset-2 focus:ring-offset-white dark:focus:ring-offset-slate-900',
                  isActive
                    ? 'border-l-4 border-sky-500 bg-sky-500/10 text-sky-600 dark:text-sky-100'
                    : 'border-l-4 border-transparent text-gray-700 hover:bg-gray-100 hover:text-gray-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-slate-100'
                )}
                aria-current={isActive ? 'page' : undefined}
              >
                <Icon className="h-5 w-5 flex-shrink-0" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        {/* Sidebar footer (optional) */}
        <div className="absolute bottom-0 left-0 right-0 border-t border-gray-200 dark:border-slate-800 p-4">
          <p className="text-xs text-gray-500 dark:text-slate-500">RAG Sample v0.1</p>
        </div>
      </aside>
    </>
  );
}
