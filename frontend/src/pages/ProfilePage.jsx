import { useState } from 'react';
import { CheckCircle2, Mail, RefreshCw, ShieldCheck, AlertTriangle } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../api/client';

export default function ProfilePage() {
  const { user, profile, syncWarning, syncProfile } = useAuth();
  const [refreshing, setRefreshing] = useState(false);
  const [backendMe, setBackendMe] = useState(null);
  const [meError, setMeError] = useState('');

  async function handleVerifyBackend() {
    setRefreshing(true);
    setMeError('');
    try {
      await syncProfile();
      const me = await apiRequest('/api/auth/me');
      setBackendMe(me);
    } catch (err) {
      setMeError(err.message);
    } finally {
      setRefreshing(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            {user?.photoURL ? (
              <img
                src={user.photoURL}
                alt={profile?.display_name || 'User'}
                className="h-14 w-14 rounded-2xl object-cover ring-2 ring-indigo-100"
              />
            ) : (
              <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-indigo-100 text-xl font-bold text-indigo-700">
                {(profile?.display_name || user?.email || 'D')[0].toUpperCase()}
              </div>
            )}
            <div>
              <h1 className="text-xl font-bold text-slate-900">
                {profile?.display_name || user?.displayName || 'Detective User'}
              </h1>
              <p className="mt-0.5 flex items-center gap-1.5 text-sm text-slate-500">
                <Mail className="h-3.5 w-3.5" />
                {user?.email}
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={handleVerifyBackend}
            disabled={refreshing}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-60"
          >
            <RefreshCw className={`h-4 w-4 ${refreshing ? 'animate-spin' : ''}`} />
            Verify Backend Token
          </button>
        </div>

        <div className="mt-6 grid gap-4 sm:grid-cols-2">
          <div className="rounded-xl border border-slate-100 bg-slate-50 p-4">
            <div className="text-xs font-semibold uppercase tracking-wide text-slate-400">
              Firebase UID
            </div>
            <div className="mt-1 truncate font-mono text-xs text-slate-700">{user?.uid}</div>
          </div>

          <div className="rounded-xl border border-slate-100 bg-slate-50 p-4">
            <div className="text-xs font-semibold uppercase tracking-wide text-slate-400">
              Firestore Sync Status
            </div>
            <div className="mt-1 flex items-center gap-1.5 text-sm font-medium">
              {profile ? (
                <>
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  <span className="text-emerald-700">Synced with FastAPI</span>
                </>
              ) : (
                <>
                  <AlertTriangle className="h-4 w-4 text-amber-500" />
                  <span className="text-amber-700">
                    {syncWarning || 'Pending backend sync'}
                  </span>
                </>
              )}
            </div>
          </div>
        </div>

        {meError && (
          <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
            {meError}
          </div>
        )}

        {backendMe && (
          <div className="mt-5 rounded-xl border border-emerald-200 bg-emerald-50/70 p-4">
            <div className="flex items-center gap-2 text-sm font-semibold text-emerald-800">
              <ShieldCheck className="h-4 w-4" />
              Protected Endpoint Response (`GET /api/auth/me`)
            </div>
            <pre className="mt-2 overflow-x-auto text-xs text-emerald-900">
              {JSON.stringify(backendMe, null, 2)}
            </pre>
          </div>
        )}
      </div>
    </div>
  );
}
