import { Link } from 'react-router-dom';
import { Sparkles, X } from 'lucide-react';
import { useNotifications } from '../context/NotificationContext';

export default function NotificationToast() {
  const { latestToast, dismissToast, markAsRead } = useNotifications();

  if (!latestToast) return null;

  return (
    <div className="fixed right-4 bottom-4 z-50 w-full max-w-sm rounded-2xl border border-indigo-200 bg-white p-4 shadow-xl">
      <div className="flex items-start gap-3">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-indigo-600 text-white">
          <Sparkles className="h-4 w-4" />
        </div>
        <div className="min-w-0 flex-1">
          <div className="text-xs font-bold text-slate-900">{latestToast.title}</div>
          <p className="mt-0.5 line-clamp-2 text-xs text-slate-600">{latestToast.message}</p>
          <div className="mt-2.5 flex items-center gap-3">
            <Link
              to="/matches"
              onClick={() => {
                markAsRead(latestToast.id);
                dismissToast();
              }}
              className="text-xs font-semibold text-indigo-600 hover:text-indigo-700"
            >
              Inspect Match &rarr;
            </Link>
          </div>
        </div>
        <button
          type="button"
          onClick={dismissToast}
          className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          aria-label="Dismiss notification"
        >
          <X className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}
