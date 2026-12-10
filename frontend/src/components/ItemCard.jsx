import { Link } from 'react-router-dom';
import { Calendar, MapPin, Package, ShieldCheck } from 'lucide-react';
import { formatEventDate, getCategoryLabel, resolveImageUrl } from '../utils/itemHelpers';

export default function ItemCard({ item }) {
  const isLost = item.type === 'lost';
  const imgSrc = resolveImageUrl(item.image_url);

  return (
    <Link
      to={`/items/${item.id}`}
      className="group flex flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs transition hover:-translate-y-0.5 hover:border-indigo-200 hover:shadow-md"
    >
      <div className="relative h-48 w-full overflow-hidden bg-slate-100">
        {imgSrc ? (
          <img
            src={imgSrc}
            alt={item.title}
            className="h-full w-full object-cover transition duration-300 group-hover:scale-105"
          />
        ) : (
          <div className="flex h-full w-full flex-col items-center justify-center text-slate-400">
            <Package className="h-10 w-10" />
            <span className="mt-1.5 text-xs font-medium">No photo uploaded</span>
          </div>
        )}

        <div className="absolute top-3 left-3 flex items-center gap-1.5">
          <span
            className={`rounded-full px-2.5 py-1 text-xs font-bold uppercase tracking-wide shadow-xs ${
              isLost
                ? 'bg-rose-600 text-white'
                : 'bg-emerald-600 text-white'
            }`}
          >
            {isLost ? 'Lost' : 'Found'}
          </span>
          {item.status === 'resolved' && (
            <span className="rounded-full bg-slate-900/80 px-2.5 py-1 text-xs font-semibold text-white">
              Resolved
            </span>
          )}
        </div>

        {item.has_verification_questions && (
          <div
            title="Protected by ownership verification questions"
            className="absolute top-3 right-3 inline-flex items-center gap-1 rounded-full bg-white/95 px-2.5 py-1 text-[11px] font-semibold text-indigo-700 shadow-xs"
          >
            <ShieldCheck className="h-3.5 w-3.5" />
            Verified Claim
          </div>
        )}
      </div>

      <div className="flex flex-1 flex-col p-4">
        <div className="text-xs font-semibold uppercase tracking-wider text-indigo-600">
          {getCategoryLabel(item.category)}
        </div>
        <h3 className="mt-1 line-clamp-1 text-base font-bold text-slate-900 group-hover:text-indigo-700">
          {item.title}
        </h3>
        <p className="mt-1.5 line-clamp-2 flex-1 text-sm text-slate-600">{item.description}</p>

        {item.ai_tags?.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-1.5">
            {item.ai_tags.slice(0, 4).map((tag) => (
              <span
                key={tag}
                className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600"
              >
                #{tag}
              </span>
            ))}
          </div>
        )}

        <div className="mt-4 space-y-1.5 border-t border-slate-100 pt-3 text-xs text-slate-500">
          <div className="flex items-center gap-1.5 truncate">
            <MapPin className="h-3.5 w-3.5 shrink-0 text-slate-400" />
            <span className="truncate">{item.location?.address}</span>
          </div>
          <div className="flex items-center gap-1.5">
            <Calendar className="h-3.5 w-3.5 shrink-0 text-slate-400" />
            <span>{formatEventDate(item.event_timestamp)}</span>
          </div>
        </div>
      </div>
    </Link>
  );
}
