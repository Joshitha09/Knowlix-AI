'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { supabase } from '../../lib/supabase';
import { Cpu, ArrowRight, AlertCircle, CheckCircle2, Loader2, Sun, Moon } from 'lucide-react';
import { useTheme } from '../../components/ThemeProvider';

async function simpleHash(str: string): Promise<string> {
  const msgBuffer = new TextEncoder().encode(str);
  const hashBuffer = await crypto.subtle.digest('SHA-256', msgBuffer);
  const hashArray = Array.from(new Uint8Array(hashBuffer));
  return hashArray.map((b) => b.toString(16).padStart(2, '0')).join('');
}

export default function LoginPage() {
  const router = useRouter();
  const { theme, toggleTheme } = useTheme();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [successMsg, setSuccessMsg] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const regMsg = localStorage.getItem('knowlix_reg_msg');
    if (regMsg) {
      setSuccessMsg(regMsg);
      localStorage.removeItem('knowlix_reg_msg');
    }
  }, []);

  const loginLocally = async (emailVal: string, passwordVal: string): Promise<boolean> => {
    const existingRaw = localStorage.getItem('knowlix_local_users');
    if (!existingRaw) return false;
    const existingUsers: Record<string, { fullName: string; passwordHash: string; id: string }> =
      JSON.parse(existingRaw);
    const userRecord = existingUsers[emailVal];
    if (!userRecord) return false;
    const hash = await simpleHash(passwordVal);
    if (hash !== userRecord.passwordHash) return false;
    localStorage.setItem('knowlix_user', JSON.stringify({ email: emailVal, fullName: userRecord.fullName, id: userRecord.id }));
    return true;
  };

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg('');
    setSuccessMsg('');
    if (!email.trim() || !password) {
      setErrorMsg('Please enter both email and password.');
      return;
    }
    setLoading(true);
    try {
      const { data, error } = await supabase.auth.signInWithPassword({ email: email.trim(), password });
      if (!error && data?.user) {
        localStorage.setItem('knowlix_user', JSON.stringify({
          email: data.user.email, id: data.user.id,
          fullName: data.user.user_metadata?.full_name || data.user.email,
        }));
        router.push('/dashboard');
        return;
      }
      const localOk = await loginLocally(email.trim().toLowerCase(), password);
      if (localOk) { router.push('/dashboard'); return; }
      setErrorMsg('Invalid email or password. Please check your credentials and try again.');
    } catch {
      const localOk = await loginLocally(email.trim().toLowerCase(), password);
      if (localOk) { router.push('/dashboard'); return; }
      setErrorMsg('Unable to connect. Please check your network and try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col items-center justify-center p-4" style={{ backgroundColor: 'var(--bg)' }}>

      {/* Theme toggle — top right */}
      <div className="fixed top-4 right-4">
        <button
          onClick={toggleTheme}
          aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
          className="p-2.5 rounded-xl border transition-all hover:scale-105 active:scale-95"
          style={{ backgroundColor: 'var(--surface)', borderColor: 'var(--border)', color: 'var(--text-muted)' }}
        >
          {theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
        </button>
      </div>

      <div className="w-full max-w-md">
        {/* Logo */}
        <div className="flex flex-col items-center mb-8">
          <div className="w-12 h-12 rounded-2xl bg-indigo-600 flex items-center justify-center text-white shadow-xl shadow-indigo-500/20 mb-3">
            <Cpu className="w-6 h-6" />
          </div>
          <h1 className="text-2xl font-bold" style={{ color: 'var(--text)' }}>Welcome back</h1>
          <p className="text-sm mt-1" style={{ color: 'var(--text-muted)' }}>Sign in to your Knowlix AI workspace</p>
        </div>

        <div className="glass-panel p-8">
          {successMsg && (
            <div className="mb-6 p-4 bg-emerald-500/10 border border-emerald-500/25 rounded-xl text-emerald-600 dark:text-emerald-400 text-xs flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 flex-shrink-0" />
              <span>{successMsg}</span>
            </div>
          )}
          {errorMsg && (
            <div className="mb-6 p-4 bg-red-500/10 border border-red-500/25 rounded-xl text-red-600 dark:text-red-400 text-xs flex items-center gap-2">
              <AlertCircle className="w-4 h-4 flex-shrink-0" />
              <span>{errorMsg}</span>
            </div>
          )}

          <form onSubmit={handleLogin} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider mb-1.5" style={{ color: 'var(--text-muted)' }}>
                Email Address
              </label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="jane@example.com"
                className="input-field"
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider mb-1.5" style={{ color: 'var(--text-muted)' }}>
                Password
              </label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="input-field"
                required
              />
            </div>
            <button type="submit" disabled={loading} className="w-full btn-primary py-3 mt-6 text-sm">
              {loading ? (
                <><Loader2 className="w-4 h-4 animate-spin no-theme-transition" /> Signing in...</>
              ) : (
                <>Login <ArrowRight className="w-4 h-4" /></>
              )}
            </button>
          </form>

          <div className="mt-6 pt-6 border-t text-center text-xs" style={{ borderColor: 'var(--border)', color: 'var(--text-muted)' }}>
            Don&apos;t have an account?{' '}
            <Link href="/register" className="text-indigo-500 dark:text-indigo-400 font-semibold hover:underline">
              Register
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
