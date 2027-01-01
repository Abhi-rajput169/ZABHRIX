import { Link } from 'react-router-dom';
import {
  ArrowRight,
  FileSearch,
  Layers,
  ShieldCheck,
  Sparkles,
  UploadCloud,
  Users,
} from 'lucide-react';

const FEATURES = [
  {
    icon: UploadCloud,
    title: 'Bulk Resume Intake',
    desc: 'Securely upload up to 25 PDF/DOCX resumes at once with magic-byte validation, SHA-256 deduplication, and automatic text parsing.',
  },
  {
    icon: FileSearch,
    title: 'Human-Verified Intelligence',
    desc: 'Structured extraction pulls contact details, skills, experience, education, and certifications — always editable and verifiable by recruiters.',
  },
  {
    icon: Sparkles,
    title: 'Explainable AI Matching',
    desc: 'Transparent requirement scoring highlights missing mandatory skills and quotes exact resume evidence snippets for every recommendation.',
  },
  {
    icon: Layers,
    title: 'Structured Hiring Pipeline',
    desc: 'Manage openings from Draft to Published and move candidates through review, shortlist, interview, and hire with enforced rules.',
  },
  {
    icon: ShieldCheck,
    title: 'Multi-Tenant Security',
    desc: 'Strict organization isolation, Argon2 password hashing, JWT authentication, and role-based access control across every endpoint.',
  },
  {
    icon: Users,
    title: 'Candidate Portal',
    desc: 'Job seekers discover open roles, apply directly with their resume, track status changes live, and withdraw anytime.',
  },
];

export default function LandingPage() {
  return (
    <div>
      {/* Hero */}
      <section className="relative overflow-hidden border-b border-slate-200 bg-slate-950 text-white">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_top_right,rgba(99,102,241,0.28),transparent_50%),radial-gradient(circle_at_bottom_left,rgba(16,185,129,0.14),transparent_45%)]" />
        <div className="relative mx-auto max-w-7xl px-4 py-20 sm:px-6 sm:py-28 lg:px-8">
          <div className="max-w-3xl">
            <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-indigo-400/30 bg-indigo-500/10 px-3.5 py-1.5 text-xs font-semibold text-indigo-200">
              <Sparkles className="h-3.5 w-3.5" />
              Explainable Talent Intelligence Platform
            </div>
            <h1 className="text-4xl font-extrabold tracking-tight sm:text-5xl lg:text-6xl">
              Automate recruitment.
              <span className="block text-indigo-400">
                Keep humans in command.
              </span>
            </h1>
            <p className="mt-6 max-w-2xl text-base leading-relaxed text-slate-300 sm:text-lg">
              ZABHRIX streamlines job publishing, bulk resume parsing, explainable
              candidate matching, and full hiring pipelines — built as a secure,
              multi-tenant SaaS where recruiters always make the final call.
            </p>
            <div className="mt-9 flex flex-wrap gap-3">
              <Link
                to="/register?mode=org"
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-6 py-3 text-sm font-semibold text-white shadow-lg shadow-indigo-600/30 transition hover:bg-indigo-500"
              >
                Launch Recruiter Workspace
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                to="/jobs"
                className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-900/80 px-6 py-3 text-sm font-semibold text-white transition hover:border-slate-500 hover:bg-slate-800"
              >
                Browse Open Jobs
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* Capabilities */}
      <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8 lg:py-20">
        <div className="mb-12 max-w-2xl">
          <h2 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
            End-to-end hiring infrastructure
          </h2>
          <p className="mt-2 text-sm text-slate-600 sm:text-base">
            Every workflow connects cleanly to your PostgreSQL-backed FastAPI backend.
          </p>
        </div>

        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map(({ icon: Icon, title, desc }) => (
            <div
              key={title}
              className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs transition hover:border-indigo-200 hover:shadow-md"
            >
              <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
                <Icon className="h-5 w-5" />
              </div>
              <h3 className="text-base font-semibold text-slate-900">{title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">{desc}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
