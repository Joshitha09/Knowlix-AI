'use client';

import React, { useState, useEffect } from 'react';
import ProtectedRoute from '../../components/ProtectedRoute';
import Navbar from '../../components/Navbar';
import { supabase } from '../../lib/supabase';
import { useRouter } from 'next/navigation';
import { User, Mail, Calendar, LogOut, Shield } from 'lucide-react';

export default function ProfilePage() {
  const router = useRouter();
  const [userInfo, setUserInfo] = useState<{ email: string; fullName: string; createdAt: string }>({
    email: '', fullName: '', createdAt: new Date().toLocaleDateString(),
  });

  useEffect(() => {
    const getUserData = async () => {
      try {
        const { data: { session } } = await supabase.auth.getSession();
        if (session?.user) {
          const u = session.user;
          setUserInfo({
            email: u.email || 'user@knowlix.ai',
            fullName: u.user_metadata?.full_name || u.email || 'Knowlix User',
            createdAt: u.created_at ? new Date(u.created_at).toLocaleDateString() : '08 Sep 2026',
          });
          return;
        }
      } catch (e) {
        console.error('Profile fetch error:', e);
      }
      const localUserStr = localStorage.getItem('knowlix_user');
      if (localUserStr) {
        try {
          const parsed = JSON.parse(localUserStr);
          setUserInfo({
            email: parsed.email || 'devuser@knowlix.ai',
            fullName: parsed.fullName || 'Dev User',
            createdAt: '08 Sep 2026',
          });
        } catch (e) {}
      }
    };
    getUserData();
  }, []);

  const handleLogout = async () => {
    try { await supabase.auth.signOut(); } catch (e) {}
    localStorage.removeItem('knowlix_user');
    router.push('/login');
  };

  return (
    <ProtectedRoute>
      <div className="min-h-screen flex flex-col" style={{ backgroundColor: 'var(--bg)' }}>
        <Navbar />

        <main className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-12 flex-1 w-full space-y-8">
          <div>
            <h1 className="text-2xl font-bold" style={{ color: 'var(--text)' }}>User Profile</h1>
            <p className="text-sm mt-0.5" style={{ color: 'var(--text-muted)' }}>
              Account settings and authentication status
            </p>
          </div>

          <div className="glass-panel p-8 space-y-6">
            {/* Avatar row */}
            <div className="flex items-center gap-4 pb-6 border-b" style={{ borderColor: 'var(--border)' }}>
              <div className="w-16 h-16 rounded-2xl bg-indigo-600 flex items-center justify-center text-white font-bold text-2xl shadow-xl shadow-indigo-500/20">
                {userInfo.fullName.charAt(0).toUpperCase()}
              </div>
              <div>
                <h3 className="text-xl font-bold" style={{ color: 'var(--text)' }}>{userInfo.fullName}</h3>
                <p className="text-sm flex items-center gap-1.5 mt-0.5" style={{ color: 'var(--text-muted)' }}>
                  <Shield className="w-4 h-4 text-emerald-500" /> Authenticated Supabase User
                </p>
              </div>
            </div>

            {/* Info cards */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-6 text-sm">
              <div className="glass-card flex items-center gap-3">
                <Mail className="w-5 h-5 text-indigo-500 dark:text-indigo-400 flex-shrink-0" />
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--text-faint)' }}>
                    Email Address
                  </p>
                  <p className="font-medium mt-0.5" style={{ color: 'var(--text)' }}>{userInfo.email}</p>
                </div>
              </div>
              <div className="glass-card flex items-center gap-3">
                <Calendar className="w-5 h-5 text-indigo-500 dark:text-indigo-400 flex-shrink-0" />
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--text-faint)' }}>
                    Account Created
                  </p>
                  <p className="font-medium mt-0.5" style={{ color: 'var(--text)' }}>{userInfo.createdAt}</p>
                </div>
              </div>
            </div>

            {/* Sign out */}
            <div className="pt-6 border-t flex justify-end" style={{ borderColor: 'var(--border)' }}>
              <button
                onClick={handleLogout}
                className="btn-secondary flex items-center gap-2 text-sm text-red-500 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-500/10 border-red-200 dark:border-red-500/20"
              >
                <LogOut className="w-4 h-4" /> Sign Out
              </button>
            </div>
          </div>
        </main>
      </div>
    </ProtectedRoute>
  );
}
