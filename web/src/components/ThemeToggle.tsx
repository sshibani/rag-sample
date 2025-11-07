'use client';

import { useTheme } from 'next-themes';
import { Sun, Moon } from 'lucide-react';
import { useEffect, useState } from 'react';

export default function ThemeToggle() {
  const { theme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);

  // Prevent hydration mismatch by only rendering after mount
  useEffect(() => {
    setMounted(true);
  }, []);

  if (!mounted) {
    return (
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="h-5 w-5" />
          <div>
            <div className="text-sm font-medium text-gray-900 dark:text-slate-100">
              Theme
            </div>
            <div className="text-xs text-gray-600 dark:text-slate-400">
              Switch between light and dark mode
            </div>
          </div>
        </div>
        <div className="h-6 w-11 rounded-full bg-gray-300 dark:bg-slate-700" />
      </div>
    );
  }

  const isDark = theme === 'dark';

  const toggleTheme = () => {
    setTheme(isDark ? 'light' : 'dark');
  };

  return (
    <div className="flex items-center justify-between">
      <div className="flex items-center gap-3">
        {isDark ? (
          <Moon className="h-5 w-5 text-sky-400" />
        ) : (
          <Sun className="h-5 w-5 text-amber-500" />
        )}
        <div>
          <div className="text-sm font-medium text-gray-900 dark:text-slate-100">
            Theme
          </div>
          <div className="text-xs text-gray-600 dark:text-slate-400">
            Switch between light and dark mode
          </div>
        </div>
      </div>

      <button
        type="button"
        role="switch"
        aria-checked={isDark}
        onClick={toggleTheme}
        className="relative inline-flex h-6 w-11 flex-shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none focus:ring-2 focus:ring-sky-500 focus:ring-offset-2 dark:focus:ring-offset-slate-900"
        style={{
          backgroundColor: isDark ? 'rgb(14 165 233)' : 'rgb(209 213 219)',
        }}
      >
        <span className="sr-only">Toggle theme</span>
        <span
          aria-hidden="true"
          className="pointer-events-none inline-block h-5 w-5 transform rounded-full bg-white shadow ring-0 transition duration-200 ease-in-out"
          style={{
            transform: isDark ? 'translateX(1.25rem)' : 'translateX(0)',
          }}
        />
      </button>
    </div>
  );
}
