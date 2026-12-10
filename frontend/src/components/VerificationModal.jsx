import { useEffect, useState } from 'react';
import { AlertCircle, Loader2, ShieldCheck, X } from 'lucide-react';
import { apiRequest } from '../api/client';

export default function VerificationModal({ match, onClose, onSubmitted }) {
  const [questions, setQuestions] = useState([]);
  const [answers, setAnswers] = useState({});
  const [additionalProof, setAdditionalProof] = useState('');
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    async function loadQuestions() {
      setLoading(true);
      setError('');
      try {
        const qs = await apiRequest(`/api/claims/match/${match.id}/questions`);
        if (active) {
          setQuestions(qs);
          const initial = {};
          qs.forEach((q) => {
            initial[q.id] = '';
          });
          setAnswers(initial);
        }
      } catch (err) {
        if (active) setError(err.message || 'Could not load verification questions.');
      } finally {
        if (active) setLoading(false);
      }
    }
    loadQuestions();
    return () => {
      active = false;
    };
  }, [match.id]);

  async function handleSubmit(e) {
    e.preventDefault();
    setSubmitting(true);
    setError('');
    try {
      const payload = {
        match_id: match.id,
        answers: questions.map((q) => ({
          id: q.id,
          answer: (answers[q.id] || '').trim(),
        })),
        additional_proof: additionalProof.trim() || null,
      };
      const claim = await apiRequest('/api/claims', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      onSubmitted?.(claim);
    } catch (err) {
      setError(err.message || 'Could not submit verification answers.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-xs">
      <div className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-slate-900">Verify Ownership</h2>
              <p className="text-xs text-slate-500">
                Answer the finder&apos;s security questions for &ldquo;{match.found_item.title}&rdquo;
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            aria-label="Close modal"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {error && (
          <div className="mt-4 flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {loading ? (
          <div className="flex min-h-[160px] items-center justify-center">
            <Loader2 className="h-6 w-6 animate-spin text-indigo-600" />
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            {questions.map((q, idx) => (
              <div key={q.id}>
                <label className="mb-1.5 block text-xs font-semibold text-slate-700">
                  {idx + 1}. {q.question}
                </label>
                <input
                  type="text"
                  required
                  value={answers[q.id] || ''}
                  onChange={(e) =>
                    setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))
                  }
                  placeholder="Enter your answer..."
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20"
                />
              </div>
            ))}

            <div>
              <label className="mb-1.5 block text-xs font-semibold text-slate-700">
                Additional Proof (Optional)
              </label>
              <textarea
                rows={2}
                value={additionalProof}
                onChange={(e) => setAdditionalProof(e.target.value)}
                placeholder="Any extra identifying detail, receipt info, or serial number suffix..."
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm outline-none focus:border-indigo-500"
              />
            </div>

            <div className="flex justify-end gap-2.5 pt-2">
              <button
                type="button"
                onClick={onClose}
                className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2 text-sm font-semibold text-white shadow-xs transition hover:bg-indigo-700 disabled:opacity-60"
              >
                {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
                Submit Verification
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
