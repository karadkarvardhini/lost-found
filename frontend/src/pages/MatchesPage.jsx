import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, Loader2, Radar, ShieldCheck, Sparkles } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';
import MatchCard from '../components/MatchCard';
import ClaimReviewCard from '../components/ClaimReviewCard';
import VerificationModal from '../components/VerificationModal';

export default function MatchesPage() {
  const { user } = useAuth();
  const [matches, setMatches] = useState([]);
  const [claims, setClaims] = useState([]);
  const [myItems, setMyItems] = useState([]);
  const [selectedItemId, setSelectedItemId] = useState('');
  const [activeTab, setActiveTab] = useState('all'); // 'all' | 'lost' | 'found' | 'claims'
  const [activeVerifyMatch, setActiveVerifyMatch] = useState(null);
  const [loading, setLoading] = useState(true);
  const [scanning, setScanning] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  const loadData = useCallback(async () => {
    if (!user) return;
    setLoading(true);
    setError('');
    try {
      const roleParam = activeTab === 'lost' || activeTab === 'found' ? `?role=${activeTab}` : '';
      const [matchList, claimList, itemList] = await Promise.all([
        apiRequest(`/api/matches${roleParam}`),
        apiRequest('/api/claims'),
        apiRequest(`/api/items?user_id=${encodeURIComponent(user.uid)}`),
      ]);
      setMatches(matchList);
      setClaims(claimList);
      setMyItems(itemList);
      if (itemList.length && !selectedItemId) {
        setSelectedItemId(itemList[0].id);
      }
    } catch (err) {
      setError(err.message || 'Could not load matches.');
    } finally {
      setLoading(false);
    }
  }, [user, activeTab, selectedItemId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  async function handleRunScan() {
    if (!selectedItemId) return;
    setScanning(true);
    setNotice('');
    setError('');
    try {
      const scanned = await apiRequest(`/api/matches/scan/${selectedItemId}`, {
        method: 'POST',
      });
      setNotice(`Scan complete — found ${scanned.length} potential match(es) above threshold.`);
      await loadData();
    } catch (err) {
      setError(err.message || 'Scan failed.');
    } finally {
      setScanning(false);
    }
  }

  async function handleDismiss(matchId) {
    try {
      await apiRequest(`/api/matches/${matchId}/dismiss`, { method: 'PATCH' });
      setMatches((prev) => prev.filter((m) => m.id !== matchId));
    } catch (err) {
      setError(err.message || 'Could not dismiss match.');
    }
  }

  async function handleClaimSubmitted(newClaim) {
    setActiveVerifyMatch(null);
    setActiveTab('claims');
    setNotice(
      `Verification submitted! AI Confidence: ${Math.round(
        (newClaim.ai_confidence || 0) * 100
      )}%. The finder has been notified to review your claim.`
    );
    await loadData();
  }

  async function handleClaimDecision(claimId, decision, handoffNote) {
    setError('');
    try {
      await apiRequest(`/api/claims/${claimId}/decision`, {
        method: 'POST',
        body: JSON.stringify({ decision, handoff_note: handoffNote || null }),
      });
      setNotice(
        decision === 'approved'
          ? 'Claim approved! Safe handoff contact details have been shared.'
          : 'Claim rejected.'
      );
      await loadData();
    } catch (err) {
      setError(err.message || 'Could not update claim decision.');
    }
  }

  const pendingClaimsCount = claims.filter((c) => c.status === 'pending_review').length;

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
            AI Match Inspector
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Ranked lost &amp; found matches and ownership verification claims.
          </p>
        </div>

        <div className="flex flex-wrap rounded-xl bg-slate-100 p-1">
          {[
            { id: 'all', label: 'All Matches' },
            { id: 'lost', label: 'My Lost' },
            { id: 'found', label: 'My Found' },
            {
              id: 'claims',
              label: pendingClaimsCount > 0 ? `Claims (${pendingClaimsCount})` : 'Claims',
            },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={`rounded-lg px-3.5 py-1.5 text-xs font-semibold transition ${
                activeTab === tab.id
                  ? 'bg-white text-slate-900 shadow-xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {/* Manual Scan Bar */}
      {activeTab !== 'claims' && myItems.length > 0 && (
        <div className="mt-6 flex flex-wrap items-center gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
            <Radar className="h-4 w-4 text-indigo-600" />
            Re-scan Item:
          </div>
          <select
            value={selectedItemId}
            onChange={(e) => setSelectedItemId(e.target.value)}
            className="flex-1 min-w-[200px] rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-800 outline-none focus:border-indigo-500"
          >
            {myItems.map((item) => (
              <option key={item.id} value={item.id}>
                [{item.type.toUpperCase()}] {item.title}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={handleRunScan}
            disabled={scanning}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white shadow-xs transition hover:bg-indigo-700 disabled:opacity-60"
          >
            {scanning ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Sparkles className="h-4 w-4" />
            )}
            Run AI Match Scan
          </button>
        </div>
      )}

      {notice && (
        <div className="mt-4 rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-3 text-sm text-indigo-800">
          {notice}
        </div>
      )}

      {error && (
        <div className="mt-4 flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="flex min-h-[260px] items-center justify-center">
          <Loader2 className="h-6 w-6 animate-spin text-indigo-600" />
        </div>
      ) : activeTab === 'claims' ? (
        claims.length === 0 ? (
          <div className="mt-8 rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center">
            <ShieldCheck className="mx-auto h-8 w-8 text-indigo-500" />
            <h3 className="mt-3 text-base font-semibold text-slate-900">
              No ownership claims yet
            </h3>
            <p className="mx-auto mt-1 max-w-md text-sm text-slate-500">
              When a lost-item owner answers verification questions on a match, the claim appears
              here for review and handoff.
            </p>
          </div>
        ) : (
          <div className="mt-6 space-y-5">
            {claims.map((claim) => (
              <ClaimReviewCard
                key={claim.id}
                claim={claim}
                currentUserId={user?.uid}
                onDecide={handleClaimDecision}
              />
            ))}
          </div>
        )
      ) : matches.length === 0 ? (
        <div className="mt-8 rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center">
          <Sparkles className="mx-auto h-8 w-8 text-indigo-500" />
          <h3 className="mt-3 text-base font-semibold text-slate-900">No AI matches found yet</h3>
          <p className="mx-auto mt-1 max-w-md text-sm text-slate-500">
            Matches appear automatically when a Lost report and a Found report cross our similarity,
            location, and timeline thresholds.
          </p>
          <Link
            to="/report"
            className="mt-4 inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white"
          >
            Report an Item
          </Link>
        </div>
      ) : (
        <div className="mt-6 space-y-5">
          {matches.map((match) => (
            <MatchCard
              key={match.id}
              match={match}
              currentUserId={user?.uid}
              onDismiss={handleDismiss}
              onVerifyClick={(m) => setActiveVerifyMatch(m)}
            />
          ))}
        </div>
      )}

      {activeVerifyMatch && (
        <VerificationModal
          match={activeVerifyMatch}
          onClose={() => setActiveVerifyMatch(null)}
          onSubmitted={handleClaimSubmitted}
        />
      )}
    </div>
  );
}
