'use client';

import React, { useState, useEffect, useRef } from 'react';
import ProtectedRoute from '../../components/ProtectedRoute';
import Navbar from '../../components/Navbar';
import DocumentStatusTracker from '../../components/DocumentStatusTracker';
import { api } from '../../lib/api';
import { DocumentItem, DocumentStatus, QueryResponse, SummarizeResponse } from '../../types';
import {
  UploadCloud, FileText, Send, Sparkles, AlertCircle,
  Loader2, Bot, BookOpen, Layers, Trash2, FileSearch,
  CheckCircle2, ChevronDown, List, AlignLeft, User,
} from 'lucide-react';

type ActiveTab = 'query' | 'summarize';

interface ChatEntry {
  id: string;
  question: string;
  result: QueryResponse;
}

export default function DashboardPage() {
  // ── Upload state ──────────────────────────────────────────────────────────
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState('');
  const [userDocs, setUserDocs] = useState<DocumentItem[]>([]);
  const [activeStatus, setActiveStatus] = useState<DocumentStatus | null>(null);

  // ── Query / chat state ────────────────────────────────────────────────────
  const [queryText, setQueryText] = useState('');
  const [isQuerying, setIsQuerying] = useState(false);
  const [queryError, setQueryError] = useState('');
  // Chat history: every Q&A pair this session, oldest first
  const [chatHistory, setChatHistory] = useState<ChatEntry[]>([]);
  const chatBottomRef = useRef<HTMLDivElement>(null);

  // ── Summarize state ───────────────────────────────────────────────────────
  const [selectedDocId, setSelectedDocId] = useState('');
  const [summaryMode, setSummaryMode] = useState<'concise' | 'detailed'>('concise');
  const [isSummarizing, setIsSummarizing] = useState(false);
  const [summarizeError, setSummarizeError] = useState('');
  const [summaryResult, setSummaryResult] = useState<SummarizeResponse | null>(null);

  // ── Tab state ─────────────────────────────────────────────────────────────
  const [activeTab, setActiveTab] = useState<ActiveTab>('query');

  const fileInputRef = useRef<HTMLInputElement>(null);

  const completedDocs = userDocs.filter(d => d.status === 'COMPLETED');

  const fetchDocuments = async () => {
    try {
      const docs = await api.getDocuments();
      setUserDocs(docs);
    } catch (err) {
      console.error('Failed to load documents:', err);
    }
  };

  useEffect(() => { fetchDocuments(); }, []);

  // ── File select ───────────────────────────────────────────────────────────
  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      const file = e.target.files[0];
      setUploadError('');
      const ext = file.name.split('.').pop()?.toLowerCase();
      if (!['pdf', 'docx', 'doc', 'txt', 'md', 'csv', 'xlsx', 'xls'].includes(ext || '')) {
        setUploadError('Unsupported file type. Please upload a PDF, DOCX, TXT, CSV, or Excel file.');
        return;
      }
      if (file.size > 50 * 1024 * 1024) {
        setUploadError('File size exceeds 50MB limit.');
        return;
      }
      setSelectedFile(file);
    }
  };

  // ── Upload ────────────────────────────────────────────────────────────────
  const handleUpload = async () => {
    if (!selectedFile) return;
    setIsUploading(true);
    setUploadError('');
    setActiveStatus(null);
    try {
      const doc = await api.uploadDocument(selectedFile);
      setSelectedFile(null);
      if (fileInputRef.current) fileInputRef.current.value = '';

      let statusRes = await api.getDocumentStatus(doc.id);
      setActiveStatus(statusRes);

      const interval = setInterval(async () => {
        try {
          const res = await api.getDocumentStatus(doc.id);
          setActiveStatus(res);
          if (res.status === 'COMPLETED' || res.status === 'FAILED') {
            clearInterval(interval);
            fetchDocuments();
          }
        } catch (e) { clearInterval(interval); }
      }, 1500);
    } catch (err: any) {
      setUploadError(err.response?.data?.detail || 'Failed to upload document.');
    } finally {
      setIsUploading(false);
    }
  };

  // ── Query — appends to history, clears input on success ──────────────────
  const handleQuery = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = queryText.trim();
    if (!trimmed || isQuerying) return;

    setIsQuerying(true);
    setQueryError('');

    // Thread conversation_id from last response so context carries over
    const lastConvId = chatHistory.length > 0
      ? chatHistory[chatHistory.length - 1].result.conversation_id
      : undefined;

    try {
      const res = await api.query(trimmed, lastConvId);
      setChatHistory(prev => [
        ...prev,
        { id: res.message_id || String(Date.now()), question: trimmed, result: res },
      ]);
      // Clear the textarea immediately so the user can type the next question
      setQueryText('');
      setQueryError('');
      // Scroll the latest response into view
      setTimeout(() => chatBottomRef.current?.scrollIntoView({ behavior: 'smooth' }), 80);
    } catch (err: any) {
      setQueryError(err.response?.data?.detail || 'Failed to execute document query.');
    } finally {
      setIsQuerying(false);
    }
  };

  // ── Summarize ─────────────────────────────────────────────────────────────
  const handleSummarize = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedDocId) return;
    setIsSummarizing(true);
    setSummarizeError('');
    setSummaryResult(null);
    try {
      const res = await api.summarizeDocument(selectedDocId, summaryMode);
      setSummaryResult(res);
    } catch (err: any) {
      setSummarizeError(err.response?.data?.detail || 'Failed to generate document summary.');
    } finally {
      setIsSummarizing(false);
    }
  };

  // ── Delete doc ────────────────────────────────────────────────────────────
  const handleDeleteDoc = async (id: string) => {
    try {
      await api.deleteDocument(id);
      setUserDocs(userDocs.filter(d => d.id !== id));
      if (activeStatus?.id === id) setActiveStatus(null);
      if (selectedDocId === id) { setSelectedDocId(''); setSummaryResult(null); }
    } catch (err) {
      console.error('Failed to delete document:', err);
    }
  };

  const tabClass = (tab: ActiveTab) =>
    `flex items-center gap-2 px-5 py-2.5 rounded-xl text-sm font-semibold transition-all duration-150 ${
      activeTab === tab
        ? 'bg-indigo-500/15 text-indigo-600 dark:text-indigo-300 border border-indigo-500/25'
        : 'text-slate-500 dark:text-slate-400 hover:text-slate-800 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800/50'
    }`;

  return (
    <ProtectedRoute>
      <div className="min-h-screen flex flex-col" style={{ backgroundColor: 'var(--bg)' }}>
        <Navbar />

        <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 flex-1 w-full space-y-8">

          {/* WELCOME */}
          <div className="glass-panel p-6 sm:p-8"
            style={{ background: 'linear-gradient(135deg, var(--surface) 0%, color-mix(in srgb, #6366f1 8%, var(--surface)) 100%)' }}>
            <div className="flex items-center gap-3 mb-2">
              <Sparkles className="w-6 h-6 text-indigo-500 dark:text-indigo-400" />
              <h1 className="text-2xl sm:text-3xl font-extrabold" style={{ color: 'var(--text)' }}>
                Welcome to Knowlix AI
              </h1>
            </div>
            <p className="text-sm sm:text-base max-w-3xl" style={{ color: 'var(--text-muted)' }}>
              Upload your documents, ask questions, or generate AI-powered summaries — all verified by
              our 7-agent LangGraph multi-agent workflow.
            </p>
          </div>

          {/* UPLOAD */}
          <section className="glass-panel p-6">
            <h2 className="text-lg font-bold mb-4 flex items-center gap-2" style={{ color: 'var(--text)' }}>
              <UploadCloud className="w-5 h-5 text-indigo-500 dark:text-indigo-400" /> Upload Document
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6 items-start">
              <div
                onClick={() => fileInputRef.current?.click()}
                className="md:col-span-2 border-2 border-dashed rounded-2xl p-8 text-center cursor-pointer transition-all group"
                style={{ borderColor: 'var(--border-strong)', backgroundColor: 'var(--bg-subtle)' }}
                onMouseEnter={e => (e.currentTarget.style.borderColor = '#6366f1')}
                onMouseLeave={e => (e.currentTarget.style.borderColor = 'var(--border-strong)')}
              >
                <input type="file" ref={fileInputRef} onChange={handleFileChange}
                  accept=".pdf,.docx,.doc,.txt,.csv,.xlsx,.xls" className="hidden" />
                <UploadCloud className="w-10 h-10 text-indigo-500 dark:text-indigo-400 mx-auto mb-3 group-hover:scale-110 transition-transform no-theme-transition" />
                <p className="text-sm font-semibold" style={{ color: 'var(--text)' }}>
                  {selectedFile ? selectedFile.name : 'Click to select or drag and drop a document'}
                </p>
                <p className="text-xs mt-1" style={{ color: 'var(--text-faint)' }}>
                  PDF, DOCX, TXT, CSV, XLSX, XLS — max 50 MB
                </p>
              </div>
              <div className="space-y-4">
                {selectedFile ? (
                  <div className="glass-card p-4 text-xs space-y-1">
                    <p className="font-semibold truncate" style={{ color: 'var(--text)' }}>{selectedFile.name}</p>
                    <p style={{ color: 'var(--text-muted)' }}>Size: {(selectedFile.size / (1024 * 1024)).toFixed(2)} MB</p>
                    <p className="text-indigo-500 dark:text-indigo-400 uppercase font-semibold">
                      Type: {selectedFile.name.split('.').pop()}
                    </p>
                  </div>
                ) : (
                  <p className="text-xs italic" style={{ color: 'var(--text-faint)' }}>No file selected yet.</p>
                )}
                <button onClick={handleUpload} disabled={!selectedFile || isUploading} className="w-full btn-primary py-3 text-sm">
                  {isUploading
                    ? <><Loader2 className="w-4 h-4 animate-spin no-theme-transition" /> Uploading & Processing...</>
                    : <><UploadCloud className="w-4 h-4" /> Upload Document</>}
                </button>
              </div>
            </div>
            {uploadError && (
              <div className="mt-4 p-4 bg-red-500/10 border border-red-500/25 rounded-xl text-red-600 dark:text-red-400 text-xs flex items-center gap-2">
                <AlertCircle className="w-4 h-4 flex-shrink-0" /><span>{uploadError}</span>
              </div>
            )}
            {activeStatus && <DocumentStatusTracker statusData={activeStatus} />}
          </section>

          {/* ACTIVE DOCUMENTS */}
          <section className="glass-panel p-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-bold flex items-center gap-2" style={{ color: 'var(--text)' }}>
                <FileText className="w-5 h-5 text-indigo-500 dark:text-indigo-400" />
                Active Documents ({userDocs.length})
              </h2>
            </div>
            {userDocs.length === 0 ? (
              <div className="text-center py-8 text-sm" style={{ color: 'var(--text-faint)' }}>
                Upload your first document to start asking questions.
              </div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                {userDocs.map((doc) => (
                  <div key={doc.id} className="glass-card flex items-center justify-between p-4">
                    <div className="flex items-center gap-3 overflow-hidden">
                      <FileText className="w-8 h-8 text-indigo-500 dark:text-indigo-400 flex-shrink-0" />
                      <div className="truncate">
                        <p className="text-sm font-semibold truncate" style={{ color: 'var(--text)' }}>{doc.filename}</p>
                        <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
                          {doc.chunk_count} chunks &bull;{' '}
                          <span className={doc.status === 'COMPLETED'
                            ? 'text-emerald-600 dark:text-emerald-400 font-semibold'
                            : 'text-indigo-500 font-semibold'}>
                            {doc.status}
                          </span>
                        </p>
                      </div>
                    </div>
                    <button onClick={() => handleDeleteDoc(doc.id)} aria-label="Delete document"
                      className="p-2 rounded-lg transition-colors hover:bg-red-50 dark:hover:bg-red-500/10 hover:text-red-500"
                      style={{ color: 'var(--text-faint)' }}>
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* TAB PANEL */}
          <section className="glass-panel overflow-hidden">
            {/* Tab header */}
            <div className="flex items-center gap-2 p-4 border-b" style={{ borderColor: 'var(--border)' }}>
              <button className={tabClass('query')} onClick={() => setActiveTab('query')}>
                <Bot className="w-4 h-4" /> Ask Knowlix AI
              </button>
              <button className={tabClass('summarize')} onClick={() => setActiveTab('summarize')}>
                <FileSearch className="w-4 h-4" /> Summarize Document
              </button>
            </div>

            {/* ── QUERY TAB ── */}
            {activeTab === 'query' && (
              <div className="p-6 sm:p-8 flex flex-col gap-6">

                {/* Chat history — all previous Q&A pairs */}
                {chatHistory.length > 0 && (
                  <div className="space-y-8">
                    {chatHistory.map((entry, entryIdx) => (
                      <div key={entry.id} className="space-y-3">

                        {/* Separator between turns (except first) */}
                        {entryIdx > 0 && (
                          <div className="border-t pt-4" style={{ borderColor: 'var(--border)' }} />
                        )}

                        {/* User question bubble */}
                        <div className="flex items-start gap-3 justify-end">
                          <div
                            className="max-w-[85%] rounded-2xl rounded-tr-sm px-4 py-3 text-sm leading-relaxed"
                            style={{ background: 'linear-gradient(135deg,#6366f1,#8b5cf6)', color: '#fff' }}
                          >
                            {entry.question}
                          </div>
                          <div className="w-8 h-8 rounded-full bg-indigo-600 flex items-center justify-center flex-shrink-0 mt-0.5 shadow-md shadow-indigo-500/20">
                            <User className="w-4 h-4 text-white" />
                          </div>
                        </div>

                        {/* AI response */}
                        <div className="flex items-start gap-3">
                          <div
                            className="w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 mt-0.5"
                            style={{ backgroundColor: 'var(--brand-light)' }}
                          >
                            <Bot className="w-4 h-4 text-indigo-500 dark:text-indigo-400" />
                          </div>
                          <div className="flex-1 min-w-0 space-y-3">

                            {/* Agent steps — compact */}
                            <div
                              className="rounded-xl border p-3 space-y-1"
                              style={{ backgroundColor: 'var(--bg-subtle)', borderColor: 'var(--border)' }}
                            >
                              <h4 className="text-[11px] font-bold text-indigo-500 dark:text-indigo-400 uppercase tracking-wider flex items-center gap-1.5">
                                <Layers className="w-3 h-3" /> LangGraph Pipeline
                              </h4>
                              <div className="space-y-0.5 text-[11px] font-mono" style={{ color: 'var(--text-muted)' }}>
                                {entry.result.agent_steps.map((step, idx) => (
                                  <div key={idx} className="flex items-center gap-1.5">
                                    <span className="text-emerald-600 dark:text-emerald-400">&#10003;</span>
                                    {step}
                                  </div>
                                ))}
                              </div>
                            </div>

                            {/* Answer bubble */}
                            <div
                              className="rounded-2xl rounded-tl-sm p-4 border-l-4 border-l-indigo-500"
                              style={{
                                backgroundColor: 'var(--surface)',
                                border: '1px solid var(--border)',
                                borderLeftColor: '#6366f1',
                              }}
                            >
                              <p className="text-sm leading-relaxed whitespace-pre-wrap" style={{ color: 'var(--text)' }}>
                                {entry.result.answer}
                              </p>

                              {/* Citations */}
                              {entry.result.citations.length > 0 && (
                                <div className="mt-4 pt-3 border-t" style={{ borderColor: 'var(--border)' }}>
                                  <h4 className="text-[11px] font-bold uppercase tracking-wider mb-2 flex items-center gap-1.5"
                                    style={{ color: 'var(--text-muted)' }}>
                                    <BookOpen className="w-3.5 h-3.5 text-indigo-500 dark:text-indigo-400" /> Sources
                                  </h4>
                                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                                    {entry.result.citations.map((cit, idx) => (
                                      <div key={idx} className="p-2.5 rounded-xl border text-xs space-y-0.5"
                                        style={{ backgroundColor: 'var(--bg-subtle)', borderColor: 'var(--border)' }}>
                                        <p className="font-semibold text-indigo-500 dark:text-indigo-300">
                                          {idx + 1}. {cit.document_name} &mdash;{' '}
                                          <span style={{ color: 'var(--text-muted)' }}>Page {cit.page_number}</span>
                                        </p>
                                        {cit.snippet && (
                                          <p className="italic text-[10px] line-clamp-2" style={{ color: 'var(--text-faint)' }}>
                                            &quot;{cit.snippet}&quot;
                                          </p>
                                        )}
                                      </div>
                                    ))}
                                  </div>
                                </div>
                              )}
                            </div>

                          </div>
                        </div>

                      </div>
                    ))}

                    {/* Invisible anchor — scrolled into view after each response */}
                    <div ref={chatBottomRef} />
                  </div>
                )}

                {/* Error banner */}
                {queryError && (
                  <div className="p-4 bg-red-500/10 border border-red-500/25 rounded-xl text-red-600 dark:text-red-400 text-xs flex items-center gap-2">
                    <AlertCircle className="w-4 h-4 flex-shrink-0" /><span>{queryError}</span>
                  </div>
                )}

                {/* Input form — always visible, clears after each successful response */}
                <form onSubmit={handleQuery} className="space-y-2">
                  {chatHistory.length > 0 && (
                    <p className="text-xs" style={{ color: 'var(--text-faint)' }}>
                      {chatHistory.length} message{chatHistory.length !== 1 ? 's' : ''} this session
                      &mdash; conversation context is maintained between questions.
                    </p>
                  )}
                  <div className="flex gap-3 items-end">
                    <textarea
                      value={queryText}
                      onChange={(e) => setQueryText(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' && !e.shiftKey) {
                          e.preventDefault();
                          if (queryText.trim() && !isQuerying) handleQuery(e as any);
                        }
                      }}
                      placeholder={
                        chatHistory.length === 0
                          ? 'e.g. What are the main causes of deadlock described in the uploaded document?'
                          : 'Ask a follow-up question...'
                      }
                      rows={3}
                      className="input-field resize-none flex-1"
                    />
                    <button
                      type="submit"
                      disabled={isQuerying || !queryText.trim()}
                      aria-label="Send question"
                      className="btn-primary px-4 py-3 flex-shrink-0 self-end"
                    >
                      {isQuerying
                        ? <Loader2 className="w-5 h-5 animate-spin no-theme-transition" />
                        : <Send className="w-5 h-5" />}
                    </button>
                  </div>
                  <p className="text-xs" style={{ color: 'var(--text-faint)' }}>
                    Enter to send &nbsp;&middot;&nbsp; Shift+Enter for a new line
                  </p>
                </form>

              </div>
            )}

            {/* ── SUMMARIZE TAB ── */}
            {activeTab === 'summarize' && (
              <div className="p-6 sm:p-8 space-y-6">
                <p className="text-sm" style={{ color: 'var(--text-muted)' }}>
                  Select a fully processed document and choose a summary style. The AI will analyze
                  all indexed content and generate a structured summary covering key points,
                  major sections, and conclusions.
                </p>

                <form onSubmit={handleSummarize} className="space-y-5">
                  {/* Document selector */}
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider mb-2"
                      style={{ color: 'var(--text-muted)' }}>
                      Select Document
                    </label>
                    {completedDocs.length === 0 ? (
                      <div className="p-4 rounded-xl border text-sm"
                        style={{ backgroundColor: 'var(--bg-subtle)', borderColor: 'var(--border)', color: 'var(--text-faint)' }}>
                        No processed documents available. Upload and process a document first.
                      </div>
                    ) : (
                      <div className="relative">
                        <select
                          value={selectedDocId}
                          onChange={(e) => { setSelectedDocId(e.target.value); setSummaryResult(null); setSummarizeError(''); }}
                          className="input-field appearance-none pr-10 cursor-pointer"
                        >
                          <option value="">— Choose a document —</option>
                          {completedDocs.map(doc => (
                            <option key={doc.id} value={doc.id}>
                              {doc.filename} ({doc.chunk_count} chunks)
                            </option>
                          ))}
                        </select>
                        <ChevronDown className="w-4 h-4 absolute right-3 top-1/2 -translate-y-1/2 pointer-events-none"
                          style={{ color: 'var(--text-faint)' }} />
                      </div>
                    )}
                  </div>

                  {/* Mode selector */}
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider mb-2"
                      style={{ color: 'var(--text-muted)' }}>
                      Summary Style
                    </label>
                    <div className="grid grid-cols-2 gap-3">
                      {(['concise', 'detailed'] as const).map((m) => (
                        <button
                          key={m}
                          type="button"
                          onClick={() => { setSummaryMode(m); setSummaryResult(null); }}
                          className="flex items-center gap-2.5 p-4 rounded-xl border text-sm font-medium transition-all"
                          style={{
                            backgroundColor: summaryMode === m ? 'var(--brand-light)' : 'var(--bg-subtle)',
                            borderColor: summaryMode === m ? 'rgba(99,102,241,0.4)' : 'var(--border)',
                            color: summaryMode === m ? 'var(--brand)' : 'var(--text-muted)',
                          }}
                        >
                          {m === 'concise' ? (
                            <><List className="w-4 h-4 flex-shrink-0" />
                              <div className="text-left">
                                <div className="font-semibold">Concise</div>
                                <div className="text-xs opacity-70">150-250 words, key points</div>
                              </div></>
                          ) : (
                            <><AlignLeft className="w-4 h-4 flex-shrink-0" />
                              <div className="text-left">
                                <div className="font-semibold">Detailed</div>
                                <div className="text-xs opacity-70">Full analysis, all sections</div>
                              </div></>
                          )}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="flex justify-end">
                    <button type="submit" disabled={isSummarizing || !selectedDocId} className="btn-primary px-6 py-3 text-sm">
                      {isSummarizing
                        ? <><Loader2 className="w-4 h-4 animate-spin no-theme-transition" /> Generating Summary...</>
                        : <><FileSearch className="w-4 h-4" /> Generate Summary</>}
                    </button>
                  </div>
                </form>

                {summarizeError && (
                  <div className="p-4 bg-red-500/10 border border-red-500/25 rounded-xl text-red-600 dark:text-red-400 text-xs flex items-center gap-2">
                    <AlertCircle className="w-4 h-4 flex-shrink-0" /><span>{summarizeError}</span>
                  </div>
                )}

                {summaryResult && (
                  <div className="space-y-5 pt-6 border-t" style={{ borderColor: 'var(--border)' }}>
                    {/* Pipeline steps */}
                    <div className="rounded-xl border p-4 space-y-2"
                      style={{ backgroundColor: 'var(--bg-subtle)', borderColor: 'var(--border)' }}>
                      <h4 className="text-xs font-bold text-indigo-500 dark:text-indigo-400 uppercase tracking-wider flex items-center gap-1.5">
                        <Layers className="w-3.5 h-3.5" /> Summarization Pipeline Steps
                      </h4>
                      <div className="space-y-1 text-xs font-mono" style={{ color: 'var(--text-muted)' }}>
                        {summaryResult.agent_steps.map((step, idx) => (
                          <div key={idx} className="flex items-center gap-2">
                            <CheckCircle2 className="w-3 h-3 text-emerald-500 flex-shrink-0" />{step}
                          </div>
                        ))}
                      </div>
                    </div>

                    {/* Summary card */}
                    <div className="glass-card p-6 border-l-4 border-l-indigo-500">
                      <div className="flex items-start justify-between mb-4 gap-4">
                        <div>
                          <h3 className="text-base font-bold flex items-center gap-2" style={{ color: 'var(--text)' }}>
                            <FileSearch className="w-5 h-5 text-indigo-500 dark:text-indigo-400" />
                            {summaryResult.mode === 'concise' ? 'Concise' : 'Detailed'} Summary
                          </h3>
                          <p className="text-xs mt-0.5" style={{ color: 'var(--text-faint)' }}>
                            {summaryResult.filename} &bull; {summaryResult.chunk_count} chunks analyzed
                          </p>
                        </div>
                        <span className="px-2.5 py-1 rounded-full text-xs font-semibold flex-shrink-0"
                          style={{ backgroundColor: 'var(--brand-light)', color: 'var(--brand)' }}>
                          {summaryResult.mode}
                        </span>
                      </div>

                      <div className="text-sm leading-relaxed whitespace-pre-wrap" style={{ color: 'var(--text-muted)' }}>
                        {summaryResult.summary}
                      </div>

                      {summaryResult.key_points.length > 0 && (
                        <div className="mt-6 pt-4 border-t" style={{ borderColor: 'var(--border)' }}>
                          <h4 className="text-xs font-bold uppercase tracking-wider mb-3 flex items-center gap-1.5"
                            style={{ color: 'var(--text-muted)' }}>
                            <List className="w-4 h-4 text-indigo-500 dark:text-indigo-400" /> Key Points
                          </h4>
                          <ul className="space-y-2">
                            {summaryResult.key_points.map((pt, idx) => (
                              <li key={idx} className="flex items-start gap-2 text-sm" style={{ color: 'var(--text-muted)' }}>
                                <span className="mt-1.5 w-1.5 h-1.5 rounded-full bg-indigo-500 flex-shrink-0" />
                                {pt}
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </div>
                  </div>
                )}
              </div>
            )}

          </section>

        </main>
      </div>
    </ProtectedRoute>
  );
}
