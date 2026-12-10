import { useState } from 'react';
import { CheckCircle2, Loader2, Mail, ShieldCheck, Sparkles, XCircle } from 'lucide-react';

export default function ClaimReviewCard({ claim, currentUserId, onDecide }) {
  const [handoffNote, setHandoffNote] = useState('');
  const [deciding, setDeciding] = useState(false);

  const isFinder = currentUserId === claim.finder_id;
  const pct = Math.round((claim.ai_confidence || 0) * 100);
  const answerMap = Object.fromEntries(
    (claim.submitted_answers || []).map((a) => [a.id, a.answer])
  );

  const statusBadge =
    claim.status === 'approved'
      ? 'bg-emerald-100 text-emerald-800'
      : claim.status === 'rejected'
        ? 'bg-rose-100 text-rose-800'
        : 'bg-amber-100 text-amber-800';

  async function submitDecision(decision) {
    setDeciding(true);
    try {
      await onDecide?.(claim.id, decision, handoffNote);
    } finally {
      setDeciding(false);
    }
  }

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className={`rounded-full px-2.5 py-0.5 text-xs font-bold capitalize ${statusBadge}`}>
              {claim.status.replaceAll('_', ' ')}
            </span>
            <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700">
              <Sparkles className="h-3 w-3" />
              AI Confidence: {pct}%
            </span>
          </div>
          <h3 className="mt-2 text-base font-bold text-slate-900">
            Claim for &ldquo;{claim.found_item_title || 'Found Item'}&rdquo;
          </h3>
          <p className="text-xs text-slate-500">
            {isFinder
              ? `Submitted by ${claim.claimant_name || 'Claimant'}`
              : `Your claim against "${claim.lost_item_title || 'Lost Item'}"`}
          </p>
        </div>
      </div>

      {claim.ai_reasoning && (
        <div className="mt-4 rounded-xl border border-indigo-100 bg-indigo-50/60 px-3.5 py-2.5 text-xs text-indigo-900">
          <strong>AI Evaluation:</strong> {claim.ai_reasoning}
        </div>
      )}

      {/* Q&A List */}
      <div className="mt-4 space-y-2.5">
        {(claim.questions || []).map((q, idx) => (
          <div key={q.id} className="rounded-xl border border-slate-100 bg-slate-50 p-3">
            <div className="text-xs font-semibold text-slate-600">
              Q{idx + 1}: {q.question}
            </div>
            <div className="mt-1 text-sm font-medium text-slate-900">
              {answerMap[q.id] || '—'}
            </div>
          </div>
        ))}
        {claim.additional_proof && (
          <div className="rounded-xl border border-slate-100 bg-slate-50 p-3">
            <div className="text-xs font-semibold text-slate-600">Additional Proof</div>
            <div className="mt-1 text-sm text-slate-800">{claim.additional_proof}</div>
          </div>
        )}
      </div>

      {/* Finder Review Controls */}
      {isFinder && claim.status === 'pending_review' && (
        <div className="mt-5 space-y-3 border-t border-slate-100 pt-4">
          <input
            type="text"
            value={handoffNote}
            onChange={(e) => setHandoffNote(e.target.value)}
            placeholder="Optional handoff instructions (e.g. Meet at Main Campus Security Desk)"
            className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm outline-none focus:border-indigo-500"
          />
          <div className="flex flex-wrap gap-2.5">
            <button
              type="button"
              onClick={() => submitDecision('approved')}
              disabled={deciding}
              className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white shadow-xs transition hover:bg-emerald-700 disabled:opacity-60"
            >
              {deciding ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <CheckCircle2 className="h-3.5 w-3.5" />}
              Approve &amp; Share Contact
            </button>
            <button
              type="button"
              onClick={() => submitDecision('rejected')}
              disabled={deciding}
              className="inline-flex items-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2 text-xs font-semibold text-rose-700 transition hover:bg-rose-100 disabled:opacity-60"
            >
              <XCircle className="h-3.5 w-3.5" />
              Reject Claim
            </button>
          </div>
        </div>
      )}

      {/* Approved Handoff Card */}
      {claim.status === 'approved' && (
        <div className="mt-5 rounded-xl border border-emerald-200 bg-emerald-50 p-4">
          <div className="flex items-center gap-2 text-sm font-bold text-emerald-800">
            <ShieldCheck className="h-4 w-4" />
            Ownership Verified — Safe Handoff Unlocked
          </div>
          {claim.handoff_contact && (
            <div className="mt-2 flex items-center gap-2 text-sm text-emerald-900">
              <Mail className="h-4 w-4 shrink-0" />
              <span>
                Finder Contact: <strong>{claim.handoff_contact}</strong>
              </span>
            </div>
          )}
          {claim.handoff_note && (
            <p className="mt-1 text-xs text-emerald-800">
              <strong>Note:</strong> {claim.handoff_note}
            </p>
          )}
        </div>
      )}
    </div>
  );
}
