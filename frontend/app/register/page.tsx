'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { supabase } from '../../lib/supabase';
import { Cpu, ArrowRight, AlertCircle, Loader2, Sun, Moon } from 'lucide-react';
import { useTheme } from '../../components/ThemeProvider';

async function simpleHash(str: string): Promise<string> {
  const msgBuffer = new TextEncoder().encode(str);
  const hashBuffer = await crypto.subtle.digest('SHA-256', msgBuffer);
  const hashArray = Array.from(new Uint8Array(hashBuffer));
  return hashArray.map((b) => b.toString(16).padStart(2, '0')).join('');
}

export default function RegisterPage() {
  const router = useRouter();
  const { theme, toggleTheme } = useTheme();

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const [loading, setLoading] = useState(false);

  const registerLocally = async (emailVal: string, passwordVal: string, nameVal: string) => {
    const existingRaw = localStorage.getItem('knowlix_local_users');
    const existingUsers: Record<string, { fullName: string; passwordHash: string; id: string }> =
      existingRaw ? JSON.parse(existingRaw) : {};
    if (existingUsers[emailVal]) {
      setErrorMsg('Email address is already registered. Please sign in.');
      return false;
    }
    const passwordHash = await simpleHash(passwordVal);
    const userId = `local-${Date.now()}-${Math.random().toString(36).slice(2)}`;
    existingUsers[emailVal] = { fullName: nameVal, passwordHash, id: userId };
    localStorage.setItem('knowlix_local_users', JSON.stringify(existingUsers));
    localStorage.setItem('knowlix_reg_msg', 'Registration successful. Please login to continue.');
    return true;
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg('');
    if (!fullName.trim() || !email.trim() || !password || !confirmPassword) {
      setErrorMsg('All fields are required.'); return;
    }
    if (!email.includes('@') || !email.includes('.')) {
      setErrorMsg('Please enter a valid email address.'); return;
    }
    if (password.length < 6) {
      setErrorMsg('Password must be at least 6 characters long.'); return;
    }
    if (password !== confirmPassword) {
      setErrorMsg('Password and Confirm Password must match.'); return;
    }
    setLoading(true);
    try {
      const { data, error } = await supabase.auth.signUp({
        email: email.trim(), password,
        options: { data: { full_name: fullName.trim() } },
      });
      if (!error && data?.user) {
        localStorage.setItem('knowlix_reg_msg', 'Registration successful. Please login to continue.');
        router.push('/login');
        return;
      }
      const ok = await registerLocally(email.trim().toLowerCase(), password, fullName.trim());
      if (ok) router.push('/login');
    } catch {
      const ok = await registerLocally(email.trim().toLowerCase(), password, fullName.trim());
      if (ok) router.push('/login');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col items-center justify-center p-4" style={{ backgroundColor: 'var(--bg)' }}>

      {/* Theme toggle */}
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
          <h1 className="text-2xl font-bold" style={{ color: 'var(--text)' }}>Create your account</h1>
          <p className="text-sm mt-1" style={{ color: 'var(--text-muted)' }}>Get started with Knowlix AI Platform</p>
        </div>

        <div className="glass-panel p-8">
          {errorMsg && (
            <div className="mb-6 p-4 bg-red-500/10 border border-red-500/25 rounded-xl text-red-600 dark:text-red-400 text-xs flex items-center gap-2">
              <AlertCircle className="w-4 h-4 flex-shrink-0" />
              <span>{errorMsg}</span>
            </div>
          )}

          <form onSubmit={handleRegister} className="space-y-4">
            {[
              { label: 'Full Name', type: 'text', value: fullName, set: setFullName, placeholder: 'Jane Doe' },
              { label: 'Email Address', type: 'email', value: email, set: setEmail, placeholder: 'jane@example.com' },
              { label: 'Password', type: 'password', value: password, set: setPassword, placeholder: '••••••••' },
              { label: 'Confirm Password', type: 'password', value: confirmPassword, set: setConfirmPassword, placeholder: '••••••••' },
            ].map(({ label, type, value, set, placeholder }) => (
              <div key={label}>
                <label className="block text-xs font-semibold uppercase tracking-wider mb-1.5" style={{ color: 'var(--text-muted)' }}>
                  {label}
                </label>
                <input
                  type={type}
                  value={value}
                  onChange={(e) => set(e.target.value)}
                  placeholder={placeholder}
                  className="input-field"
                  required
                />
              </div>
            ))}

            <button type="submit" disabled={loading} className="w-full btn-primary py-3 mt-6 text-sm">
              {loading ? (
                <><Loader2 className="w-4 h-4 animate-spin no-theme-transition" /> Creating account...</>
              ) : (
                <>Register <ArrowRight className="w-4 h-4" /></>
              )}
            </button>
          </form>

          <div className="mt-6 pt-6 border-t text-center text-xs" style={{ borderColor: 'var(--border)', color: 'var(--text-muted)' }}>
            Already have an account?{' '}
            <Link href="/login" className="text-indigo-500 dark:text-indigo-400 font-semibold hover:underline">
              Sign In
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
