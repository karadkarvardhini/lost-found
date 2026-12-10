import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  AlertCircle,
  ArrowLeft,
  Calendar,
  CheckCircle2,
  Loader2,
  MapPin,
  Package,
  ShieldCheck,
  Sparkles,
  User,
} from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';
import MapPicker from '../components/MapPicker';
import { formatEventDate, getCategoryLabel, resolveImageUrl } from '../utils/itemHelpers';

export default function ItemDetailPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const [item, setItem] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [updatingStatus, setUpdatingStatus] = useState(false);
  const [scanningMatches, setScanningMatches] = useState(false);
  const [scanResult, setScanResult] = useState(null);

  useEffect(() => {
    let active = true;
    async function loadItem() {
      setLoading(true);
      try {
        const data = await apiRequest(`/api/items/${id}`);
        if (active) setItem(data);
      } catch (err) {
        if (active) setError(err.message || 'Item not found.');
      } finally {
        if (active) setLoading(false);
      }
    }
    loadItem();
    return () => {
      active = false;
    };
  }, [id]);

  async function handleToggleStatus() {
    if (!item) return;
    setUpdatingStatus(true);
    try {
      const nextStatus = item.status === 'resolved' ? 'open' : 'resolved';
      const updated = await apiRequest(`/api/items/${item.id}/status`, {
        method: 'PATCH',
        body: JSON.stringify({ status: nextStatus }),
      });
      setItem(updated);
    } catch (err) {
      setError(err.message);
    } finally {
      setUpdatingStatus(false);
    }
  }

  async function handleScanMatches() {
    if (!item) return;
    setScanningMatches(true);
    setScanResult(null);
    try {
      const found = await apiRequest(`/api/matches/scan/${item.id}`, { method: 'POST' });
      setScanResult(found.length);
    } catch (err) {
      setError(err.message);
    } finally {
      setScanningMatches(false);
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <Loader2 className="h-6 w-6 animate-spin text-indigo-600" />
      </div>
    );
  }

  if (error || !item) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12 sm:px-6">
        <div className="flex items-center gap-2.5 rounded-2xl border border-rose-200 bg-rose-50 p-5 text-sm text-rose-700">
          <AlertCircle className="h-5 w-5 shrink-0" />
          <span>{error || 'Item not found.'}</span>
        </div>
        <Link
          to="/explore"
          className="mt-4 inline-flex items-center gap-1.5 text-sm font-semibold text-indigo-600"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Explore
        </Link>
      </div>
    );
  }

  const isOwner = user?.uid === item.user_id;
  const isLost = item.type === 'lost';
  const imgSrc = resolveImageUrl(item.image_url);

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
      <Link
        to="/explore"
        className="inline-flex items-center gap-1.5 text-sm font-semibold text-slate-600 hover:text-indigo-600"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to Lost &amp; Found Board
      </Link>

      <div className="mt-5 grid gap-8 lg:grid-cols-12">
        {/* Image & Map */}
        <div className="space-y-6 lg:col-span-6">
          <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs">
            {imgSrc ? (
              <img src={imgSrc} alt={item.title} className="h-80 w-full object-cover" />
            ) : (
              <div className="flex h-64 flex-col items-center justify-center bg-slate-100 text-slate-400">
                <Package className="h-12 w-12" />
                <span className="mt-2 text-xs font-medium">No photo provided</span>
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-900">
              <MapPin className="h-4 w-4 text-indigo-600" />
              Reported Location: {item.location?.address}
            </h2>
            <MapPicker
              lat={item.location?.lat}
              lng={item.location?.lng}
              readOnly
              heightClass="h-56"
            />
          </div>
        </div>

        {/* Details Card */}
        <div className="lg:col-span-6">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={`rounded-full px-3 py-1 text-xs font-bold uppercase tracking-wide ${
                  isLost ? 'bg-rose-100 text-rose-700' : 'bg-emerald-100 text-emerald-700'
                }`}
              >
                {isLost ? 'Lost Item' : 'Found Item'}
              </span>
              <span className="rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700">
                {getCategoryLabel(item.category)}
              </span>
              <span
                className={`rounded-full px-3 py-1 text-xs font-semibold capitalize ${
                  item.status === 'resolved'
                    ? 'bg-slate-200 text-slate-700'
                    : 'bg-amber-50 text-amber-700'
                }`}
              >
                {item.status}
              </span>
            </div>

            <h1 className="mt-4 text-2xl font-bold text-slate-900">{item.title}</h1>
            <p className="mt-3 whitespace-pre-line text-sm leading-relaxed text-slate-600">
              {item.description}
            </p>

            {item.ai_tags?.length > 0 && (
              <div className="mt-5 flex flex-wrap gap-1.5">
                {item.ai_tags.map((tag) => (
                  <span
                    key={tag}
                    className="rounded-lg bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700"
                  >
                    #{tag}
                  </span>
                ))}
              </div>
            )}

            <div className="mt-6 space-y-2.5 border-t border-slate-100 pt-5 text-sm text-slate-600">
              <div className="flex items-center gap-2">
                <Calendar className="h-4 w-4 text-slate-400" />
                <span>
                  {isLost ? 'Lost on' : 'Found on'}:{' '}
                  <strong className="text-slate-800">
                    {formatEventDate(item.event_timestamp)}
                  </strong>
                </span>
              </div>
              <div className="flex items-center gap-2">
                <User className="h-4 w-4 text-slate-400" />
                <span>
                  Reported by:{' '}
                  <strong className="text-slate-800">{item.user_name || 'Detective User'}</strong>
                </span>
              </div>
            </div>

            {item.has_verification_questions && (
              <div className="mt-5 flex items-start gap-2.5 rounded-xl border border-indigo-200 bg-indigo-50/70 p-3.5 text-xs text-indigo-800">
                <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-indigo-600" />
                <span>
                  This found item has private ownership verification questions. AI matching &amp;
                  claim verification unlock in Phases 4 &amp; 5.
                </span>
              </div>
            )}

            {isOwner && (
              <div className="mt-6 space-y-3 border-t border-slate-100 pt-5">
                <div className="flex flex-wrap gap-2.5">
                  <button
                    type="button"
                    onClick={handleScanMatches}
                    disabled={scanningMatches}
                    className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white shadow-xs transition hover:bg-indigo-700 disabled:opacity-60"
                  >
                    {scanningMatches ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Sparkles className="h-4 w-4" />
                    )}
                    Scan for AI Matches
                  </button>

                  <button
                    type="button"
                    onClick={handleToggleStatus}
                    disabled={updatingStatus}
                    className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-60"
                  >
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                    {item.status === 'resolved' ? 'Reopen Report' : 'Mark as Resolved'}
                  </button>
                </div>

                {scanResult !== null && (
                  <div className="rounded-xl border border-indigo-200 bg-indigo-50 px-3.5 py-2.5 text-xs text-indigo-800">
                    Found <strong>{scanResult}</strong> potential match(es).{' '}
                    <Link to="/matches" className="font-semibold underline">
                      Open AI Match Inspector &rarr;
                    </Link>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
