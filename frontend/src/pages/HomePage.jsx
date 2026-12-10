import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Search,
  ShieldCheck,
  Sparkles,
  MapPin,
  Bell,
  ArrowRight,
  Camera,
  CheckCircle2,
} from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function HomePage() {
  const { user } = useAuth();
  const [stats, setStats] = useState({ lost: 0, found: 0, resolved: 0 });

  useEffect(() => {
    let active = true;
    async function loadStats() {
      try {
        const items = await apiRequest('/api/items?limit=100');
        if (!active || !Array.isArray(items)) return;
        setStats({
          lost: items.filter((i) => i.type === 'lost' && i.status !== 'resolved').length,
          found: items.filter((i) => i.type === 'found' && i.status !== 'resolved').length,
          resolved: items.filter((i) => i.status === 'resolved').length,
        });
      } catch {
        // leave default zero counts if backend is unreachable
      }
    }
    loadStats();
    return () => {
      active = false;
    };
  }, []);

  return (
    <main className="mx-auto max-w-6xl px-4 py-12 sm:px-6 lg:py-16">
      <div className="grid gap-10 lg:grid-cols-12 lg:items-center">
        <div className="lg:col-span-7">
          <div className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-indigo-50/80 px-3.5 py-1 text-xs font-semibold text-indigo-700">
            <Sparkles className="h-3.5 w-3.5" />
            AI-Powered Visual, Text &amp; Spatio-Temporal Matching
          </div>
          <h1 className="mt-4 text-4xl font-extrabold tracking-tight text-slate-900 sm:text-5xl">
            Reunite lost items with{' '}
            <span className="bg-gradient-to-r from-indigo-600 to-violet-600 bg-clip-text text-transparent">
              intelligent detective work.
            </span>
          </h1>
          <p className="mt-4 max-w-2xl text-base leading-relaxed text-slate-600 sm:text-lg">
            Report lost or found belongings with photos, timestamps, and map coordinates. Our AI
            engine scores visual and semantic similarity, validates spatio-temporal plausibility, and
            verifies ownership before sharing contact details.
          </p>

          <div className="mt-8 flex flex-wrap gap-3">
            <Link
              to={user ? '/report' : '/auth?mode=signup'}
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white shadow-sm shadow-indigo-600/20 transition hover:bg-indigo-700"
            >
              {user ? 'Report Lost or Found Item' : 'Get Started — Report an Item'}
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              to="/explore"
              className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-5 py-3 text-sm font-semibold text-slate-700 shadow-xs transition hover:bg-slate-50"
            >
              Browse Lost &amp; Found Board
            </Link>
          </div>
        </div>

        {/* How It Works & Live Activity Card */}
        <div className="lg:col-span-5">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
                How Detective Works
              </h2>
              <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-700">
                3-Step Recovery
              </span>
            </div>

            <div className="mt-4 space-y-3">
              <StepRow
                step="1"
                icon={Camera}
                title="Report with Photo & Map Pin"
                description="Upload an image for instant AI tagging and mark where & when it happened."
              />
              <StepRow
                step="2"
                icon={Sparkles}
                title="AI Similarity & Geo-Time Match"
                description="We compare visuals, descriptions, distance, and timeline plausibility."
              />
              <StepRow
                step="3"
                icon={CheckCircle2}
                title="Verify Ownership & Reunite"
                description="Claimants answer hidden security questions before contact details unlock."
              />
            </div>

            <div className="mt-5 grid grid-cols-3 gap-2.5 border-t border-slate-100 pt-4 text-center">
              <div className="rounded-xl bg-rose-50/70 px-2 py-2.5">
                <div className="text-lg font-bold text-rose-700">{stats.lost}</div>
                <div className="text-[11px] font-medium text-rose-600">Open Lost</div>
              </div>
              <div className="rounded-xl bg-emerald-50/70 px-2 py-2.5">
                <div className="text-lg font-bold text-emerald-700">{stats.found}</div>
                <div className="text-[11px] font-medium text-emerald-600">Open Found</div>
              </div>
              <div className="rounded-xl bg-indigo-50/70 px-2 py-2.5">
                <div className="text-lg font-bold text-indigo-700">{stats.resolved}</div>
                <div className="text-[11px] font-medium text-indigo-600">Reunited</div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Core Capabilities */}
      <div className="mt-14 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
        <FeatureCard
          icon={Search}
          title="Multi-Modal AI"
          description="Matches images and descriptions even when reporters describe items differently."
        />
        <FeatureCard
          icon={MapPin}
          title="Geo & Time Aware"
          description="Factors Haversine distance and causal lost-before-found timestamps."
        />
        <FeatureCard
          icon={ShieldCheck}
          title="Ownership Verification"
          description="Hidden AI-assisted security questions protect items from false claims."
        />
        <FeatureCard
          icon={Bell}
          title="Realtime Alerts"
          description="Instant notifications when high-confidence matches or claims appear."
        />
      </div>
    </main>
  );
}

function StepRow({ step, icon: Icon, title, description }) {
  return (
    <div className="flex items-start gap-3 rounded-xl border border-slate-100 bg-slate-50/70 p-3">
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-600 text-xs font-bold text-white">
        {step}
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-1.5 text-sm font-semibold text-slate-800">
          <Icon className="h-3.5 w-3.5 text-indigo-600" />
          {title}
        </div>
        <p className="mt-0.5 text-xs leading-relaxed text-slate-500">{description}</p>
      </div>
    </div>
  );
}

function FeatureCard({ icon: Icon, title, description }) {
  return (
    <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs transition hover:border-indigo-200 hover:shadow-sm">
      <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
        <Icon className="h-5 w-5" />
      </div>
      <h3 className="mt-4 text-base font-semibold text-slate-900">{title}</h3>
      <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{description}</p>
    </div>
  );
}
