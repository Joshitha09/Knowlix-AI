'use client';

import React from 'react';
import Link from 'next/link';
import { Cpu, ShieldCheck, Zap, Network, ArrowRight, FileText, Database, Bot, Sun, Moon } from 'lucide-react';
import { useTheme } from '../components/ThemeProvider';

export default function LandingPage() {
  const { theme, toggleTheme } = useTheme();
  const isDark = theme === 'dark';

  return (
    <div className="min-h-screen flex flex-col" style={{ backgroundColor: 'var(--bg)', color: 'var(--text)' }}>

      {/* HEADER */}
      <header
        className="sticky top-0 z-50 backdrop-blur-md border-b"
        style={{
          backgroundColor: 'color-mix(in srgb, var(--surface) 90%, transparent)',
          borderColor: 'var(--border)',
        }}
      >
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-indigo-600 flex items-center justify-center text-white shadow-lg shadow-indigo-500/25">
              <Cpu className="w-5 h-5" />
            </div>
            <div>
              <span className="text-xl font-bold bg-gradient-to-r from-indigo-600 to-violet-500 dark:from-white dark:to-indigo-200 bg-clip-text text-transparent">
                Knowlix AI
              </span>
              <span className="block text-[10px] uppercase tracking-wider font-semibold text-indigo-500 dark:text-indigo-400">
                Multi-Agent RAG Platform
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {/* Theme toggle */}
            <button
              onClick={toggleTheme}
              aria-label={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
              className="p-2 rounded-xl border transition-all hover:scale-105"
              style={{ backgroundColor: 'var(--surface-raised)', borderColor: 'var(--border)', color: 'var(--text-muted)' }}
            >
              {isDark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
            <Link href="/login"
              className="px-4 py-2 rounded-xl text-sm font-medium transition-all hover:bg-slate-100 dark:hover:bg-slate-800/60"
              style={{ color: 'var(--text-muted)' }}>
              Login
            </Link>
            <Link href="/register" className="btn-primary text-sm">
              Register <ArrowRight className="w-4 h-4" />
            </Link>
          </div>
        </div>
      </header>

      {/* HERO */}
      <section className="relative py-24 px-6 max-w-7xl mx-auto text-center flex flex-col items-center">
        <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full border text-xs font-semibold uppercase tracking-wider mb-8"
             style={{ backgroundColor: 'var(--brand-light)', borderColor: 'rgba(99,102,241,0.25)', color: 'var(--brand)' }}>
          <Zap className="w-4 h-4" /> Powered by Google Gemini &amp; LangGraph
        </div>
        <h1 className="text-4xl sm:text-6xl font-extrabold tracking-tight max-w-4xl leading-tight" style={{ color: 'var(--text)' }}>
          Intelligent Multi-Agent Document Intelligence &amp; RAG Platform
        </h1>
        <p className="mt-6 text-lg sm:text-xl max-w-3xl leading-relaxed" style={{ color: 'var(--text-muted)' }}>
          Knowlix AI lets you upload documents and ask natural-language questions.
          It uses Retrieval-Augmented Generation and multiple AI agents to retrieve
          relevant information and generate grounded answers with source citations.
        </p>
        <div className="mt-10 flex flex-wrap gap-4 justify-center">
          <Link href="/register" className="btn-primary text-base px-8 py-3.5">
            Get Started Free <ArrowRight className="w-5 h-5" />
          </Link>
          <Link href="/login" className="btn-secondary text-base px-8 py-3.5">
            Sign In to Workspace
          </Link>
        </div>
      </section>

      {/* WHAT IS KNOWLIX */}
      <section className="py-20 border-y" style={{ backgroundColor: 'var(--surface)', borderColor: 'var(--border)' }}>
        <div className="max-w-7xl mx-auto px-6 grid grid-cols-1 md:grid-cols-2 gap-12 items-center">
          <div>
            <h2 className="text-3xl font-bold mb-6" style={{ color: 'var(--text)' }}>What is Knowlix AI?</h2>
            <p className="leading-relaxed text-base mb-4" style={{ color: 'var(--text-muted)' }}>
              Knowlix AI is an enterprise-grade document intelligence platform designed to replace
              manual searching across long PDF, DOCX, and text files. By processing documents into
              structured vector embeddings and running a 7-stage autonomous multi-agent pipeline,
              Knowlix AI delivers precise, hallucination-checked answers.
            </p>
            <p className="leading-relaxed text-base" style={{ color: 'var(--text-faint)' }}>
              Every document chunk is indexed with metadata and isolated per user.
              You receive verifiable answers with explicit page number citations.
            </p>
          </div>
          <div className="glass-panel p-8 space-y-6">
            {[
              { Icon: FileText, title: 'Multi-Format Processing', desc: 'Extracts structured text from PDF, DOCX, and TXT files using PyMuPDF and python-docx.' },
              { Icon: Database, title: 'Isolated ChromaDB Vectors', desc: 'Semantic vector retrieval with strict user-level authorization filtering.' },
              { Icon: Bot, title: '7-Agent LangGraph Workflow', desc: 'Query understanding, planner, retriever, reranker, reasoning, validation, and response agents.' },
            ].map(({ Icon, title, desc }) => (
              <div key={title} className="flex items-start gap-4">
                <div className="p-3 rounded-xl flex-shrink-0" style={{ backgroundColor: 'var(--brand-light)', color: 'var(--brand)' }}>
                  <Icon className="w-6 h-6" />
                </div>
                <div>
                  <h4 className="font-semibold" style={{ color: 'var(--text)' }}>{title}</h4>
                  <p className="text-sm mt-0.5" style={{ color: 'var(--text-muted)' }}>{desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* KEY FEATURES */}
      <section className="py-20 max-w-7xl mx-auto px-6">
        <div className="text-center mb-16">
          <h2 className="text-3xl font-bold" style={{ color: 'var(--text)' }}>Key Features</h2>
          <p className="mt-2" style={{ color: 'var(--text-muted)' }}>Built for precision, security, and document intelligence</p>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
          {[
            { Icon: ShieldCheck, title: 'Supabase Auth & RLS', desc: 'Complete user isolation with Supabase Authentication and Row Level Security policies.' },
            { Icon: Network, title: 'Grounded Answers & Citations', desc: 'Every response includes document filename and page number citations to verify claims.' },
            { Icon: Bot, title: 'Hallucination Control', desc: 'Validation agent cross-checks draft answers against retrieved document evidence before responding.' },
          ].map(({ Icon, title, desc }) => (
            <div key={title} className="glass-card">
              <div className="p-3 rounded-xl inline-flex mb-4" style={{ backgroundColor: 'var(--brand-light)', color: 'var(--brand)' }}>
                <Icon className="w-6 h-6" />
              </div>
              <h3 className="text-lg font-semibold mb-2" style={{ color: 'var(--text)' }}>{title}</h3>
              <p className="text-sm" style={{ color: 'var(--text-muted)' }}>{desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* HOW IT WORKS */}
      <section className="py-20 border-t" style={{ backgroundColor: 'var(--surface)', borderColor: 'var(--border)' }}>
        <div className="max-w-7xl mx-auto px-6">
          <h2 className="text-3xl font-bold text-center mb-16" style={{ color: 'var(--text)' }}>How It Works</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
            {[
              { n: 1, title: 'Upload Document', desc: 'Upload PDF, DOCX, or TXT documents up to 50 MB.' },
              { n: 2, title: 'Vector Indexing', desc: 'Text is chunked, embedded, and indexed into ChromaDB.' },
              { n: 3, title: 'Ask a Question', desc: 'Enter a natural-language query about your uploaded documents.' },
              { n: 4, title: 'Receive Cited Answer', desc: 'Get grounded answers backed by exact page citations.' },
            ].map(({ n, title, desc }) => (
              <div key={n} className="glass-card text-center">
                <div className="w-10 h-10 rounded-full bg-indigo-600 text-white font-bold flex items-center justify-center mx-auto mb-4">
                  {n}
                </div>
                <h4 className="font-semibold mb-2" style={{ color: 'var(--text)' }}>{title}</h4>
                <p className="text-xs" style={{ color: 'var(--text-muted)' }}>{desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="py-20 text-center max-w-4xl mx-auto px-6">
        <h2 className="text-3xl font-bold mb-4" style={{ color: 'var(--text)' }}>
          Ready to analyze your documents with AI?
        </h2>
        <p className="mb-8" style={{ color: 'var(--text-muted)' }}>
          Start asking questions about your PDF and Word documents in seconds.
        </p>
        <div className="flex justify-center gap-4">
          <Link href="/register" className="btn-primary text-base px-8 py-3">Register Now</Link>
          <Link href="/login" className="btn-secondary text-base px-8 py-3">Login</Link>
        </div>
      </section>

      {/* FOOTER */}
      <footer className="mt-auto border-t py-8 text-center text-sm" style={{ borderColor: 'var(--border)', color: 'var(--text-faint)' }}>
        © 2026 Knowlix AI. Built for Smart Document Intelligence &amp; RAG Retrieval.
      </footer>
    </div>
  );
}
