'use client';

import React, { useState, useEffect } from 'react';
import ProtectedRoute from '../../components/ProtectedRoute';
import Navbar from '../../components/Navbar';
import { api } from '../../lib/api';
import { DocumentItem } from '../../types';
import { FileText, Trash2, CheckCircle2, AlertCircle, Loader2, ArrowLeft } from 'lucide-react';
import Link from 'next/link';

export default function DocumentsPage() {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [loading, setLoading] = useState(true);

  const fetchDocs = async () => {
    setLoading(true);
    try {
      const data = await api.getDocuments();
      setDocuments(data);
    } catch (e) {
      console.error('Failed to load documents:', e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchDocs(); }, []);

  const handleDelete = async (id: string) => {
    if (!confirm('Are you sure you want to delete this document? This will remove all associated vector embeddings from ChromaDB.')) return;
    try {
      await api.deleteDocument(id);
      setDocuments(documents.filter(d => d.id !== id));
    } catch (e) {
      console.error('Failed to delete document:', e);
    }
  };

  return (
    <ProtectedRoute>
      <div className="min-h-screen flex flex-col" style={{ backgroundColor: 'var(--bg)' }}>
        <Navbar />

        <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 flex-1 w-full space-y-6">

          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-2xl font-bold" style={{ color: 'var(--text)' }}>Document Library</h1>
              <p className="text-sm mt-0.5" style={{ color: 'var(--text-muted)' }}>
                Manage your indexed documents and ChromaDB vector collections
              </p>
            </div>
            <Link href="/dashboard" className="btn-secondary text-xs">
              <ArrowLeft className="w-3.5 h-3.5" /> Back to Dashboard
            </Link>
          </div>

          <div className="glass-panel p-6 overflow-x-auto">
            {loading ? (
              <div className="py-12 text-center flex flex-col items-center gap-3">
                <Loader2 className="w-6 h-6 animate-spin text-indigo-500 no-theme-transition" />
                <span className="text-sm" style={{ color: 'var(--text-muted)' }}>Loading document library...</span>
              </div>
            ) : documents.length === 0 ? (
              <div className="py-12 text-center text-sm" style={{ color: 'var(--text-faint)' }}>
                No documents uploaded yet.{' '}
                <Link href="/dashboard" className="text-indigo-500 dark:text-indigo-400 underline">
                  Go to Dashboard
                </Link>{' '}
                to upload your first document.
              </div>
            ) : (
              <table className="w-full text-left text-sm border-collapse">
                <thead>
                  <tr className="border-b text-xs font-semibold uppercase tracking-wider"
                      style={{ borderColor: 'var(--border)', color: 'var(--text-muted)' }}>
                    <th className="py-3 px-4">Document Name</th>
                    <th className="py-3 px-4">Type</th>
                    <th className="py-3 px-4">Chunks</th>
                    <th className="py-3 px-4">Status</th>
                    <th className="py-3 px-4">Uploaded On</th>
                    <th className="py-3 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {documents.map((doc) => (
                    <tr
                      key={doc.id}
                      className="border-b transition-colors hover:bg-indigo-500/5"
                      style={{ borderColor: 'var(--border)' }}
                    >
                      <td className="py-4 px-4 font-medium flex items-center gap-3" style={{ color: 'var(--text)' }}>
                        <FileText className="w-5 h-5 text-indigo-500 dark:text-indigo-400 flex-shrink-0" />
                        <span className="truncate max-w-xs">{doc.filename}</span>
                      </td>
                      <td className="py-4 px-4 uppercase font-semibold text-xs" style={{ color: 'var(--text-muted)' }}>
                        {doc.file_type}
                      </td>
                      <td className="py-4 px-4" style={{ color: 'var(--text)' }}>
                        {doc.chunk_count}
                      </td>
                      <td className="py-4 px-4">
                        {doc.status === 'COMPLETED' ? (
                          <span className="px-2.5 py-1 bg-emerald-500/10 border border-emerald-500/30 text-emerald-600 dark:text-emerald-400 rounded-full text-xs font-semibold inline-flex items-center gap-1">
                            <CheckCircle2 className="w-3 h-3" /> COMPLETED
                          </span>
                        ) : doc.status === 'FAILED' ? (
                          <span className="px-2.5 py-1 bg-red-500/10 border border-red-500/30 text-red-600 dark:text-red-400 rounded-full text-xs font-semibold inline-flex items-center gap-1">
                            <AlertCircle className="w-3 h-3" /> FAILED
                          </span>
                        ) : (
                          <span className="px-2.5 py-1 bg-indigo-500/10 border border-indigo-500/30 text-indigo-600 dark:text-indigo-400 rounded-full text-xs font-semibold inline-flex items-center gap-1">
                            <Loader2 className="w-3 h-3 animate-spin no-theme-transition" /> {doc.status}
                          </span>
                        )}
                      </td>
                      <td className="py-4 px-4 text-xs" style={{ color: 'var(--text-muted)' }}>
                        {new Date(doc.created_at).toLocaleDateString(undefined, {
                          year: 'numeric', month: 'short', day: 'numeric',
                        })}
                      </td>
                      <td className="py-4 px-4 text-right">
                        <button
                          onClick={() => handleDelete(doc.id)}
                          aria-label="Delete document"
                          className="p-2 rounded-lg transition-colors hover:bg-red-50 dark:hover:bg-red-500/10 hover:text-red-500"
                          style={{ color: 'var(--text-faint)' }}
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>

        </main>
      </div>
    </ProtectedRoute>
  );
}
