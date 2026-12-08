'use client';

import React from 'react';
import { CheckCircle2, AlertCircle, Loader2, FileText } from 'lucide-react';
import { DocumentStatus } from '../types';

interface DocumentStatusTrackerProps {
  statusData: DocumentStatus;
}

export default function DocumentStatusTracker({ statusData }: DocumentStatusTrackerProps) {
  const { filename, status, error_message, chunk_count, steps } = statusData;

  const isCompleted = status === 'COMPLETED';
  const isFailed = status === 'FAILED';

  return (
    <div className="glass-panel p-5 my-4 border-l-4 border-l-indigo-500">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <div className="p-2 rounded-lg bg-indigo-500/10 text-indigo-500 dark:text-indigo-400">
            <FileText className="w-5 h-5" />
          </div>
          <div>
            <h4 className="font-semibold" style={{ color: 'var(--text)' }}>{filename}</h4>
            <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
              {chunk_count > 0 ? `${chunk_count} text chunks generated` : 'Processing pipeline active'}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {isCompleted && (
            <span className="px-3 py-1 bg-emerald-500/10 border border-emerald-500/30 text-emerald-600 dark:text-emerald-400 rounded-full text-xs font-semibold flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5" /> COMPLETED
            </span>
          )}
          {isFailed && (
            <span className="px-3 py-1 bg-red-500/10 border border-red-500/30 text-red-600 dark:text-red-400 rounded-full text-xs font-semibold flex items-center gap-1.5">
              <AlertCircle className="w-3.5 h-3.5" /> FAILED
            </span>
          )}
          {!isCompleted && !isFailed && (
            <span className="px-3 py-1 bg-indigo-500/10 border border-indigo-500/30 text-indigo-600 dark:text-indigo-400 rounded-full text-xs font-semibold flex items-center gap-1.5">
              <Loader2 className="w-3.5 h-3.5 animate-spin no-theme-transition" /> {status}
            </span>
          )}
        </div>
      </div>

      {/* Step breakdown */}
      <div
        className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 pt-3 border-t text-xs"
        style={{ borderColor: 'var(--border)' }}
      >
        {Object.entries(steps || {}).map(([stepName, stepDone], idx) => (
          <div key={idx} className="flex items-center gap-2">
            {stepDone ? (
              <CheckCircle2 className="w-4 h-4 text-emerald-500 flex-shrink-0" />
            ) : isFailed ? (
              <AlertCircle className="w-4 h-4 flex-shrink-0" style={{ color: 'var(--text-faint)' }} />
            ) : (
              <Loader2 className="w-4 h-4 text-indigo-500 animate-spin flex-shrink-0 no-theme-transition" />
            )}
            <span style={{ color: stepDone ? 'var(--text)' : 'var(--text-muted)' }}
                  className={stepDone ? 'font-medium' : ''}>
              {stepName}
            </span>
          </div>
        ))}
      </div>

      {isFailed && error_message && (
        <div className="mt-3 p-3 bg-red-500/10 border border-red-500/20 rounded-xl text-red-600 dark:text-red-300 text-xs">
          Processing failed: {error_message}. Please try uploading the document again.
        </div>
      )}
    </div>
  );
}
