import { Clock } from 'lucide-react';

export default function PhaseStubPage({ title, phaseLabel, description }) {
  return (
    <div className="mx-auto max-w-3xl px-4 py-14 sm:px-6">
      <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center shadow-xs">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
          <Clock className="h-6 w-6" />
        </div>
        <span className="mt-4 inline-block rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700">
          {phaseLabel}
        </span>
        <h1 className="mt-3 text-2xl font-bold text-slate-900">{title}</h1>
        <p className="mx-auto mt-2 max-w-md text-sm text-slate-600">{description}</p>
      </div>
    </div>
  );
}
