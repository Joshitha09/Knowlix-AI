'use client';

import React from 'react';
import { Sun, Moon } from 'lucide-react';
import { useTheme } from './ThemeProvider';

export default function ThemeToggle() {
  const { theme, toggleTheme } = useTheme();
  const isDark = theme === 'dark';

  return (
    <button
      onClick={toggleTheme}
      aria-label={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
      title={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
      className="relative flex items-center gap-1.5 px-3 py-2 rounded-xl border text-sm font-medium transition-all duration-200 hover:scale-105 active:scale-95"
      style={{
        backgroundColor: 'var(--brand-light)',
        borderColor: isDark ? 'rgba(99,102,241,0.3)' : 'rgba(79,70,229,0.25)',
        color: isDark ? '#818cf8' : '#4f46e5',
      }}
    >
      {isDark ? (
        <>
          <Sun className="w-4 h-4" />
          <span className="hidden sm:inline text-xs font-semibold">Light</span>
        </>
      ) : (
        <>
          <Moon className="w-4 h-4" />
          <span className="hidden sm:inline text-xs font-semibold">Dark</span>
        </>
      )}
    </button>
  );
}
