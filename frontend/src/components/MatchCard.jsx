import { Link } from 'react-router-dom';
import {
  Clock,
  FileText,
  Image as ImageIcon,
  MapPin,
  Package,
  ShieldCheck,
  Sparkles,
  XCircle,
} from 'lucide-react';
import { formatEventDate, resolveImageUrl } from '../utils/itemHelpers';

function formatTimeDelta(hours) {
  const abs = Math.abs(hours);
  const label = abs < 24 ? `${abs.toFixed(1)}h` : `${(abs / 24).toFixed(1)}d`;
  if (hours >= 0) return `Found ${label} after lost`;
  return `Found ${label} before lost`;
}

function ScoreBar({ icon: Icon, label, value, sublabel }) {
  const pct = Math.round((value || 0) * 100);
  return (
    <div>
      <div className="mb-1 flex items-center justify-between text-xs">
        <span className="inline-flex items-center gap-1.5 font-medium text-slate-700">
          <Icon className="h-3.5 w-3.5 text-indigo-600" />
          {label}
        </span>
        <span className="font-semibold text-slate-900">
          {pct}%{' '}
          {sublabel && <span className="font-normal text-slate-500">({sublabel})</span>}
        </span>
      </div>
      <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
        <div
          className="h-full rounded-full bg-indigo-600 transition-all"
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

function MiniItemTile({ item, badgeLabel, badgeClass }) {
  const imgSrc = resolveImageUrl(item.image_url);
  return (
    <Link
      to={`/items/${item.id}`}
      className="flex gap-3 rounded-xl border border-slate-200 bg-slate-50/60 p-3 transition hover:border-indigo-200 hover:bg-white"
    >
      <div className="h-16 w-16 shrink-0 overflow-hidden rounded-lg bg-slate-200">
        {imgSrc ? (
          <img src={imgSrc} alt={item.title} className="h-full w-full object-cover" />
        ) : (
          <div className="flex h-full w-full items-center justify-center text-slate-400">
            <Package className="h-6 w-6" />
          </div>
        )}
      </div>
      <div className="min-w-0 flex-1">
        <span className={`inline-block rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${badgeClass}`}>
          {badgeLabel}
        </span>
        <div className="mt-1 truncate text-sm font-bold text-slate-900">{item.title}</div>
        <div className="mt-0.5 truncate text-xs text-slate-500">{item.location?.address}</div>
        <div className="mt-0.5 text-[11px] text-slate-400">
          {formatEventDate(item.event_timestamp)}
        </div>
      </div>
    </Link>
  );
}

export default function MatchCard({ match, currentUserId, onDismiss, onVerifyClick }) {
  const totalPct = Math.round((match.scores?.total || 0) * 100);
  const badgeColor =
    totalPct >= 80
      ? 'bg-emerald-100 text-emerald-800 ring-emerald-200'
      : totalPct >= 60
        ? 'bg-indigo-100 text-indigo-800 ring-indigo-200'
        : 'bg-amber-100 text-amber-800 ring-amber-200';

  const isLostOwner = currentUserId === match.lost_item.user_id;
  const bothHaveImages = Boolean(match.lost_item.image_url && match.found_item.image_url);

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs transition hover:shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
        <div className="flex items-center gap-2.5">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-bold ring-1 ${badgeColor}`}
          >
            <Sparkles className="h-3.5 w-3.5" />
            {totalPct}% AI Match
          </span>
          <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium capitalize text-slate-600">
            {match.status.replaceAll('_', ' ')}
          </span>
        </div>

        <div className="flex items-center gap-2">
          {isLostOwner && match.status !== 'verified' && (
            <button
              type="button"
              onClick={() => onVerifyClick?.(match)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow-xs transition hover:bg-indigo-700"
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              Verify Ownership
            </button>
          )}
          <button
            type="button"
            onClick={() => onDismiss?.(match.id)}
            className="inline-flex items-center gap-1 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 transition hover:bg-rose-50 hover:text-rose-700"
          >
            <XCircle className="h-3.5 w-3.5" />
            Dismiss
          </button>
        </div>
      </div>

      {/* Side-by-side item comparison */}
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <MiniItemTile
          item={match.lost_item}
          badgeLabel="Lost Report"
          badgeClass="bg-rose-100 text-rose-700"
        />
        <MiniItemTile
          item={match.found_item}
          badgeLabel="Found Report"
          badgeClass="bg-emerald-100 text-emerald-700"
        />
      </div>

      {/* 4-Factor Score Breakdown */}
      <div className="mt-5 grid gap-3.5 rounded-xl border border-slate-100 bg-slate-50/70 p-4 sm:grid-cols-2">
        <ScoreBar
          icon={ImageIcon}
          label="Image Similarity"
          value={match.scores?.image}
          sublabel={bothHaveImages ? 'visual match' : 'text-only fallback'}
        />
        <ScoreBar
          icon={FileText}
          label="Text & Tags Similarity"
          value={match.scores?.text}
        />
        <ScoreBar
          icon={MapPin}
          label="Location Proximity"
          value={match.scores?.location}
          sublabel={`${match.distance_km} km apart`}
        />
        <ScoreBar
          icon={Clock}
          label="Timeline Plausibility"
          value={match.scores?.time}
          sublabel={formatTimeDelta(match.time_delta_hours)}
        />
      </div>
    </div>
  );
}
